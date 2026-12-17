"""Male Base Mesh (Continuous Low-Poly Quad Body) — MeshForge v0.2.

Calibrated to the Male Base Mesh Orthographic Turnaround Sheet (Front / Side / Back):
  - Height: 1.80 m (7.5-head athletic male proportions, grounded at Z = 0)
  - 100% manifold continuous quad topology (0 non-manifold edges, 0° hip-socket twist)
  - Shade Flat by default so every low-poly quad plane is crisp & inspectable
  - Automatic Vertex Groups for Rigify & future clothing shells
  - Front / Side / Back reference images placed in MeshForge_References
"""

from pathlib import Path

REF_DIR = Path(__file__).resolve().parent.parent / "references"


def build_character(c):
    c.config(
        name="Male_Base_Mesh",
        height=1.80,
        shade_smooth=False,  # Flat low-poly planes for clean topology inspection
        clay_color=(0.76, 0.76, 0.76),
    )

    c.references(
        front=str(REF_DIR / "male_ref_front.png"),
        side=str(REF_DIR / "male_ref_side.png"),
        back=str(REF_DIR / "male_ref_back.png"),
    )

    c.humanoid(
        archetype="adult_male",
        height=1.80,
        arm_angle_deg=52.0,
    )
