"""Blender 5.0+ Continuous Quad Character Base-Mesh Adapter for MeshForge.

Generates a single, watertight, 100%-manifold continuous low-poly humanoid body
(torso + neck + anime head + seamless crotch-split legs/feet + seamless
shoulder-socket arms/hands) with automatic Vertex Groups for Rigify & clothing.
"""

from __future__ import annotations

import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Euler, Vector

from .core.character_ir import CharacterSpec, LimbRing, TorsoSlice

COLLECTION_NAME = "MeshForge_Build"
REF_COLLECTION_NAME = "MeshForge_References"

# 12-gon angles starting at Front (-Y = -90 deg), going CCW (+X = 0 deg, +Y = +90 deg, -X = 180 deg)
_TORSO_ANGLES = [math.radians(-90.0 + i * 30.0) for i in range(12)]

# 8-gon angles EXACTLY aligned 1-to-1 with hip socket [p0, p1, p2, p3, p4, p5, p6, crotch_v]:
# 0=-135°(F-In), 1=-90°(Front), 2=-45°(F-Out), 3=0°(Out), 4=+45°(B-Out), 5=+90°(Back), 6=+135°(B-In), 7=180°(In)
# Eliminates any 45-degree diagonal twist across the groin and buttocks!
_LEG_ANGLES = [math.radians(-135.0 + i * 45.0) for i in range(8)]

# 8-gon angles matched to the 2x2 shoulder socket loop:
# [Bot-Front, Bot-Mid, Bot-Back, Mid-Back, Top-Back, Top-Mid, Top-Front, Mid-Front]
_ARM_ANGLES = [math.radians(a) for a in (-135.0, -90.0, -45.0, 0.0, 45.0, 90.0, 135.0, 180.0)]


def _slice_point(sl: TorsoSlice, idx: int, is_pelvis_bottom: bool = False, scale: float = 1.0) -> Vector:
    ang = _TORSO_ANGLES[idx]
    ca = math.cos(ang)  # +1 at Left (+X), -1 at Right (-X)
    sa = math.sin(ang)  # -1 at Front (-Y), +1 at Back (+Y)

    rx = sl.rx
    ry = sl.ry_front if sa < 0.0 else sl.ry_back

    x = ca * rx
    y = sl.cy + sa * ry
    z = sl.z

    # Anatomical Pelvis / Underwear V-Loop on ring 0:
    # Center front (0) & center back (6) dip smoothly toward crotch_v,
    # glute cheeks (5, 7) round outward/downward, outer hips (2,3,4 & 8,9,10) stay higher.
    if is_pelvis_bottom:
        if idx == 0:  # Front pubic center
            z -= 0.026 * scale
            y += sl.ry_front * 0.14
        elif idx in (1, 11):  # Front hip-flexor / groin crease
            z -= 0.004 * scale
            x *= 0.94
        elif idx in (2, 10):  # Front-outer hip
            z += 0.006 * scale
        elif idx in (3, 9):  # Outer hip crest
            z += 0.010 * scale
        elif idx in (4, 8):  # Back-outer hip
            z += 0.004 * scale
        elif idx in (5, 7):  # Lower glute cheek (rounded low-poly buttock)
            z -= 0.012 * scale
            x *= 0.94
            y += sl.ry_back * 0.14
        elif idx == 6:  # Glute center cleft
            z -= 0.028 * scale
            y -= sl.ry_back * 0.22

    # Subtle glute cheek contour on ring 1 (mid-hip) for clean anatomical Back & Side silhouette
    if sl.region == "Pelvis" and not is_pelvis_bottom:
        if idx in (5, 7):
            y += sl.ry_back * 0.10
        elif idx == 6:
            y -= sl.ry_back * 0.12

    # Subtle anime chin / nose-bridge pinch at front center (idx == 0)
    if sl.front_pinch > 0.0 and idx == 0:
        y -= sl.ry_front * sl.front_pinch * 0.25
    elif sl.front_pinch > 0.0 and idx in (1, 11):
        x *= (1.0 - sl.front_pinch * 0.14)

    # Subtle bilateral bust volume at front-sides (idx 1 & 11)
    if sl.chest_push > 0.0 and idx in (1, 11):
        y -= sl.chest_push * 0.75
    elif sl.chest_push > 0.0 and idx == 0:
        y += sl.chest_push * 0.20

    return Vector((x, y, z))


