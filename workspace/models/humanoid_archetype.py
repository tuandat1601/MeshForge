"""MeshForge — Parametric Low-Poly Quad Humanoid Archetypes.

Change `ARCHETYPE` below to switch instantly between:
  - "child"        (Trẻ em, ~1.12m, tỷ lệ 4.5 đầu)
  - "teen_female"  (Thiếu nữ, ~1.60m, tỷ lệ 6.0 đầu)
  - "teen_male"    (Thiếu nam, ~1.68m, tỷ lệ 6.5 đầu)
  - "adult_female" (Nữ trưởng thành, ~1.70m, tỷ lệ 7.2 đầu)
  - "adult_male"   (Nam trưởng thành, ~1.82m, tỷ lệ 7.6 đầu)
"""

ARCHETYPE = "adult_male"


def build_character(c):
    c.config(
        name=f"Base_{ARCHETYPE}",
        shade_smooth=False,
        clay_color=(0.82, 0.78, 0.75),
    )
    c.humanoid(archetype=ARCHETYPE)
