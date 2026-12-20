# -*- coding: utf-8 -*-
"""
Aerodinámica SV, óptica delantera Y-LED de precisión, trasera hexagonal, alerón doble plano
anclado detrás del motor V12, difusor Venturi continuo de canales aerodinámicos y tipografía real (v2).

Correcciones clave respecto a v1:
  - Faros Y-LED finos en lámina acrílica prismática dentro de reflector oscuro + ópticas matriciales
    cuadradas/hexagonales ahumadas empotradas bajo la ceja (cero jaula de tubos ni bombillas sueltas!)
  - Splitter vertical Omega y tomas frontales como superficies continuas integradas de fibra de carbono
  - Toma lateral en Y curvada esbelta integrada con la aleta (cero cuña triangular tosca!)
  - Alerón trasero fijo de doble plano sólido (NACA 28 mm) anclado sobre zócalos estructurales
    en la cubierta trasera DETRÁS del V12 (Y=-1.98..-2.18, cero pilares atravesando el motor!)
  - Escapes hexagonales anchos de titanio en collar hexagonal de carbono (arquitectura SV fiel!)
  - Difusor trasero con rampa Venturi ascendente 20° y canales continuos (cero valla vertical!)
  - Tipografía vectorial real Bahnschrift (REVUELTO SV sin kerning roto!) y Georgia Italic (Lamborghini),
    sin logo SV gigante pintado en el guardabarros: solo insignias discretas fieles de fábrica!
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_patch_from_grid,
    create_extruded_profile,
    create_lofted_solid,
    create_swept_tube,
    create_beveled_box,
    create_textured_quad,
    create_vector_text_3d,
)


def _create_flat_led_blade(name, path_pts, half_w, depth_y, col, mat, mirror_x=True):
    """
    Crea una lámina óptica prismática rectangular ultra-fina para los DRL en Y del Revuelto
    (perfil afilado de 10 mm estilo acrílico automotriz real — NUNCA tubos cilíndricos!).
    """
    pts = [Vector(p) for p in path_pts]
    n = len(pts)
    secs = []
    for i, p in enumerate(pts):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == n - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        fwd = Vector((0.0, 1.0, 0.0))
        perp = tan.cross(fwd)
        if perp.length < 1e-4:
            perp = tan.cross(Vector((0.0, 0.0, 1.0)))
        perp.normalize()
        # Sección trapezoidal afilada: cara frontal fina y brillante, trasera encajada en el reflector
        secs.append([
            p + perp * half_w + fwd * (depth_y * 0.35),
            p - perp * half_w + fwd * (depth_y * 0.35),
            p - perp * (half_w * 1.15) - fwd * (depth_y * 0.65),
            p + perp * (half_w * 1.15) - fwd * (depth_y * 0.65),
        ])
    return create_lofted_solid(
        name,
        secs,
        col,
        mat=mat,
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.92,
        mirror_x=mirror_x,
        subsurf=1,
    )


# =============================================================================
# 1. SPLITTER FRONTAL VERTICAL OMEGA CONTINUO, PARACHOQUES Y MATRÍCULA VECTORIAL
# =============================================================================
def build_front_aero_omega(col, mats):
    # A. Splitter frontal inferior de carbono continuo (recogido -12 mm para calcar exactamente c3_Ortho_Side_Overlay!)
    n_x = 20
    spl_secs = []
    for ix in range(n_x):
        u = ix / (n_x - 1)
        x = u * 0.990
        y_front = 2.428 - 0.105 * (u ** 1.35) - 0.125 * (u ** 2.5)
        y_back = 2.10 - 0.15 * (u ** 1.6)
        z_bot = 0.124 + 0.010 * math.exp(-((u) / 0.28) ** 2) + 0.012 * (u ** 2.2)
        thick = 0.018 if u < 0.78 else 0.024
        up_kick = 0.085 * S.smoothstep(0.90, 1.0, u)
        spl_secs.append([
            (x, y_front, z_bot + thick * 0.45 + up_kick),
            (x, y_front - 0.024, z_bot + thick + up_kick),
            (x, y_back, z_bot + thick * 1.15 + up_kick * 0.85),
            (x, y_back, z_bot + up_kick * 0.50),
            (x, y_front - 0.016, z_bot + up_kick * 0.75),
        ])

    create_lofted_solid(
        "Aero_FrontSplitter_Omega_Carbon",
        spl_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.88,
        mirror_x=True,
        subsurf=2,
    )

    # B. Pilares aerodinámicos verticales del canal Omega (carenados y fundidos suavemente, barrido limpio hacia atrás!)
    om_secs = []
    for k in range(6):
        t = k / 5.0  # 0 = pie en el splitter (Z=0.122) -> 1 = techo del conducto bajo shark-nose (Z=0.395)
        x = S.lerp(0.345, 0.378, t)
        y_f = S.lerp(2.430, 2.365, t)
        y_b = S.lerp(2.170, 2.195, t)
        z = S.lerp(0.124, 0.395, t)
        hw = 0.014 + 0.014 * ((2.0 * t - 1.0) ** 4)
        om_secs.append([
            (x, y_f, z),
            (x + hw, (y_f + y_b) * 0.55, z),
            (x + hw * 0.8, y_b, z),
            (x - hw * 0.8, y_b, z),
            (x - hw, (y_f + y_b) * 0.55, z),
        ])
    create_lofted_solid(
        "Aero_FrontSplitter_OmegaPillar_Carbon",
        om_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.82,
        mirror_x=True,
        subsurf=2,
    )

    # Fino y sobrio hilo Rosso SV en el borde delantero exterior del splitter
    red_spl_pts = []
    for ix in range(10):
        u = S.lerp(0.36, 0.94, ix / 9.0)
        x = u * 0.990
        y_f = 2.443 - 0.110 * (u ** 1.35) - 0.130 * (u ** 2.5)
        z_b = 0.132 + 0.012 * (u ** 2.2)
        red_spl_pts.append((x, y_f, z_b))
    create_swept_tube(
        "Accent_FrontSplitter_RedLine",
        red_spl_pts,
        radius_profile=0.0040,
        collection=col,
        mat=mats["paint_red"],
        n_ring=8,
        aspect_z=0.60,
        mirror_x=True,
        subsurf=1,
    )

    # C. Lama diagonal esculpida del parachoques (integra suavemente la punta del faro con el paso de rueda!)
    diag_secs = []
    for k in range(12):
        t = k / 11.0
        x = S.lerp(0.375, 0.978, t)
        y = S.lerp(2.380, 2.248, t) + 0.028 * math.sin(t * math.pi)
        z = S.lerp(0.415, 0.205, t)
        # Sección aerodinámica más fluida y continua que en v1
        sec = [
            (x, y + 0.032, z + 0.016),
            (x, y - 0.085, z + 0.026),
            (x, y - 0.095, z - 0.022),
            (x, y + 0.026, z - 0.016),
        ]
        diag_secs.append(sec)

    create_lofted_solid(
        "Body_FrontBumper_DiagonalVane",
        diag_secs,
        col,
        mat=mats["paint_black"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.86,
        mirror_x=True,
        subsurf=2,
    )

    # Sutilísimo filo Rosso SV en la arista inferior de la lama diagonal delantera
    diag_red_pts = [
        (
            S.lerp(0.390, 0.968, k / 11.0),
            S.lerp(2.408, 2.275, k / 11.0) + 0.028 * math.sin((k / 11.0) * math.pi),
            S.lerp(0.402, 0.196, k / 11.0),
        )
        for k in range(12)
    ]
    create_swept_tube(
        "Accent_FrontBumper_DiagonalRed",
        diag_red_pts,
        radius_profile=0.0046,
        collection=col,
        mat=mats["paint_red"],
        n_ring=8,
        aspect_z=0.55,
        mirror_x=True,
        subsurf=1,
    )

    # D. Lamas aerodinámicas horizontales de carbono en las tomas laterales del parachoques + radares ADAS
    for level_i, (z_str, y_str) in enumerate([(0.195, 2.30), (0.250, 2.28)]):
        str_pts = [
            (0.38, y_str + 0.03, z_str),
            (0.84 - level_i * 0.14, y_str - 0.03, z_str - 0.01),
            (0.82 - level_i * 0.14, y_str - 0.16, z_str - 0.01),
            (0.38, y_str - 0.12, z_str),
        ]
        create_extruded_profile(
            f"Aero_FrontIntake_Strake_{level_i + 1}",
            str_pts,
            (0.0, 0.0, 0.009),
            col,
            mat=mats["carbon_satin"],
            bevel_width=0.0015,
            subsurf=0,
            mirror_x=True,
        )

    create_swept_tube(
        "Front_ADAS_RadarPod",
        [(0.47, 2.18, 0.330), (0.47, 2.27, 0.330)],
        radius_profile=0.028,
        collection=col,
        mat=mats["dark_cavity"],
        n_ring=16,
        mirror_x=True,
        subsurf=0,
    )

    # E. MATRÍCULA DELANTERA CON TIPOGRAFÍA VECTORIAL REAL (Bahnschrift — KERNING 100% IMPECABLE!)
    create_beveled_box(
        "Front_Plate_Backing",
        center=(0.0, 2.380, 0.248),
        size=(0.455, 0.020, 0.112),
        collection=col,
        mat=mats["carbon_satin"],
        rot_euler=(math.radians(-6.0), 0.0, 0.0),
        bevel_width=0.003,
    )
    create_textured_quad(
        "Front_Plate_FaceBG",
        [
            (+0.220, 2.391, 0.199),
            (-0.220, 2.391, 0.199),
            (-0.215, 2.401, 0.297),
            (+0.215, 2.401, 0.297),
        ],
        col,
        mats["plate_bg"],
    )
    create_vector_text_3d(
        "Front_Plate_Text_REVUELTO",
        "REVUELTO",
        loc=(+0.052, 2.399, 0.257),
        rot_euler=(math.radians(84.0), 0.0, math.radians(180.0)),
        size=0.048,
        col=col,
        mat=mats["white_lettering"],
        font_file="bahnschrift.ttf",
        extrude=0.0012,
        bevel=0.0003,
        space_character=1.08,
    )
    create_vector_text_3d(
        "Front_Plate_Text_SV",
        "SV",
        loc=(-0.145, 2.399, 0.249),
        rot_euler=(math.radians(84.0), 0.0, math.radians(180.0)),
        size=0.072,
        col=col,
        mat=mats["paint_red"],
        font_file="bahnschrift.ttf",
        extrude=0.0016,
        bevel=0.0004,
        space_character=1.02,
    )

    # F. Escudo Lamborghini dorado/negro en la punta del morro shark-nose (bisel oscuro sin reflejo blanco!)
    create_beveled_box(
        "Front_BullBadge_Base",
        center=(0.0, 2.392, 0.484),
        size=(0.064, 0.076, 0.004),
        collection=col,
        mat=mats["carbon_satin"],
        rot_euler=(math.radians(-14.5), 0.0, 0.0),
        bevel_width=0.0015,
    )
    create_textured_quad(
        "Front_BullBadge_Crest",
        [
            (+0.030, 2.428, 0.476),
            (-0.030, 2.428, 0.476),
            (-0.030, 2.356, 0.496),
            (+0.030, 2.356, 0.496),
        ],
        col,
        mats["bull_crest"],
    )


# =============================================================================
# 2. FAROS DELANTEROS Y-LED DE PRECISIÓN AUTOMOTRIZ (SIN JAULA DE TUBOS NI BOMBILLAS!)
# =============================================================================
def build_front_headlights(col, mats):
    # A. Carcasa triangular profunda en carbono mate con canales ópticos esculpidos
    cav_grid = []
    for ui in range(4):
        u = ui / 3.0
        row = []
        for vi in range(4):
            v = vi / 3.0
            p_top = np.array([S.lerp(0.425, 0.855, u), S.lerp(2.265, 1.955, u), S.lerp(0.435, 0.585, u)])
            p_bot = np.array([S.lerp(0.425, 0.915, u), S.lerp(2.265, 2.155, u), S.lerp(0.435, 0.235, u)])
            pt = p_top * (1.0 - v) + p_bot * v
            pt[1] -= 0.025 * math.sin(u * math.pi) * math.sin(v * math.pi)
            row.append(pt)
        cav_grid.append(row)

    create_patch_from_grid(
        "Headlight_InnerHousing_Carbon",
        cav_grid,
        col,
        mat=mats["dark_cavity"],
        mirror_x=True,
        mirror_clip=False,
        subsurf=0,
        solidify=0.008,
    )

    # B. FIRMA LUMÍNICA Y-LED EN LÁMINA PRISMÁTICA FINA (8 mm perfil rectangular afilado, cero tubos redondos!)
    # Calibrada directamente sobre calibrated_front_grid.png (step_97_shot_3.png)!
    v_y = np.array([0.818, 2.265, 0.402])
    arm_upper = S.catmull_rom_chain([v_y, (0.848, 2.165, 0.495), (0.868, 2.025, 0.585)], 10)
    arm_lower = S.catmull_rom_chain([v_y, (0.882, 2.262, 0.318), (0.935, 2.255, 0.232)], 10)
    arm_inner = S.catmull_rom_chain([v_y, (0.645, 2.325, 0.415), (0.462, 2.362, 0.424)], 10)

    for tag, pts in [("Upper", arm_upper), ("Lower", arm_lower), ("Inner", arm_inner)]:
        # Canal reflector oscuro mecanizado rodeando la lámina acrílica LED
        refl_pts = [(p[0] - 0.002, p[1] - 0.010, p[2]) for p in pts]
        _create_flat_led_blade(f"Headlight_DRL_ReflectorChannel_{tag}", refl_pts, half_w=0.0115, depth_y=0.022, col=col, mat=mats["dark_cavity"], mirror_x=True)
        # Lámina emisiva LED ultra-nítida (5.5 mm de grosor real!)
        _create_flat_led_blade(f"Headlight_DRL_AcrylicBlade_{tag}", pts, half_w=0.0052, depth_y=0.012, col=col, mat=mats["led_drl"], mirror_x=True)

    # C. MÓDULO ÓPTICO MATRICIAL INTERNO EMPOTRADO BAJO LA CEJA (sin bolas blancas sueltas!)
    # Máscara angular negra de aluminio anodizado albergando dos proyectores rectangulares ahumados
    for side in (1, -1):
        stag = "R" if side > 0 else "L"
        # Máscara óptica escalonada de carbono satinado bajo la ceja del faro
        create_beveled_box(
            f"Headlight_MatrixMask_{stag}",
            center=(side * 0.725, 2.135, 0.492),
            size=(0.245, 0.065, 0.058),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(math.radians(6.0), 0.0, side * math.radians(-24.0)),
            bevel_width=0.006,
        )
        # Dos módulos ópticos LED Matrix profundos (carcasa anodizada + aro metálico satinado + lente óptica azulada!)
        for pidx, (px, py, pz) in enumerate([(0.778, 2.138, 0.506), (0.692, 2.178, 0.486)]):
            create_beveled_box(
                f"Headlight_MatrixShroud_{stag}_{pidx + 1}",
                center=(side * px, py, pz),
                size=(0.060, 0.036, 0.034),
                collection=col,
                mat=mats["dark_cavity"],
                rot_euler=(math.radians(6.0), 0.0, side * math.radians(-24.0)),
                bevel_width=0.005,
            )
            create_beveled_box(
                f"Headlight_MatrixBezel_{stag}_{pidx + 1}",
                center=(side * px, py + 0.014, pz),
                size=(0.048, 0.010, 0.024),
                collection=col,
                mat=mats["brushed_steel"],
                rot_euler=(math.radians(6.0), 0.0, side * math.radians(-24.0)),
                bevel_width=0.004,
            )
            create_beveled_box(
                f"Headlight_MatrixOpticCore_{stag}_{pidx + 1}",
                center=(side * px, py + 0.018, pz),
                size=(0.034, 0.008, 0.016),
                collection=col,
                mat=mats["projector_optic"],
                rot_euler=(math.radians(6.0), 0.0, side * math.radians(-24.0)),
                bevel_width=0.005,
            )
        # Lamas internas aerodinámicas negras entre el DRL interior y el módulo matricial
        for lidx, zl in enumerate([0.445, 0.464]):
            create_beveled_box(
                f"Headlight_OpticLouver_{stag}_{lidx + 1}",
                center=(side * 0.695, 2.205, zl),
                size=(0.24, 0.040, 0.005),
                collection=col,
                mat=mats["carbon_satin"],
                rot_euler=(0.0, 0.0, side * math.radians(-22.0)),
                bevel_width=0.001,
            )

    # D. Lente exterior de policarbonato transparente esculpida al ras + borde perimetral oscuro (frit)
    lens_grid = []
    for ui in range(5):
        u = ui / 4.0
        row = []
        for vi in range(5):
            v = vi / 4.0
            p_top = np.array([S.lerp(0.435, 0.872, u), S.lerp(2.350, 2.005, u), S.lerp(0.455, 0.600, u)])
            p_bot = np.array([S.lerp(0.435, 0.942, u), S.lerp(2.350, 2.250, u), S.lerp(0.432, 0.225, u)])
            pt = p_top * (1.0 - v) + p_bot * v
            pt[1] += 0.014 * math.sin(u * math.pi) * math.sin(v * math.pi)
            row.append(pt)
        lens_grid.append(row)

    create_patch_from_grid(
        "Headlight_OuterLens_Polycarbonate",
        lens_grid,
        col,
        mat=mats["glass_headlight"],
        crease_border=0.92,
        mirror_x=True,
        mirror_clip=False,
        subsurf=2,
        solidify=0.003,
    )
    # Junta perimetral oculta en el borde interno del faro (sin línea brillante cruzada)
    frit_border = [(p[0], p[1] - 0.008, p[2]) for p in (list(lens_grid[0]) + [r[-1] for r in lens_grid[1:]] + list(reversed(lens_grid[-1][:-1])) + [r[0] for r in reversed(lens_grid[1:-1])])]
    create_swept_tube(
        "Headlight_LensPerimeterSeal",
        frit_border,
        radius_profile=0.0045,
        collection=col,
        mat=mats["dark_cavity"],
        n_ring=8,
        cap_ends=False,
        mirror_x=True,
        subsurf=0,
    )


# =============================================================================
# 3. FALDONES DE CARBONO, ENTRADA LATERAL CURVADA FIEL Y 4 BRANQUIAS DEL V12
# =============================================================================
def build_side_aero_and_louvers(col, mats):
    # A. Faldones laterales de carbono 2x2 calibrados a la altura real de c1_Ortho_Side_Overlay (Z=0.128 m!)
    sk_ys = [0.98, 0.55, 0.10, -0.35, -0.74, -0.96]
    sk_secs = []
    for i, y in enumerate(sk_ys):
        t = i / (len(sk_ys) - 1)
        x_in = 0.82
        x_out = S.lerp(0.950, 1.012, t ** 1.2)
        z_bot = S.lerp(0.128, 0.136, t)
        z_top = S.lerp(0.212, 0.238, t) + (0.140 if i == len(sk_ys) - 1 else (0.042 if i == len(sk_ys) - 2 else 0.0))
        sk_secs.append([
            (x_in, y, z_bot),
            (x_out, y, z_bot),
            (x_out + 0.007, y, z_bot + 0.030),
            (x_out - 0.012, y, z_top),
            (x_in, y, z_top - 0.02),
        ])

    create_lofted_solid(
        "Aero_SideSkirt_Carbon",
        sk_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.88,
        mirror_x=True,
        subsurf=1,
    )

    # Sobrio hilo rojo en la arista superior del faldón lateral
    sk_red_pts = [
        (
            S.lerp(0.952, 1.006, k / 9.0),
            S.lerp(0.92, -0.92, k / 9.0),
            S.lerp(0.208, 0.230, k / 9.0) + (0.110 if k == 9 else (0.032 if k == 8 else 0.0)),
        )
        for k in range(10)
    ]
    create_swept_tube(
        "Accent_SideSkirt_RedLine",
        sk_red_pts,
        radius_profile=0.0036,
        collection=col,
        mat=mats["paint_red"],
        n_ring=8,
        mirror_x=True,
        subsurf=1,
    )

    # B. ENTRADA LATERAL EN Y CURVADA Y INTEGRADA (fiel a step_90_shot_2 — cero cuña triangular tosca!)
    # Marco fino en carbono satinado envolviendo el borde anterior de la boca lateral y fundiéndose en la cavidad
    chev_up_a = S.catmull_rom_chain([(0.924, -0.34, 0.562), (0.940, -0.46, 0.675), (0.946, -0.58, 0.755)], 10)
    chev_up_b = S.catmull_rom_chain([(0.896, -0.39, 0.548), (0.870, -0.50, 0.640), (0.855, -0.62, 0.725)], 10)
    chev_lo_a = S.catmull_rom_chain([(0.924, -0.34, 0.548), (0.942, -0.46, 0.390), (0.952, -0.58, 0.242)], 10)
    chev_lo_b = S.catmull_rom_chain([(0.896, -0.39, 0.542), (0.865, -0.51, 0.395), (0.848, -0.63, 0.248)], 10)

    for tag, ca, cb in [("Upper", chev_up_a, chev_up_b), ("Lower", chev_lo_a, chev_lo_b)]:
        mid = [(a + b) * 0.5 + np.array([0.004, 0.0, 0.0]) for a, b in zip(ca, cb)]
        create_patch_from_grid(
            f"Aero_SideIntake_FrameCarbon_{tag}",
            [ca, mid, cb],
            col,
            mat=mats["carbon_gloss"],
            crease_u={0: 0.85, 2: 0.80},
            crease_v={0: 0.85, -1: 0.80},
            mirror_x=True,
            mirror_clip=False,
            subsurf=2,
            solidify=0.012,
        )

    # Aletas de intercooler oscuras empotradas en la profundidad de la toma lateral
    for side in (1, -1):
        stag = "R" if side > 0 else "L"
        for r_i in range(7):
            z_fin = 0.27 + r_i * 0.068
            create_beveled_box(
                f"SideIntake_RadiatorFin_{stag}_{r_i + 1}",
                center=(side * 0.71, -0.68, z_fin),
                size=(0.15, 0.22, 0.008),
                collection=col,
                mat=mats["dark_cavity"],
                rot_euler=(0.0, 0.0, side * math.radians(-18.0)),
                bevel_width=0.001,
            )

    # Toma de refrigeración superior en el hombro (integrada a ras tras el pilar C)
    upper_duct_pts = [
        (0.910, -0.52, 0.805),
        (0.902, -0.76, 0.862),
        (0.916, -0.79, 0.818),
        (0.922, -0.56, 0.770),
    ]
    create_extruded_profile(
        "Aero_UpperShoulder_DuctCarbon",
        upper_duct_pts,
        (-0.036, 0.0, 0.0),
        col,
        mat=mats["carbon_satin"],
        bevel_width=0.0025,
        subsurf=1,
        mirror_x=True,
    )

    # C. 4 BRANQUIAS SIMÉTRICAS DE EXTRACCIÓN DEL V12 A CADA LADO DEL CONTRAFUERTE
    c_butt = S.catmull_rom_chain(S.BUTTRESS_OUTER_RIDGE_PTS, 16)
    spine_secs = []
    for j in range(1, 13):
        p = c_butt[j]
        spine_secs.append([
            (p[0] - 0.010, p[1], p[2] - 0.006),
            (p[0] - 0.175, p[1], p[2] - 0.042),
            (p[0] - 0.178, p[1], p[2] - 0.072),
            (p[0] - 0.012, p[1], p[2] - 0.034),
        ])
    create_lofted_solid(
        "EngineBay_LouverSpine_Carbon",
        spine_secs,
        col,
        mat=mats["carbon_satin"],
        closed_ring=True,
        cap_ends=True,
        mirror_x=True,
        subsurf=1,
    )
    for side in (1, -1):
        stag = "R" if side > 0 else "L"
        for idx in range(4):
            y_l = -0.88 - idx * 0.245
            p_b = S.eval_curve_by_y(c_butt, y_l)
            lx = side * (p_b[0] - 0.095)
            lz = p_b[2] - 0.024
            create_beveled_box(
                f"EngineBay_LouverSlot_{stag}_{idx + 1}",
                center=(lx, y_l, lz - 0.012),
                size=(0.132, 0.155, 0.018),
                collection=col,
                mat=mats["dark_cavity"],
                rot_euler=(math.radians(10.5), side * math.radians(-13.0), side * math.radians(-10.0)),
                bevel_width=0.002,
            )
            create_beveled_box(
                f"EngineBay_LouverFin_{stag}_{idx + 1}",
                center=(lx, y_l + 0.032, lz + 0.004),
                size=(0.142, 0.084, 0.012),
                collection=col,
                mat=mats["carbon_gloss"],
                rot_euler=(math.radians(18.0), side * math.radians(-13.0), side * math.radians(-10.0)),
                bevel_width=0.002,
            )


# =============================================================================
# 4. ALERÓN TRASERO FIJO DE DOBLE PLANO SÓLIDO Y BIEN ANCLADO DETRÁS DEL V12!
# =============================================================================
def build_rear_double_plane_wing(col, mats):
    """
    Alerón fijo de doble plano (biplano ranurado en tercios exteriores) con Gurney flap,
    espesor aerodinámico NACA realista (28 mm) y doble pilar inferior anclado sobre
    zócalos estructurales de carbono en la cubierta trasera (Y = -2.00..-2.22, DETRÁS del V12!).
    """
    def airfoil_section(x, y_le, z_le, chord, thick, angle_deg, gurney_h=0.0):
        ang = math.radians(angle_deg)
        ca, sa = math.cos(ang), math.sin(ang)
        us_top = [0.0, 0.12, 0.30, 0.55, 0.80, 1.0]
        pts = []
        for u in us_top:
            yt = -u * chord
            zt = thick * (0.48 * math.sin(u * math.pi) - 0.10 * (u ** 2))
            if u == 1.0 and gurney_h > 0.0:
                pts.append((x, y_le + yt * ca - zt * sa, z_le + yt * sa + zt * ca))
                pts.append((x, y_le + yt * ca - (zt + gurney_h) * sa, z_le + yt * sa + (zt + gurney_h) * ca))
                pts.append((x, y_le + (yt - 0.009) * ca - (zt + gurney_h) * sa, z_le + (yt - 0.009) * sa + (zt + gurney_h) * ca))
            else:
                pts.append((x, y_le + yt * ca - zt * sa, z_le + yt * sa + zt * ca))
        for u in reversed(us_top[:-1]):
            yt = -u * chord
            zb = -thick * (0.82 * math.sin(u * math.pi) + 0.14 * math.sin(u * math.pi * 0.5))
            pts.append((x, y_le + yt * ca - zb * sa, z_le + yt * sa + zb * ca))
        return pts

    # Plano principal superior calibrado al milímetro sobre c2_Ortho_Side_Overlay (+8 cm adelante, +26 mm arriba!)
    xs_upper = [0.0, 0.15, 0.32, 0.395, 0.445, 0.495, 0.62, 0.76, 0.855, 0.888]
    upper_secs = []
    for x in xs_upper:
        step_t = S.smoothstep(0.390, 0.495, x)
        z_le = 1.168 + 0.044 * step_t - 0.018 * max(0.0, (x - 0.68) / 0.208) ** 1.5
        y_le = -1.845 + 0.035 * step_t - 0.024 * (x / 0.888) ** 2
        chord = 0.274 - 0.020 * step_t - 0.018 * (x / 0.888) ** 2
        thick = 0.030 if x < 0.85 else 0.022
        upper_secs.append(airfoil_section(x, y_le, z_le, chord, thick, angle_deg=6.4, gurney_h=0.016))

    create_lofted_solid(
        "Aero_RearWing_UpperPlane_Carbon",
        upper_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.90,
        mirror_x=True,
        subsurf=2,
    )

    # Hilo fino Rosso SV en el labio trasero del Gurney Flap
    gurney_red_pts = []
    for x in xs_upper:
        step_t = S.smoothstep(0.390, 0.495, x)
        z_le = 1.168 + 0.044 * step_t - 0.018 * max(0.0, (x - 0.68) / 0.208) ** 1.5
        y_le = -1.845 + 0.035 * step_t - 0.024 * (x / 0.888) ** 2
        chord = 0.274 - 0.020 * step_t - 0.018 * (x / 0.888) ** 2
        ang = math.radians(6.4)
        gurney_red_pts.append((x, y_le - chord * math.cos(ang) - 0.009, z_le - chord * math.sin(ang) + 0.016))
    create_swept_tube(
        "Accent_RearWing_GurneyRedLine",
        gurney_red_pts,
        radius_profile=0.0038,
        collection=col,
        mat=mats["paint_red"],
        n_ring=8,
        mirror_x=True,
        subsurf=1,
    )

    # Plano secundario inferior ranurado en los tercios exteriores (ranuras biplano nítidas!)
    xs_lower = [0.412, 0.465, 0.56, 0.69, 0.81, 0.885]
    lower_secs = []
    for x in xs_lower:
        t = (x - 0.412) / (0.885 - 0.412)
        z_le = 1.150 - 0.010 * math.sin(t * math.pi) - 0.008 * t
        y_le = -1.870 - 0.012 * t
        chord = 0.190 - 0.020 * t
        lower_secs.append(airfoil_section(x, y_le, z_le, chord, 0.020, angle_deg=4.5, gurney_h=0.0))

    create_lofted_solid(
        "Aero_RearWing_LowerBiplane_Carbon",
        lower_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.88,
        mirror_x=True,
        subsurf=2,
    )

    # Endplates exteriores sólidos con labio inferior caído
    ep_pts = [
        (0.888, -1.825, 1.206),
        (0.888, -2.155, 1.170),
        (0.900, -2.175, 1.084),
        (0.892, -2.025, 1.100),
        (0.878, -1.845, 1.132),
    ]
    create_extruded_profile(
        "Aero_RearWing_Endplate",
        ep_pts,
        (-0.022, 0.0, 0.0),
        col,
        mat=mats["carbon_gloss"],
        bevel_width=0.0025,
        subsurf=1,
        mirror_x=True,
    )

    # Zócalos estructurales de anclaje en la cubierta trasera (Y = -1.89..-2.09, DETRÁS del vano motor V12!)
    create_beveled_box(
        "Aero_RearWing_DeckMountPlinth",
        center=(0.402, -1.985, 0.856),
        size=(0.068, 0.220, 0.036),
        collection=col,
        mat=mats["carbon_gloss"],
        bevel_width=0.008,
        mirror_x=True,
    )

    # Doble pilar inferior perfilado en NACA anclado sólidamente desde el zócalo trasero hasta el alerón!
    pylon_secs = []
    for k in range(7):
        t = k / 6.0
        x = S.lerp(0.402, 0.432, t)
        y_f = S.lerp(-1.885, -1.870, t)
        y_b = S.lerp(-2.085, -2.095, t)
        z = S.lerp(0.862, 1.174, t)
        hw = 0.020 + 0.012 * ((2.0 * t - 1.0) ** 4)
        pylon_secs.append([
            (x, y_f, z),
            (x + hw, (y_f + y_b) * 0.48, z),
            (x, y_b, z),
            (x - hw, (y_f + y_b) * 0.48, z),
        ])

    create_lofted_solid(
        "Aero_RearWing_TwinPylon",
        pylon_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.86,
        mirror_x=True,
        subsurf=2,
    )


# =============================================================================
# 5. ESCAPES HEXAGONALES ANCHOS SV, PILOTOS Y-LED, DIFUSOR VENTURI CONTINUO E INSIGNIAS
# =============================================================================
def build_rear_exhausts_lights_diffuser(col, mats):
    # A. ESCAPES HEXAGONALES ALTOS DOBLES FIELES AL SV (calibrated_rear_grid.png!)
    # Dos grandes bocas hexagonales ensanchadas de titanio-bronce con cámara interna hexagonal oscurecida
    ex_cx, ex_cz = 0.215, 0.695
    hw, hh = 0.168, 0.074

    def hex_ring(cx, y, cz, sx, sz):
        return [
            (cx - sx * 0.62, y, cz + sz),
            (cx + sx * 0.62, y, cz + sz),
            (cx + sx, y, cz),
            (cx + sx * 0.62, y, cz - sz),
            (cx - sx * 0.62, y, cz - sz),
            (cx - sx, y, cz),
        ]

    # Collar envolvente hexagonal ABIERTO (calibrado +5 cm adelante con la zaga oficial!)
    shroud_secs = [
        hex_ring(ex_cx, -2.18, ex_cz, hw * 1.18, hh * 1.24),
        hex_ring(ex_cx, -2.27, ex_cz + 0.004, hw * 1.12, hh * 1.16),
        hex_ring(ex_cx, -2.27, ex_cz + 0.004, hw * 0.99, hh * 0.99),
        hex_ring(ex_cx, -2.18, ex_cz, hw * 0.96, hh * 0.96),
    ]
    create_lofted_solid(
        "Rear_Exhaust_CarbonCollar",
        shroud_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=False,
        crease_rings={1: 0.88, 2: 0.88},
        mirror_x=True,
        subsurf=1,
    )

    # Boca hexagonal exterior afilada de titanio con doble chaflán real y garganta profunda ABIERTA!
    outer_secs = [
        hex_ring(ex_cx, -2.15, ex_cz, hw * 0.96, hh * 0.96),
        hex_ring(ex_cx, -2.302, ex_cz + 0.006, hw, hh),
        hex_ring(ex_cx, -2.318, ex_cz + 0.008, hw * 0.93, hh * 0.89),
        hex_ring(ex_cx, -2.295, ex_cz + 0.004, hw * 0.84, hh * 0.77),
        hex_ring(ex_cx, -2.10, ex_cz, hw * 0.78, hh * 0.70),
    ]
    create_lofted_solid(
        "Rear_Exhaust_HexOutlet_Titanium",
        outer_secs,
        col,
        mat=mats["titanium_exhaust"],
        closed_ring=True,
        cap_ends=False,
        crease_rings={1: 0.92, 2: 0.94, 3: 0.88},
        mirror_x=True,
        subsurf=1,
    )

    # Dos salidas internas hexagonales metálicas oscurecidas y HUECAS dentro de cada boca hexagonal!
    for dx in (-0.066, +0.066):
        px = ex_cx + dx
        in_secs = [
            hex_ring(px, -2.10, ex_cz + 0.003, 0.056, 0.048),
            hex_ring(px, -2.282, ex_cz + 0.006, 0.055, 0.047),
            hex_ring(px, -2.288, ex_cz + 0.006, 0.048, 0.040),
            hex_ring(px, -2.10, ex_cz + 0.003, 0.046, 0.038),
        ]
        create_lofted_solid(
            f"Rear_Exhaust_InnerHexPipe_{'In' if dx < 0 else 'Out'}",
            in_secs,
            col,
            mat=mats["titanium_exhaust"],
            closed_ring=True,
            cap_ends=False,
            crease_rings={1: 0.90, 2: 0.90},
            mirror_x=True,
            subsurf=1,
        )
        cap_hex = hex_ring(px, -2.12, ex_cz + 0.003, 0.045, 0.037)
        create_extruded_profile(
            f"Rear_Exhaust_DeepThroatBack_{'In' if dx < 0 else 'Out'}",
            cap_hex,
            (0.0, 0.02, 0.0),
            col,
            mat=mats["exhaust_inner"],
            bevel_width=0.0,
            subsurf=0,
            mirror_x=True,
        )

    # B. PILOTOS TRASEROS HORIZONTALES EN Y EN LÁMINA ÓPTICA PRISMÁTICA FINA
    v_tail = np.array([0.772, -2.238, 0.695])
    t_inner = S.catmull_rom_chain([(0.430, -2.282, 0.695), (0.605, -2.266, 0.695), v_tail], 8)
    t_upper = S.catmull_rom_chain([v_tail, (0.862, -2.208, 0.738), (0.930, -2.172, 0.772)], 8)
    t_lower = S.catmull_rom_chain([v_tail, (0.862, -2.212, 0.655), (0.928, -2.185, 0.620)], 8)

    for tag, pts in [("Inner", t_inner), ("Upper", t_upper), ("Lower", t_lower)]:
        b_pts = [(p[0], p[1] + 0.012, p[2]) for p in pts]
        _create_flat_led_blade(f"Rear_Taillight_Housing_{tag}", b_pts, half_w=0.015, depth_y=0.024, col=col, mat=mats["dark_cavity"], mirror_x=True)
        _create_flat_led_blade(f"Rear_Taillight_LEDBlade_{tag}", pts, half_w=0.0085, depth_y=0.014, col=col, mat=mats["led_tail"], mirror_x=True)

    # C. PUENTE TRASERO DE CARBONO Y DIFUSOR VENTURI CONTINUO DE CANALES AERODINÁMICOS!
    arch_xs = np.linspace(0.0, 0.916, 18)
    arch_secs = []
    for x in arch_xs:
        arch_z = 0.505 if x < 0.32 else S.lerp(0.505, 0.458, min(1.0, (x - 0.32) / 0.14))
        y_b = -2.308 + 0.082 * ((x / 0.916) ** 2.2)
        arch_secs.append([
            (x, y_b, arch_z + 0.026),
            (x, y_b + 0.072, arch_z + 0.030),
            (x, y_b + 0.082, arch_z - 0.024),
            (x, y_b, arch_z - 0.022),
        ])
    create_lofted_solid(
        "Aero_RearBumper_CarbonArch",
        arch_secs,
        col,
        mat=mats["carbon_gloss"],
        closed_ring=True,
        cap_ends=True,
        mirror_x=True,
        subsurf=2,
    )

    # Superficie continua de túneles Venturi del difusor (strictly DEBAJO de la matrícula REVUELTO SV!)
    vent_grid = []
    xs_v = np.linspace(0.0, 0.898, 28)
    for t_y in (0.0, 0.35, 0.70, 1.0):
        row = []
        for x in xs_v:
            y_start = -1.70
            y_end = -2.265 + 0.075 * ((x / 0.898) ** 2.2)
            y = S.lerp(y_start, y_end, t_y)
            z_end = 0.280 if x < 0.34 else S.lerp(0.286, 0.338, min(1.0, (x - 0.34) / 0.30))
            z_ramp = S.lerp(0.132, z_end, t_y ** 1.15)
            dome = 0.022 * t_y * abs(math.sin((x / 0.300) * math.pi)) * (0.35 if x < 0.34 else 1.0)
            row.append(np.array([x, y, z_ramp + dome]))
        vent_grid.append(row)

    create_patch_from_grid(
        "Aero_RearDiffuser_VenturiTunnels_Carbon",
        vent_grid,
        col,
        mat=mats["carbon_gloss"],
        crease_u={0: 0.85, 3: 0.90},
        mirror_x=True,
        mirror_clip=True,
        subsurf=2,
        solidify=0.010,
    )

    # 6 aletas Venturi esculpidas y ahusadas siguiendo la rampa ascendente 20° (calibradas en Y=-2.295!)
    for x_fin, z_top, y_back, tag in [
        (0.350, 0.542, -2.290, "Inner"),
        (0.630, 0.512, -2.270, "Mid"),
        (0.890, 0.472, -2.222, "Outer"),
    ]:
        fin_secs = []
        for t in (0.0, 0.35, 0.72, 1.0):
            y_pos = S.lerp(-1.72, y_back, t)
            z_lo = S.lerp(0.136, 0.282 + (0.042 if tag == "Outer" else 0.0), t ** 1.12)
            z_hi = S.lerp(0.245, z_top, t ** 0.90)
            hw_f = 0.010 if t < 0.8 else 0.007
            fin_secs.append([
                (x_fin - hw_f, y_pos, z_lo),
                (x_fin + hw_f, y_pos, z_lo),
                (x_fin + hw_f * 0.8, y_pos, z_hi),
                (x_fin - hw_f * 0.8, y_pos, z_hi),
            ])
        create_lofted_solid(
            f"Aero_RearDiffuser_VenturiStrake_{tag}",
            fin_secs,
            col,
            mat=mats["carbon_gloss"],
            closed_ring=True,
            cap_ends=True,
            crease_ends=0.88,
            mirror_x=True,
            subsurf=1,
        )
        z_lo_end = 0.282 + (0.042 if tag == "Outer" else 0.0)
        create_swept_tube(
            f"Accent_RearDiffuser_RedTip_{tag}",
            [(x_fin, y_back - 0.002, z_lo_end + 0.006), (x_fin, y_back + 0.004, z_lo_end + 0.098)],
            radius_profile=0.0030,
            collection=col,
            mat=mats["paint_red"],
            n_ring=8,
            mirror_x=True,
            subsurf=0,
        )

    # Reflectores rojos traseros simétricos
    for side in (1, -1):
        create_beveled_box(
            f"Rear_Reflector_Strip_{'R' if side > 0 else 'L'}",
            center=(side * 0.765, -2.256, 0.398),
            size=(0.158, 0.016, 0.020),
            collection=col,
            mat=mats["reflector_red"],
            rot_euler=(0.0, 0.0, side * math.radians(10.0)),
            bevel_width=0.002,
        )

    # D. INSIGNIA TRASERA "Lamborghini" EN CURSIVA REAL (aluminio cepillado fino, ultra-nítida!)
    create_beveled_box(
        "Rear_Lamborghini_Plinth",
        center=(0.0, -2.305, 0.542),
        size=(0.275, 0.018, 0.040),
        collection=col,
        mat=mats["carbon_gloss"],
        bevel_width=0.003,
    )
    create_vector_text_3d(
        "Badge_Lamborghini_RearScript",
        "Lamborghini",
        loc=(0.0, -2.317, 0.542),
        rot_euler=(math.radians(90.0), 0.0, 0.0),
        size=0.036,
        col=col,
        mat=mats["aluminum"],
        font_file="georgiai.ttf",
        extrude=0.0018,
        bevel=0.00022,
        space_character=1.06,
    )

    create_beveled_box(
        "Rear_Plate_Backing",
        center=(0.0, -2.280, 0.382),
        size=(0.470, 0.018, 0.116),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.003,
    )
    create_textured_quad(
        "Rear_Plate_FaceBG",
        [
            (-0.225, -2.291, 0.330),
            (+0.225, -2.291, 0.330),
            (+0.225, -2.291, 0.434),
            (-0.225, -2.291, 0.434),
        ],
        col,
        mats["plate_bg"],
    )
    create_vector_text_3d(
        "Rear_Plate_Text_REVUELTO",
        "REVUELTO",
        loc=(-0.054, -2.294, 0.392),
        rot_euler=(math.radians(90.0), 0.0, 0.0),
        size=0.048,
        col=col,
        mat=mats["white_lettering"],
        font_file="bahnschrift.ttf",
        extrude=0.0012,
        bevel=0.0003,
        space_character=1.08,
    )
    create_vector_text_3d(
        "Rear_Plate_Text_SV",
        "SV",
        loc=(+0.148, -2.294, 0.384),
        rot_euler=(math.radians(90.0), 0.0, 0.0),
        size=0.072,
        col=col,
        mat=mats["paint_red"],
        font_file="bahnschrift.ttf",
        extrude=0.0016,
        bevel=0.0004,
        space_character=1.02,
    )

    # E. INSIGNIA DISCRETA DE FÁBRICA "SV" EN EL ZÓCALO LATERAL DEL FALDÓN (en lugar de pegatina roja gigante!)
    for side in (1, -1):
        tag = "R" if side > 0 else "L"
        create_beveled_box(
            f"Badge_SideSkirt_SVPlaque_{tag}",
            center=(side * 1.002, -0.76, 0.165),
            size=(0.008, 0.115, 0.032),
            collection=col,
            mat=mats["carbon_satin"],
            bevel_width=0.002,
        )
        create_vector_text_3d(
            f"Badge_SideSkirt_SVText_{tag}",
            "SV",
            loc=(side * 1.008, -0.76, 0.165),
            rot_euler=(math.radians(90.0), 0.0, math.radians(-90.0 if side < 0 else 90.0)),
            size=0.025,
            col=col,
            mat=mats["paint_red"],
            font_file="bahnschrift.ttf",
            extrude=0.0010,
            bevel=0.0002,
        )


def build_aero_sv(root_col, mats):
    col = get_or_create_collection("03_Aero_Lights_SV", root_col)
    build_front_aero_omega(col, mats)
    build_front_headlights(col, mats)
    build_side_aero_and_louvers(col, mats)
    build_rear_double_plane_wing(col, mats)
    build_rear_exhausts_lights_diffuser(col, mats)
    return col