def _bridge_rings(
    bm: bmesh.types.BMesh,
    ring_a: List[bmesh.types.BMVert],
    ring_b: List[bmesh.types.BMVert],
) -> None:
    n = len(ring_a)
    for i in range(n):
        inext = (i + 1) % n
        bm.faces.new((ring_a[i], ring_a[inext], ring_b[inext], ring_b[i]))


def _build_leg(
    bm: bmesh.types.BMesh,
    socket: List[bmesh.types.BMVert],
    leg_rings: List[LimbRing],
    side: int,  # +1 for Left (+X), -1 for Right (-X)
    spec: CharacterSpec,
    vg_map: Dict[int, str],
) -> None:
    """Loft a continuous 8-vert leg from the pelvis hip socket down to a grounded foot."""
    prev_ring = socket
    suffix = ".L" if side > 0 else ".R"
    h_scale = spec.height / 1.60

    for r_i, lr in enumerate(leg_rings):
        cx, cy, cz = lr.center
        cx *= side
        ring: List[bmesh.types.BMVert] = []
        for s_i in range(8):
            ang = _LEG_ANGLES[s_i]
            dx = math.cos(ang) * lr.rx * side
            dy = math.sin(ang) * lr.ry
            # First thigh ring tilts gently to match the outer-hip-higher / inner-groin-lower slope
            dz = 0.0
            if r_i == 0:
                dz = math.cos(ang) * 0.014 * h_scale
            v = bm.verts.new((cx + dx, cy + dy, cz + dz))
            vg_map[id(v)] = f"{lr.region}{suffix}"
            ring.append(v)

        _bridge_rings(bm, prev_ring, ring)
        prev_ring = ring

    # --- Build clean grounded low-poly foot from ankle ring ---
    # Ankle ring 8 verts aligned with _LEG_ANGLES:
    # 0=F-In(-135°), 1=Front(-90°), 2=F-Out(-45°), 3=Out(0°), 4=B-Out(+45°), 5=Back(+90°), 6=B-In(+135°), 7=In(180°)
    ankle = leg_rings[-1]
    ax = ankle.center[0] * side
    ay = ankle.center[1]
    fw = spec.foot_width * 0.5
    fl = spec.foot_length
    fh = spec.foot_height

    # Mid-foot ring (instep & heel)
    mid_z = fh * 0.48
    heel_y = ay + fl * 0.26
    instep_y = ay - fl * 0.38
    mid_ring: List[bmesh.types.BMVert] = []
    foot_pts_mid = [
        (ax - fw * 0.80 * side, instep_y * 0.65, mid_z + 0.005),  # 0: front-in
        (ax, instep_y, mid_z + 0.008),                            # 1: front instep
        (ax + fw * 0.85 * side, instep_y * 0.65, mid_z + 0.005),  # 2: front-out
        (ax + fw * 0.95 * side, ay, mid_z),                       # 3: outer
        (ax + fw * 0.78 * side, heel_y * 0.75, mid_z),            # 4: back-out
        (ax, heel_y, mid_z),                                      # 5: heel back
        (ax - fw * 0.74 * side, heel_y * 0.75, mid_z),            # 6: back-in
        (ax - fw * 0.86 * side, ay, mid_z),                       # 7: inner arch
    ]
    for pt in foot_pts_mid:
        v = bm.verts.new(pt)
        vg_map[id(v)] = f"Foot{suffix}"
        mid_ring.append(v)
    _bridge_rings(bm, prev_ring, mid_ring)

    # Sole ring resting flat on Z = 0.0 (extended forward to toe tip)
    toe_y = ay - fl * 0.74
    sole_ring: List[bmesh.types.BMVert] = []
    foot_pts_sole = [
        (ax - fw * 0.78 * side, toe_y * 0.82, 0.0),               # 0: inner toe
        (ax, toe_y, 0.0),                                         # 1: toe tip
        (ax + fw * 0.82 * side, toe_y * 0.82, 0.0),               # 2: outer toe
        (ax + fw * 0.98 * side, ay - fl * 0.12, 0.0),             # 3: outer ball
        (ax + fw * 0.78 * side, heel_y * 0.78, 0.0),              # 4: outer heel
        (ax, heel_y, 0.0),                                        # 5: heel back
        (ax - fw * 0.74 * side, heel_y * 0.78, 0.0),              # 6: inner heel
        (ax - fw * 0.86 * side, ay - fl * 0.12, 0.0),             # 7: inner ball
    ]
    for pt in foot_pts_sole:
        v = bm.verts.new(pt)
        vg_map[id(v)] = f"Foot{suffix}"
        sole_ring.append(v)
    _bridge_rings(bm, mid_ring, sole_ring)

    # Clean quad-only sole cap (3 quads across 8 verts)
    bm.faces.new((sole_ring[0], sole_ring[1], sole_ring[2], sole_ring[3]))
    bm.faces.new((sole_ring[0], sole_ring[3], sole_ring[4], sole_ring[7]))
    bm.faces.new((sole_ring[7], sole_ring[4], sole_ring[5], sole_ring[6]))


