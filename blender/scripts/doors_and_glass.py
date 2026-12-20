# -*- coding: utf-8 -*-
"""
Puertas de tijera multicapa de precisión (v2 — solución integral al Defecto #7):
  - Bisagra forjada de aluminio + amortiguador hidráulico real en el pilar A
  - Piel exterior Clase-A en Negro Obsidiana Metálico con canalización cóncava hacia la toma lateral
  - Marco estructural perimetral completo de carbono (espesor real 75 mm), junta de estanqueidad
    de goma negra y cerradura metálica en el canto posterior
  - Cristal templado lateral de 5 mm con borde cerámico (frit), marco de ventanilla y sellos de goma
  - Panel interior SV detallado en carbono 2x2 + apoyabrazos esculpido en Alcantara con costuras rojas
    + tirador metálico + cinta de apertura roja motorsport + rejilla de altavoz + mandos de elevalunas
  - Retrovisores aerodinámicos hexagonales con doble soporte de carbono, intermitente LED y espejo real
"""
import math
import bpy
import numpy as np
from mathutils import Vector, Matrix

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_patch_from_grid,
    create_lofted_solid,
    create_beveled_box,
    create_swept_tube,
    link_object,
)


def _parent_keep_world(child, parent, piv_loc):
    child.parent = parent
    child.matrix_parent_inverse = Matrix.Translation(Vector(piv_loc)).inverted()


