"""Male Sculpted Base Mesh (Stage 2 High-Res Anatomical Sculpt on MeshForge Base).

Built 100% directly on top of our own clean quad Male Base Mesh:
  - 5-finger articulated hands (thumb + index, middle, ring, pinky)
  - Catmull-Clark Subdivision Level 2 (~11,000+ clean quads, 0 non-manifold)
  - Procedural Anatomical Sculpting Pass:
      * Front: clavicles, pectorals, 6-pack abs, navel, obliques, V-line
      * Back: spine furrow, trapezius, scapulae, lats, sculpted rounded glutes
      * Limbs: deltoids, biceps, triceps, forearms, quads, patella, calves, Achilles
      * Head: brow ridge, eye sockets, nose bridge/tip, cheekbones, lips, jaw, ears
  - Ready for further manual Sculpt Mode polishing or Normal Map baking to low-poly!
"""

from pathlib import Path

REF_DIR = Path(__file__).resolve().parent.parent / "references"


def build_character(c):
    c.config(
        name="Male_Sculpt_Mesh",
        height=1.80,
        shade_smooth=True,
        clay_color=(0.74, 0.74, 0.75),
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

    # Stage 2: High-Res SubD + Procedural Anatomical Sculpting + 5-Finger Hands
    c.sculpt(
        subdiv_levels=2,
        anatomy=True,
        strength=1.22,
        gender="male",
        fingers=True,
    )