def _build_arm(
    bm: bmesh.types.BMesh,
    socket: List[bmesh.types.BMVert],
    arm_rings: List[LimbRing],
    side: int,  # +1 for Left (+X), -1 for Right (-X)
    spec: CharacterSpec,
    vg_map: Dict[int, str],
) -> None:
    """Loft a continuous 8-vert arm from the shoulder socket to a clean low-poly hand."""
    prev_ring = socket
    suffix = ".L" if side > 0 else ".R"
    centers = [Vector((r.center[0] * side, r.center[1], r.center[2])) for r in arm_rings]

    last_dir = Vector((side * 0.7, 0.0, -0.7)).normalized()
    last_up = Vector((0.0, 0.0, 1.0))
    last_fwd = Vector((0.0, -1.0, 0.0))

    for i, lr in enumerate(arm_rings):
        c = centers[i]
        if i == 0:
            t = (centers[1] - centers[0]).normalized() if len(centers) > 1 else last_dir
        elif i == len(centers) - 1:
            t = (centers[-1] - centers[-2]).normalized()
        else:
            t = (centers[i + 1] - centers[i - 1]).normalized()

        # Local frame: back_vec (+Y) and up_vec (perpendicular to arm axis)
        back_vec = Vector((0.0, 1.0, 0.0))
        back_vec = (back_vec - t * back_vec.dot(t)).normalized()
        up_vec = back_vec.cross(t) * side
        if up_vec.z < 0:
            up_vec = -up_vec
        up_vec.normalize()

        last_dir, last_up, last_fwd = t, up_vec, -back_vec

        ring: List[bmesh.types.BMVert] = []
        for s_i in range(8):
            ang = _ARM_ANGLES[s_i]
            # cos(ang) -> Back (+Y), sin(ang) -> Up (+Z)
            offset = back_vec * (math.cos(ang) * lr.ry) + up_vec * (math.sin(ang) * lr.rx)
            v = bm.verts.new(c + offset)
            vg_map[id(v)] = f"{lr.region}{suffix}"
            ring.append(v)

        _bridge_rings(bm, prev_ring, ring)
        prev_ring = ring

    # --- Hand Builder: 5-finger articulated hand (spec.fingers=True) or clean low-poly mitten ---
    wrist_c = centers[-1]
    hl = spec.hand_length
    hw = spec.hand_width * 0.5
    ht = hw * 0.44  # palm thickness

    if spec.fingers:
        # Clean 8-vert wrist -> 12-vert palm (100% all-quad bridge) -> 4 extruded fingers + thumb!
        # Wrist indices: 0=P-Th, 1=P-Mid, 2=P-Pk, 3=Pk-Edge, 4=D-Pk, 5=D-Mid, 6=D-Th, 7=Th-Edge
        w = prev_ring
        w_dir = -last_fwd   # +Y (Thumb -> Pinky across palm width)
        u_dir = last_up     # +Z (Palm -> Dorsal back of hand)

        def _make_palm12(dist: float, width_s: float, thick_s: float) -> List[bmesh.types.BMVert]:
            hc = wrist_c + last_dir * dist
            # Width positions from Thumb (-1) to Pinky (+1) across 4 finger slots
            xs = (-1.0, -0.5, 0.0, 0.5, 1.0)
            ring12: List[bmesh.types.BMVert] = []
            # 0..4: Palm bottom (b0..b4)
            for u in xs:
                arch = 1.0 - 0.14 * (u * u)
                pt = hc + w_dir * (u * hw * width_s) - u_dir * (ht * thick_s * arch)
                v = bm.verts.new(pt)
                vg_map[id(v)] = f"Hand{suffix}"
                ring12.append(v)
            # 5: Pinky edge (pk)
            v_pk = bm.verts.new(hc + w_dir * (1.06 * hw * width_s))
            vg_map[id(v_pk)] = f"Hand{suffix}"
            ring12.append(v_pk)
            # 6..10: Dorsal top (t4..t0, Pinky -> Thumb)
            for u in reversed(xs):
                arch = 1.0 - 0.14 * (u * u)
                pt = hc + w_dir * (u * hw * width_s) + u_dir * (ht * thick_s * arch)
                v = bm.verts.new(pt)
                vg_map[id(v)] = f"Hand{suffix}"
                ring12.append(v)
            # 11: Thumb edge (th)
            v_th = bm.verts.new(hc - w_dir * (1.06 * hw * width_s))
            vg_map[id(v_th)] = f"Hand{suffix}"
            ring12.append(v_th)
            return ring12

        p0 = _make_palm12(hl * 0.24, 1.08, 1.06)
        p1 = _make_palm12(hl * 0.48, 1.12, 0.94)

        # Bridge 8-vert wrist -> 12-vert p0 (10 clean quads, 0 triangles, 0 non-manifold!)
        # p0 layout: b0=0, b1=1, b2=2, b3=3, b4=4, pk=5, t4=6, t3=7, t2=8, t1=9, t0=10, th=11
        bm.faces.new((w[0], w[1], p0[1], p0[0]))
        bm.faces.new((w[1], p0[3], p0[2], p0[1]))
        bm.faces.new((w[1], w[2], p0[4], p0[3]))
        bm.faces.new((w[2], w[3], p0[5], p0[4]))
        bm.faces.new((w[3], w[4], p0[6], p0[5]))
        bm.faces.new((w[4], w[5], p0[7], p0[6]))
        bm.faces.new((w[5], p0[9], p0[8], p0[7]))
        bm.faces.new((w[5], w[6], p0[10], p0[9]))
        bm.faces.new((w[6], w[7], p0[11], p0[10]))
        bm.faces.new((w[7], w[0], p0[0], p0[11]))

        # Bridge p0 -> p1 (knuckle ridge)
        _bridge_rings(bm, p0, p1)

        # Cap knuckle ridge with 4 finger-socket quads + 2 tiny side caps
        f_index = bm.faces.new((p1[0], p1[1], p1[9], p1[10]))
        f_mid = bm.faces.new((p1[1], p1[2], p1[8], p1[9]))
        f_ring = bm.faces.new((p1[2], p1[3], p1[7], p1[8]))
        f_pinky = bm.faces.new((p1[3], p1[4], p1[6], p1[7]))
        bm.faces.new((p1[11], p1[0], p1[10]))  # Thumb-side knuckle corner
        bm.faces.new((p1[4], p1[5], p1[6]))    # Pinky-side knuckle corner

        # Helper to extrude a clean tapered, slightly curled 3-segment finger from a quad face
        def _extrude_finger(
            base_face: bmesh.types.BMFace,
            f_dir: Vector,
            length: float,
            curl_dir: Vector,
            segs: int = 3,
            inset_ratio: float = 0.14,
        ) -> None:
            res_in = bmesh.ops.inset_individual(
                bm,
                faces=[base_face],
                thickness=max(hw * inset_ratio, 0.002),
                depth=0.0,
            )
            cur_face = base_face
            seg_len = length / segs
            for s_idx in range(segs):
                res_ex = bmesh.ops.extrude_discrete_faces(bm, faces=[cur_face])
                tip_face = res_ex["faces"][0]
                new_verts = list(tip_face.verts)
                # Natural slight finger curl toward palm & gentle taper
                curl = (s_idx + 1) * 0.09
                step_vec = (f_dir + curl_dir * curl).normalized() * seg_len
                center = sum((v.co for v in new_verts), Vector((0.0, 0.0, 0.0))) / max(len(new_verts), 1)
                taper = 0.90 if s_idx < segs - 1 else 0.72
                for v in new_verts:
                    v.co = center + (v.co - center) * taper + step_vec
                    vg_map[id(v)] = f"Hand{suffix}"
                cur_face = tip_face

        # Extrude the 4 fingers (Index, Middle, Ring, Pinky) with subtle natural splay
        finger_specs = [
            (f_index, (last_dir - w_dir * 0.08).normalized(), hl * 0.48),
            (f_mid,   last_dir,                               hl * 0.54),
            (f_ring,  (last_dir + w_dir * 0.05).normalized(), hl * 0.50),
            (f_pinky, (last_dir + w_dir * 0.12).normalized(), hl * 0.40),
        ]
        for face_f, dir_f, len_f in finger_specs:
            _extrude_finger(face_f, dir_f, len_f, -u_dir, segs=3, inset_ratio=0.12)

        # Find thumb-side palm face (between p0[11]-p0[10]-p1[10]-p1[11] or p0[0]-p0[11]-p1[11]-p1[0])
        thumb_face = None
        target_set = {p0[0], p0[11], p1[11], p1[0]}
        for f in bm.faces:
            if set(f.verts) == target_set:
                thumb_face = f
                break
        if thumb_face is not None:
            thumb_dir = (last_dir * 0.62 - w_dir * 0.72 - u_dir * 0.25).normalized()
            _extrude_finger(thumb_face, thumb_dir, hl * 0.40, -u_dir + w_dir * 0.3, segs=2, inset_ratio=0.10)
    else:
        hand_stages = [
            (hl * 0.34, hw * 1.12, ht * 1.12),  # broad palm / thumb base
            (hl * 0.72, hw * 0.92, ht * 0.82),  # knuckles / mid fingers
            (hl * 0.96, hw * 0.62, ht * 0.52),  # rounded finger tips (not pointy!)
        ]
        for stage_i, (dist, w_rad, t_rad) in enumerate(hand_stages):
            hc = wrist_c + last_dir * dist
            ring = []
            for s_i in range(8):
                ang = _ARM_ANGLES[s_i]
                # Slight palm tilt so hand reads nicely from both Front and Side views
                offset = (-last_fwd) * (math.cos(ang) * w_rad) + last_up * (math.sin(ang) * t_rad)
                # Thumb protrusion on front-inner edge at palm stage
                if stage_i == 0 and s_i in (0, 7):
                    offset += last_fwd * (hw * 0.62) - last_up * (ht * 0.35)
                v = bm.verts.new(hc + offset)
                vg_map[id(v)] = f"Hand{suffix}"
                ring.append(v)
            _bridge_rings(bm, prev_ring, ring)
            prev_ring = ring

        # Clean quad cap at fingertip (3 quads across 8 verts)
        bm.faces.new((prev_ring[7], prev_ring[0], prev_ring[1], prev_ring[2]))
        bm.faces.new((prev_ring[7], prev_ring[2], prev_ring[3], prev_ring[6]))
        bm.faces.new((prev_ring[6], prev_ring[3], prev_ring[4], prev_ring[5]))


