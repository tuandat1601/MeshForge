"""Blender 5.0+ bmesh Geometry, Normals, and Material Adapter for MeshForge."""

from __future__ import annotations

import importlib.util
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import bmesh
import bpy
from mathutils import Euler, Matrix, Vector

from . import character_adapter
from .core.character_dsl import CharacterBuilder
from .core.character_ir import CharacterSpec
from .core.dsl import Model
from .core.ir import MaterialSpec, ModelSpec, PartSpec

COLLECTION_NAME = "MeshForge_Build"


def load_model_from_file(script_path: Path):
    """Dynamically load a workspace script defining `def build_model(m):` or `def build_character(c):`."""
    path = Path(script_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Model script not found: {path}")

    spec = importlib.util.spec_from_file_location("meshforge_user_model", str(path))
    if spec is None or spec.loader is None:
        raise RuntimeError(f"Cannot load module from: {path}")

    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)

    build_char_fn = getattr(module, "build_character", None)
    if callable(build_char_fn):
        builder = CharacterBuilder(name=path.stem)
        build_char_fn(builder)
        return builder.resolve()

    build_fn = getattr(module, "build_model", None)
    if callable(build_fn):
        model = Model(name=path.stem)
        build_fn(model)
        return model.resolve()

    raise AttributeError(
        f"Script '{path.name}' must define `def build_model(m):` or `def build_character(c):`."
    )


def _unhide_layer_collection(layer_col, target_name: str) -> None:
    if layer_col.collection.name == target_name:
        layer_col.exclude = False
        layer_col.hide_viewport = False
        return
    for child in layer_col.children:
        _unhide_layer_collection(child, target_name)


def _get_or_create_collection(context) -> bpy.types.Collection:
    col = bpy.data.collections.get(COLLECTION_NAME)
    if col is None:
        col = bpy.data.collections.new(COLLECTION_NAME)
        context.scene.collection.children.link(col)
    elif col.name not in context.scene.collection.children:
        context.scene.collection.children.link(col)
    col.hide_viewport = False
    col.hide_render = False
    if getattr(context, "view_layer", None) is not None:
        _unhide_layer_collection(context.view_layer.layer_collection, COLLECTION_NAME)
    return col


def clear_model(context) -> int:
    """Remove all objects inside the MeshForge_Build collection."""
    col = bpy.data.collections.get(COLLECTION_NAME)
    if col is None:
        return 0

    objs = list(col.objects)
    count = len(objs)
    for obj in objs:
        mesh_data = obj.data if obj.type == "MESH" else None
        bpy.data.objects.remove(obj, do_unlink=True)
        if mesh_data is not None and mesh_data.users == 0:
            bpy.data.meshes.remove(mesh_data)
    return count


def _get_or_create_material(mat_spec: MaterialSpec) -> bpy.types.Material:
    mat_name = f"MF_Mat_{mat_spec.name}"
    mat = bpy.data.materials.get(mat_name)
    if mat is None:
        mat = bpy.data.materials.new(name=mat_name)
    mat.use_nodes = True

    # Set viewport/workbench display color so Workbench 4-view preview shows material colors
    r, g, b = mat_spec.color
    mat.diffuse_color = (r, g, b, mat_spec.alpha)
    mat.roughness = mat_spec.roughness
    mat.metallic = mat_spec.metallic

    nt = mat.node_tree
    if nt is not None:
        bsdf = None
        for node in nt.nodes:
            if node.type == "BSDF_PRINCIPLED":
                bsdf = node
                break
        if bsdf is None:
            nt.nodes.clear()
            bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
            out = nt.nodes.new("ShaderNodeOutputMaterial")
            nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

        if "Base Color" in bsdf.inputs:
            bsdf.inputs["Base Color"].default_value = (r, g, b, 1.0)
        if "Roughness" in bsdf.inputs:
            bsdf.inputs["Roughness"].default_value = mat_spec.roughness
        if "Metallic" in bsdf.inputs:
            bsdf.inputs["Metallic"].default_value = mat_spec.metallic
        if "Transmission Weight" in bsdf.inputs:
            bsdf.inputs["Transmission Weight"].default_value = mat_spec.transmission
        elif "Transmission" in bsdf.inputs:
            bsdf.inputs["Transmission"].default_value = mat_spec.transmission
        if "Alpha" in bsdf.inputs:
            bsdf.inputs["Alpha"].default_value = mat_spec.alpha
        if "Emission Color" in bsdf.inputs:
            bsdf.inputs["Emission Color"].default_value = (r, g, b, 1.0)
        if "Emission Strength" in bsdf.inputs:
            bsdf.inputs["Emission Strength"].default_value = max(0.0, float(mat_spec.emission))

    return mat


