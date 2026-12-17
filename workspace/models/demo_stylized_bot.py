"""MeshForge v0.1 Demo — Stylized Low-Poly Mini Bot.

Demonstrates relative anchors (on_top_of, attach_side, in_front_of, behind),
taper, bevel, mirror_x, and stylized PBR material palette.
"""


def build_model(m):
    m.config("Stylized_MiniBot", ground=True, weighted_normals=True)

    # Custom stylized palette
    m.material("armor", (0.22, 0.52, 0.78), roughness=0.45, metallic=0.15)
    m.material("accent", (0.94, 0.62, 0.16), roughness=0.38, metallic=0.20)
    m.material("visor", (0.06, 0.08, 0.12), roughness=0.12, metallic=0.30)

    # --- Lower body ---
    pelvis = m.box("pelvis", size=(0.30, 0.22, 0.14), at=(0.0, 0.0, 0.56), mat="dark_metal").bevel(0.012)

    # Mirrored legs & boots
    leg = (
        m.box("leg", size=(0.11, 0.12, 0.36), mat="dark_metal")
        .taper(top=1.08, bottom=0.85)
        .bevel(0.010)
        .below(pelvis, overlap=0.02, offset=(0.09, 0.0, 0.0))
        .mirror_x()
    )
    m.box("boot", size=(0.13, 0.20, 0.12), mat="armor").taper(top=0.82).bevel(0.012).below(
        leg, overlap=0.02, offset=(0.0, -0.03, 0.0)
    ).mirror_x()

    # --- Torso & Backpack ---
    chest = (
        m.box("chest", size=(0.40, 0.26, 0.34), mat="armor")
        .taper(top=1.10, bottom=0.82)
        .bevel(0.018)
        .on_top_of(pelvis, overlap=0.02)
    )
    m.box("chest_core", size=(0.12, 0.04, 0.10), mat="glow").bevel(0.006).in_front_of(
        chest, overlap=0.01, offset=(0.0, 0.0, 0.02)
    )
    m.box("backpack", size=(0.28, 0.14, 0.26), mat="accent").taper(top=0.88).bevel(0.014).behind(
        chest, overlap=0.02, offset=(0.0, 0.0, 0.02)
    )

    # --- Shoulders & Arms (mirrored) ---
    shoulder = (
        m.sphere("shoulder", radius=0.085, segments=10, rings=6, mat="accent")
        .attach_side(chest, side="L", overlap=0.02, align_z="top", offset=(0.0, 0.0, -0.02))
        .mirror_x()
    )
    arm = (
        m.box("arm", size=(0.10, 0.10, 0.30), mat="dark_metal")
        .taper(top=1.05, bottom=0.85)
        .bevel(0.010)
        .below(shoulder, overlap=0.03)
        .rot(ry=-6.0)
        .mirror_x()
    )
    m.box("hand", size=(0.11, 0.11, 0.10), mat="armor").bevel(0.012).below(arm, overlap=0.015).mirror_x()

    # --- Neck, Head, Visor, Antenna ---
    neck = m.cylinder("neck", radius=0.065, height=0.07, segments=8, mat="dark_metal").on_top_of(
        chest, overlap=0.015
    )
    head = (
        m.box("head", size=(0.30, 0.28, 0.24), mat="armor")
        .taper(top=0.92, bottom=0.95)
        .bevel(0.022)
        .on_top_of(neck, overlap=0.015)
    )
    visor = m.box("visor", size=(0.24, 0.04, 0.11), mat="visor").bevel(0.008).in_front_of(
        head, overlap=0.018, offset=(0.0, 0.0, 0.01)
    )
    # Glowing eyes inside visor
    m.box("eye", size=(0.045, 0.02, 0.035), mat="glow").in_front_of(
        visor, overlap=0.012, offset=(0.055, 0.0, 0.0)
    ).mirror_x()

    # Side ear-pods + top antenna
    m.cylinder("ear_pod", radius=0.055, height=0.04, segments=8, mat="accent").rot(ry=90.0).attach_side(
        head, side="L", overlap=0.012
    ).mirror_x()
    antenna = m.cone("antenna", radius_bottom=0.022, radius_top=0.008, height=0.14, segments=6, mat="dark_metal").on_top_of(
        head, overlap=0.01
    )
    m.sphere("antenna_tip", radius=0.024, segments=8, rings=5, mat="glow").on_top_of(antenna, overlap=0.005)