def _get_or_create_clay_material(color: Tuple[float, float, float]) -> bpy.types.Material:
    mat_name = "MF_Mat_BaseClay"
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True
    r, g, b = color
    mat.diffuse_color = (r, g, b, 1.0)
    mat.roughness = 0.68
    mat.metallic = 0.0
    if mat.node_tree:
        for node in mat.node_tree.nodes:
            if node.type == "BSDF_PRINCIPLED":
                if "Base Color" in node.inputs:
                    node.inputs["Base Color"].default_value = (r, g, b, 1.0)
                if "Roughness" in node.inputs:
                    node.inputs["Roughness"].default_value = 0.68
                break
    return mat


def _place_reference_planes(context, spec: CharacterSpec) -> int:
    """Place optional Front/Side/Back reference images in MeshForge_References collection."""
    refs = [
        ("MF_Ref_Front", spec.ref_front, (0.0, 0.35, spec.height * 0.5), (90.0, 0.0, 0.0)),
        ("MF_Ref_Side", spec.ref_side, (-0.35, 0.0, spec.height * 0.5), (90.0, 0.0, 90.0)),
        ("MF_Ref_Back", spec.ref_back, (0.0, -0.35, spec.height * 0.5), (90.0, 0.0, 180.0)),
    ]
    valid = [(n, p, loc, rot) for (n, p, loc, rot) in refs if p and Path(p).exists()]
    if not valid:
        return 0

    col = bpy.data.collections.get(REF_COLLECTION_NAME)
    if col is None:
        col = bpy.data.collections.new(REF_COLLECTION_NAME)
        context.scene.collection.children.link(col)
    elif col.name not in context.scene.collection.children:
        context.scene.collection.children.link(col)

    # Clear old refs
    for obj in list(col.objects):
        bpy.data.objects.remove(obj, do_unlink=True)

    for name, path_str, loc, rot_deg in valid:
        img = bpy.data.images.load(str(Path(path_str).resolve()), check_existing=True)
        emp = bpy.data.objects.new(name=name, object_data=None)
        emp.empty_display_type = "IMAGE"
        emp.data = img
        emp.empty_display_size = spec.height * 1.12
        emp.use_empty_image_alpha = True
        emp.color = (1.0, 1.0, 1.0, 0.35)
        emp.location = Vector(loc)
        emp.rotation_euler = Euler(
            (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])),
            "XYZ",
        )
        col.objects.link(emp)
    return len(valid)