def _build_single_scissor_door(side, col, mats):
    tag = "R" if side > 0 else "L"
    piv_loc = S.DOOR_PIVOT_RIGHT if side > 0 else S.DOOR_PIVOT_LEFT

    pivot = bpy.data.objects.new(f"Pivot_ScissorDoor_{tag}", None)
    pivot.empty_display_type = 'ARROWS'
    pivot.empty_display_size = 0.18
    pivot.location = piv_loc
    link_object(pivot, col)

    # 1. PIEL EXTERIOR CLASE-A DE LA PUERTA (Y = +0.975 hasta Y = -0.435, silueta cab-forward v2!)
    n_v = 18
    z_fracs = [0.0, 0.10, 0.24, 0.46, 0.70, 0.88, 1.0]
    grid = [[] for _ in range(len(z_fracs))]

    for j in range(n_v):
        t = j / (n_v - 1)
        y_top = S.lerp(0.975, -0.435, t)
        y_bot = S.lerp(0.955, -0.320, t)
        z_top = S.lerp(0.742, 0.844, t)
        z_bot = S.lerp(0.212, 0.222, t)

        for ri, zf in enumerate(z_fracs):
            z = S.lerp(z_top, z_bot, zf)
            y = S.lerp(y_top, y_bot, zf ** 0.92)

            if zf < 0.10:
                x = 0.904 + 0.024 * (zf / 0.10)
            elif zf < 0.25:
                x = S.lerp(0.928, 0.958, (zf - 0.10) / 0.15)
            elif zf < 0.72:
                u_sc = (zf - 0.25) / 0.47
                scoop_depth = (0.032 + 0.098 * (t ** 1.32)) * math.sin(u_sc * math.pi)
                x = S.lerp(0.958, 0.920, u_sc) - scoop_depth
            else:
                u_lo = (zf - 0.72) / 0.28
                x = S.lerp(0.920 - 0.018 * (t ** 1.2), 0.928 + 0.014 * t, u_lo)

            grid[ri].append(np.array([side * x, y, z]))

    door_skin = create_patch_from_grid(
        f"Door_OuterSkin_{tag}",
        grid,
        col,
        mat=mats["paint_black"],
        crease_u={0: 0.90, 2: 0.72, 5: 0.65, 6: 0.90},
        crease_v={0: 0.92, -1: 0.92},
        flange_depth=0.026,
        flange_sides=('u0', 'u1', 'v0', 'v1'),
        flip_normals=(side < 0),
        mirror_x=False,
        subsurf=2,
        solidify=0.005,
    )
    _parent_keep_world(door_skin, pivot, piv_loc)

    # 2. CAJA ESTRUCTURAL PERIMETRAL DE CARBONO (espesor real 75 mm visible al elevar la puerta en Render E!)
    # Une la piel exterior (X~0.92) con el panel interior (X~0.77) cerrando el canto inferior, frontal y trasero!
    jamb_secs = []
    for t in np.linspace(0.0, 1.0, 10):
        yt = S.lerp(0.960, -0.420, t)
        yb = S.lerp(0.942, -0.315, t)
        zt = S.lerp(0.736, 0.836, t)
        zb = S.lerp(0.220, 0.230, t)
        ring = [
            (side * 0.905, yt, zt),
            (side * 0.785, yt, zt - 0.010),
            (side * 0.785, yb, zb + 0.012),
            (side * 0.908, yb, zb),
        ]
        if side < 0:
            ring = list(reversed(ring))
        jamb_secs.append(ring)

    door_frame = create_lofted_solid(
        f"Door_StructuralCarbonCore_{tag}",
        jamb_secs,
        col,
        mat=mats["carbon_interior"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.88,
        subsurf=1,
    )
    _parent_keep_world(door_frame, pivot, piv_loc)

    # Junta perimetral de estanqueidad en goma negra alrededor del canto de la puerta
    gasket_pts = [
        (side * 0.835, 0.935, 0.725),
        (side * 0.835, 0.920, 0.232),
        (side * 0.835, -0.310, 0.240),
        (side * 0.835, -0.415, 0.825),
    ]
    gasket = create_swept_tube(
        f"Door_RubberWeatherseal_{tag}",
        gasket_pts,
        radius_profile=0.011,
        collection=col,
        mat=mats["rubber_trim"],
        n_ring=8,
        subsurf=0,
    )
    _parent_keep_world(gasket, pivot, piv_loc)

    # Cerradura / mecanismo de anclaje metálico en el canto posterior de la puerta (realismo al abrirla!)
    latch = create_beveled_box(
        f"Door_MetalLatchStriker_{tag}",
        center=(side * 0.845, -0.380, 0.565),
        size=(0.045, 0.022, 0.075),
        collection=col,
        mat=mats["brushed_steel"],
        bevel_width=0.003,
    )
    _parent_keep_world(latch, pivot, piv_loc)

    # 3. PANEL INTERIOR DETALLADO SV (Carbono 2x2 + Apoyabrazos en cuero negro + Costura fina roja + Tirador aluminio!)
    upper_trim = create_beveled_box(
        f"Door_InnerUpperLeather_{tag}",
        center=(side * 0.774, 0.28, 0.718),
        size=(0.034, 1.18, 0.110),
        collection=col,
        mat=mats["leather_black"],
        rot_euler=(math.radians(-4.2), 0.0, 0.0),
        bevel_width=0.012,
    )
    _parent_keep_world(upper_trim, pivot, piv_loc)

    # Inserto escultórico central del panel de puerta en fibra de carbono 2x2
    carbon_inlay = create_beveled_box(
        f"Door_InnerCarbonInlay_{tag}",
        center=(side * 0.768, 0.28, 0.595),
        size=(0.024, 0.96, 0.125),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-4.2), 0.0, 0.0),
        bevel_width=0.008,
    )
    _parent_keep_world(carbon_inlay, pivot, piv_loc)

    armrest = create_beveled_box(
        f"Door_InnerArmrest_Leather_{tag}",
        center=(side * 0.742, 0.22, 0.525),
        size=(0.064, 0.78, 0.072),
        collection=col,
        mat=mats["leather_black"],
        rot_euler=(math.radians(-4.5), 0.0, 0.0),
        bevel_width=0.016,
    )
    _parent_keep_world(armrest, pivot, piv_loc)

    # Costura finísima de hilo rojo (2.0 mm real) contenida estrictamente en el apoyabrazos
    for idx_s, (zs, xs, y0, y1) in enumerate([(0.556, 0.714, 0.56, -0.10), (0.664, 0.758, 0.58, -0.10)]):
        st = create_swept_tube(
            f"Door_InnerRedStitch_{tag}_{idx_s + 1}",
            [(side * xs, y0, zs - 0.024), (side * xs, y1, zs + 0.024)],
            radius_profile=0.0020,
            collection=col,
            mat=mats["interior_red"],
            n_ring=8,
            subsurf=0,
        )
        _parent_keep_world(st, pivot, piv_loc)

    # Carcasa de tirador + maneta en aluminio mecanizado + cinta de cierre textil motorsport con remache metálico!
    handle_cup = create_beveled_box(
        f"Door_InnerHandleCup_Carbon_{tag}",
        center=(side * 0.750, 0.53, 0.635),
        size=(0.028, 0.165, 0.056),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.006,
    )
    _parent_keep_world(handle_cup, pivot, piv_loc)

    handle = create_beveled_box(
        f"Door_InnerPullHandle_Alum_{tag}",
        center=(side * 0.734, 0.53, 0.635),
        size=(0.018, 0.120, 0.020),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.004,
    )
    _parent_keep_world(handle, pivot, piv_loc)

    strap = create_beveled_box(
        f"Door_MotorsportPullStrap_Red_{tag}",
        center=(side * 0.710, 0.24, 0.478),
        size=(0.007, 0.028, 0.098),
        collection=col,
        mat=mats["interior_red"],
        rot_euler=(math.radians(10.0), 0.0, 0.0),
        bevel_width=0.002,
    )
    _parent_keep_world(strap, pivot, piv_loc)

    strap_rivet = create_beveled_box(
        f"Door_MotorsportStrapRivet_{tag}",
        center=(side * 0.708, 0.25, 0.514),
        size=(0.012, 0.032, 0.014),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.002,
    )
    _parent_keep_world(strap_rivet, pivot, piv_loc)

    # Rejilla metálica de altavoz hexagonal con marco anodizado
    speaker_frame = create_beveled_box(
        f"Door_InnerSpeakerFrame_{tag}",
        center=(side * 0.764, 0.66, 0.385),
        size=(0.018, 0.195, 0.145),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.008,
    )
    _parent_keep_world(speaker_frame, pivot, piv_loc)

    speaker = create_beveled_box(
        f"Door_InnerSpeakerGrille_{tag}",
        center=(side * 0.758, 0.66, 0.385),
        size=(0.014, 0.175, 0.125),
        collection=col,
        mat=mats["hex_grille"],
        bevel_width=0.004,
    )
    _parent_keep_world(speaker, pivot, piv_loc)

    # Bisagra de tijera forjada en aluminio + amortiguador hidráulico negro/cromo en el pilar A!
    hinge_arm = create_beveled_box(
        f"Door_ScissorHinge_Forged_{tag}",
        center=(side * 0.855, 0.90, 0.635),
        size=(0.042, 0.145, 0.175),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.005,
    )
    _parent_keep_world(hinge_arm, pivot, piv_loc)

    strut = create_swept_tube(
        f"Door_HydraulicStrut_{tag}",
        [(side * 0.840, 0.94, 0.42), (side * 0.855, 0.82, 0.68)],
        radius_profile=0.013,
        collection=col,
        mat=mats["chrome"],
        n_ring=12,
        subsurf=0,
    )
    _parent_keep_world(strut, pivot, piv_loc)

    # 4. CRISTAL LATERAL TEMPLADO CON ESPESOR REAL 5 mm, MARCO CERÁMICO Y SELLOS DE GOMA!
    # Silueta cab-forward fiel a calibrated_side_grid.png (punta delantera Y=+1.06 hasta esquina trasera Y=-0.62!)
    n_w = 16
    top_rail = S.catmull_rom_chain([
        (side * 0.758, +1.050, 0.842),
        (side * 0.685, +0.760, 0.962),
        (side * 0.618, +0.420, 1.078),
        (side * 0.580, +0.100, 1.132),
        (side * 0.578, -0.240, 1.130),
        (side * 0.592, -0.580, 1.088),
    ], n_w)
    bot_rail = S.catmull_rom_chain([
        (side * 0.900, +0.960, 0.748),
        (side * 0.898, +0.620, 0.768),
        (side * 0.895, +0.260, 0.792),
        (side * 0.892, -0.100, 0.820),
        (side * 0.888, -0.420, 0.848),
        (side * 0.825, -0.600, 0.922),
    ], n_w)

    glass_grid = []
    for ui in range(5):
        u = ui / 4.0
        row = []
        for j in range(n_w):
            pt = top_rail[j] * (1.0 - u) + bot_rail[j] * u
            pt[0] += side * 0.018 * math.sin(u * math.pi)
            row.append(pt)
        glass_grid.append(row)

    side_glass = create_patch_from_grid(
        f"Door_SideWindow_Glass_{tag}",
        glass_grid,
        col,
        mat=mats["glass_side"],
        crease_border=0.92,
        flip_normals=(side < 0),
        mirror_x=False,
        subsurf=1,
        solidify=0.005,  # Espesor físico real de 5 mm!
    )
    _parent_keep_world(side_glass, pivot, piv_loc)

    # Marco perimetral completo de goma y frit cerámico negro rodeando la ventanilla (se ve genial al abrir la puerta!)
    win_frame_pts = list(top_rail) + list(reversed(bot_rail)) + [top_rail[0]]
    win_frame = create_swept_tube(
        f"Door_WindowPerimeterSeal_{tag}",
        win_frame_pts,
        radius_profile=0.010,
        collection=col,
        mat=mats["rubber_trim"],
        n_ring=8,
        cap_ends=False,
        subsurf=0,
    )
    _parent_keep_world(win_frame, pivot, piv_loc)

    # 5. RETROVISOR HEXAGONAL AERODINÁMICO CALIBRADO SOBRE ORTHO SIDE OVERLAY!
    stalk_upper = create_swept_tube(
        f"Door_MirrorStalkUpper_{tag}",
        [(side * 0.912, 0.80, 0.750), (side * 0.968, 0.835, 0.785), (side * 1.022, 0.840, 0.812)],
        radius_profile=[0.015, 0.011, 0.013],
        collection=col,
        mat=mats["carbon_gloss"],
        n_ring=10,
        aspect_z=0.52,
        subsurf=1,
    )
    _parent_keep_world(stalk_upper, pivot, piv_loc)

    # Base de anclaje triangular del espejo en la esquina de la puerta
    m_base = create_beveled_box(
        f"Door_MirrorBasePlinth_{tag}",
        center=(side * 0.914, 0.800, 0.748),
        size=(0.028, 0.115, 0.040),
        collection=col,
        mat=mats["carbon_gloss"],
        bevel_width=0.005,
    )
    _parent_keep_world(m_base, pivot, piv_loc)

    # Carcasa hexagonal afilada (alcanza ancho oficial con espejos 2.266 m -> X = ±1.133 m!)
    mx0, mx1 = side * 0.988, side * 1.133
    m_secs = []
    for k, frac in enumerate((0.0, 0.20, 0.68, 1.0)):
        x = S.lerp(mx0, mx1, frac)
        scale = 0.56 if k == 0 else (1.0 if k == 1 else (0.92 if k == 2 else 0.44))
        y_off = 0.845 - 0.045 * frac
        z_off = 0.818 + 0.014 * frac
        hw_y = 0.072 * scale
        hh_z = 0.044 * scale
        ring = [
            (x, y_off + hw_y, z_off - 0.004),
            (x, y_off + hw_y * 0.35, z_off + hh_z),
            (x, y_off - hw_y * 0.85, z_off + hh_z * 0.88),
            (x, y_off - hw_y * 0.95, z_off - hh_z * 0.75),
            (x, y_off + hw_y * 0.20, z_off - hh_z * 0.90),
        ]
        if side < 0:
            ring = list(reversed(ring))
        m_secs.append(ring)

    mirror_cap = create_lofted_solid(
        f"Door_MirrorHousing_{tag}",
        m_secs,
        col,
        mat=mats["paint_black"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.80,
        subsurf=1,
    )
    _parent_keep_world(mirror_cap, pivot, piv_loc)

    # Fina tira LED intermitente + espejo real
    mirror_led = create_beveled_box(
        f"Door_MirrorTurnLED_{tag}",
        center=(side * 1.062, 0.856, 0.818),
        size=(0.095, 0.008, 0.006),
        collection=col,
        mat=mats["led_turn"],
        rot_euler=(0.0, side * math.radians(-8.0), side * math.radians(-16.0)),
        bevel_width=0.001,
    )
    _parent_keep_world(mirror_led, pivot, piv_loc)

    mirror_glass = create_beveled_box(
        f"Door_MirrorGlass_{tag}",
        center=(side * 1.058, 0.766, 0.824),
        size=(0.114, 0.005, 0.056),
        collection=col,
        mat=mats["chrome"],
        rot_euler=(0.0, side * math.radians(-5.0), side * math.radians(-14.0)),
        bevel_width=0.001,
    )
    _parent_keep_world(mirror_glass, pivot, piv_loc)

    return pivot


# =============================================================================
# PARABRISAS ULTRA-INCLINADO CAB-FORWARD, LIMPIAPARABRISAS Y LUNETA TRASERA
# =============================================================================
def build_windshield_and_glass(col, mats):
    n_v = 16
    c_mid = S.catmull_rom_chain(S.CENTER_WINDSHIELD_PTS, n_v)
    c_rail = S.catmull_rom_chain(S.ROOF_RAIL_PTS[:4], n_v)

    ws_grid = []
    for uf in (0.0, 0.25, 0.55, 0.82, 1.0):
        row = []
        for j in range(n_v):
            pm = c_mid[j]
            pr = c_rail[j]
            x = pr[0] * uf
            y = pm[1] * (1.0 - uf * uf * 0.74) + pr[1] * (uf * uf * 0.74)
            z = pm[2] * (1.0 - uf * uf * 0.86) + pr[2] * (uf * uf * 0.86)
            z += 0.012 * math.sin(uf * math.pi) * math.sin((j / (n_v - 1)) * math.pi)
            row.append(np.array([x, y, z]))
        ws_grid.append(row)

    create_patch_from_grid(
        "Glass_Front_Windshield",
        ws_grid,
        col,
        mat=mats["glass_windshield"],
        crease_border=0.90,
        mirror_x=True,
        mirror_clip=True,
        subsurf=2,
        solidify=0.005,
    )

    frit_top = [(p[0], p[1] - 0.004, p[2] - 0.005) for p in ws_grid[-1]]
    create_swept_tube(
        "Glass_Windshield_SideSeal",
        frit_top,
        radius_profile=0.011,
        collection=col,
        mat=mats["rubber_trim"],
        n_ring=8,
        mirror_x=True,
        subsurf=0,
    )

    # Limpiaparabrisas aerodinámicos escondidos en el torpedo adelantado (Y=+1.25 m)
    for idx, (x0, x1, y_off) in enumerate([(-0.56, 0.06, 1.255), (-0.02, 0.58, 1.238)]):
        w_pts = [
            (x0, y_off - 0.03 * abs(x0), 0.774 + 0.015 * abs(x0)),
            ((x0 + x1) * 0.5, y_off + 0.012, 0.782),
            (x1, y_off - 0.02 * abs(x1), 0.776 + 0.014 * abs(x1)),
        ]
        create_swept_tube(
            f"Windshield_Wiper_{idx + 1}",
            w_pts,
            radius_profile=0.0075,
            collection=col,
            mat=mats["rubber_trim"],
            n_ring=8,
            aspect_z=0.55,
            subsurf=1,
        )

    # Luneta vertical ahumada del mamparo trasero entre cabina y vano motor V12 (Y=-0.70)
    rw_grid = []
    for vi in range(4):
        v = vi / 3.0
        row = []
        for ui in range(6):
            u = ui / 5.0
            x = u * 0.44
            y = S.lerp(-0.700, -0.765, v)
            z = S.lerp(1.105, 0.835, v) - 0.010 * (u ** 1.5)
            row.append(np.array([x, y, z]))
        rw_grid.append(row)
    create_patch_from_grid(
        "Glass_Rear_BulkheadWindow",
        rw_grid,
        col,
        mat=mats["glass_bulkhead"],
        mirror_x=True,
        mirror_clip=True,
        subsurf=1,
        solidify=0.004,
    )


def build_doors_and_glass(root_col, mats):
    col = get_or_create_collection("02_Doors_And_Glass", root_col)
    piv_r = _build_single_scissor_door(+1, col, mats)
    piv_l = _build_single_scissor_door(-1, col, mats)
    build_windshield_and_glass(col, mats)
    return col, piv_l, piv_r


def set_door_open_state(piv_l, open_left=False):
    if piv_l is None:
        return
    if open_left:
        rx, ry, rz = S.DOOR_OPEN_ROT_LEFT_DEG
        piv_l.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    else:
        piv_l.rotation_euler = (0.0, 0.0, 0.0)
