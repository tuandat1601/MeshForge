"""Headless Blender 5.x Integration Test Suite for MeshForge.

Run with:
    /Applications/Blender.app/Contents/MacOS/Blender --background --python tests/blender_integration_test.py
"""

from __future__ import annotations

import importlib
import sys
import tempfile
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

import addon as meshforge  # noqa: E402
from addon import mesh_adapter, preview_adapter, rigify_adapter  # noqa: E402
from addon.core.character_dsl import CharacterBuilder  # noqa: E402
from addon.core.dsl import Model  # noqa: E402


def _assert(cond: bool, msg: str) -> None:
    if not cond:
        raise AssertionError(f"FAIL: {msg}")


def test_addon_register_cycle() -> None:
    print("[1/7] Testing addon register / unregister cycle...")
    meshforge.register()
    _assert(hasattr(bpy.types.Scene, "meshforge"), "Scene.meshforge property missing after register")
    meshforge.unregister()
    _assert(not hasattr(bpy.types.Scene, "meshforge"), "Scene.meshforge not cleaned up on unregister")
    meshforge.register()
    print("  OK")


def test_all_workspace_models() -> None:
    print("[2/7] Testing all workspace/models/*.py builds...")
    models_dir = ROOT / "workspace" / "models"
    scripts = sorted(p for p in models_dir.glob("*.py") if not p.name.startswith("_"))
    _assert(len(scripts) >= 5, f"Expected >=5 workspace models, found {len(scripts)}")

    for script in scripts:
        spec = mesh_adapter.load_model_from_file(script)
        report = mesh_adapter.build_model_in_scene(bpy.context, spec)
        nm = report["non_manifold_edges"]
        bmin_z = report["bounds_min"][2]
        print(
            f"  - {script.name}: tris={report['total_tris']}, "
            f"non_manifold={nm}, min_z={bmin_z:.4f}"
        )
        # All geometric primitives must be 100% manifold (0 non-manifold edges).
        # Blender FONT curve-to-mesh (`kind == "text"`) may have internal bevel overlaps on glyphs like '$'.
        if "parts" in report:
            geom_nm = sum(p["non_manifold_edges"] for p in report["parts"] if p.get("kind") != "text")
            _assert(geom_nm == 0, f"{script.name} has {geom_nm} non-manifold edges on geometric parts!")
        else:
            _assert(nm == 0, f"{script.name} has {nm} non-manifold edges!")
        _assert(abs(bmin_z) < 0.01, f"{script.name} not grounded at Z=0 (min_z={bmin_z})")

        # Base character meshes without fingers should be 100% pure quads (no 12-pole crown tris!)
        if report.get("mode") == "continuous_character" and not getattr(spec, "fingers", False):
            _assert(
                report["quad_faces"] == report["total_faces"],
                f"{script.name} expected 100% quads, got {report['quad_faces']}/{report['total_faces']}",
            )
    print("  OK")


def test_join_mesh_auto_uv_and_emission_reset() -> None:
    print("[3/7] Testing join_mesh=True, auto_uv=True, and emission reset...")
    m1 = Model("JoinUVTest")
    m1.config("JoinUVTest", ground=True, join_mesh=True, auto_uv=True)
    m1.material("lamp", (0.2, 0.9, 1.0), emission=3.5)
    b = m1.box("base", size=(0.5, 0.5, 0.2), mat="lamp")
    m1.cylinder("post", radius=0.1, height=0.4, mat="metal").on_top_of(b)
    rep1 = mesh_adapter.build_model_in_scene(bpy.context, m1.resolve())

    _assert(rep1["parts_count"] == 1, f"Expected 1 joined mesh, got {rep1['parts_count']}")
    _assert(rep1["auto_uv"] is True, "Expected auto_uv=True in report")
    col = bpy.data.collections.get(mesh_adapter.COLLECTION_NAME)
    mesh_objs = [o for o in col.objects if o.type == "MESH"]
    _assert(len(mesh_objs) == 1 and len(mesh_objs[0].data.uv_layers) > 0, "UVMap not created on joined mesh")

    # Rebuild with emission=0.0 on same material name and verify reset
    m2 = Model("EmissionResetTest")
    m2.material("lamp", (0.2, 0.9, 1.0), emission=0.0)
    m2.box("base", size=(0.5, 0.5, 0.2), mat="lamp")
    mesh_adapter.build_model_in_scene(bpy.context, m2.resolve())

    mat = bpy.data.materials.get("MF_Mat_lamp")
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    em_strength = bsdf.inputs["Emission Strength"].default_value
    _assert(abs(em_strength) < 1e-6, f"Emission Strength failed to reset to 0.0 (got {em_strength})")
    print("  OK")