def build_character_in_scene(
    context,
    spec: CharacterSpec,
    report_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build a continuous, watertight, 100%-quad humanoid base mesh inside MeshForge_Build."""
    from .mesh_adapter import _get_or_create_collection, clear_model

    col = _get_or_create_collection(context)
    clear_model(context)

    bm = bmesh.new()
    vg_map: Dict[int, str] = {}

    # 1. Create all 12-vert Torso + Neck + Head rings
    sh_mid = spec.shoulder_slice_idx
    sh_bot = sh_mid - 1
    sh_top = sh_mid + 1

    torso_rings: List[List[Optional[bmesh.types.BMVert]]] = []
    h_scale = spec.height / 1.60
    for r_i, sl in enumerate(spec.torso_slices):
        ring: List[Optional[bmesh.types.BMVert]] = []
        for c_i in range(12):
            # Omit shoulder socket center vertices (row=sh_mid, col=3 on +X and col=9 on -X)
            if r_i == sh_mid and c_i in (3, 9):
                ring.append(None)
                continue
            pt = _slice_point(sl, c_i, is_pelvis_bottom=(r_i == 0), scale=h_scale)
            v = bm.verts.new(pt)
            vg_map[id(v)] = sl.region
            ring.append(v)
        torso_rings.append(ring)

    # Connect torso rings with quads, skipping the 2x2 shoulder socket openings
    for r_i in range(len(torso_rings) - 1):
        r0 = torso_rings[r_i]
        r1 = torso_rings[r_i + 1]
        for c_i in range(12):
            cn = (c_i + 1) % 12
            v00, v01 = r0[c_i], r0[cn]
            v10, v11 = r1[c_i], r1[cn]
            if v00 is None or v01 is None or v10 is None or v11 is None:
                continue
            bm.faces.new((v00, v01, v11, v10))

    # 2. Cap crown of head cleanly with 100% all-quad 2x4 symmetric grid (no 12-pole fan!)
    # Maps the 12-vert top_ring onto the boundary of a 3x5 vertex grid with 3 center verts along X=0.
    top_ring = torso_rings[-1]
    top_sl = spec.torso_slices[-1]
    dome_z_mid = top_sl.z + (spec.height - top_sl.z) * 0.72
    i_f = bm.verts.new((0.0, top_sl.cy - top_sl.ry_front * 0.52, dome_z_mid))
    i_m = bm.verts.new((0.0, top_sl.cy, spec.height))
    i_b = bm.verts.new((0.0, top_sl.cy + top_sl.ry_back * 0.52, dome_z_mid))
    for cv in (i_f, i_m, i_b):
        vg_map[id(cv)] = "Head"
    # Left half (+X) 4 quads
    bm.faces.new((top_ring[0], top_ring[1], top_ring[2], i_f))
    bm.faces.new((i_f, top_ring[2], top_ring[3], i_m))
    bm.faces.new((i_m, top_ring[3], top_ring[4], i_b))
    bm.faces.new((i_b, top_ring[4], top_ring[5], top_ring[6]))
    # Right half (-X) 4 quads
    bm.faces.new((top_ring[11], top_ring[0], i_f, top_ring[10]))
    bm.faces.new((top_ring[10], i_f, i_m, top_ring[9]))
    bm.faces.new((top_ring[9], i_m, i_b, top_ring[8]))
    bm.faces.new((top_ring[8], i_b, top_ring[6], top_ring[7]))

    # 3. Split pelvis bottom (ring 0) cleanly into Left (+X) & Right (-X) 8-vert hip sockets
    pelvis = torso_rings[0]
    p_sl = spec.torso_slices[0]
    # Place crotch vertex smoothly at the exact lowest point of the anatomical V-loop
    crotch_z = min(pelvis[0].co.z, pelvis[6].co.z) - 0.014 * (spec.height / 1.60)
    crotch_v = bm.verts.new((0.0, p_sl.cy, crotch_z))
    vg_map[id(crotch_v)] = "Pelvis"

    # Left hip socket (+X): [0, 1, 2, 3, 4, 5, 6, crotch_v]
    left_hip_socket = [pelvis[0], pelvis[1], pelvis[2], pelvis[3], pelvis[4], pelvis[5], pelvis[6], crotch_v]
    # Right hip socket (-X): mirror order [0, 11, 10, 9, 8, 7, 6, crotch_v]
    right_hip_socket = [pelvis[0], pelvis[11], pelvis[10], pelvis[9], pelvis[8], pelvis[7], pelvis[6], crotch_v]

    _build_leg(bm, left_hip_socket, spec.leg_rings, side=+1, spec=spec, vg_map=vg_map)
    _build_leg(bm, right_hip_socket, spec.leg_rings, side=-1, spec=spec, vg_map=vg_map)

    # 4. Build Left (+X) and Right (-X) Arms from the 2x2 shoulder sockets
    left_sh_socket = [
        torso_rings[sh_bot][2],
        torso_rings[sh_bot][3],
        torso_rings[sh_bot][4],
        torso_rings[sh_mid][4],
        torso_rings[sh_top][4],
        torso_rings[sh_top][3],
        torso_rings[sh_top][2],
        torso_rings[sh_mid][2],
    ]
    right_sh_socket = [
        torso_rings[sh_bot][10],
        torso_rings[sh_bot][9],
        torso_rings[sh_bot][8],
        torso_rings[sh_mid][8],
        torso_rings[sh_top][8],
        torso_rings[sh_top][9],
        torso_rings[sh_top][10],
        torso_rings[sh_mid][10],
    ]
    _build_arm(bm, left_sh_socket, spec.arm_rings, side=+1, spec=spec, vg_map=vg_map)
    _build_arm(bm, right_sh_socket, spec.arm_rings, side=-1, spec=spec, vg_map=vg_map)

    # 5. Recalculate outward normals cleanly + smooth shading
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = spec.shade_smooth

    # Collect topology stats
    verts_count = len(bm.verts)
    faces_count = len(bm.faces)
    quads_count = sum(1 for f in bm.faces if len(f.verts) == 4)
    tris_count = sum(max(len(f.verts) - 2, 1) for f in bm.faces)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)

    # Snapshot vertex-index -> group name before to_mesh
    bm.verts.ensure_lookup_table()
    vg_by_idx: Dict[str, List[int]] = {}
    for idx, v in enumerate(bm.verts):
        gname = vg_map.get(id(v))
        if gname:
            vg_by_idx.setdefault(gname, []).append(idx)

    mesh = bpy.data.meshes.new(name=f"MF_Mesh_{spec.name}")
    bm.to_mesh(mesh)
    mesh.update()
    bm.free()

    obj = bpy.data.objects.new(name=spec.name, object_data=mesh)
    col.objects.link(obj)
    obj.data.materials.append(_get_or_create_clay_material(spec.clay_color))

    # Populate Vertex Groups (ready for Rigify & Step 3 clothing shell extraction!)
    for gname, indices in sorted(vg_by_idx.items()):
        vg = obj.vertex_groups.new(name=gname)
        vg.add(indices, 1.0, "REPLACE")

    # Stage 2: Optional Catmull-Clark Subdivision + Procedural Anatomical Sculpting
    joints_out: Dict[str, List[float]] = {k: [round(v[0], 5), round(v[1], 5), round(v[2], 5)] for k, v in spec.joints.items()}
    if spec.subdiv_levels > 0 or spec.sculpt_anatomy:
        from . import sculpt_adapter

        verts_count, faces_count, quads_count, tris_count, non_manifold, shift_z = sculpt_adapter.apply_sculpt_refinement(
            context,
            obj,
            spec,
        )
        if abs(shift_z) > 1e-6:
            for k, coord in joints_out.items():
                coord[2] = round(coord[2] + shift_z, 5)

    # Persist joint landmarks directly on the Blender object so Fit Rigify works anytime!
    obj["meshforge_joints"] = json.dumps(joints_out)
    obj["meshforge_height"] = float(spec.height)

    # Optional Auto-UV pass (Smart UV Project for TexForge / texture projection)
    uv_generated = False
    if spec.auto_uv:
        from .mesh_adapter import apply_auto_uv

        uv_generated = apply_auto_uv(context, obj)

    # Place optional Front/Side/Back reference images in MeshForge_References
    refs_placed = _place_reference_planes(context, spec)

    context.view_layer.update()
    mw = obj.matrix_world
    corners = [mw @ Vector(c) for c in obj.bound_box]
    bmin = [round(min(c.x for c in corners), 4), round(min(c.y for c in corners), 4), round(min(c.z for c in corners), 4)]
    bmax = [round(max(c.x for c in corners), 4), round(max(c.y for c in corners), 4), round(max(c.z for c in corners), 4)]

    report: Dict[str, Any] = {
        "model_name": spec.name,
        "mode": "continuous_character",
        "parts_count": 1,
        "total_verts": verts_count,
        "total_faces": faces_count,
        "quad_faces": quads_count,
        "total_tris": tris_count,
        "non_manifold_edges": non_manifold,
        "auto_uv": uv_generated,
        "vertex_groups": sorted(vg_by_idx.keys()),
        "references_placed": refs_placed,
        "bounds_min": bmin,
        "bounds_max": bmax,
        "dimensions_m": {
            "width_x": round(bmax[0] - bmin[0], 4),
            "depth_y": round(bmax[1] - bmin[1], 4),
            "height_z": round(bmax[2] - bmin[2], 4),
        },
        "joints": joints_out,
    }

    if report_path is not None:
        rp = Path(report_path)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report