def _ensure_object_mode(context) -> None:
    """Safely switch to OBJECT mode before running object-level operators."""
    active = getattr(context, "active_object", None)
    if active is not None and active.mode != "OBJECT":
        try:
            bpy.ops.object.mode_set(mode="OBJECT")
        except Exception:
            pass


def apply_auto_uv(context, obj: bpy.types.Object, angle_limit_deg: float = 66.0, island_margin: float = 0.02) -> bool:
    """Generate clean non-overlapping UVs via Smart UV Project (with pure-bmesh box fallback)."""
    if obj.type != "MESH" or obj.data is None or len(obj.data.polygons) == 0:
        return False

    _ensure_object_mode(context)
    mesh = obj.data
    if not mesh.uv_layers:
        mesh.uv_layers.new(name="UVMap")

    try:
        bpy.ops.object.select_all(action="DESELECT")
        obj.select_set(True)
        context.view_layer.objects.active = obj
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.mesh.select_all(action="SELECT")
        bpy.ops.uv.smart_project(
            angle_limit=math.radians(angle_limit_deg),
            island_margin=island_margin,
            correct_aspect=True,
            scale_to_bounds=True,
        )
        bpy.ops.object.mode_set(mode="OBJECT")
        return True
    except Exception:
        _ensure_object_mode(context)
        # Pure bmesh triplanar/box fallback so Auto-UV never fails in restricted contexts
        bm = bmesh.new()
        bm.from_mesh(mesh)
        uv_layer = bm.loops.layers.uv.verify()
        for f in bm.faces:
            n = f.normal
            ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
            for loop in f.loops:
                co = loop.vert.co
                if az >= ax and az >= ay:
                    u, v = co.x, co.y
                elif ax >= ay:
                    u, v = co.y, co.z
                else:
                    u, v = co.x, co.z
                loop[uv_layer].uv = (u * 0.5 + 0.5, v * 0.5 + 0.5)
        bm.to_mesh(mesh)
        mesh.update()
        bm.free()
        return True


def _join_mesh_objects(
    context,
    mesh_objs: List[bpy.types.Object],
    target_name: str,
) -> bpy.types.Object:
    """Safely unparent (preserving world transforms) and join multiple mesh objects into one."""
    _ensure_object_mode(context)
    bpy.ops.object.select_all(action="DESELECT")
    for obj in mesh_objs:
        mw = obj.matrix_world.copy()
        obj.parent = None
        obj.matrix_world = mw
        obj.select_set(True)
    context.view_layer.objects.active = mesh_objs[0]
    if len(mesh_objs) > 1:
        bpy.ops.object.join()
    joined = context.view_layer.objects.active
    joined.name = target_name
    return joined


def _build_lathe_bmesh(bm: bmesh.types.BMesh, part: PartSpec) -> None:
    """Revolve a 2D (radius, z) profile around the Z axis cleanly without axis wire edges."""
    if len(part.profile) < 2:
        raise ValueError(f"Lathe part '{part.name}' requires at least 2 profile points.")

    segs = max(3, part.segments)
    rings: List[List[bmesh.types.BMVert]] = []
    is_pole: List[bool] = []
    for r, z in part.profile:
        if abs(r) <= 1e-6:
            rings.append([bm.verts.new((0.0, 0.0, z))])
            is_pole.append(True)
        else:
            ring = []
            for s in range(segs):
                ang = (2.0 * math.pi * s) / segs
                ring.append(bm.verts.new((r * math.cos(ang), r * math.sin(ang), z)))
            rings.append(ring)
            is_pole.append(False)

    n_rings = len(rings)
    pair_count = n_rings if part.closed_profile else (n_rings - 1)
    for i in range(pair_count):
        j = (i + 1) % n_rings
        # Skip consecutive pole points on the rotation axis (they would create an internal wire edge)
        if is_pole[i] and is_pole[j]:
            continue
        r0 = rings[i]
        r1 = rings[j]
        for s in range(segs):
            sn = (s + 1) % segs
            try:
                if is_pole[i]:
                    bm.faces.new((r0[0], r1[sn], r1[s]))
                elif is_pole[j]:
                    bm.faces.new((r0[s], r0[sn], r1[0]))
                else:
                    bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))
            except ValueError:
                pass

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-5)


