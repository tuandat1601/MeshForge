"""Pure-Python unit tests for MeshForge Zero-bpy Core (`addon/core`).

Run with:
    python3 -m unittest discover -s tests -p "test_*.py" -v
"""

from __future__ import annotations

import importlib.util
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ADDON_DIR = ROOT / "addon"
MODELS_DIR = ROOT / "workspace" / "models"

if str(ADDON_DIR) not in sys.path:
    sys.path.insert(0, str(ADDON_DIR))

from core.character_dsl import CharacterBuilder  # noqa: E402
from core.character_ir import CharacterSpec  # noqa: E402
from core.dsl import Model  # noqa: E402
from core.ir import ModelSpec  # noqa: E402


class TestModularDSL(unittest.TestCase):
    def test_grounding_and_anchors(self):
        m = Model("AnchorTest")
        m.config("AnchorTest", ground=True, join_mesh=True, auto_uv=True)
        base = m.box("base", size=(1.0, 1.0, 0.2), at=(0.0, 0.0, 0.5))
        m.box("top", size=(0.5, 0.5, 0.4)).on_top_of(base, overlap=0.01)
        m.box("side_l", size=(0.2, 0.2, 0.2)).attach_side(base, side="L", overlap=0.01)
        m.box("front_box", size=(0.2, 0.2, 0.1)).in_front_of(base, overlap=0.0, align_z="bottom")
        m.box("back_box", size=(0.2, 0.2, 0.1)).behind(base, overlap=0.0, align_z="top")

        spec = m.resolve()
        self.assertIsInstance(spec, ModelSpec)
        self.assertTrue(spec.join_mesh)
        self.assertTrue(spec.auto_uv)
        self.assertAlmostEqual(spec.bounds_min[2], 0.0, places=4)
        # Base height 0.2 + top height 0.4 - overlap 0.01 = 0.59
        self.assertAlmostEqual(spec.bounds_max[2], 0.59, places=4)

    def test_tube_non_centered_bounds_and_anchor(self):
        m = Model("TubeTest")
        m.config("TubeTest", ground=False)
        pts = [(0.3, 0.0, 1.0), (0.5, 0.0, 1.0), (0.5, 0.0, 1.4)]
        t = m.tube("pipe", points=pts, radius=0.05)
        m.box("cap", size=(0.1, 0.1, 0.1)).on_top_of(t, overlap=0.0)
        spec = m.resolve()

        # Pipe spans X:[0.25, 0.55], Z:[0.95, 1.45] -> center X=0.40, Z=1.20
        self.assertAlmostEqual(spec.bounds_min[0], 0.25, places=3)
        self.assertAlmostEqual(spec.bounds_max[0], 0.55, places=3)
        self.assertAlmostEqual(spec.bounds_min[2], 0.95, places=3)
        # Cap sits on top of pipe (1.45 + 0.05 center -> top 1.55)
        self.assertAlmostEqual(spec.bounds_max[2], 1.55, places=3)
        cap_spec = [p for p in spec.parts if p.name == "cap"][0]
        self.assertAlmostEqual(cap_spec.loc[0], 0.40, places=3)

    def test_mirror_bounds_symmetry(self):
        m = Model("MirrorTest")
        m.box("arm", size=(0.2, 0.2, 0.2), at=(0.4, 0.0, 0.1)).mirror_x()
        spec = m.resolve()
        self.assertEqual(spec.part_count(), 2)
        self.assertAlmostEqual(spec.bounds_min[0], -0.5, places=4)
        self.assertAlmostEqual(spec.bounds_max[0], 0.5, places=4)

    def test_error_on_duplicate_or_missing_anchor(self):
        m = Model("ErrTest")
        m.box("a")
        with self.assertRaises(ValueError):
            m.box("a")

        m2 = Model("ErrAnchor")
        m2.box("b").on_top_of("nonexistent")
        with self.assertRaises(ValueError):
            m2.resolve()


class TestCharacterDSL(unittest.TestCase):
    def test_all_archetypes(self):
        for arch in ("child", "teen_female", "teen_male", "adult_female", "adult_male"):
            c = CharacterBuilder(f"Test_{arch}")
            c.config(name=f"Test_{arch}", auto_uv=True)
            c.humanoid(archetype=arch)
            c.sculpt(subdiv_levels=2, anatomy=True, gender="female" if "female" in arch else "male", fingers=True)
            spec = c.resolve()

            self.assertIsInstance(spec, CharacterSpec)
            self.assertTrue(spec.auto_uv)
            self.assertGreaterEqual(len(spec.torso_slices), 12)
            # Torso slice Z must strictly increase from pelvis to crown
            zs = [sl.z for sl in spec.torso_slices]
            self.assertEqual(zs, sorted(zs))
            # All 12 core Rigify landmarks must be present
            for key in (
                "pelvis", "spine_mid", "chest", "neck", "head", "head_top",
                "shoulder.L", "elbow.L", "wrist.L", "hip.L", "knee.L", "ankle.L",
            ):
                self.assertIn(key, spec.joints, f"Missing joint '{key}' in archetype '{arch}'")

    def test_invalid_archetype_raises(self):
        c = CharacterBuilder("Bad")
        with self.assertRaises(ValueError):
            c.humanoid(archetype="giant_mech")


class TestWorkspaceBlueprintsPurePython(unittest.TestCase):
    def test_all_workspace_models_resolve_without_bpy(self):
        scripts = sorted(p for p in MODELS_DIR.glob("*.py") if not p.name.startswith("_"))
        self.assertGreater(len(scripts), 0, "Expected example models in workspace/models/")

        for script in scripts:
            with self.subTest(model=script.name):
                spec_loader = importlib.util.spec_from_file_location(f"mf_test_{script.stem}", str(script))
                mod = importlib.util.module_from_spec(spec_loader)
                spec_loader.loader.exec_module(mod)

                if hasattr(mod, "build_character"):
                    c = CharacterBuilder(script.stem)
                    mod.build_character(c)
                    res = c.resolve()
                    self.assertIsInstance(res, CharacterSpec)
                elif hasattr(mod, "build_model"):
                    m = Model(script.stem)
                    mod.build_model(m)
                    res = m.resolve()
                    self.assertIsInstance(res, ModelSpec)
                    self.assertGreater(len(res.parts), 0)
                else:
                    self.fail(f"{script.name} defines neither build_model nor build_character")


if __name__ == "__main__":
    unittest.main()
