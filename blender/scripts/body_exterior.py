# -*- coding: utf-8 -*-
"""
Carrocería Clase-A exterior v2 del Lamborghini Revuelto SV.
Reconstruida sobre las cotas fotogramétricas exactas (calibrated_side/front/rear_grid):
  - Cuña baja con cabina adelantada (base parabrisas en Y = +1.28 m!)
  - Capó largo shark-nose Y = +2.548 m en NEGRO OBSIDIANA METÁLICO unificado (nunca gris plata!)
  - Techo bajo, largo y plano Z = 1.162 m en NEGRO OBSIDIANA METÁLICO con clearcoat
  - Aletas delanteras bajas (Z_cima = 0.758 m) con paso de rueda ceñido 20" (holgura 21 mm)
  - Aletas traseras musculosas con paso de rueda 21" visiblemente mayor y rampa Venturi 20°!
"""
import math
import bpy
import numpy as np

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_patch_from_grid,
    create_extruded_profile,
    create_lofted_solid,
    create_beveled_box,
)


# =============================================================================
# 1. CAPÓ LARGO SHARK-NOSE EN NEGRO OBSIDIANA METÁLICO + NARIZ INFERIOR
# =============================================================================
def build_bonnet(col, mats):
    n_v = 24
    c_center = S.catmull_rom_chain(S.CENTER_BONNET_PTS, n_v)
    c_edge = S.catmull_rom_chain(S.BONNET_EDGE_PTS, n_v)

    grid = []
    u_fracs = [0.0, 0.22, 0.46, 0.72, 0.90, 1.0]
    for uf in u_fracs:
        row = []
        for j in range(n_v):
            t_long = j / (n_v - 1)
            pc = c_center[j]
            pe = c_edge[j]
            x = pc[0] + (pe[0] - pc[0]) * uf
            y = pc[1] + (pe[1] - pc[1]) * (uf ** 1.08)
            z_lin = pc[2] + (pe[2] - pc[2]) * (uf ** 0.90)
            # Escultura de doble nervadura en V limpia en Negro Obsidiana Metálico
            ridge = 0.011 * math.sin(uf * math.pi) * (0.25 + 0.75 * math.sin(t_long * math.pi))
            if abs(uf - 0.46) < 0.05:
                ridge += 0.010 * (0.20 + 0.80 * t_long)
            row.append(np.array([x, y, z_lin + ridge]))
        grid.append(row)

    # Capó completo en NEGRO OBSIDIANA METÁLICO con clearcoat (coherencia cromática total!)
    bonnet = create_patch_from_grid(
        "Body_Bonnet_ObsidianBlack",
        grid,
        col,
        mat=mats["paint_black"],
        crease_u={2: 0.42, 5: 0.92},
        crease_v={0: 0.95, -1: 0.85},
        flange_depth=0.014,
        flange_sides=('u1', 'v0', 'v1'),
        mirror_x=True,
        mirror_clip=True,
        subsurf=2,
        solidify=0.005,
    )

    # Labio inferior del morro shark-nose (voladizo afilado que cubre el conducto central Omega)
    nose_grid = []
    n_x = 14
    for row_idx in range(4):
        row = []
        for ix in range(n_x):
            ux = ix / (n_x - 1)
            if ux < 0.56:
                f = ux / 0.56
                top_p = c_center[0] * (1.0 - f) + c_edge[0] * f
            else:
                f = (ux - 0.56) / 0.44
                top_p = c_edge[0] * (1.0 - f) + c_edge[2] * f

            offsets = [
                (0.0, +0.002, -0.001),
                (0.0, -0.024, -0.030),
                (0.0, -0.092, -0.068),
                (0.0, -0.155, -0.092),
            ]
            p = top_p + np.array(offsets[row_idx])
            if ix == 0:
                p[0] = 0.0
            row.append(p)
        nose_grid.append(row)

    create_patch_from_grid(
        "Body_Front_SharkNose_Lip",
        nose_grid,
        col,
        mat=mats["paint_black"],
        crease_u={0: 0.92, 1: 0.65},
        mirror_x=True,
        mirror_clip=True,
        subsurf=2,
        solidify=0.006,
    )

    # Torpedo / Cowl en fibra de carbono satinada en la base adelantada del parabrisas (Y=+1.28 m)
    cowl_grid = []
    for k in range(3):
        row = []
        for ix in range(12):
            u = ix / 11.0
            x = u * 0.765
            y = 1.295 - 0.045 * (u ** 1.4) - k * 0.042
            z = 0.758 + 0.018 * (u ** 1.2) + (0.010 if k == 2 else -0.008 * k)
            row.append(np.array([x, y, z]))
        cowl_grid.append(row)
    create_patch_from_grid(
        "Body_Windshield_Cowl_Carbon",
        cowl_grid,
        col,
        mat=mats["carbon_satin"],
        crease_u={0: 0.8, 2: 0.8},
        mirror_x=True,
        mirror_clip=True,
        subsurf=1,
        solidify=0.005,
    )
    return bonnet