def _build_tube_bmesh(bm: bmesh.types.BMesh, part: PartSpec) -> None:
    """Sweep a circular cross-section along a 3D polyline with parallel-transport frames."""
    pts = [Vector(p) for p in part.points]
    if len(pts) < 2:
        raise ValueError(f"Tube part '{part.name}' requires at least 2 points.")

    segs = max(3, part.segments)
    radius = max(part.radius, 1e-4)

    # Compute unit tangents for each segment
    seg_dirs: List[Vector] = []
    for i in range(len(pts) - 1):
        d = pts[i + 1] - pts[i]
        if d.length < 1e-6:
            d = Vector((0.0, 0.0, 1.0))
        else:
            d.normalize()
        seg_dirs.append(d)

    # Initialize orthonormal frame at start
    t0 = seg_dirs[0]
    ref = Vector((0.0, 0.0, 1.0)) if abs(t0.z) < 0.9 else Vector((1.0, 0.0, 0.0))
    u = t0.cross(ref).normalized()
    v = t0.cross(u).normalized()

    rings: List[List[bmesh.types.BMVert]] = []
    for i, pt in enumerate(pts):
        if i == 0:
            tangent = seg_dirs[0]
            miter_scale = 1.0
        elif i == len(pts) - 1:
            tangent = seg_dirs[-1]
            miter_scale = 1.0
        else:
            d_prev = seg_dirs[i - 1]
            d_next = seg_dirs[i]
            bis = d_prev + d_next
            if bis.length < 1e-5:
                tangent = d_next
                miter_scale = 1.0
            else:
                tangent = bis.normalized()
                cos_half = max(tangent.dot(d_next), 0.55)
                miter_scale = min(1.0 / cos_half, 1.6)

        # Parallel transport frame onto current tangent
        if i > 0:
            u = (u - tangent * u.dot(tangent))
            if u.length < 1e-5:
                ref = Vector((0.0, 0.0, 1.0)) if abs(tangent.z) < 0.9 else Vector((1.0, 0.0, 0.0))
                u = tangent.cross(ref)
            u.normalize()
            v = tangent.cross(u).normalized()

        ring: List[bmesh.types.BMVert] = []
        for s in range(segs):
            ang = (2.0 * math.pi * s) / segs
            offset = (u * math.cos(ang) + v * math.sin(ang)) * (radius * miter_scale)
            ring.append(bm.verts.new(pt + offset))
        rings.append(ring)

    for i in range(len(rings) - 1):
        r0, r1 = rings[i], rings[i + 1]
        for s in range(segs):
            sn = (s + 1) % segs
            bm.faces.new((r0[s], r0[sn], r1[sn], r1[s]))

    # Cap both ends so the pipe is watertight
    bm.faces.new(list(reversed(rings[0])))
    bm.faces.new(rings[-1])


def _build_text_bmesh(context, bm: bmesh.types.BMesh, part: PartSpec) -> None:
    """Create extruded 3D text mesh standing upright facing -Y (front)."""
    curve = bpy.data.curves.new(name=f"_MF_Txt_{part.name}", type="FONT")
    curve.body = part.text_body or "$"
    curve.size = part.text_size
    curve.extrude = part.text_depth * 0.5
    curve.bevel_depth = part.bevel
    curve.bevel_resolution = 1
    curve.resolution_u = 4
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"

    tmp_obj = bpy.data.objects.new(name=f"_MF_TxtObj_{part.name}", object_data=curve)
    context.scene.collection.objects.link(tmp_obj)
    tmp_mesh = None
    try:
        context.view_layer.update()
        depsgraph = context.evaluated_depsgraph_get()
        eval_obj = tmp_obj.evaluated_get(depsgraph)
        tmp_mesh = bpy.data.meshes.new_from_object(eval_obj)
        bm.from_mesh(tmp_mesh)
    finally:
        bpy.data.objects.remove(tmp_obj, do_unlink=True)
        bpy.data.curves.remove(curve)
        if tmp_mesh is not None:
            bpy.data.meshes.remove(tmp_mesh)

    # Rotate +90 deg around X so text stands upright facing -Y (front)
    bmesh.ops.rotate(bm, verts=list(bm.verts), cent=(0.0, 0.0, 0.0), matrix=Matrix.Rotation(math.radians(90.0), 3, "X"))

    # Center bounding box at (0, 0, 0)
    if bm.verts:
        xs = [v.co.x for v in bm.verts]
        ys = [v.co.y for v in bm.verts]
        zs = [v.co.z for v in bm.verts]
        cx = (min(xs) + max(xs)) * 0.5
        cy = (min(ys) + max(ys)) * 0.5
        cz = (min(zs) + max(zs)) * 0.5
        bmesh.ops.translate(bm, verts=list(bm.verts), vec=(-cx, -cy, -cz))

    bmesh.ops.remove_doubles(bm, verts=list(bm.verts), dist=1e-4)