def test_finalize_from_edit_mode_preserves_transform() -> None:
    print("[4/7] Testing Finalize (1 Mesh) from EDIT mode with moved root...")
    m = Model("FinalizeTest")
    b = m.box("a", size=(0.4, 0.4, 0.4))
    m.box("b", size=(0.2, 0.2, 0.2)).on_top_of(b)
    mesh_adapter.build_model_in_scene(bpy.context, m.resolve())

    col = bpy.data.collections.get(mesh_adapter.COLLECTION_NAME)
    root = next(o for o in col.objects if o.type == "EMPTY")
    mesh_obj = next(o for o in col.objects if o.type == "MESH")
    root.location.x = 2.5
    bpy.context.view_layer.update()

    # Enter EDIT mode on one mesh to verify finalize safely switches back to OBJECT mode
    bpy.ops.object.select_all(action="DESELECT")
    mesh_obj.select_set(True)
    bpy.context.view_layer.objects.active = mesh_obj
    bpy.ops.object.mode_set(mode="EDIT")

    msg = mesh_adapter.finalize_model_to_scene(bpy.context, join=True)
    joined = bpy.data.objects.get("FinalizeTest")
    _assert(joined is not None, f"Joined finalized object missing ({msg})")
    _assert(abs(joined.matrix_world.translation.x - 2.5) < 1e-3, f"World X lost on finalize: {joined.matrix_world.translation.x}")
    # Clean up finalized test object
    bpy.data.objects.remove(joined, do_unlink=True)
    print("  OK")


def test_female_and_child_sculpt() -> None:
    print("[5/7] Testing Female & Child procedural sculpt + Auto-UV...")
    for arch, gender, fingers in [("adult_female", "female", True), ("child", "female", False)]:
        c = CharacterBuilder(f"Sculpt_{arch}")
        c.config(name=f"Sculpt_{arch}", auto_uv=True)
        c.humanoid(archetype=arch)
        c.sculpt(subdiv_levels=1, anatomy=True, strength=1.0, gender=gender, fingers=fingers)
        rep = mesh_adapter.build_model_in_scene(bpy.context, c.resolve())
        _assert(rep["non_manifold_edges"] == 0, f"{arch} sculpt has non-manifold edges: {rep['non_manifold_edges']}")
        _assert(abs(rep["bounds_min"][2]) < 0.005, f"{arch} sculpt not grounded: {rep['bounds_min'][2]}")
        _assert(rep["auto_uv"] is True, f"{arch} sculpt auto_uv failed")
        if not fingers:
            _assert(rep["quad_faces"] == rep["total_faces"], f"{arch} sculpt not 100% quad")
    print("  OK")


def test_rigify_bridge() -> None:
    print("[6/7] Testing Rigify Metarig Fitting + Draft Auto Weights...")
    c = CharacterBuilder("RigifyTestChar")
    c.humanoid(archetype="teen_female")
    mesh_adapter.build_model_in_scene(bpy.context, c.resolve())

    res = rigify_adapter.fit_rigify_metarig(bpy.context, apply_auto_weights=True)
    print(f"  - Rigify result: {res}")
    _assert(res["bones_snapped"] >= 18, f"Expected >=18 snapped bones, got {res['bones_snapped']}")
    _assert(res["weights_applied"] is True, "Draft Automatic Weights failed to apply")
    rig_obj = bpy.data.objects.get(res["rig_name"])
    _assert(rig_obj is not None and rig_obj.type == "ARMATURE", "Metarig object missing")
    print("  OK")


def test_preview_4view_isolation() -> None:
    print("[7/7] Testing 4-View Preview (Ortho + NumPy stitch + scene isolation)...")
    # Create a distractor object outside MeshForge_Build to verify hide_render isolation & restore
    bpy.ops.mesh.primitive_cube_add(location=(0.0, 0.0, 1.0))
    distractor = bpy.context.active_object
    distractor.name = "MF_Distractor"
    distractor.hide_render = False

    with tempfile.TemporaryDirectory() as tmpdir:
        out_img = preview_adapter.render_4view_preview(
            bpy.context,
            output_dir=Path(tmpdir),
            filename="test_preview.png",
            tile_size=256,
        )
        _assert(out_img.exists() and out_img.stat().st_size > 1000, f"Preview PNG invalid: {out_img}")
        _assert(distractor.hide_render is False, "Distractor hide_render was not restored!")

    bpy.data.objects.remove(distractor, do_unlink=True)
    print("  OK")


def main() -> None:
    test_addon_register_cycle()
    test_all_workspace_models()
    test_join_mesh_auto_uv_and_emission_reset()
    test_finalize_from_edit_mode_preserves_transform()
    test_female_and_child_sculpt()
    test_rigify_bridge()
    test_preview_4view_isolation()
    print("\nALL BLENDER INTEGRATION TESTS PASSED!")


if __name__ == "__main__":
    main()