# =============================================================================
# 2. ALETAS DELANTERAS BAJAS Y AFILADAS (PASO DE RUEDA 20" CEÑIDO!)
# =============================================================================
def build_front_fenders(col, mats):
    yc = S.Y_FRONT_AXLE
    zc = S.Z_AXLE_F
    r_arch = S.ARCH_RAD_F  # 0.3678 m -> arco ceñido Z_top = 0.710 m!

    n_ang = 30
    angles = np.linspace(math.radians(-18.0), math.radians(198.0), n_ang)
    c_bonnet = S.catmull_rom_chain(S.BONNET_EDGE_PTS, 52)
    c_crest = S.catmull_rom_chain(S.FRONT_FENDER_CREST_PTS, 52)

    grid = [[] for _ in range(6)]
    for ang in angles:
        ya = yc + r_arch * math.cos(ang)
        za = zc + r_arch * math.sin(ang)
        ang_deg = math.degrees(ang)
        # Ancho frontal elegante (~1.99 m, ligeramente más estrecho que las caderas traseras 2.038 m!)
        flare_x = 0.986 + 0.010 * math.sin(max(0.0, min(math.pi, ang)))

        p0 = np.array([flare_x - 0.036, ya, za - 0.004])
        p1 = np.array([flare_x, ya, za])

        if ang_deg < 44.0:
            t = (ang_deg - (-18.0)) / (44.0 - (-18.0))
            if t < 0.60:
                tf = t / 0.60
                # Flanco delantero barriendo suavemente hacia la esquina del faro y el splitter
                p4 = np.array([
                    S.lerp(0.962, 0.918, tf),
                    S.lerp(2.260, 2.100, tf),
                    S.lerp(0.205, 0.530, tf),
                ])
                p5 = np.array([
                    S.lerp(0.935, 0.858, tf),
                    S.lerp(2.305, 2.165, tf),
                    S.lerp(0.200, 0.538, tf),
                ])
            else:
                tf = (t - 0.60) / 0.40
                p4 = np.array([
                    S.lerp(0.918, 0.908, tf),
                    S.lerp(2.100, 1.950, tf),
                    S.lerp(0.530, 0.652, tf),
                ])
                p5 = np.array([
                    S.lerp(0.858, 0.585, tf),
                    S.lerp(2.165, 1.970, tf),
                    S.lerp(0.538, 0.610, tf),
                ])
        elif ang_deg <= 138.0:
            t = (ang_deg - 44.0) / (138.0 - 44.0)
            y_target = S.lerp(1.950, 1.150, t)
            pc_cr = S.eval_curve_by_y(c_crest, y_target)
            pc_bn = S.eval_curve_by_y(c_bonnet, max(1.26, y_target))
            p4 = pc_cr
            p5 = np.array([pc_bn[0] + 0.004, pc_bn[1], pc_bn[2] + 0.002])
        else:
            # Transición tangente y continua al corte de puerta (Y=+0.978, al ras exacto con Door_OuterSkin!)
            t = (ang_deg - 138.0) / (198.0 - 138.0)
            # Curva X coincidente con el perfil delantero de la puerta (0.928 arriba -> 0.954 hombro -> 0.924 abajo)
            x_door_edge = 0.928 + 0.026 * math.sin(t * math.pi)
            p4 = np.array([
                x_door_edge,
                S.lerp(0.992, 0.968, t),
                S.lerp(0.742, 0.214, t),
            ])
            p5 = np.array([
                x_door_edge - 0.018,
                S.lerp(0.985, 0.962, t),
                S.lerp(0.740, 0.212, t),
            ])

        p2 = p1 * 0.72 + p4 * 0.28 + np.array([0.012, 0.0, 0.005])
        p3 = p1 * 0.36 + p4 * 0.64 + np.array([0.013, 0.0, 0.007])
        for ri, pt in enumerate((p0, p1, p2, p3, p4, p5)):
            grid[ri].append(pt)

    create_patch_from_grid(
        "Body_Front_Fender",
        grid,
        col,
        mat=mats["paint_black"],
        crease_u={1: 0.90, 4: 0.56, 5: 0.85},
        crease_v={0: 0.85, -1: 0.85},
        mirror_x=True,
        mirror_clip=False,
        subsurf=2,
        solidify=0.004,
    )

    # Ceja superior del faro fundida con continuidad tangente a la aleta y al capó (cero escalón!)
    brow_grid = []
    n_b = 12
    for row_i in range(5):
        u = row_i / 4.0
        row = []
        for j in range(n_b):
            t = j / (n_b - 1)
            y_in = S.lerp(2.320, 1.965, t)
            p_in = S.eval_curve_by_y(c_bonnet, y_in)
            p_inner = np.array([p_in[0] + 0.004, p_in[1], p_in[2] + 0.001])
            p_outer = np.array([
                S.lerp(0.858, 0.908, t),
                S.lerp(2.165, 1.950, t),
                S.lerp(0.538, 0.652, t),
            ])
            pt = p_inner * (1.0 - u) + p_outer * u
            # Abombamiento centrado que vuelve a 0 en u=0 y u=1 para continuidad C1 exacta en la aleta!
            pt[2] += 0.008 * math.sin(u * math.pi) * (0.30 + 0.70 * t)
            row.append(pt)
        brow_grid.append(row)

    create_patch_from_grid(
        "Body_Front_Headlight_Brow",
        brow_grid,
        col,
        mat=mats["paint_black"],
        crease_u={0: 0.72, 4: 0.12},
        crease_v={0: 0.85},
        mirror_x=True,
        mirror_clip=False,
        subsurf=2,
        solidify=0.004,
    )

    # Carena trapezoidal inferior de carbono brillante oscuro detrás de la rueda delantera (integrada sin reflejo gris!)
    create_extruded_profile(
        "Aero_FrontWheel_TrailingFairing_Carbon",
        [
            (0.952, 1.028, 0.205),
            (0.938, 1.000, 0.485),
            (0.922, 0.945, 0.460),
            (0.928, 0.725, 0.136),
            (0.956, 1.005, 0.136),
        ],
        (-0.024, 0.0, 0.0),
        col,
        mat=mats["carbon_gloss"],
        bevel_width=0.003,
        subsurf=1,
        mirror_x=True,
    )

    # Paso de rueda delantero interior
    liner_grid = []
    liner_angs = np.linspace(math.radians(-20.0), math.radians(200.0), 24)
    for x_in in (0.56, 0.78, 0.952):
        row = [np.array([x_in, yc + (r_arch - 0.004) * math.cos(a), zc + (r_arch - 0.004) * math.sin(a)]) for a in liner_angs]
        liner_grid.append(row)
    create_patch_from_grid(
        "Chassis_WheelWell_Front",
        liner_grid,
        col,
        mat=mats["dark_cavity"],
        mirror_x=True,
        mirror_clip=False,
        subsurf=1,
        solidify=0.004,
    )


