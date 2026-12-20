"""Procedural Anatomical Sculpting Engine for MeshForge (Stage 2).

Takes our own 100%-manifold continuous quad Character Base Mesh, applies
Catmull-Clark Subdivision directly in Blender, and sculpts realistic
anatomical muscle forms, skeletal landmarks, and facial structure using
smooth symmetric Gaussian/ridge fields (just like Clay Strips & Crease brushes).
"""

from __future__ import annotations

import math
from typing import Tuple

import bmesh
import bpy
from mathutils import Vector

from .core.character_ir import CharacterSpec


def _gauss(d: float, sigma: float) -> float:
    """Smooth Gaussian falloff in [0, 1]."""
    u = d / max(sigma, 1e-6)
    if u > 3.5 or u < -3.5:
        return 0.0
    return math.exp(-0.5 * u * u)


def _gauss2(dx: float, sx: float, dy: float, sy: float) -> float:
    """2D axis-aligned Gaussian bump."""
    ux = dx / max(sx, 1e-6)
    uy = dy / max(sy, 1e-6)
    r2 = ux * ux + uy * uy
    if r2 > 12.0:
        return 0.0
    return math.exp(-0.5 * r2)


def _gauss3(dx: float, sx: float, dy: float, sy: float, dz: float, sz: float) -> float:
    """3D ellipsoid Gaussian bump."""
    ux = dx / max(sx, 1e-6)
    uy = dy / max(sy, 1e-6)
    uz = dz / max(sz, 1e-6)
    r2 = ux * ux + uy * uy + uz * uz
    if r2 > 12.0:
        return 0.0
    return math.exp(-0.5 * r2)


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    if edge1 == edge0:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / (edge1 - edge0)))
    return t * t * (3.0 - 2.0 * t)


