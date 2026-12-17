"""MeshForge v0.1.5 — Stylized Low-Poly Steampunk Money Cannon.

Demonstrates v0.1.5 primitives: lathe (hollow flared brass funnel),
tube (bent brass side pipes + translucent rear glass tube), text (3D '$' emblem),
and procedural brick/rivet loops.
Coordinate convention: Front = -Y, Back = +Y, Up = +Z, Left = +X, Right = -X.
"""


def build_model(m):
    m.config("Money_Cannon", ground=True, weighted_normals=True)

    # Stylized PBR material palette matching concept art
    m.material("steel_green", (0.24, 0.42, 0.28), roughness=0.68, metallic=0.18)
    m.material("steel_dark", (0.15, 0.28, 0.19), roughness=0.72, metallic=0.22)
    m.material("brick_red", (0.64, 0.22, 0.16), roughness=0.88, metallic=0.0)
    m.material("brick_alt", (0.56, 0.18, 0.13), roughness=0.90, metallic=0.0)
    m.material("mortar", (0.22, 0.12, 0.10), roughness=0.95, metallic=0.0)
    m.material("brass", (0.76, 0.57, 0.24), roughness=0.34, metallic=0.82)
    m.material("brass_dark", (0.52, 0.38, 0.16), roughness=0.44, metallic=0.78)
    m.material("snow", (0.88, 0.92, 0.96), roughness=0.72, metallic=0.0)
    m.material("crystal_glow", (0.28, 0.96, 0.48), roughness=0.14, metallic=0.0, emission=3.2)
    m.material("glass_tube", (0.84, 0.90, 0.92), roughness=0.10, metallic=0.0, transmission=0.86, alpha=0.38)

    # =========================================================================
    # 1. GREEN STEEL BASE PLINTH + CORNER BOLTS
    # =========================================================================
    base = m.box("base_plinth", size=(0.94, 0.94, 0.10), at=(0.0, 0.0, 0.05), mat="steel_green").bevel(0.012)

    # Corner bolts on base top
    for i, (bx, by) in enumerate([(0.41, -0.41), (0.41, 0.41)]):
        m.cylinder(f"base_bolt_top_{i}", radius=0.022, height=0.018, segments=6, mat="steel_dark").at(
            bx, by, 0.106
        ).mirror_x()
    # Side rivets on base skirt
    for i, by in enumerate([-0.34, 0.34]):
        m.cylinder(f"base_bolt_side_{i}", radius=0.018, height=0.020, segments=6, mat="steel_dark").rot(
            ry=90.0
        ).at(0.472, by, 0.05).mirror_x()
        m.cylinder(f"base_bolt_fb_{i}", radius=0.018, height=0.020, segments=6, mat="steel_dark").rot(
            rx=90.0
        ).at(by, -0.472, 0.05)
        m.cylinder(f"base_bolt_bk_{i}", radius=0.018, height=0.020, segments=6, mat="steel_dark").rot(
            rx=90.0
        ).at(by, 0.472, 0.05)

    # =========================================================================
    # 2. RED BRICK CHIMNEY BASE (3 staggered rows around mortar core + snow)
    # =========================================================================
    brick_z0 = 0.10
    row_h = 0.125
    brick_rows = 3
    brick_total_h = row_h * brick_rows

    m.box("mortar_core", size=(0.74, 0.74, brick_total_h), at=(0.0, 0.0, brick_z0 + brick_total_h * 0.5), mat="mortar")

    # Generate staggered low-poly beveled bricks around all 4 sides
    brick_idx = 0
    for r in range(brick_rows):
        cz = brick_z0 + (r + 0.5) * row_h
        stagger = (r % 2) == 1
        # Front (-Y) and Back (+Y) walls
        cols_fb = [-0.28, 0.0, 0.28] if not stagger else [-0.34, -0.11, 0.12, 0.34]
        w_fb = 0.265 if not stagger else 0.205
        for side_sign, tag in [(-1.0, "f"), (1.0, "b")]:
            for c_i, cx in enumerate(cols_fb):
                bw = w_fb if (not stagger or c_i in (1, 2)) else 0.17
                mat_b = "brick_red" if (brick_idx % 3 != 0) else "brick_alt"
                jitter_y = 0.006 if (brick_idx % 2 == 0) else -0.004
                m.box(
                    f"brick_{tag}_{r}_{c_i}",
                    size=(bw, 0.105, row_h - 0.008),
                    at=(cx, side_sign * (0.375 + jitter_y), cz),
                    mat=mat_b,
                ).bevel(0.012)
                brick_idx += 1

        # Left (+X) and Right (-X) walls
        cols_lr = [-0.25, 0.0, 0.25] if stagger else [-0.19, 0.19]
        d_lr = 0.245 if stagger else 0.365
        for side_sign, tag in [(1.0, "l"), (-1.0, "r")]:
            for c_i, cy in enumerate(cols_lr):
                mat_b = "brick_red" if (brick_idx % 3 != 0) else "brick_alt"
                jitter_x = 0.005 if (brick_idx % 2 == 0) else -0.005
                m.box(
                    f"brick_{tag}_{r}_{c_i}",
                    size=(0.105, d_lr, row_h - 0.008),
                    at=(side_sign * (0.375 + jitter_x), cy, cz),
                    mat=mat_b,
                ).bevel(0.012)
                brick_idx += 1

    # Snow patches on brick top corners
    brick_top_z = brick_z0 + brick_total_h
    m.box("snow_front", size=(0.18, 0.12, 0.032), at=(0.24, -0.35, brick_top_z + 0.012), mat="snow").taper(
        top=0.72
    ).bevel(0.008).mirror_x()
    m.box("snow_side", size=(0.12, 0.16, 0.030), at=(0.35, 0.26, brick_top_z + 0.012), mat="snow").taper(
        top=0.70
    ).bevel(0.008).mirror_x()

    # =========================================================================
    # 3. GREEN STEEL MACHINE HOUSING + SLOPED SHOULDER + RIVETS
    # =========================================================================
    body_h = 0.50
    body_cz = brick_top_z + body_h * 0.5
    body = m.box("machine_body", size=(0.66, 0.66, body_h), at=(0.0, 0.0, body_cz), mat="steel_green").bevel(0.022)

    # Sloped chamfered upper shoulder cap
    cap_h = 0.22
    cap_cz = brick_top_z + body_h + cap_h * 0.5 - 0.015
    cap = (
        m.box("machine_cap", size=(0.65, 0.65, cap_h), at=(0.0, 0.0, cap_cz), mat="steel_green")
        .taper(top=(0.62, 0.62))
        .bevel(0.018)
    )

    # Vertical front-edge brass rivets (mirrored L/R)
    for i in range(4):
        rz = brick_top_z + 0.065 + i * 0.125
        m.cylinder(f"rivet_front_{i}", radius=0.014, height=0.016, segments=6, mat="brass").rot(rx=90.0).at(
            0.275, -0.332, rz
        ).mirror_x()
        m.cylinder(f"rivet_side_{i}", radius=0.014, height=0.016, segments=6, mat="brass").rot(ry=90.0).at(
            0.332, -0.24 + i * 0.16, brick_top_z + 0.055
        ).mirror_x()

    # Sloped shoulder rivets (mirrored L/R)
    for i, t in enumerate([0.25, 0.60, 0.90]):
        rx_pos = 0.27 - t * 0.085
        ry_pos = -0.305 + t * 0.095
        rz_pos = brick_top_z + body_h + t * 0.175
        m.cylinder(f"rivet_slope_{i}", radius=0.013, height=0.015, segments=6, mat="brass").rot(rx=52.0).at(
            rx_pos, ry_pos, rz_pos
        ).mirror_x()

    # =========================================================================
    # 4. BRASS '$' EMBLEM ON FRONT FACE (-Y)
    # =========================================================================
    m.text(
        "dollar_sign",
        body="$",
        size=0.36,
        depth=0.048,
        bevel=0.008,
        at=(0.0, -0.345, body_cz + 0.01),
        mat="brass",
    )

    # =========================================================================
    # 5. GLOWING GREEN CRYSTAL + BRASS HEX SOCKET ON UPPER FRONT SLOPE
    # =========================================================================
    crystal_base_y = -0.245
    crystal_base_z = brick_top_z + body_h + 0.082
    m.cylinder("crystal_socket", radius=0.078, height=0.045, segments=6, mat="brass").bevel(0.006).rot(
        rx=42.0
    ).at(0.0, crystal_base_y, crystal_base_z)
    m.cylinder("crystal_rim", radius=0.056, height=0.032, segments=6, mat="brass_dark").rot(rx=42.0).at(
        0.0, crystal_base_y - 0.015, crystal_base_z + 0.015
    )
    m.cone("crystal_gem", radius_bottom=0.048, radius_top=0.022, height=0.115, segments=6, mat="crystal_glow").bevel(
        0.008
    ).rot(rx=42.0).at(0.0, crystal_base_y - 0.048, crystal_base_z + 0.050)

    # =========================================================================
    # 6. BENT BRASS SIDE PIPES (MIRRORED L/R) + FLANGE COLLARS
    # =========================================================================
    pipe_pts = [
        (0.30, 0.08, brick_top_z + 0.45),
        (0.41, 0.08, brick_top_z + 0.45),
        (0.41, -0.12, brick_top_z + 0.26),
        (0.41, -0.12, brick_top_z + 0.10),
        (0.30, -0.12, brick_top_z + 0.10),
    ]
    m.tube("side_pipe", points=pipe_pts, radius=0.026, segments=8, mat="brass").mirror_x()

    # Brass flange rings along the side pipe
    m.cylinder("pipe_flange_top", radius=0.042, height=0.028, segments=8, mat="brass_dark").rot(ry=90.0).at(
        0.34, 0.08, brick_top_z + 0.45
    ).mirror_x()
    m.cylinder("pipe_flange_mid", radius=0.038, height=0.026, segments=8, mat="brass_dark").at(
        0.41, -0.12, brick_top_z + 0.19
    ).mirror_x()
    m.cylinder("pipe_flange_bot", radius=0.042, height=0.028, segments=8, mat="brass_dark").rot(ry=90.0).at(
        0.34, -0.12, brick_top_z + 0.10
    ).mirror_x()

    # =========================================================================
    # 7. TRANSLUCENT REAR GLASS TUBE + BRASS COUPLINGS
    # =========================================================================
    glass_pts = [
        (0.0, 0.29, brick_top_z + 0.34),
        (0.0, 0.45, brick_top_z + 0.43),
        (0.0, 0.47, brick_top_z + 0.71),
        (0.0, 0.38, brick_top_z + 0.90),
        (0.0, 0.16, brick_top_z + 0.93),
    ]
    m.tube("rear_glass_tube", points=glass_pts, radius=0.072, segments=10, mat="glass_tube").shade("smooth")

    # Brass couplings on rear glass tube
    m.cylinder("rear_collar_low", radius=0.092, height=0.045, segments=10, mat="brass").bevel(0.006).at(
        0.0, 0.46, brick_top_z + 0.56
    )
    m.cylinder("rear_collar_high", radius=0.092, height=0.045, segments=10, mat="brass").bevel(0.006).rot(
        rx=82.0
    ).at(0.0, 0.24, brick_top_z + 0.92)

    # =========================================================================
    # 8. FLARED HOLLOW MULTI-STEP BRASS FUNNEL / CANNON MOUTH ON TOP
    # =========================================================================
    # Closed 2D (radius, z) profile revolved around Z -> 100% watertight hollow funnel!
    funnel_profile = [
        (0.20, 0.00),   # bottom base outer
        (0.22, 0.05),   # lower collar step
        (0.18, 0.08),   # neck groove
        (0.17, 0.19),   # neck waist
        (0.21, 0.24),   # upper neck step
        (0.32, 0.41),   # wide flared bell outer
        (0.31, 0.46),   # outer rim bevel
        (0.25, 0.46),   # inner rim lip
        (0.14, 0.23),   # deep hollow inner throat
        (0.10, 0.05),   # inner bottom bore
        (0.00, 0.03),   # sealed inner center floor
        (0.00, 0.00),   # sealed outer center base
    ]
    m.lathe("brass_funnel", profile=funnel_profile, segments=10, closed=True, mat="brass").rot(
        rx=19.0
    ).at(0.0, -0.02, brick_top_z + body_h + 0.31)