# =============================================================================
# 3. TECHO BAJO EN NEGRO OBSIDIANA METÁLICO, PILARES A Y CONTRAFUERTES
# =============================================================================
def build_roof_and_buttresses(col, mats):
    n_v = 16
    c_mid = S.catmull_rom_chain(S.CENTER_ROOF_PTS, n_v)
    c_rail = S.catmull_rom_chain(S.ROOF_RAIL_PTS[3:], n_v)

    roof_grid = []
    for uf in (0.0, 0.25, 0.52, 0.78, 0.92, 1.0):
        row = []
        for j in range(n_v):
            pm = c_mid[j]
            pr = c_rail[j]
            x = pr[0] * uf
            y = pm[1] * (1.0 - uf) + pr[1] * uf
            z = pm[2] * (1.0 - uf * uf) + pr[2] * (uf * uf)
            # Sutil doble canal longitudinal en el techo (carácter Lamborghini!)
            channel = -0.006 * math.exp(-((uf - 0.62) / 0.16) ** 2)
            row.append(np.array([x, y, z + channel]))
        roof_grid.append(row)

    # Techo completo en NEGRO OBSIDIANA METÁLICO con clearcoat (coherente con capó y carrocería!)
    create_patch_from_grid(
        "Body_Roof_Panel_ObsidianBlack",
        roof_grid,
        col,
        mat=mats["paint_black"],
        crease_u={4: 0.72, 5: 0.90},
        crease_v={0: 0.85, -1: 0.85},
        mirror_x=True,
        mirror_clip=True,
        subsurf=2,
        solidify=0.006,
    )

    # Pilar A ultra-inclinado + riel lateral del techo
    ap_pts = S.catmull_rom_chain(S.ROOF_RAIL_PTS, 20)
    sections = []
    for i, p in enumerate(ap_pts):
        t = i / (len(ap_pts) - 1)
        w_out = 0.020 if t < 0.5 else 0.024
        h_in = 0.028
        sections.append([
            (p[0] + 0.008, p[1], p[2] + 0.003),
            (p[0] - 0.022, p[1] + 0.008, p[2] + 0.004),
            (p[0] - 0.032, p[1] - 0.015, p[2] - h_in),
            (p[0] + w_out * 0.6, p[1] - 0.012, p[2] - h_in * 0.95),
        ])
    create_lofted_solid(
        "Body_APillar_RoofRail",
        sections,
        col,
        mat=mats["paint_black"],
        closed_ring=True,
        cap_ends=True,
        mirror_x=True,
        subsurf=1,
    )

    # Contrafuertes traseros (Flying Buttresses) en Negro Obsidiana Metálico tendidos hasta la zaga!
    n_b = 20
    c_top = S.catmull_rom_chain(S.BUTTRESS_OUTER_RIDGE_PTS, n_b)
    c_haunch = S.catmull_rom_chain(S.REAR_HAUNCH_CREST_PTS, n_b)
    butt_grid = []
    for row_i in range(5):
        row = []
        for j in range(n_b):
            pt = c_top[j]
            ph = c_haunch[j]
            if row_i == 0:
                p = np.array([pt[0] - 0.088, pt[1], pt[2] - 0.016])
            elif row_i == 1:
                p = np.array([pt[0], pt[1], pt[2] + 0.003])
            elif row_i == 2:
                p = pt * 0.68 + ph * 0.32 + np.array([0.006, 0.0, 0.007])
            elif row_i == 3:
                p = pt * 0.32 + ph * 0.68 + np.array([0.008, 0.0, 0.005])
            else:
                p = np.array([ph[0] - 0.004, ph[1], ph[2] - 0.002])
            row.append(p)
        butt_grid.append(row)

    create_patch_from_grid(
        "Body_Flying_Buttress",
        butt_grid,
        col,
        mat=mats["paint_black"],
        crease_u={0: 0.85, 1: 0.88, 4: 0.55},
        crease_v={0: 0.85, -1: 0.85},
        mirror_x=True,
        mirror_clip=False,
        subsurf=2,
        solidify=0.005,
    )

    # Fino hilo rojo sobrio en la arista superior del pilar A y contrafuerte (estilo oficial SV!)
    stripe_pts = S.catmull_rom_chain(S.ROOF_RAIL_PTS[1:] + S.BUTTRESS_OUTER_RIDGE_PTS[1:], 34)
    stripe_secs = [
        [
            (p[0] + 0.001, p[1], p[2] + 0.005),
            (p[0] + 0.007, p[1], p[2] + 0.003),
            (p[0] + 0.006, p[1], p[2] - 0.002),
            (p[0] - 0.001, p[1], p[2] - 0.001),
        ]
        for p in stripe_pts
    ]
    create_lofted_solid(
        "Accent_RoofButtress_RedLine",
        stripe_secs,
        col,
        mat=mats["paint_red"],
        closed_ring=True,
        cap_ends=True,
        mirror_x=True,
        subsurf=1,
    )


