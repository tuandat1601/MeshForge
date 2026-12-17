"""MeshForge — Continuous Low-Poly Quad Anime Female Base Mesh.

Calibrated to the 3-view Turnaround Sheet (Front / Side / Back in A-pose):
  - Single continuous, watertight, 100%-manifold quad body (zero detached boxes)
  - 3 edge loops at knees and elbows for clean Rigify deformation
  - Automatic Vertex Groups (Head, Neck, Chest, Waist, Pelvis, Thigh/Shin/Foot, UpperArm/Forearm/Hand)
  - Neutral clay shading (no texture/clothes/hair — pure base anatomy)
"""

from pathlib import Path

REF_DIR = Path(__file__).resolve().parent.parent / "references"


def build_character(c):
    c.config(
        name="Anime_Girl_Base",
        height=1.60,
        shade_smooth=False,
        clay_color=(0.82, 0.78, 0.75),
    )
    c.references(
        front=str(REF_DIR / "ref_front.png"),
        side=str(REF_DIR / "ref_side.png"),
        back=str(REF_DIR / "ref_back.png"),
    )
    c.anime_female(
        height=1.60,
        head_scale=1.18,
        shoulder_width=0.290,
        waist_width=0.188,
        hip_width=0.272,
        bust_depth=0.022,
        arm_angle_deg=47.0,
        leg_stance_x=0.088,
    )
