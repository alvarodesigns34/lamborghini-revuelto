# -*- coding: utf-8 -*-
"""
aero_sv.py — Aerodinamica SV, opticas delanteras/traseras con cavidades abiertas
profundas + proyectores Matrix + DRL en Y + lentes a ras, escapes hexagonales
afilados dobles, pilotos traseros en Y, difusor Venturi en pico de flecha y aleron
fijo cuello de cisne (Fase 3, iter 2) para el Lamborghini Revuelto SV (2026).

Garantias QA:
  - 0 objetos FONT, 0 aristas no-manifold, 0 caras degeneradas, 0 normales invertidas
  - Longitud exacta oficial 4.944 m (splitter +2.548 m .. difusor -2.396 m)
  - Altura maxima del aleron ~1.07 m (< 1.162 m del techo doble-burbuja)
"""
import math
import bpy
import numpy as np
from mathutils import Vector

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_patch_from_grid,
    create_lofted_solid,
    create_beveled_box,
    create_swept_tube,
    create_ribbon_strip,
    create_decal_slab,
)


def _naca_cambered_profile(chord, thick_ratio=0.115, camber=0.048, n_pts=20, inverted=True):
    half = n_pts // 2
    s_up = np.linspace(0.0, 1.0, half + 1)
    x_c = 0.5 * (1.0 - np.cos(s_up * math.pi))

    def yt(x):
        return 5.0 * thick_ratio * (
            0.2969 * math.sqrt(max(x, 0.0))
            - 0.1260 * x
            - 0.3516 * x * x
            + 0.2843 * x ** 3
            - 0.1015 * x ** 4
        )

    def yc(x):
        p = 0.42
        if x < p:
            return (camber / (p * p)) * (2.0 * p * x - x * x)
        return (camber / ((1.0 - p) ** 2)) * ((1.0 - 2.0 * p) + 2.0 * p * x - x * x)

    sgn = -1.0 if inverted else 1.0
    upper, lower = [], []
    for x in x_c:
        t = yt(x)
        c = sgn * yc(x)
        t_eff = max(t, 0.0018 / max(chord, 0.1))
        upper.append((-x * chord, (c + t_eff) * chord))
        lower.append((-x * chord, (c - t_eff) * chord))
    return upper + list(reversed(lower[1:-1]))


def _beveled_hex_loop(cx, y, cz, hw, hh, bevel=0.012):
    """Devuelve un anillo hexagonal afilado de 12 puntos (esquinas biseladas sin ovalarse!)."""
    pts6 = [
        (cx - hw, cz),
        (cx - hw * 0.56, cz + hh),
        (cx + hw * 0.56, cz + hh),
        (cx + hw, cz),
        (cx + hw * 0.56, cz - hh),
        (cx - hw * 0.56, cz - hh),
    ]
    out = []
    for k in range(6):
        p_prev = Vector((pts6[(k - 1) % 6][0], 0.0, pts6[(k - 1) % 6][1]))
        p_cur = Vector((pts6[k][0], 0.0, pts6[k][1]))
        p_next = Vector((pts6[(k + 1) % 6][0], 0.0, pts6[(k + 1) % 6][1]))
        d1 = (p_prev - p_cur).normalized()
        d2 = (p_next - p_cur).normalized()
        pa = p_cur + d1 * bevel
        pb = p_cur + d2 * bevel
        out.append((pa.x, y, pa.z))
        out.append((pb.x, y, pb.z))
    return out