# =============================================================================
# 4. ALETAS TRASERAS MUSCULOSAS (PASO 21" MAYOR + RAMPA TRASERA VENTURI 20°!)
# =============================================================================
def build_rear_quarter_haunches(col, mats):
    yc = S.Y_REAR_AXLE
    zc = S.Z_AXLE_R
    r_arch = S.ARCH_RAD_R  # 0.3952 m -> arco 21" claramente mayor que el delantero 20"!

    n_ang = 30
    angles = np.linspace(math.radians(-16.0), math.radians(196.0), n_ang)
    c_haunch = S.catmull_rom_chain(S.REAR_HAUNCH_CREST_PTS, 52)
    c_butt = S.catmull_rom_chain(S.BUTTRESS_OUTER_RIDGE_PTS, 52)

    grid = [[] for _ in range(6)]
    for ang in angles:
        ya = yc + r_arch * math.cos(ang)
        za = zc + r_arch * math.sin(ang)
        ang_deg = math.degrees(ang)
        # Anchura trasera oficial = 2.038 m -> X = 1.019 m!
        flare_x = 1.012 + 0.011 * math.sin(max(0.0, min(math.pi, ang)))

        p0 = np.array([flare_x - 0.042, ya, za - 0.004])
        p1 = np.array([flare_x, ya, za])

        if ang_deg < 44.0:
            t = (ang_deg - (-16.0)) / (44.0 - (-16.0))
            p4 = np.array([
                S.lerp(0.985, 0.935, t),
                S.lerp(-0.900, -0.520, t),
                S.lerp(0.240, 0.840, t),
            ])
            p5 = np.array([
                S.lerp(0.750, 0.785, t),
                S.lerp(-0.840, -0.500, t),
                S.lerp(0.245, 0.832, t),
            ])
        elif ang_deg <= 145.0:
            t = (ang_deg - 44.0) / (145.0 - 44.0)
            y_t = S.lerp(-0.520, -2.195, t)
            ph = S.eval_curve_by_y(c_haunch, y_t)
            pb = S.eval_curve_by_y(c_butt, min(-0.70, y_t))
            p4 = ph
            p5 = ph * 0.78 + pb * 0.22
        else:
            # Esquina trasera compacta y suave hacia el difusor Venturi (sin arista especular dura en Render C!)
            t = (ang_deg - 145.0) / (196.0 - 145.0)
            p4 = np.array([
                S.lerp(0.910, 0.935, t),
                S.lerp(-2.205, -2.238, t),
                S.lerp(0.836, 0.435, t),
            ])
            p5 = np.array([
                S.lerp(0.865, 0.905, t),
                S.lerp(-2.240, -2.262, t),
                S.lerp(0.826, 0.430, t),
            ])

        bulge = 0.020 if 35.0 <= ang_deg <= 155.0 else 0.008
        p2 = p1 * 0.70 + p4 * 0.30 + np.array([bulge, 0.0, 0.008])
        p3 = p1 * 0.34 + p4 * 0.66 + np.array([bulge * 1.05, 0.0, 0.013])
        for ri, pt in enumerate((p0, p1, p2, p3, p4, p5)):
            grid[ri].append(pt)

    create_patch_from_grid(
        "Body_Rear_Quarter_Haunch",
        grid,
        col,
        mat=mats["paint_black"],
        crease_u={1: 0.90, 4: 0.50, 5: 0.35},
        crease_v={0: 0.80, -1: 0.32},
        mirror_x=True,
        mirror_clip=False,
        subsurf=2,
        solidify=0.005,
    )

    # Vela del pilar B/C fundida tangencialmente entre el contrafuerte y el hombro (reflejo continuo en Render B!)
    b_sail_grid = []
    for ui in range(5):
        u = ui / 4.0
        row = []
        for vi in range(6):
            v = vi / 5.0
            p_top = np.array([S.lerp(0.576, 0.625, v), S.lerp(-0.62, -0.96, v), S.lerp(1.116, 1.064, v)])
            p_bot = np.array([S.lerp(0.914, 0.960, v), S.lerp(-0.42, -0.82, v), S.lerp(0.844, 0.888, v)])
            pt = p_top * (1.0 - u) + p_bot * u
            pt[0] += 0.009 * math.sin(u * math.pi)
            pt[2] += 0.005 * math.sin(u * math.pi)
            row.append(pt)
        b_sail_grid.append(row)
    create_patch_from_grid(
        "Body_Rear_BPillar_Sail",
        b_sail_grid,
        col,
        mat=mats["paint_black"],
        crease_u={0: 0.68, 4: 0.32},
        crease_v={0: 0.78},
        mirror_x=True,
        mirror_clip=False,
        subsurf=2,
        solidify=0.005,
    )

    # Conducto interior profundo de la toma lateral
    duct_grid = []
    for z_val in (0.22, 0.40, 0.60, 0.76):
        duct_grid.append([
            np.array([0.74, -0.34, z_val]),
            np.array([0.60, -0.66, z_val]),
            np.array([0.64, -0.94, z_val]),
            np.array([0.92, -0.88, z_val]),
        ])
    create_patch_from_grid(
        "Chassis_SideIntake_DuctWall",
        duct_grid,
        col,
        mat=mats["dark_cavity"],
        mirror_x=True,
        mirror_clip=False,
        subsurf=1,
        solidify=0.008,
    )

    # Paso de rueda trasero interior
    liner_grid = []
    liner_angs = np.linspace(math.radians(-20.0), math.radians(200.0), 24)
    for x_in in (0.50, 0.76, 0.972):
        row = [np.array([x_in, yc + (r_arch - 0.004) * math.cos(a), zc + (r_arch - 0.004) * math.sin(a)]) for a in liner_angs]
        liner_grid.append(row)
    create_patch_from_grid(
        "Chassis_WheelWell_Rear",
        liner_grid,
        col,
        mat=mats["dark_cavity"],
        mirror_x=True,
        mirror_clip=False,
        subsurf=1,
        solidify=0.004,
    )