def _build_primitive_bmesh(context, part: PartSpec) -> bmesh.types.BMesh:
    """Create a centered primitive in bmesh and apply taper, bevel, and normals."""
    bm = bmesh.new()

    if part.kind == "box":
        bmesh.ops.create_cube(bm, size=1.0)
        sx, sy, sz = part.size
        bmesh.ops.scale(bm, vec=(sx, sy, sz), verts=bm.verts)

    elif part.kind == "wedge":
        hx, hy, hz = part.size[0] * 0.5, part.size[1] * 0.5, part.size[2] * 0.5
        # Bottom quad (4 verts) + top-back edge (2 verts) -> slopes down toward front (-Y)
        v0 = bm.verts.new((-hx, -hy, -hz))
        v1 = bm.verts.new((hx, -hy, -hz))
        v2 = bm.verts.new((hx, hy, -hz))
        v3 = bm.verts.new((-hx, hy, -hz))
        v4 = bm.verts.new((hx, hy, hz))
        v5 = bm.verts.new((-hx, hy, hz))
        bm.faces.new((v0, v3, v2, v1))  # bottom
        bm.faces.new((v3, v5, v4, v2))  # back (+Y)
        bm.faces.new((v0, v1, v4, v5))  # slope (front-top)
        bm.faces.new((v1, v2, v4))      # left (+X)
        bm.faces.new((v0, v5, v3))      # right (-X)

    elif part.kind == "cylinder":
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=part.segments,
            radius1=part.radius,
            radius2=part.radius,
            depth=part.height,
        )

    elif part.kind == "cone":
        bmesh.ops.create_cone(
            bm,
            cap_ends=True,
            cap_tris=False,
            segments=part.segments,
            radius1=part.radius,
            radius2=part.radius_top,
            depth=part.height,
        )

    elif part.kind == "sphere":
        bmesh.ops.create_uvsphere(
            bm,
            u_segments=part.segments,
            v_segments=part.rings,
            radius=part.radius,
        )

    elif part.kind == "lathe":
        _build_lathe_bmesh(bm, part)

    elif part.kind == "tube":
        _build_tube_bmesh(bm, part)

    elif part.kind == "text":
        _build_text_bmesh(context, bm, part)

    else:
        bm.free()
        raise ValueError(f"Unsupported primitive kind: '{part.kind}'")

    bm.verts.ensure_lookup_table()

    # Apply top / bottom taper (skip for text/tube)
    if part.kind not in ("text", "tube") and (part.taper_top is not None or part.taper_bottom is not None):
        zs = [v.co.z for v in bm.verts]
        min_z, max_z = min(zs), max(zs)
        eps = max((max_z - min_z) * 0.05, 1e-4)
        for v in bm.verts:
            if part.taper_top is not None and (max_z - v.co.z) <= eps:
                v.co.x *= part.taper_top[0]
                v.co.y *= part.taper_top[1]
            elif part.taper_bottom is not None and (v.co.z - min_z) <= eps:
                v.co.x *= part.taper_bottom[0]
                v.co.y *= part.taper_bottom[1]

    # Apply low-poly bevel (text already applies curve bevel_depth)
    if part.bevel > 0.0 and part.kind != "text":
        bm.edges.ensure_lookup_table()
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=part.bevel,
            offset_type="OFFSET",
            segments=part.bevel_segments,
            profile=0.5,
            affect="EDGES",
            clamp_overlap=True,
        )

    # Recalculate normals cleanly outward
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))

    # Blender 5.0+ compatible shading & sharp-edge marking (no deprecated use_auto_smooth)
    if part.shade == "flat":
        for f in bm.faces:
            f.smooth = False
        for e in bm.edges:
            e.smooth = False
    elif part.shade == "smooth":
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            e.smooth = True
    else:  # "auto"
        threshold = math.radians(part.sharp_angle)
        for f in bm.faces:
            f.smooth = True
        for e in bm.edges:
            if len(e.link_faces) == 2:
                angle = e.calc_face_angle(0.0)
                e.smooth = angle <= threshold
            else:
                e.smooth = False

    return bm


