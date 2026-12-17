"""MeshForge v0.1 — Stylized Low-Poly Guard Dog (Diorama Reference).

Coordinate convention: Front = -Y, Back = +Y, Up = +Z, Left = +X, Right = -X.
"""


def build_model(m):
    m.config("Guard_Dog", ground=True, weighted_normals=True)

    # Stylized low-poly palette matching the Guard Dog diorama reference
    m.material("fur_main", (0.52, 0.30, 0.16), roughness=0.84, metallic=0.0)
    m.material("fur_light", (0.69, 0.50, 0.32), roughness=0.86, metallic=0.0)
    m.material("fur_dark", (0.31, 0.17, 0.09), roughness=0.84, metallic=0.0)
    m.material("collar", (0.50, 0.07, 0.06), roughness=0.52, metallic=0.05)
    m.material("collar_tag", (0.88, 0.68, 0.22), roughness=0.28, metallic=0.88)
    m.material("nose", (0.05, 0.04, 0.04), roughness=0.18, metallic=0.0)
    m.material("eye", (0.03, 0.03, 0.04), roughness=0.10, metallic=0.0)

    # --- Torso (unified sleek low-poly body + chest volume) ---
    torso = (
        m.box("torso", size=(0.22, 0.42, 0.21), at=(0.0, 0.0, 0.34), mat="fur_main")
        .taper(top=(0.90, 0.96), bottom=(0.82, 0.94))
        .bevel(0.028)
    )
    chest_front = (
        m.box("chest_front", size=(0.23, 0.16, 0.20), mat="fur_main")
        .taper(top=0.88, bottom=0.82)
        .bevel(0.026)
        .in_front_of(torso, overlap=0.12, offset=(0.0, 0.0, 0.005))
    )
    m.box("belly", size=(0.15, 0.32, 0.05), mat="fur_light").bevel(0.014).below(
        torso, overlap=0.032, offset=(0.0, -0.01, 0.0)
    )

    # --- Neck & Collar ---
    neck = (
        m.box("neck", size=(0.15, 0.145, 0.14), mat="fur_main")
        .taper(top=0.88)
        .bevel(0.022)
        .on_top_of(chest_front, overlap=0.06, offset=(0.0, -0.015, 0.0))
        .rot(rx=18.0)
    )
    collar = (
        m.cylinder("collar", radius=0.095, height=0.042, segments=10, mat="collar")
        .bevel(0.006)
        .on_top_of(chest_front, overlap=0.04, offset=(0.0, -0.018, 0.012))
        .rot(rx=20.0)
    )
    m.cylinder("collar_tag", radius=0.018, height=0.008, segments=8, mat="collar_tag").rot(
        rx=90.0
    ).in_front_of(collar, overlap=0.005, offset=(0.0, 0.0, -0.018))

    # --- Head, Snout, Face & Pointed Ears ---
    head = (
        m.box("head", size=(0.21, 0.21, 0.19), mat="fur_main")
        .taper(top=0.88, bottom=0.94)
        .bevel(0.028)
        .on_top_of(neck, overlap=0.052, offset=(0.0, -0.028, 0.0))
    )
    snout = (
        m.box("snout", size=(0.11, 0.115, 0.080), mat="fur_light")
        .taper(top=0.82, bottom=0.88)
        .bevel(0.016)
        .in_front_of(head, overlap=0.035, offset=(0.0, 0.0, -0.024))
    )
    m.box("jaw", size=(0.080, 0.085, 0.030), mat="fur_light").bevel(0.008).below(
        snout, overlap=0.014, offset=(0.0, 0.012, 0.0)
    )
    m.box("nose", size=(0.048, 0.034, 0.034), mat="nose").bevel(0.010).in_front_of(
        snout, overlap=0.014, offset=(0.0, 0.0, 0.018)
    )
    m.sphere("eye", radius=0.018, segments=8, rings=6, mat="eye").in_front_of(
        head, overlap=0.012, offset=(0.052, 0.0, 0.026)
    ).mirror_x()
    m.box("brow", size=(0.044, 0.022, 0.016), mat="fur_dark").bevel(0.004).rot(ry=-14.0).in_front_of(
        head, overlap=0.008, offset=(0.052, 0.0, 0.050)
    ).mirror_x()
    m.cone("ear", radius_bottom=0.046, radius_top=0.008, height=0.125, segments=4, mat="fur_dark").bevel(
        0.006
    ).rot(rx=-8.0, ry=18.0, rz=12.0).on_top_of(
        head, overlap=0.030, offset=(0.068, 0.02, 0.0)
    ).mirror_x()

    # --- Front Legs & Paws (matched height so all 4 paws touch Z = 0) ---
    front_leg = (
        m.box("front_leg", size=(0.066, 0.070, 0.255), mat="fur_main")
        .taper(top=1.12, bottom=0.80)
        .bevel(0.012)
        .below(torso, overlap=0.050, offset=(0.074, -0.145, 0.0))
        .mirror_x()
    )
    m.box("front_paw", size=(0.064, 0.088, 0.044), mat="fur_light").taper(top=0.84).bevel(0.010).below(
        front_leg, overlap=0.012, offset=(0.0, -0.014, 0.0)
    ).mirror_x()

    # --- Back Legs & Paws ---
    back_thigh = (
        m.box("back_thigh", size=(0.074, 0.098, 0.145), mat="fur_main")
        .taper(top=1.10, bottom=0.82)
        .bevel(0.015)
        .rot(rx=-10.0)
        .below(torso, overlap=0.065, offset=(0.074, 0.135, 0.0))
        .mirror_x()
    )
    back_shin = (
        m.box("back_shin", size=(0.056, 0.062, 0.138), mat="fur_main")
        .taper(top=1.08, bottom=0.82)
        .bevel(0.010)
        .rot(rx=7.0)
        .below(back_thigh, overlap=0.032, offset=(0.0, 0.012, 0.0))
        .mirror_x()
    )
    m.box("back_paw", size=(0.064, 0.088, 0.044), mat="fur_light").taper(top=0.84).bevel(0.010).below(
        back_shin, overlap=0.012, offset=(0.0, -0.014, 0.0)
    ).mirror_x()

    # --- Perked-Up Tail (embedded cleanly into rear torso) ---
    m.cone("tail", radius_bottom=0.038, radius_top=0.011, height=0.19, segments=6, mat="fur_dark").bevel(
        0.005
    ).rot(rx=-40.0).behind(torso, overlap=0.065, align_z="top", offset=(0.0, 0.0, 0.025))