# =============================================================================
# 5. ZAGA TRASERA, CUBIERTA DE ANCLAJE DEL ALERÓN, SUELO PLANO Y MONOCASCO
# =============================================================================
def build_rear_fascia_and_chassis(col, mats):
    # A. Puente superior trasero sólido (Y = -1.89..-2.275) — soporta los pilares del alerón DETRÁS del V12 y calca Ortho Side Overlay!
    deck_grid = []
    n_x = 16
    for row_i in range(5):
        row = []
        for ix in range(n_x):
            u = ix / (n_x - 1)
            x = u * 0.905
            arch_bump = 0.022 * math.exp(-((x - 0.215) / 0.14) ** 2)
            if row_i == 0:
                y = -1.89 - 0.10 * (u ** 1.3)
                z = 0.858 + 0.020 * (u ** 1.2) + arch_bump * 0.3
            elif row_i == 1:
                y = -2.09 - 0.06 * u
                z = 0.846 + 0.024 * (u ** 1.1) + arch_bump * 0.7
            elif row_i == 2:
                y = -2.21 - 0.02 * u
                z = 0.826 + 0.026 * (u ** 1.1) + arch_bump
            elif row_i == 3:
                y = -2.275 + 0.045 * (u ** 1.6)
                z = 0.800 + 0.024 * u + arch_bump * 0.85
            else:
                y = -2.255 + 0.055 * (u ** 1.6)
                z = 0.748 + 0.022 * u
            row.append(np.array([x, y, z]))
        deck_grid.append(row)

    create_patch_from_grid(
        "Body_Rear_UpperDeck_Bridge",
        deck_grid,
        col,
        mat=mats["paint_black"],
        crease_u={2: 0.78, 3: 0.88},
        mirror_x=True,
        mirror_clip=True,
        subsurf=2,
        solidify=0.006,
    )

    # Acento fino rojo sobre el arco de los escapes hexagonales
    lip_pts = []
    for ix in range(14):
        u = ix / 13.0
        x = u * 0.44
        arch_bump = 0.020 * math.exp(-((x - 0.215) / 0.13) ** 2)
        lip_pts.append((x, -2.278 + 0.015 * u, 0.804 + arch_bump))
    lip_secs = [
        [
            (p[0], p[1] - 0.005, p[2] + 0.0035),
            (p[0], p[1] - 0.005, p[2] - 0.0025),
            (p[0], p[1] + 0.009, p[2] - 0.002),
            (p[0], p[1] + 0.009, p[2] + 0.0035),
        ]
        for p in lip_pts
    ]
    create_lofted_solid(
        "Accent_RearExhaustArch_RedLine",
        lip_secs,
        col,
        mat=mats["paint_red"],
        closed_ring=True,
        cap_ends=True,
        mirror_x=True,
        subsurf=1,
    )

    # B. Panel trasero de rejilla hexagonal honeycomb empotrado DETRÁS de los escapes (Y=-2.185, nunca tapona los escapes!)
    back_grid = []
    for row_i in range(4):
        v = row_i / 3.0
        row = []
        for ix in range(12):
            u = ix / 11.0
            x = u * 0.910
            y = -2.185 + 0.055 * (u ** 2.0) + 0.025 * v
            z = S.lerp(0.798, 0.305, v) + 0.022 * (u ** 1.3) * (1.0 - v)
            row.append(np.array([x, y, z]))
        back_grid.append(row)

    create_patch_from_grid(
        "Body_Rear_Fascia_HexGrille",
        back_grid,
        col,
        mat=mats["hex_grille"],
        mirror_x=True,
        mirror_clip=True,
        subsurf=1,
        solidify=0.006,
        uv_scale=2.2,
    )

    # C. Carena lateral trasera de carbono barriendo HACIA ARRIBA detrás de la rueda 21" (compacta a Y=-2.275!)
    side_rear_pts = [
        (0.968, -1.76, 0.56),
        (0.946, -2.21, 0.61),
        (0.916, -2.275, 0.43),
        (0.945, -1.99, 0.27),
        (0.978, -1.76, 0.16),
    ]
    create_extruded_profile(
        "Body_Rear_Bumper_SideCarbon",
        side_rear_pts,
        (-0.042, 0.0, 0.0),
        col,
        mat=mats["carbon_gloss"],
        bevel_width=0.0045,
        subsurf=1,
        mirror_x=True,
    )

    # D. Suelo plano estructural completo de carbono + rampa Venturi trasera real a 20°!
    floor_ys = [2.38, 1.98, 1.39, 0.85, 0.0, -0.85, -1.45, -1.72, -2.01, -2.285]
    floor_grid = []
    for uf in (0.0, 0.45, 0.82, 1.0):
        row = []
        for y in floor_ys:
            if y > 1.85:
                w = 0.78
            elif y > 0.92:
                w = 0.56
            elif y > -0.92:
                w = 0.88
            elif y > -1.82:
                w = 0.52
            else:
                w = 0.88
            x = w * uf
            if y > -1.72:
                z = S.Z_FLOOR_FRONT + 0.008 * (1.0 - max(0.0, (y - 1.2) / 1.3))
            else:
                # Rampa ascendente Venturi de 20° (sube de Z=0.11 a Z=0.355 en la salida!)
                t_diff = (-1.72 - y) / (2.34 - 1.72)
                z = S.Z_FLOOR_MID + 0.245 * (t_diff ** 1.25)
            row.append(np.array([x, y, z]))
        floor_grid.append(row)

    create_patch_from_grid(
        "Chassis_Carbon_Underbody",
        floor_grid,
        col,
        mat=mats["carbon_satin"],
        mirror_x=True,
        mirror_clip=True,
        subsurf=1,
        solidify=0.012,
    )

    # E. Monocasco interior de carbono (umbrales de puerta, mamparo delantero, mamparo motor y vano V12)
    create_beveled_box(
        "Monocoque_DoorSill",
        center=(0.79, 0.22, 0.215),
        size=(0.18, 1.50, 0.165),
        collection=col,
        mat=mats["carbon_interior"],
        bevel_width=0.012,
        mirror_x=True,
    )
    create_beveled_box(
        "Monocoque_DoorSill_RedTrim",
        center=(0.82, 0.22, 0.300),
        size=(0.018, 0.72, 0.004),
        collection=col,
        mat=mats["paint_red"],
        bevel_width=0.001,
        mirror_x=True,
    )
    create_beveled_box(
        "Monocoque_Front_Firewall",
        center=(0.0, 1.12, 0.44),
        size=(1.44, 0.06, 0.62),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.005,
    )
    create_beveled_box(
        "Monocoque_Rear_Firewall",
        center=(0.0, -0.74, 0.48),
        size=(1.44, 0.07, 0.66),
        collection=col,
        mat=mats["carbon_interior"],
        bevel_width=0.006,
    )
    for side in (1, -1):
        create_beveled_box(
            f"EngineBay_SideWall_{'R' if side > 0 else 'L'}",
            center=(side * 0.44, -1.40, 0.62),
            size=(0.04, 1.24, 0.46),
            collection=col,
            mat=mats["carbon_satin"],
            bevel_width=0.004,
        )
    create_beveled_box(
        "EngineBay_FloorPan",
        center=(0.0, -1.40, 0.34),
        size=(0.94, 1.32, 0.04),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.004,
    )

    # Rejilla frontal honeycomb detrás del canal Omega
    front_grille_grid = []
    for zi in range(4):
        z = S.lerp(0.11, 0.40, zi / 3.0)
        front_grille_grid.append([
            np.array([0.0, 2.30, z]),
            np.array([0.45, 2.24, z]),
            np.array([0.88, 2.15, z]),
        ])
    create_patch_from_grid(
        "Chassis_Front_HoneycombGrille",
        front_grille_grid,
        col,
        mat=mats["hex_grille"],
        mirror_x=True,
        mirror_clip=True,
        subsurf=0,
        solidify=0.010,
        uv_scale=2.5,
    )


def build_exterior_body(root_col, mats):
    col = get_or_create_collection("01_Body_Exterior", root_col)
    build_bonnet(col, mats)
    build_front_fenders(col, mats)
    build_roof_and_buttresses(col, mats)
    build_rear_quarter_haunches(col, mats)
    build_rear_fascia_and_chassis(col, mats)
    return col