def _spawn_part_object(
    col: bpy.types.Collection,
    root_empty: bpy.types.Object,
    part: PartSpec,
    bm: bmesh.types.BMesh,
    mat: bpy.types.Material,
    weighted_normals: bool,
    obj_name: str,
    loc: Tuple[float, float, float],
    rot_deg: Tuple[float, float, float],
) -> Tuple[bpy.types.Object, Dict[str, int]]:
    mesh = bpy.data.meshes.new(name=f"MF_Mesh_{obj_name}")
    bm.to_mesh(mesh)
    mesh.update()

    # Gather topology diagnostics before freeing bmesh
    non_manifold = sum(1 for e in bm.edges if not e.is_manifold)
    verts_count = len(bm.verts)
    faces_count = len(bm.faces)
    tris_count = sum(max(len(f.verts) - 2, 1) for f in bm.faces)

    obj = bpy.data.objects.new(name=obj_name, object_data=mesh)
    col.objects.link(obj)
    obj.parent = root_empty
    obj.location = Vector(loc)
    obj.rotation_euler = Euler(
        (math.radians(rot_deg[0]), math.radians(rot_deg[1]), math.radians(rot_deg[2])),
        "XYZ",
    )

    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat

    if weighted_normals and part.shade == "auto" and part.bevel > 0.0:
        try:
            mod = obj.modifiers.new(name="WeightedNormal", type="WEIGHTED_NORMAL")
            mod.keep_sharp = True
        except Exception:
            pass

    return obj, {
        "verts": verts_count,
        "faces": faces_count,
        "tris": tris_count,
        "non_manifold_edges": non_manifold,
    }


def _compute_world_bounds(objects: List[bpy.types.Object]) -> Tuple[List[float], List[float]]:
    if not objects:
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]

    min_v = Vector((float("inf"), float("inf"), float("inf")))
    max_v = Vector((float("-inf"), float("-inf"), float("-inf")))
    for obj in objects:
        if obj.type != "MESH":
            continue
        mw = obj.matrix_world
        for corner in obj.bound_box:
            wc = mw @ Vector(corner)
            min_v.x = min(min_v.x, wc.x)
            min_v.y = min(min_v.y, wc.y)
            min_v.z = min(min_v.z, wc.z)
            max_v.x = max(max_v.x, wc.x)
            max_v.y = max(max_v.y, wc.y)
            max_v.z = max(max_v.z, wc.z)

    if not math.isfinite(min_v.x):
        return [0.0, 0.0, 0.0], [0.0, 0.0, 0.0]
    return (
        [round(min_v.x, 4), round(min_v.y, 4), round(min_v.z, 4)],
        [round(max_v.x, 4), round(max_v.y, 4), round(max_v.z, 4)],
    )