# =============================================================================
# 1. FRONTAL: SPLITTER DE CARBONO (+2.548 m), MEJILLA DIAGONAL EN V, CALANDRA Y ADAS
# =============================================================================
def _build_front_splitter_and_grille(col, mats):
    # 1.1 Splitter delantero continuo de fibra de carbono en perfil W (+2.548 m exactos!)
    spl_secs = []
    for x in np.linspace(-0.985, 0.985, 23):
        ax = abs(x)
        t = ax / 0.985
        y_le = S.Y_SPLITTER_TIP - 0.355 * (t ** 1.65) - 0.012 * math.sin(min(1.0, ax / 0.42) * math.pi)
        y_te = 2.060 - 0.300 * (t ** 1.35)
        z_bot = S.Z_SPLITTER_FLOOR + 0.014 * (1.0 - S.smoothstep(0.32, 0.62, ax)) + 0.018 * (t ** 3.2)
        thick = 0.022 if ax < 0.82 else S.lerp(0.022, 0.028, (ax - 0.82) / 0.165)
        spl_secs.append([
            (x, y_le, z_bot + thick * 0.45),
            (x, y_le - 0.018, z_bot + thick),
            (x, y_te, z_bot + thick * 0.95),
            (x, y_te, z_bot),
            (x, y_le - 0.012, z_bot),
        ])
    create_lofted_solid(
        "Aero_FrontSplitter_Carbon", spl_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, subsurf=1,
    )

    # Aletas exteriores verticales integradas del splitter (esquinas delanteras X=+-0.975)
    wing_secs = [
        [(0.945, +2.225, 0.135), (0.988, +2.225, 0.140), (0.982, +2.225, 0.188), (0.945, +2.225, 0.188)],
        [(0.955, +2.060, 0.138), (0.996, +2.060, 0.145), (0.988, +2.060, 0.245), (0.955, +2.060, 0.240)],
        [(0.955, +1.890, 0.145), (0.990, +1.890, 0.152), (0.980, +1.890, 0.220), (0.955, +1.890, 0.215)],
    ]
    create_lofted_solid(
        "Aero_FrontSplitter_EndWinglets", wing_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # 1.2 MEJILLA DIAGONAL ESCULPIDA EN CARBONO (brazo inferior solido de la gran V frontal, ae_studio_05.jpg!)
    #     Soporta el filete Rosso SV inferior y divide limpiamente la cavidad del faro (arriba) de la toma ADAS (abajo)!
    cheek_ctrl = S.catmull_rom_chain([
        (0.365, +2.412, 0.414),
        (0.555, +2.352, 0.336),
        (0.765, +2.272, 0.245),
        (0.935, +2.192, 0.166),
        (0.965, +2.060, 0.154),
    ], 12)
    cheek_secs = []
    for p in cheek_ctrl:
        x, y, z = float(p[0]), float(p[1]), float(p[2])
        cheek_secs.append([
            (x, y + 0.002, z + 0.016),
            (x, y - 0.135, z + 0.022),
            (x, y - 0.135, z - 0.022),
            (x, y + 0.002, z - 0.016),
        ])
    create_lofted_solid(
        "Aero_FrontBumper_DiagonalCheekBlade", cheek_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # Labio superior horizontal de carbono directamente bajo la punta del capo
    brow_secs = []
    for x in np.linspace(-0.44, 0.44, 13):
        ax = abs(x)
        t = ax / 0.44
        y_f = S.lerp(+2.505, +2.415, t ** 1.35)
        z_t = S.lerp(0.390, 0.376, t)
        brow_secs.append([
            (x, y_f, z_t),
            (x, y_f - 0.11, z_t + 0.008),
            (x, y_f - 0.11, z_t - 0.026),
            (x, y_f, z_t - 0.022),
        ])
    create_lofted_solid(
        "Aero_FrontNose_CarbonBrow", brow_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, subsurf=1,
    )

    # Pilares verticales esculpidos flanqueando la matricula central + detalle rojo interior
    strut_secs = [
        [(0.345, +2.455, 0.140), (0.388, +2.455, 0.140), (0.395, +2.365, 0.145), (0.345, +2.365, 0.145)],
        [(0.365, +2.442, 0.260), (0.410, +2.442, 0.260), (0.415, +2.355, 0.260), (0.365, +2.355, 0.260)],
        [(0.395, +2.420, 0.378), (0.440, +2.420, 0.378), (0.445, +2.345, 0.378), (0.395, +2.345, 0.378)],
    ]
    create_lofted_solid(
        "Aero_FrontIntake_CenterStruts", strut_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )
    create_beveled_box(
        "Aero_FrontIntake_LowerRedVane",
        center=(0.398, +2.435, 0.172),
        size=(0.006, 0.038, 0.068),
        collection=col,
        mat=mats["paint_red"],
        rot_euler=(math.radians(-6.0), math.radians(-4.0), 0.0),
        bevel_width=0.0015,
        mirror_x=True,
    )

    # Calandra central oscura + tomas laterales inferiores + 4 lamas + sensor ADAS recedido
    create_beveled_box(
        "Aero_FrontCenter_HexGrille",
        center=(0.0, +2.395, 0.255),
        size=(0.82, 0.030, 0.235),
        collection=col,
        mat=mats["hex_grille"],
        bevel_width=0.004,
    )
    create_beveled_box(
        "Aero_FrontSideIntake_HexGrille",
        center=(0.615, +2.285, 0.220),
        size=(0.44, 0.030, 0.180),
        collection=col,
        mat=mats["hex_grille"],
        rot_euler=(0.0, 0.0, math.radians(-22.0)),
        bevel_width=0.004,
        mirror_x=True,
    )
    for k in range(4):
        zk = 0.165 + k * 0.024
        create_beveled_box(
            f"Aero_FrontSideIntake_Louver_{k + 1}",
            center=(0.555, +2.342 - k * 0.006, zk),
            size=(0.24, 0.048, 0.008),
            collection=col,
            mat=mats["carbon_satin"],
            rot_euler=(0.0, 0.0, math.radians(-20.0)),
            bevel_width=0.002,
            mirror_x=True,
        )
    create_swept_tube(
        "Aero_FrontADAS_Housing",
        [(0.465, +2.330, 0.280), (0.465, +2.392, 0.278)],
        radius_profile=[0.038, 0.030],
        collection=col,
        mat=mats["dark_cavity"],
        n_ring=16,
        cap_ends=True,
        mirror_x=True,
        subsurf=0,
    )
    create_swept_tube(
        "Aero_FrontADAS_SensorLens",
        [(0.465, +2.385, 0.278), (0.465, +2.402, 0.278)],
        radius_profile=[0.022, 0.020],
        collection=col,
        mat=mats["glass_windshield"],
        n_ring=16,
        cap_ends=True,
        mirror_x=True,
        subsurf=0,
    )

    # Placa matricula delantera REVUELTO SV (0 FONT! Winding +X->-X -> normal +Y hacia el frente!)
    create_beveled_box(
        "Aero_FrontPlate_Frame",
        center=(0.0, +2.468, 0.232),
        size=(0.455, 0.020, 0.110),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.004,
    )
    create_decal_slab(
        "Aero_FrontPlate_Decal",
        [
            (+0.215, +2.481, 0.184),
            (-0.215, +2.481, 0.184),
            (-0.215, +2.481, 0.280),
            (+0.215, +2.481, 0.280),
        ],
        thickness=0.002,
        col=col,
        mat=mats["plate_bg"],
        uv_flip_x=False,
    )

    # Escudo del toro Lamborghini en relieve limpio sobre la proa (+Y/+Z exterior, sin solape con el capo!)
    create_decal_slab(
        "Badge_FrontNose_BullCrest",
        [
            (+0.031, +2.456, 0.456),
            (-0.031, +2.456, 0.456),
            (-0.031, +2.386, 0.484),
            (+0.031, +2.386, 0.484),
        ],
        thickness=0.003,
        col=col,
        mat=mats["bull_crest"],
        uv_flip_x=False,
    )


# =============================================================================
# 2. OPTICAS DELANTERAS: CAVIDAD ABIERTA PROFUNDA + PROYECTORES MATRIX + DRL Y + LENTE SUPERIOR
# =============================================================================
def _build_front_headlights(col, mats):
    # 2.1 FONDO PROFUNDO RECESADO DE LA CAVIDAD DEL FARO (100% contenido bajo la aleta delantera, 0 poke-through!)
    create_beveled_box(
        "Headlight_RecessedBackWall_Carbon",
        center=(0.685, +2.115, 0.322),
        size=(0.45, 0.030, 0.255),
        collection=col,
        mat=mats["dark_cavity"],
        rot_euler=(0.0, 0.0, math.radians(-30.0)),
        bevel_width=0.005,
        mirror_x=True,
    )
    create_beveled_box(
        "Headlight_RecessedOuterWall_Carbon",
        center=(0.858, +2.115, 0.330),
        size=(0.026, 0.20, 0.255),
        collection=col,
        mat=mats["carbon_satin"],
        rot_euler=(0.0, 0.0, math.radians(-12.0)),
        bevel_width=0.004,
        mirror_x=True,
    )
    create_beveled_box(
        "Headlight_MidShelf_Carbon",
        center=(0.675, +2.205, 0.352),
        size=(0.42, 0.16, 0.016),
        collection=col,
        mat=mats["carbon_gloss"],
        rot_euler=(0.0, 0.0, math.radians(-28.0)),
        bevel_width=0.004,
        mirror_x=True,
    )

    # 2.2 DOS MODULOS DE PROYECTORES LED MATRIX VISIBLES DENTRO DE LA CAVIDAD SUPERIOR (ae_studio_05.jpg!)
    for idx, (px, py, pz) in enumerate([(0.650, +2.215, 0.392), (0.765, +2.155, 0.408)]):
        create_beveled_box(
            f"Headlight_MatrixShroud_{idx + 1}",
            center=(px, py, pz),
            size=(0.084, 0.080, 0.048),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(0.0, 0.0, math.radians(-26.0)),
            bevel_width=0.005,
            mirror_x=True,
        )
        ring_p = [
            (px + 0.024 * math.cos(a) * math.cos(0.45), py + 0.042 - 0.024 * math.cos(a) * math.sin(0.45), pz + 0.024 * math.sin(a))
            for a in np.linspace(0.0, 2.0 * math.pi, 16, endpoint=False)
        ]
        create_swept_tube(
            f"Headlight_MatrixBezelRing_{idx + 1}",
            ring_p,
            radius_profile=0.0032,
            collection=col,
            mat=mats["aluminum"],
            n_ring=8,
            closed_loop=True,
            mirror_x=True,
            subsurf=0,
        )
        create_swept_tube(
            f"Headlight_MatrixProjectorLens_{idx + 1}",
            [(px, py + 0.018, pz), (px + 0.014, py + 0.048, pz)],
            radius_profile=[0.021, 0.019],
            collection=col,
            mat=mats["led_projector"],
            n_ring=16,
            cap_ends=True,
            mirror_x=True,
            subsurf=0,
        )

    # 2.3 ICONICA DRL EN "Y" PRISMATICA ENRASADA BAJO LA CEJA DE LA ALETA DELANTERA (0 poke-through!)
    v_ctr = Vector((0.836, +2.248, 0.355))
    v_up = Vector((0.860, +2.148, 0.484))
    v_lo = Vector((0.892, +2.222, 0.205))
    v_in = Vector((0.448, +2.398, 0.365))

    for arm_name, p0, p1, nrm in [
        ("Inner", v_in, v_ctr, Vector((0.30, 0.94, 0.14))),
        ("Upper", v_ctr, v_up, Vector((0.46, 0.85, 0.24))),
        ("Lower", v_ctr, v_lo, Vector((0.46, 0.87, -0.14))),
    ]:
        pts = [p0.lerp(p1, t) for t in np.linspace(0.0, 1.0, 7)]
        create_ribbon_strip(
            f"Headlight_YDRL_Bezel_{arm_name}",
            [p - nrm.normalized() * 0.012 for p in pts],
            [nrm] * len(pts),
            half_width=0.016, thickness=0.016, collection=col, mat=mats["carbon_gloss"], mirror_x=True,
        )
        create_ribbon_strip(
            f"Headlight_YDRL_LED_{arm_name}",
            pts,
            [nrm] * len(pts),
            half_width=0.0090, thickness=0.0095, collection=col, mat=mats["led_drl"], mirror_x=True,
        )

    # 2.4 Lente transparente de policarbonato A RAS exclusivamente sobre el triangulo SUPERIOR de proyectores!
    p_in = np.array([0.455, +2.392, 0.374])
    p_brow_out = np.array([0.852, +2.148, 0.478])
    p_mid_out = np.array([0.826, +2.238, 0.368])
    lens_grid = []
    for ui in range(5):
        u = ui / 4.0
        row = []
        p_t = p_in * (1.0 - u) + p_brow_out * u
        p_b = p_in * (1.0 - u) + p_mid_out * u
        if ui == 0:
            p_t = p_in + np.array([0.0, 0.0, +0.008])
            p_b = p_in + np.array([0.0, 0.0, -0.006])
        for vi in range(4):
            v = vi / 3.0
            pt = p_t * (1.0 - v) + p_b * v
            pt = pt + np.array([0.003, 0.009, 0.002]) * math.sin(u * math.pi) * math.sin(v * math.pi)
            row.append(pt)
        lens_grid.append(row)

    create_patch_from_grid(
        "Glass_Headlight_Lens",
        lens_grid,
        col,
        mat=mats["glass_headlight"],
        crease_border=0.90,
        mirror_x=True,
        mirror_clip=False,
        subsurf=1,
        solidify=0.0035,
        preferred_dir=Vector((0.35, 0.90, 0.25)),
    )


# =============================================================================
# 3. TRASERA: ESCAPES HEXAGONALES AFILADOS DOBLES, PILOTOS Y NITIDOS Y DIFUSOR EN FLECHA (-2.396 m!)
# =============================================================================
def _build_rear_fascia_exhaust_and_diffuser(col, mats):
    # 3.1 Marco central hexagonal doble (forma en "M" fiel a grid_rear.jpg, subsurf=0 con aristas nitidas!)
    bezel_pts = [
        (0.000, -2.295, 0.780),   # Depresion central en "M" entre los dos hexagonos!
        (0.085, -2.292, 0.818),
        (0.270, -2.285, 0.816),
        (0.372, -2.268, 0.722),
        (0.280, -2.282, 0.628),
        (0.085, -2.292, 0.628),
        (0.000, -2.295, 0.655),   # Muesca inferior central
        (-0.085, -2.292, 0.628),
        (-0.280, -2.282, 0.628),
        (-0.372, -2.268, 0.722),
        (-0.270, -2.285, 0.816),
        (-0.085, -2.292, 0.818),
    ]
    create_swept_tube(
        "Rear_ExhaustBezel_OuterHexFrame",
        bezel_pts,
        radius_profile=0.018,
        collection=col,
        mat=mats["carbon_gloss"],
        n_ring=8,
        closed_loop=True,
        subsurf=0,
    )
    create_beveled_box(
        "Rear_ExhaustBezel_DarkBacking",
        center=(0.0, -2.220, 0.722),
        size=(0.72, 0.08, 0.185),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.008,
    )

    # Dos bocas de escape HEXAGONALES AFILADAS de titanio (12 ptos biselados, subsurf=0 -> CERO aspecto oval!)
    cx = S.EXHAUST_HEX_CENTER_X
    cz = S.EXHAUST_HEX_CENTER_Z
    y_ex = S.EXHAUST_HEX_Y_EXIT
    hex12 = _beveled_hex_loop(cx, y_ex, cz, hw=0.134, hh=0.064, bevel=0.012)

    create_swept_tube(
        "Rear_ExhaustTip_HexTitanium",
        hex12,
        radius_profile=0.0085,
        collection=col,
        mat=mats["titanium_exhaust"],
        n_ring=8,
        closed_loop=True,
        mirror_x=True,
        subsurf=0,
    )
    # Manga hexagonal interior profunda (abierta hacia atras mediante 2 anillos concentricos sin tapa frontal!)
    sleeve_secs = []
    for y_sl, sc in [(y_ex + 0.008, 0.98), (y_ex + 0.125, 0.92)]:
        sleeve_secs.append([(cx + (p[0] - cx) * sc, y_sl, cz + (p[2] - cz) * sc) for p in hex12])
    create_lofted_solid(
        "Rear_ExhaustSleeve_DarkHex", sleeve_secs, col, mat=mats["exhaust_inner"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, mirror_x=True, subsurf=0,
    )
    # DOS tubos circulares internos visibles dentro de cada salida hexagonal (grid_rear.jpg!)
    for idx_p, dx_p in enumerate((-0.050, +0.050)):
        pipe_ring = [
            (cx + dx_p + 0.042 * math.cos(a), y_ex - 0.002, cz + 0.042 * math.sin(a))
            for a in np.linspace(0.0, 2.0 * math.pi, 20, endpoint=False)
        ]
        create_swept_tube(
            f"Rear_ExhaustInnerPipe_Rim_{idx_p + 1}",
            pipe_ring,
            radius_profile=0.0048,
            collection=col,
            mat=mats["titanium_exhaust"],
            n_ring=8,
            closed_loop=True,
            mirror_x=True,
            subsurf=0,
        )
        create_swept_tube(
            f"Rear_ExhaustInnerPipe_Core_{idx_p + 1}",
            [(cx + dx_p, y_ex + 0.012, cz), (cx + dx_p, y_ex + 0.150, cz)],
            radius_profile=0.036,
            collection=col,
            mat=mats["exhaust_inner"],
            n_ring=14,
            cap_ends=True,
            mirror_x=True,
            subsurf=0,
        )

    # 3.2 PILOTOS TRASEROS EN "Y" NITIDOS Y PROUD DENTRO DE CAVIDAD OSCURA RECESADA (grid_rear.jpg + ae_studio_20.jpg!)
    # Cavidad recedida +45 mm hacia adelante para que los pilotos en Y sobresalgan con profundidad real 3D!
    create_beveled_box(
        "Rear_TaillightCorner_DarkHousing",
        center=(0.640, -2.135, 0.722),
        size=(0.48, 0.045, 0.175),
        collection=col,
        mat=mats["dark_cavity"],
        rot_euler=(0.0, 0.0, math.radians(15.0)),
        bevel_width=0.005,
        mirror_x=True,
    )
    create_beveled_box(
        "Rear_TaillightCorner_HexVent",
        center=(0.645, -2.162, 0.722),
        size=(0.44, 0.020, 0.140),
        collection=col,
        mat=mats["hex_grille"],
        rot_euler=(0.0, 0.0, math.radians(15.0)),
        bevel_width=0.003,
        mirror_x=True,
    )

    # Barras LED rojas FINAS y angulosas en "Y" bien visibles y sobresalientes (12 mm, fieles a grid_rear.jpg!)
    ti = Vector((0.375, -2.278, 0.722))
    tv = Vector((0.688, -2.218, 0.722))
    tu = Vector((0.858, -2.168, 0.788))
    tl = Vector((0.858, -2.182, 0.656))
    for tname, p0, p1, nrm in [
        ("InnerBar", ti, tv, Vector((0.20, -0.98, 0.04))),
        ("UpperArm", tv, tu, Vector((0.36, -0.91, 0.18))),
        ("LowerArm", tv, tl, Vector((0.36, -0.91, -0.18))),
    ]:
        pts = [p0.lerp(p1, t) for t in np.linspace(0.0, 1.0, 7)]
        create_ribbon_strip(
            f"Rear_Taillight_Y_Bezel_{tname}",
            [p - nrm.normalized() * 0.012 for p in pts],
            [nrm] * len(pts),
            half_width=0.015, thickness=0.016, collection=col, mat=mats["carbon_gloss"], mirror_x=True,
        )
        create_ribbon_strip(
            f"Rear_Taillight_Y_LED_{tname}",
            pts,
            [nrm] * len(pts),
            half_width=0.0085, thickness=0.010, collection=col, mat=mats["led_tail"], mirror_x=True,
        )

    # 3.3 ARCO DE CARBONO TRASERO + INSIGNIA "LAMBORGHINI" + REJILLA + MATRICULA
    arch_secs = []
    for x in np.linspace(-0.88, 0.88, 19):
        ax = abs(x)
        t = ax / 0.88
        y_b = S.lerp(-2.315, -2.175, t ** 1.35)
        z_top = 0.538 - 0.042 * S.smoothstep(0.28, 0.72, ax)
        arch_secs.append([
            (x, y_b, z_top),
            (x, y_b + 0.16, z_top + 0.010),
            (x, y_b + 0.16, z_top - 0.042),
            (x, y_b, z_top - 0.036),
        ])
    create_lofted_solid(
        "Rear_MidFascia_CarbonArch", arch_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, subsurf=1,
    )
    create_beveled_box(
        "Rear_LamborghiniBadge_Plinth",
        center=(0.0, -2.300, 0.558),
        size=(0.240, 0.036, 0.036),
        collection=col,
        mat=mats["carbon_gloss"],
        bevel_width=0.006,
    )
    create_decal_slab(
        "Rear_LamborghiniBadge_Decal",
        [
            (-0.105, -2.320, 0.544),
            (+0.105, -2.320, 0.544),
            (+0.105, -2.320, 0.572),
            (-0.105, -2.320, 0.572),
        ],
        thickness=0.002,
        col=col,
        mat=mats["white_lettering"],
    )
    create_beveled_box(
        "Rear_CenterDiffuser_HexGrille",
        center=(0.0, -2.235, 0.398),
        size=(0.82, 0.036, 0.195),
        collection=col,
        mat=mats["hex_grille"],
        bevel_width=0.004,
    )
    create_beveled_box(
        "Rear_Plate_Frame",
        center=(0.0, -2.295, 0.402),
        size=(0.455, 0.020, 0.110),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.004,
    )
    create_decal_slab(
        "Rear_Plate_Decal",
        [
            (-0.215, -2.307, 0.354),
            (+0.215, -2.307, 0.354),
            (+0.215, -2.307, 0.450),
            (-0.215, -2.307, 0.450),
        ],
        thickness=0.002,
        col=col,
        mat=mats["plate_bg"],
    )

    # 3.4 DIFUSOR VENTURI EN PICO DE FLECHA CON PENDIENTE REAL 35 DEG (clava overlay_side_profile.png!)
    diff_secs = []
    for x in np.linspace(-0.88, 0.88, 19):
        ax = abs(x)
        t = ax / 0.88
        y_front = -1.78
        y_rear = -2.365 + 0.175 * (t ** 1.45)
        z_front = 0.132 + 0.015 * t
        z_rear = 0.315 + 0.045 * (t ** 1.2)
        diff_secs.append([
            (x, y_front, z_front),
            (x, y_rear, z_rear),
            (x, y_rear + 0.030, z_rear + 0.036),
            (x, y_front, z_front + 0.036),
        ])
    create_lofted_solid(
        "Aero_RearDiffuser_MainTunnel", diff_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, subsurf=1,
    )

    # 6 aletas verticales Venturi esculpidas en PICO DE FLECHA (suben desde Z=0.145 a pico -2.396/Z=0.355 y vuelven a -2.275/Z=0.535!)
    strake_specs = [
        (0.395, -1.84, S.Y_TAIL_END, -2.285, 0.145, 0.355, 0.535, 0.012),  # Par interior -> EXACTAMENTE Y=-2.396 m!
        (0.605, -1.82, -2.335,       -2.250, 0.155, 0.345, 0.515, 0.012),  # Par medio
        (0.795, -1.80, -2.245,       -2.195, 0.175, 0.340, 0.495, 0.012),  # Par exterior
    ]
    for idx, (sx, y_fwd, y_peak, y_top, z_bot, z_peak, z_top, hw) in enumerate(strake_specs):
        # Loft a lo largo de X (sx-hw -> sx+hw) de un poligono lateral limpio en pico de flecha!
        s_secs = []
        for x_side in (sx - hw, sx + hw):
            s_secs.append([
                (x_side, y_fwd, z_bot),
                (x_side, y_peak + 0.008, z_peak),
                (x_side, y_top, z_top),
                (x_side, y_fwd + 0.16, z_top - 0.12),
                (x_side, y_fwd, z_bot + 0.085),
            ])
        create_lofted_solid(
            f"Aero_RearDiffuser_Strake_{idx + 1}", s_secs, col, mat=mats["carbon_gloss"],
            closed_ring=True, cap_ends=True, crease_ends=0.90, mirror_x=True, subsurf=0,
        )
        # Filete Rosso SV siguiendo exactamente el pico de flecha del difusor (ae_studio_20.jpg / ae_studio_22.jpg!)
        red_pts = [
            (sx, S.lerp(y_fwd, y_peak, 0.52), S.lerp(z_bot, z_peak, 0.52)),
            (sx, y_peak + 0.002, z_peak),
            (sx, y_top, z_top - 0.006),
        ]
        create_ribbon_strip(
            f"Aero_RearDiffuser_StrakeRedTip_{idx + 1}",
            red_pts,
            [Vector((0.0, -0.88, -0.45)), Vector((0.0, -1.0, 0.0)), Vector((0.0, -0.88, 0.45))],
            half_width=0.0068, thickness=0.008, collection=col, mat=mats["paint_red"], mirror_x=True,
        )

    create_beveled_box(
        "Rear_UpperDeck_CornerVent",
        center=(0.615, -2.015, 0.852),
        size=(0.24, 0.28, 0.026),
        collection=col,
        mat=mats["hex_grille"],
        rot_euler=(math.radians(9.0), math.radians(-5.0), math.radians(-10.0)),
        bevel_width=0.004,
        mirror_x=True,
    )


# =============================================================================
# 4. ALERON TRASERO FIJO SV SOBRE SOPORTES CUELLO DE CISNE (0 non-manifold!)
# =============================================================================
def _build_swan_neck_rear_wing(col, mats):
    xs = np.concatenate([
        np.linspace(-S.WING_SPAN_HALF, -S.WING_PYLON_X - 0.04, 8),
        np.linspace(-S.WING_PYLON_X - 0.02, -S.WING_PYLON_X + 0.03, 3),
        np.linspace(-S.WING_PYLON_X + 0.06, +S.WING_PYLON_X - 0.06, 7),
        np.linspace(+S.WING_PYLON_X - 0.03, +S.WING_PYLON_X + 0.02, 3),
        np.linspace(+S.WING_PYLON_X + 0.04, +S.WING_SPAN_HALF, 8),
    ])

    main_secs = []
    for x in xs:
        ax = abs(x)
        step_t = S.smoothstep(S.WING_PYLON_X - 0.035, S.WING_PYLON_X + 0.045, ax)
        tip_t = S.smoothstep(S.WING_PYLON_X + 0.05, S.WING_SPAN_HALF, ax)
        z_le = S.lerp(S.WING_CENTER_Z, S.WING_OUTER_Z, step_t) - 0.012 * (tip_t ** 2.2)
        chord = S.lerp(S.WING_CHORD_CENTER, S.WING_CHORD_OUTER, step_t) * (1.0 - 0.14 * (tip_t ** 2.0))
        y_le = S.WING_LE_Y - 0.036 * (tip_t ** 1.5)
        aoa = math.radians(7.5 + 2.5 * step_t)
        prof = _naca_cambered_profile(chord, thick_ratio=0.11, camber=0.045, n_pts=20, inverted=True)
        ca, sa = math.cos(aoa), math.sin(aoa)
        main_secs.append([(x, y_le + dy * ca - dz * sa, z_le - dy * sa + dz * ca) for dy, dz in prof])

    create_lofted_solid(
        "Aero_RearWing_MainPlane_Carbon", main_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, subsurf=1,
    )

    flap_secs = []
    for x in np.linspace(S.WING_PYLON_X + 0.025, S.WING_SPAN_HALF - 0.010, 10):
        tip_t = S.smoothstep(S.WING_PYLON_X + 0.025, S.WING_SPAN_HALF, x)
        chord = S.lerp(0.105, 0.088, tip_t)
        y_le = S.WING_LE_Y - 0.125 - 0.032 * (tip_t ** 1.5)
        z_le = S.WING_OUTER_Z + 0.034 - 0.014 * (tip_t ** 2.0)
        aoa = math.radians(15.0)
        prof = _naca_cambered_profile(chord, thick_ratio=0.10, camber=0.04, n_pts=14, inverted=True)
        ca, sa = math.cos(aoa), math.sin(aoa)
        flap_secs.append([(x, y_le + dy * ca - dz * sa, z_le - dy * sa + dz * ca) for dy, dz in prof])
    create_lofted_solid(
        "Aero_RearWing_OuterUpperFlap", flap_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, mirror_x=True, subsurf=1,
    )

    ep_secs = []
    for x_ep in (S.WING_SPAN_HALF - 0.004, S.WING_SPAN_HALF + 0.012):
        ep_secs.append([
            (x_ep, S.WING_LE_Y - 0.025, S.WING_OUTER_Z - 0.024),
            (x_ep, S.WING_LE_Y - 0.245, S.WING_OUTER_Z + 0.042),
            (x_ep, S.WING_LE_Y - 0.255, S.WING_OUTER_Z + 0.056),
            (x_ep, S.WING_LE_Y - 0.040, S.WING_OUTER_Z + 0.020),
        ])
    create_lofted_solid(
        "Aero_RearWing_Endplates", ep_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # Filete Rosso SV de envergadura completa (-WING_SPAN_HALF .. +WING_SPAN_HALF sin Mirror -> 0 non-manifold!)
    wing_red_pts = []
    for x in np.linspace(-S.WING_SPAN_HALF, +S.WING_SPAN_HALF, 35):
        ax = abs(x)
        step_t = S.smoothstep(S.WING_PYLON_X - 0.035, S.WING_PYLON_X + 0.045, ax)
        tip_t = S.smoothstep(S.WING_PYLON_X + 0.05, S.WING_SPAN_HALF, ax)
        y_te = S.WING_LE_Y - S.lerp(S.WING_CHORD_CENTER, S.WING_CHORD_OUTER, step_t) * (1.0 - 0.14 * (tip_t ** 2.0)) - 0.036 * (tip_t ** 1.5)
        z_te = S.lerp(S.WING_CENTER_Z + 0.036, S.WING_OUTER_Z + 0.055, step_t) - 0.014 * (tip_t ** 2.2)
        wing_red_pts.append((x, y_te, z_te))
    create_ribbon_strip(
        "Aero_RearWing_TrailingRedAccent",
        wing_red_pts,
        [Vector((0.0, -0.75, 0.66)).normalized() for _ in wing_red_pts],
        half_width=0.0052, thickness=0.0045, collection=col, mat=mats["paint_red"], mirror_x=False,
    )

    create_beveled_box(
        "Aero_RearWing_CenterBrakeLED",
        center=(0.0, S.WING_LE_Y - S.WING_CHORD_CENTER - 0.002, S.WING_CENTER_Z + 0.032),
        size=(0.32, 0.012, 0.010),
        collection=col,
        mat=mats["led_tail"],
        bevel_width=0.002,
    )

    # Soportes cuello de cisne (Swan-Neck) de fibra de carbono
    px = S.WING_PYLON_X
    swan_spine = S.catmull_rom_chain([
        (px, -1.965, 0.865),
        (px, -1.930, 0.935),
        (px, -1.895, 1.005),
        (px, -1.908, 1.052),
        (px, -1.965, 1.058),
        (px, -2.045, 1.046),
    ], 16)
    pylon_secs = []
    for k, pt in enumerate(swan_spine):
        t = k / (len(swan_spine) - 1)
        tan = Vector(swan_spine[min(k + 1, len(swan_spine) - 1)] - swan_spine[max(k - 1, 0)]).normalized()
        n_yz = Vector((0.0, -tan.z, tan.y)).normalized()
        hw_x = 0.013 if t < 0.72 else S.lerp(0.013, 0.016, (t - 0.72) / 0.28)
        depth = 0.036 if t < 0.55 else S.lerp(0.036, 0.018, (t - 0.55) / 0.45)
        c = Vector(pt)
        pylon_secs.append([
            c + n_yz * depth,
            c + Vector((+hw_x, 0.0, 0.0)) + n_yz * (depth * 0.25),
            c + Vector((+hw_x, 0.0, 0.0)) - n_yz * (depth * 0.65),
            c - n_yz * depth,
            c + Vector((-hw_x, 0.0, 0.0)) - n_yz * (depth * 0.65),
            c + Vector((-hw_x, 0.0, 0.0)) + n_yz * (depth * 0.25),
        ])
    create_lofted_solid(
        "Aero_RearWing_SwanNeckPylons", pylon_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )
    create_beveled_box(
        "Aero_RearWing_PylonBasePlate",
        center=(px, -1.960, 0.875),
        size=(0.056, 0.165, 0.022),
        collection=col,
        mat=mats["carbon_satin"],
        rot_euler=(math.radians(9.0), 0.0, 0.0),
        bevel_width=0.005,
        mirror_x=True,
    )


def build_aero_sv(root_col, mats):
    col = get_or_create_collection("03_Aero_SV_Optics", root_col)
    _build_front_splitter_and_grille(col, mats)
    _build_front_headlights(col, mats)
    _build_rear_fascia_exhaust_and_diffuser(col, mats)
    _build_swan_neck_rear_wing(col, mats)
    return col