def apply_sculpt_refinement(
    context,
    obj: bpy.types.Object,
    spec: CharacterSpec,
) -> Tuple[int, int, int, int, int, float]:
    """Subdivide and sculpt anatomical details directly on top of the base mesh object.

    Returns updated (verts_count, faces_count, quads_count, tris_count, non_manifold, shift_z).
    """
    levels = max(0, min(int(spec.subdiv_levels), 3))
    if levels > 0:
        mod = obj.modifiers.new(name="MF_Subsurf", type="SUBSURF")
        mod.subdivision_type = "CATMULL_CLARK"
        mod.levels = levels
        mod.render_levels = levels

        # Apply modifier cleanly via depsgraph (works reliably in both GUI and headless background mode!)
        depsgraph = context.evaluated_depsgraph_get()
        eval_obj = obj.evaluated_get(depsgraph)
        new_mesh = bpy.data.meshes.new_from_object(
            eval_obj,
            preserve_all_data_layers=True,
            depsgraph=depsgraph,
        )
        old_mesh = obj.data
        obj.modifiers.remove(mod)
        obj.data = new_mesh
        new_mesh.name = old_mesh.name
        if old_mesh.users == 0:
            bpy.data.meshes.remove(old_mesh)

    if not spec.sculpt_anatomy or spec.anatomy_strength <= 0.0:
        bm_chk = bmesh.new()
        bm_chk.from_mesh(obj.data)
        verts = len(bm_chk.verts)
        faces = len(bm_chk.faces)
        quads = sum(1 for f in bm_chk.faces if len(f.verts) == 4)
        tris = sum(max(len(f.verts) - 2, 1) for f in bm_chk.faces)
        non_manifold = sum(1 for e in bm_chk.edges if not e.is_manifold)
        bm_chk.free()
        return verts, faces, quads, tris, non_manifold, 0.0

    # --- Procedural Anatomical Sculpting Pass on subdivided mesh ---
    bm = bmesh.new()
    bm.from_mesh(obj.data)
    bm.verts.ensure_lookup_table()
    bm.normal_update()

    H = max(spec.height, 0.5)
    S = H / 1.80  # Normalized to 1.80m athletic male reference
    st = spec.anatomy_strength
    is_male = (spec.sculpt_gender.lower() != "female")

    # Extract key landmark Z heights from spec.joints (normalized to H)
    j = spec.joints
    z_pelvis = j.get("pelvis", (0.0, 0.0, 0.52 * H))[2] / H
    z_waist = j.get("spine_mid", (0.0, 0.0, 0.64 * H))[2] / H
    z_chest = j.get("chest", (0.0, 0.0, 0.74 * H))[2] / H
    z_neck = j.get("neck", (0.0, 0.0, 0.838 * H))[2] / H
    z_head_c = j.get("head", (0.0, 0.0, 0.925 * H))[2] / H
    z_head_top = j.get("head_top", (0.0, 0.0, H))[2] / H
    head_span = max(z_head_top - z_neck, 0.12)
    head_scale = head_span / 0.162  # Normalized against 1.80m adult male head span (1 - 0.838)
    muscle_s = 1.0 if is_male else 0.45
    z_knee = j.get("knee.L", (0.10, 0.0, 0.285 * H))[2] / H
    sh_pt = Vector(j.get("shoulder.L", (0.23, 0.0, 0.79 * H)))
    el_pt = Vector(j.get("elbow.L", (0.34, 0.01, 0.65 * H)))
    wr_pt = Vector(j.get("wrist.L", (0.44, 0.0, 0.51 * H)))
    hip_x = abs(j.get("hip.L", (0.08, 0.0, 0.49 * H))[0]) / H

    # Displacements accumulated in a list so sculpt evaluation is order-independent
    disps = [Vector((0.0, 0.0, 0.0)) for _ in range(len(bm.verts))]

    for idx, v in enumerate(bm.verts):
        co = v.co
        n = v.normal
        x = co.x
        ax = abs(x)
        sx = 1.0 if x >= 0.0 else -1.0
        y = co.y
        z = co.z

        # Normalized coordinates (fraction of height H)
        xn = ax / H
        yn = y / H
        zn = z / H

        # Front (-Y) vs Back (+Y) directional masks
        front_mask = _smoothstep(0.15, -0.35, n.y)  # 1 on front-facing surfaces
        back_mask = _smoothstep(-0.15, 0.35, n.y)   # 1 on back-facing surfaces
        side_mask = _smoothstep(0.25, 0.75, abs(n.x))

        d = Vector((0.0, 0.0, 0.0))

        # =====================================================================
        # 1. TORSO FRONT: Clavicles, Pectorals, 6-Pack Abs, Obliques, V-Line
        # =====================================================================
        if 0.46 < zn < 0.85 and xn < 0.135 and front_mask > 0.01:
            # Clavicle (collarbone) subtle ridge below neck
            clav_z = z_neck - 0.022 - 0.012 * _smoothstep(0.01, 0.09, xn)
            clav = _gauss2(zn - clav_z, 0.0085, xn - 0.048, 0.036) * (1.0 - _gauss(xn, 0.012))
            d.y -= 0.0055 * S * st * clav * front_mask
            d.z += 0.0020 * S * st * clav * front_mask

            # Sternocleidomastoid (V-shaped neck tendons)
            scm_x = 0.008 + (zn - (z_neck - 0.018)) * 0.55
            if zn > z_neck - 0.025:
                scm = _gauss2(xn - scm_x, 0.008, zn - (z_neck + 0.015), 0.026)
                d.y -= 0.0040 * S * st * scm * front_mask

            if is_male:
                # Broad square male Pectorals (2 bilateral slabs + sternum valley + bottom crease)
                pec_z = z_chest + 0.004
                pec_lobe = _gauss2(xn - 0.052, 0.036, zn - pec_z, 0.028)
                sternum_groove = _gauss2(xn, 0.010, zn - pec_z, 0.032)
                pec_under_crease = _gauss2(xn - 0.050, 0.040, zn - (pec_z - 0.030), 0.0075)
                d.y -= 0.0155 * S * st * pec_lobe * front_mask
                d.y += 0.0075 * S * st * sternum_groove * front_mask
                d.y += 0.0065 * S * st * pec_under_crease * front_mask
                d.z -= 0.0030 * S * st * pec_under_crease * front_mask

                # 6-Pack Rectus Abdominis (3 paired abdominal blocks + central linea alba + navel)
                ab_top = z_chest - 0.058
                ab_mid = z_waist + 0.010
                ab_bot = z_waist - 0.036
                abs_bump = (
                    0.85 * _gauss2(xn - 0.023, 0.015, zn - ab_top, 0.015)
                    + 1.00 * _gauss2(xn - 0.023, 0.015, zn - ab_mid, 0.016)
                    + 0.90 * _gauss2(xn - 0.020, 0.014, zn - ab_bot, 0.019)
                )
                linea_alba = _gauss2(xn, 0.0065, zn - (z_waist + 0.002), 0.068)
                semilunaris = _gauss2(xn - 0.044, 0.008, zn - (z_waist + 0.002), 0.058)
                navel = _gauss2(xn, 0.0075, zn - (z_waist - 0.022), 0.0075)

                d.y -= 0.0095 * S * st * abs_bump * front_mask
                d.y += 0.0045 * S * st * linea_alba * front_mask
                d.y += 0.0038 * S * st * semilunaris * front_mask
                d.y += 0.0065 * S * st * navel * front_mask

                # External Obliques + Iliac V-line (Adonis belt)
                oblique = _gauss2(xn - 0.066, 0.018, zn - (z_waist - 0.012), 0.034)
                d.y -= 0.0055 * S * st * oblique * front_mask
                d.x += sx * 0.0045 * S * st * oblique

                # V-line groin/inguinal crease flowing from iliac crest down to pubic center
                vline_z = (z_pelvis + 0.032) - (0.072 - min(xn, 0.072)) * 0.78
                if 0.014 < xn < 0.078:
                    vline = _gauss(zn - vline_z, 0.0085)
                    d.y += 0.0050 * S * st * vline * front_mask

                # Subtle anatomical pubic/pelvic mound
                pelvic_front = _gauss2(xn, 0.024, zn - (z_pelvis - 0.022), 0.024)
                d.y -= 0.0065 * S * st * pelvic_front * front_mask
            else:
                # Soft feminine bust fullness + gentle under-bust crease + smooth hourglass tummy
                bust_z = z_chest - 0.004
                bust_lobe = _gauss2(xn - 0.044, 0.028, zn - bust_z, 0.026)
                cleavage = _gauss2(xn, 0.011, zn - bust_z, 0.026)
                under_bust = _gauss2(xn - 0.044, 0.032, zn - (bust_z - 0.028), 0.0075)
                d.y -= 0.0145 * S * st * bust_lobe * front_mask
                d.z -= 0.0025 * S * st * bust_lobe * front_mask
                d.y += 0.0060 * S * st * cleavage * front_mask
                d.y += 0.0055 * S * st * under_bust * front_mask

                # Soft linea alba & navel (no blocky 6-pack)
                soft_linea = _gauss2(xn, 0.008, zn - (z_waist + 0.002), 0.055)
                navel = _gauss2(xn, 0.0065, zn - (z_waist - 0.020), 0.0065)
                d.y += 0.0022 * S * st * soft_linea * front_mask
                d.y += 0.0055 * S * st * navel * front_mask

                # Gentle feminine lower tummy curve
                tummy = _gauss2(xn, 0.030, zn - (z_waist - 0.038), 0.026)
                d.y -= 0.0035 * S * st * tummy * front_mask

        # =====================================================================
        # 2. TORSO BACK: Spine Furrow, Trapezius, Scapulae, Lats, Sculpted Glutes
        # =====================================================================
        if 0.44 < zn < 0.85 and xn < 0.145 and back_mask > 0.01:
            # Central vertical spine furrow (neck base down to sacrum)
            spine_env = _smoothstep(0.51, 0.57, zn) * _smoothstep(0.84, 0.78, zn)
            spine_furrow = _gauss(xn, 0.012) * spine_env
            d.y -= 0.0105 * S * st * spine_furrow * back_mask

            # Erector spinae ridges flanking lower spine
            erector = _gauss2(xn - 0.028, 0.016, zn - (z_waist - 0.010), 0.065)
            d.y += 0.0065 * S * st * erector * back_mask

            # Scapulae (shoulder blades) + Rhomboids
            scap = _gauss2(xn - 0.056, 0.028, zn - (z_chest + 0.022), 0.034)
            d.y += 0.0110 * S * st * scap * back_mask

            # Trapezius upper hood
            trap = _gauss2(xn - 0.034, 0.028, zn - (z_neck - 0.024), 0.028)
            d.y += 0.0085 * S * st * trap * back_mask
            d.z += 0.0040 * S * st * trap * back_mask

            # Lats (Latissimus dorsi V-taper)
            lats = _gauss2(xn - 0.078, 0.022, zn - (z_chest - 0.038), 0.042)
            d.y += 0.0075 * S * st * lats * back_mask
            d.x += sx * 0.0060 * S * st * lats

            # Sculpted Rounded Glutes (full cheeks + deep gluteal cleft + crisp lower glute fold!)
            glute_cheek = _gauss2(xn - 0.048, 0.034, zn - (z_pelvis - 0.010), 0.034)
            glute_cleft = _gauss2(xn, 0.010, zn - (z_pelvis - 0.014), 0.040)
            glute_fold = _gauss2(xn - 0.044, 0.032, zn - (z_pelvis - 0.048), 0.0085)
            d.y += 0.0180 * S * st * glute_cheek * back_mask
            d.y -= 0.0125 * S * st * glute_cleft * back_mask
            d.y -= 0.0095 * S * st * glute_fold * back_mask
            d.z += 0.0035 * S * st * glute_fold * back_mask

        # =====================================================================
        # 3. ARMS: Deltoid Cap, Bicep, Tricep, Forearm Muscle
        # =====================================================================
        if xn > 0.095 and 0.42 < zn < 0.84:
            # Mirror vertex to +X side for arm distance calculation
            p_arm = Vector((ax, y, z))
            # Deltoid cap around shoulder joint
            d_sh = (p_arm - sh_pt).length / H
            delt = _gauss(d_sh, 0.042)
            d += n * (0.0095 * S * st * muscle_s * delt)

            # Bicep & Tricep along upper arm (midpoint between shoulder & elbow)
            ua_mid = sh_pt.lerp(el_pt, 0.50)
            d_ua = (p_arm - ua_mid).length / H
            bicep = _gauss(d_ua, 0.045) * front_mask
            tricep = _gauss(d_ua, 0.048) * back_mask
            d += n * ((0.0070 * bicep + 0.0065 * tricep) * S * st * muscle_s)

            # Upper forearm brachioradialis fullness (just below elbow)
            fa_upper = el_pt.lerp(wr_pt, 0.30)
            d_fa = (p_arm - fa_upper).length / H
            forearm = _gauss(d_fa, 0.038)
            d += n * (0.0055 * S * st * muscle_s * forearm)

        # =====================================================================
        # 4. LEGS: Quads, Patella (Kneecap), Shin Ridge, Calves (Gastrocnemius)
        # =====================================================================
        if 0.04 < zn < 0.46 and xn < 0.145:
            leg_dx = xn - hip_x
            # Quadriceps (front-outer thigh sweep + teardrop vastus medialis above knee)
            quad = _gauss2(leg_dx - 0.008, 0.030, zn - 0.375, 0.055) * front_mask
            teardrop = _gauss2(leg_dx + 0.014, 0.016, zn - (z_knee + 0.034), 0.022) * front_mask
            d.y -= (0.0100 * quad + 0.0055 * teardrop) * S * st * muscle_s
            d.x += sx * 0.0050 * S * st * muscle_s * quad

            # Patella (kneecap) + subtle hollows beside knee
            patella = _gauss2(leg_dx, 0.013, zn - z_knee, 0.015) * front_mask
            d.y -= 0.0065 * S * st * (0.75 if not is_male else 1.0) * patella

            # Back of knee (popliteal fossa hollow)
            knee_back = _gauss2(leg_dx, 0.018, zn - z_knee, 0.018) * back_mask
            d.y -= 0.0065 * S * st * knee_back

            # Gastrocnemius (double-headed calf muscle on back of lower leg)
            calf_out = _gauss2(leg_dx - 0.012, 0.016, zn - 0.195, 0.038) * back_mask
            calf_in = _gauss2(leg_dx + 0.010, 0.015, zn - 0.188, 0.034) * back_mask
            d.y += (0.0105 * calf_out + 0.0095 * calf_in) * S * st * (0.65 if not is_male else 1.0)
            d.x += sx * (0.0045 * calf_out - 0.0035 * calf_in) * S * st * muscle_s

            # Achilles tendon pinch above heel
            achilles_side = _gauss2(abs(leg_dx) - 0.014, 0.009, zn - 0.075, 0.028) * back_mask
            d.y -= 0.0045 * S * st * achilles_side

        # =====================================================================
        # 5. HEAD & FACE: Brow Ridge, Eye Sockets, Nose, Cheeks, Lips, Jaw, Ears
        # =====================================================================
        if zn > z_neck + 0.022 * head_scale:
            # Head-span normalized coordinates so facial features adapt to any head ratio (4.5-head to 7.6-head)
            hz = (zn - z_head_c) / head_scale
            hxn = xn / head_scale
            hyn = yn / head_scale
            f_str = S * st * head_scale

            if front_mask > 0.05:
                # Brow ridge (softer on female)
                brow = _gauss2(hxn - 0.015, 0.018, hz - 0.022, 0.0065)
                d.y -= (0.0055 if is_male else 0.0028) * f_str * brow * front_mask

                # Recessed eye sockets (orbits)
                eye_sock = _gauss2(hxn - 0.017, 0.011, hz - 0.011, 0.0085)
                d.y += 0.0085 * f_str * eye_sock * front_mask

                # Nose bridge + prominent nose tip
                nose_bridge = _gauss2(hxn, 0.0065, hz - 0.004, 0.013)
                nose_tip = _gauss2(hxn, 0.0075, hz + 0.007, 0.0065)
                nose_wings = _gauss2(hxn - 0.0075, 0.005, hz + 0.008, 0.0045)
                nose_s = 1.0 if is_male else 0.78
                d.y -= (0.0090 * nose_bridge + 0.0120 * nose_tip + 0.0040 * nose_wings) * f_str * nose_s * front_mask
                d.z -= 0.0020 * f_str * nose_s * nose_tip * front_mask

                # Cheekbones (zygomatic arch)
                cheek = _gauss2(hxn - 0.028, 0.014, hz + 0.002, 0.011)
                d.y -= 0.0045 * f_str * cheek * front_mask
                d.x += sx * 0.0035 * f_str * cheek

                # Upper & lower lips + mouth parting crease
                lip_upper = _gauss2(hxn, 0.014, hz + 0.022, 0.0040)
                lip_crease = _gauss2(hxn, 0.015, hz + 0.0265, 0.0025)
                lip_lower = _gauss2(hxn, 0.012, hz + 0.031, 0.0042)
                d.y -= (0.0050 * lip_upper + 0.0045 * lip_lower) * f_str * front_mask
                d.y += 0.0045 * f_str * lip_crease * front_mask

                # Chin & jawline (strong masculine vs delicate feminine)
                chin = _gauss2(hxn, 0.014, hz + 0.045, 0.010)
                d.y -= (0.0065 if is_male else 0.0032) * f_str * chin * front_mask
                if is_male:
                    jaw = _gauss2(hxn - 0.032, 0.012, hz + 0.028, 0.014)
                    d.x += sx * 0.0045 * f_str * jaw

            # Stylized Ears on left & right sides of head
            if side_mask > 0.15 and abs(hz) < 0.032:
                ear_y = hyn - 0.004
                ear = _gauss2(ear_y, 0.012, hz - 0.002, 0.017)
                ear_bowl = _gauss2(ear_y + 0.003, 0.006, hz - 0.002, 0.009)
                d.x += sx * (0.0185 * ear - 0.0055 * ear_bowl) * f_str * side_mask
                d.y += 0.0045 * f_str * ear * side_mask

        disps[idx] = d

    # Apply accumulated displacements
    for idx, v in enumerate(bm.verts):
        v.co += disps[idx]

    # Gentle smoothing pass to blend sculpt strokes while preserving crisp anatomy
    bmesh.ops.smooth_vert(
        bm,
        verts=list(bm.verts),
        factor=0.10,
        use_axis_x=True,
        use_axis_y=True,
        use_axis_z=True,
    )

    # Re-ground lowest vertex cleanly to Z = 0.0
    min_z = min(v.co.z for v in bm.verts)
    shift_z = 0.0
    if abs(min_z) > 1e-5:
        shift_z = -min_z
        for v in bm.verts:
            v.co.z += shift_z

    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = spec.shade_smooth

    verts_count = len(bm.verts)
    faces_count = len(bm.faces)
    quads_count = sum(1 for f in bm.faces if len(f.verts) == 4)
    tris_count = sum(max(len(f.verts) - 2, 1) for f in bm.faces)
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)

    bm.to_mesh(obj.data)
    obj.data.update()
    bm.free()

    return verts_count, faces_count, quads_count, tris_count, non_manifold, shift_z