def build_model_in_scene(
    context,
    spec,
    report_path: Optional[Path] = None,
) -> Dict[str, Any]:
    """Build either a Continuous CharacterSpec or a Modular ModelSpec inside `MeshForge_Build`."""
    if isinstance(spec, CharacterSpec) or hasattr(spec, "torso_slices"):
        return character_adapter.build_character_in_scene(context, spec, report_path=report_path)

    col = _get_or_create_collection(context)
    clear_model(context)

    root_empty = bpy.data.objects.new(name=f"MF_Root_{spec.name}", object_data=None)
    root_empty.empty_display_type = "PLAIN_AXES"
    root_empty.empty_display_size = 0.25
    col.objects.link(root_empty)

    # Pre-create materials
    mat_cache: Dict[str, bpy.types.Material] = {}
    for mat_key, mat_spec in spec.materials.items():
        mat_cache[mat_key] = _get_or_create_material(mat_spec)

    created_meshes: List[bpy.types.Object] = []
    part_reports: List[Dict[str, Any]] = []
    total_verts = 0
    total_faces = 0
    total_tris = 0
    total_non_manifold = 0

    for part in spec.parts:
        mat = mat_cache.get(part.material) or mat_cache.get("default") or _get_or_create_material(MaterialSpec("default"))
        bm = _build_primitive_bmesh(context, part)
        try:
            primary_name = f"{part.name}_L" if part.mirror_x else part.name
            obj, stats = _spawn_part_object(
                col,
                root_empty,
                part,
                bm,
                mat,
                spec.weighted_normals,
                primary_name,
                part.loc,
                part.rot,
            )
            created_meshes.append(obj)
            total_verts += stats["verts"]
            total_faces += stats["faces"]
            total_tris += stats["tris"]
            total_non_manifold += stats["non_manifold_edges"]
            part_reports.append({"name": primary_name, "kind": part.kind, "material": part.material, **stats})

            if part.mirror_x:
                mx, my, mz = -part.loc[0], part.loc[1], part.loc[2]
                rx, ry, rz = part.rot[0], -part.rot[1], -part.rot[2]
                mirror_name = f"{part.name}_R"
                # Mirror local X coordinates for asymmetric geometry like tubes
                if part.kind == "tube":
                    for v in bm.verts:
                        v.co.x = -v.co.x
                    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
                obj_r, stats_r = _spawn_part_object(
                    col,
                    root_empty,
                    part,
                    bm,
                    mat,
                    spec.weighted_normals,
                    mirror_name,
                    (mx, my, mz),
                    (rx, ry, rz),
                )
                created_meshes.append(obj_r)
                total_verts += stats_r["verts"]
                total_faces += stats_r["faces"]
                total_tris += stats_r["tris"]
                total_non_manifold += stats_r["non_manifold_edges"]
                part_reports.append({"name": mirror_name, "kind": part.kind, "material": part.material, **stats_r})
        finally:
            bm.free()

    # Refresh evaluated transforms to get exact world-space bounding box
    context.view_layer.update()
    bmin, bmax = _compute_world_bounds(created_meshes)

    # Exact post-build ground snap (handles any rotated/beveled vertex precision)
    if spec.origin_ground and created_meshes and abs(bmin[2]) > 1e-4:
        shift_z = -bmin[2]
        for obj in created_meshes:
            obj.location.z += shift_z
        context.view_layer.update()
        bmin, bmax = _compute_world_bounds(created_meshes)

    # Optional join_mesh directly on build (honoring Model.config(join_mesh=True))
    if spec.join_mesh and len(created_meshes) > 1:
        joined = _join_mesh_objects(context, created_meshes, spec.name)
        joined.parent = root_empty
        created_meshes = [joined]
        context.view_layer.update()
        bmin, bmax = _compute_world_bounds(created_meshes)

    # Optional Auto-UV pass (Smart UV Project for TexForge / game engines)
    uv_generated = False
    if spec.auto_uv and created_meshes:
        for obj in created_meshes:
            if apply_auto_uv(context, obj):
                uv_generated = True

    dimensions = [
        round(bmax[0] - bmin[0], 4),
        round(bmax[1] - bmin[1], 4),
        round(bmax[2] - bmin[2], 4),
    ]

    report: Dict[str, Any] = {
        "model_name": spec.name,
        "parts_count": len(created_meshes),
        "total_verts": total_verts,
        "total_faces": total_faces,
        "total_tris": total_tris,
        "non_manifold_edges": total_non_manifold,
        "auto_uv": uv_generated,
        "bounds_min": bmin,
        "bounds_max": bmax,
        "dimensions_m": {"width_x": dimensions[0], "depth_y": dimensions[1], "height_z": dimensions[2]},
        "parts": part_reports,
    }

    if report_path is not None:
        rp = Path(report_path)
        rp.parent.mkdir(parents=True, exist_ok=True)
        rp.write_text(json.dumps(report, indent=2), encoding="utf-8")

    return report


def finalize_model_to_scene(context, join: bool = False) -> str:
    """Move built objects out of MeshForge_Build into Scene Collection so Build won't overwrite them."""
    col = bpy.data.collections.get(COLLECTION_NAME)
    if col is None or len(col.objects) == 0:
        raise RuntimeError("Nothing in MeshForge_Build to finalize.")

    objs = list(col.objects)
    root_name = "MeshForge_Asset"
    mesh_objs = []
    empty_objs = []
    for obj in objs:
        if obj.type == "EMPTY":
            empty_objs.append(obj)
            if obj.name.startswith("MF_Root_"):
                root_name = obj.name.replace("MF_Root_", "")
        elif obj.type == "MESH":
            mesh_objs.append(obj)

    scene_col = context.scene.collection
    for obj in objs:
        if obj.name not in scene_col.objects:
            scene_col.objects.link(obj)
        if obj.name in col.objects:
            col.objects.unlink(obj)

    if join and mesh_objs:
        joined = _join_mesh_objects(context, mesh_objs, root_name)
        # Remove now-unused root empties (collected before join so no stale StructRNA refs!)
        for emp in empty_objs:
            bpy.data.objects.remove(emp, do_unlink=True)
        return f"Finalized & joined into '{joined.name}'"

    return f"Finalized '{root_name}' ({len(mesh_objs)} parts) to Scene Collection"
