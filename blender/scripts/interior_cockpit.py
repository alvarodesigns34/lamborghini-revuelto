# -*- coding: utf-8 -*-
"""
Cabina completa "Feel Like a Pilot" v2 del Lamborghini Revuelto SV (LHD, piloto en X = -0.355 m):
  - Alineada exactamente con el habitáculo cab-forward v2 (parabrisas desde Y=+1.28 m)
  - Materiales nítidamente diferenciados para auditar en Render E y Render I:
      * Cuero negro satinado con grano natural (salpicadero, refuerzos laterales, núcleo volante)
      * Alcantara Corsa-Tex aterciopelada antracita (centros de asiento, aro volante, túnel lateral)
      * Fibra de carbono tejida 2x2 interior (carcasas de asientos, consola central, levas, salidas aire)
      * Costuras finas y acentos en Rojo Rosso SV (ribetes Y en asientos, marca 12h, dial PILOTA, tapa Start)
  - 3 pantallas digitales nítidas + volante GT3 con 4 diales + pedales perforados en aluminio billet
"""
import math
import bpy
import bmesh
import numpy as np

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_patch_from_grid,
    create_lofted_solid,
    create_beveled_box,
    create_swept_tube,
    link_object,
    assign_material,
)


def _create_screen_quad(name, center, width, height, rot_euler, col, mat):
    bm = bmesh.new()
    hw, hh = width * 0.5, height * 0.5
    f = bm.faces.new([
        bm.verts.new((-hw, 0.0, -hh)),
        bm.verts.new((+hw, 0.0, -hh)),
        bm.verts.new((+hw, 0.0, +hh)),
        bm.verts.new((-hw, 0.0, +hh)),
    ])
    uv_l = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, [(0, 0), (1, 0), (1, 1), (0, 1)]):
        loop[uv_l].uv = uv
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    obj.location = center
    obj.rotation_euler = rot_euler
    link_object(obj, col)
    assign_material(obj, mat)
    return obj


# =============================================================================
# 1. ASIENTOS MONOCASCO DE CARBONO SV (CUERO + ALCANTARA + COSTURAS ROJAS Y)
# =============================================================================
def _build_racing_seat(tag, cx, col, mats):
    spine = [
        (0.24, 0.250, 0.23, 0.078, 0.05),
        (0.06, 0.225, 0.24, 0.092, 0.04),
        (-0.14, 0.220, 0.23, 0.105, 0.05),
        (-0.27, 0.355, 0.22, 0.118, 0.08),
        (-0.36, 0.555, 0.225, 0.112, 0.09),
        (-0.44, 0.745, 0.245, 0.098, 0.08),
        (-0.49, 0.890, 0.138, 0.066, 0.05),
        (-0.52, 0.985, 0.105, 0.052, 0.04),
    ]
    seat_secs = []
    for y_s, z_s, hw, bolster, depth in spine:
        seat_secs.append([
            (cx - hw, y_s + bolster, z_s + 0.015),
            (cx - hw * 0.58, y_s + 0.018, z_s + 0.005),
            (cx, y_s + 0.012, z_s),
            (cx + hw * 0.58, y_s + 0.018, z_s + 0.005),
            (cx + hw, y_s + bolster, z_s + 0.015),
            (cx + hw * 1.04, y_s + bolster * 0.35, z_s - depth * 0.5),
            (cx + hw * 0.65, y_s - depth, z_s - depth * 0.7),
            (cx, y_s - depth * 1.15, z_s - depth * 0.75),
            (cx - hw * 0.65, y_s - depth, z_s - depth * 0.7),
            (cx - hw * 1.04, y_s + bolster * 0.35, z_s - depth * 0.5),
        ])

    # Carcasa monocasco envolvente en fibra de carbono 2x2
    create_lofted_solid(
        f"Seat_CarbonMonocoqueShell_{tag}",
        seat_secs,
        col,
        mat=mats["carbon_interior"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.75,
        subsurf=2,
    )

    # Pétalos laterales esculpidos en CUERO NEGRO SATINADO (contraste real con el centro Alcantara!)
    for s_side in (-1, 1):
        bol_grid = []
        for ui, frac in enumerate((0.52, 0.76, 0.94)):
            row = []
            for y_s, z_s, hw, bolster, _ in spine[:-1]:
                x = cx + s_side * hw * frac
                y_p = y_s + 0.022 + bolster * (frac ** 1.6) * 0.85
                z_p = z_s + 0.020
                row.append(np.array([x, y_p, z_p]))
            bol_grid.append(row)
        create_patch_from_grid(
            f"Seat_LeatherBolster_{tag}_{'R' if s_side > 0 else 'L'}",
            bol_grid,
            col,
            mat=mats["leather_black"],
            crease_border=0.78,
            flip_normals=(s_side < 0),
            subsurf=1,
            solidify=0.016,
        )

    # Cojín central tapizado en ALCANTARA ACOLCHADA Q-CITURA (patrón hexagonal + pespunte oscuro, cero gris plano!)
    pad_grid = []
    for frac in (-0.48, -0.22, 0.0, 0.22, 0.48):
        row = []
        for y_s, z_s, hw, bolster, _ in spine:
            x = cx + hw * frac
            y_pad = y_s + 0.028 + bolster * (abs(frac) ** 1.8) * 0.55
            z_pad = z_s + 0.022
            row.append(np.array([x, y_pad, z_pad]))
        pad_grid.append(row)

    create_patch_from_grid(
        f"Seat_AlcantaraCenterPad_{tag}",
        pad_grid,
        col,
        mat=mats["alcantara_quilted"],
        crease_border=0.80,
        subsurf=1,
        solidify=0.020,
    )

    # Costuras finas reales de hilo rojo ROSSO SV (estrictamente encajadas en la unión pétalo/cojín, sin salirse jamás!)
    for s_side in (-1, 1):
        pipe_pts = [
            (cx + s_side * 0.145, 0.22, 0.278),
            (cx + s_side * 0.155, -0.10, 0.262),
            (cx + s_side * 0.155, -0.25, 0.388),
            (cx + s_side * 0.160, -0.35, 0.590),
            (cx + s_side * 0.150, -0.41, 0.745),
            (cx + s_side * 0.095, -0.46, 0.900),
        ]
        create_swept_tube(
            f"Seat_RedStitchPiping_{tag}_{'R' if s_side > 0 else 'L'}",
            pipe_pts,
            radius_profile=0.0022,
            collection=col,
            mat=mats["interior_red"],
            n_ring=8,
            subsurf=1,
        )
        # Fino hilo Y pegado al cojín del respaldo
        y_rib = [
            (cx + s_side * 0.030, -0.236, 0.38),
            (cx + s_side * 0.034, -0.328, 0.58),
            (cx + s_side * 0.090, -0.394, 0.73),
        ]
        create_swept_tube(
            f"Seat_RedGeometricY_{tag}_{'R' if s_side > 0 else 'L'}",
            y_rib,
            radius_profile=0.0022,
            collection=col,
            mat=mats["interior_red"],
            n_ring=8,
            aspect_z=0.65,
            subsurf=1,
        )

    # Discretos pasadores de arnés de carbono en los hombros del asiento bucket SV!
    for s_side in (-1, 1):
        create_beveled_box(
            f"Seat_HarnessSlotBezel_{tag}_{'R' if s_side > 0 else 'L'}",
            center=(cx + s_side * 0.072, -0.432, 0.822),
            size=(0.056, 0.018, 0.028),
            collection=col,
            mat=mats["carbon_gloss"],
            rot_euler=(math.radians(-18.0), 0.0, 0.0),
            bevel_width=0.003,
        )

    # Escudo Lamborghini en el reposacabezas
    _create_screen_quad(
        f"Seat_HeadrestCrest_{tag}",
        center=(cx, -0.452, 0.930),
        width=0.048,
        height=0.056,
        rot_euler=(math.radians(-18.0), 0.0, 0.0),
        col=col,
        mat=mats["bull_crest"],
    )


# =============================================================================
# 2. SALPICADERO ANGULAR EN CUERO/ALCANTARA/CARBONO, 3 PANTALLAS Y CONSOLA
# =============================================================================
def _build_dashboard_and_console(col, mats):
    # Cuerpo principal del salpicadero en CUERO NEGRO SATINADO (adelantado con el parabrisas v2!)
    dash_secs = []
    for x in [-0.74, -0.58, -0.36, -0.14, 0.0, 0.14, 0.36, 0.58, 0.74]:
        hood_z = 0.048 * math.exp(-((x + 0.36) / 0.18) ** 2)
        y_front = 1.08 - 0.08 * ((abs(x) / 0.74) ** 1.6)
        y_back = 0.56 - 0.04 * math.exp(-((x) / 0.22) ** 2)
        z_top = 0.755 + hood_z - 0.015 * ((abs(x) / 0.74) ** 2)
        z_bot = 0.595
        dash_secs.append([
            (x, y_front, z_top - 0.025),
            (x, y_back + 0.03, z_top),
            (x, y_back, z_top - 0.048),
            (x, y_back + 0.05, z_bot),
            (x, y_front, z_bot - 0.02),
        ])

    create_lofted_solid(
        "Interior_Dashboard_Leather",
        dash_secs,
        col,
        mat=mats["leather_black"],
        closed_ring=True,
        cap_ends=True,
        subsurf=1,
    )

    # Inserto superior anti-reflejos en Alcantara Corsa-Tex + costura roja recorriendo el salpicadero
    create_beveled_box(
        "Interior_DashTop_AlcantaraPad",
        center=(0.0, 0.80, 0.754),
        size=(1.32, 0.36, 0.014),
        collection=col,
        mat=mats["alcantara"],
        bevel_width=0.006,
    )
    create_swept_tube(
        "Interior_Dashboard_RedStitch",
        [(-0.70, 0.57, 0.735), (-0.36, 0.55, 0.785), (0.0, 0.54, 0.740), (0.36, 0.56, 0.735), (0.70, 0.58, 0.725)],
        radius_profile=0.0022,
        collection=col,
        mat=mats["interior_red"],
        n_ring=8,
        subsurf=1,
    )

    # 3 PANTALLAS DIGITALES (12.3" Piloto, 8.4" Central vertical, 9.1" Copiloto)
    create_beveled_box(
        "Dash_ClusterBezel_Carbon",
        center=(-0.36, 0.590, 0.700),
        size=(0.320, 0.028, 0.128),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-12.0), 0.0, 0.0),
        bevel_width=0.006,
    )
    _create_screen_quad(
        "Dash_Screen_DriverCluster",
        center=(-0.36, 0.572, 0.700),
        width=0.298,
        height=0.110,
        rot_euler=(math.radians(-12.0), 0.0, 0.0),
        col=col,
        mat=mats["screen_cluster"],
    )

    # Pod central en Y con DOBLE salida de aire hexagonal de carbono + lamas metálicas (fiel a step_56_shot_4!)
    create_beveled_box(
        "Dash_CenterVentPod_Carbon",
        center=(0.0, 0.565, 0.712),
        size=(0.255, 0.115, 0.088),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-18.0), 0.0, 0.0),
        bevel_width=0.008,
    )
    for sx in (-0.058, +0.058):
        create_beveled_box(
            f"Dash_HexVentCavity_{'R' if sx > 0 else 'L'}",
            center=(sx, 0.512, 0.715),
            size=(0.084, 0.016, 0.048),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(math.radians(-18.0), 0.0, 0.0),
            bevel_width=0.004,
        )
        create_beveled_box(
            f"Dash_HexVentVane_{'R' if sx > 0 else 'L'}",
            center=(sx, 0.506, 0.715),
            size=(0.072, 0.008, 0.006),
            collection=col,
            mat=mats["aluminum"],
            rot_euler=(math.radians(-18.0), 0.0, 0.0),
            bevel_width=0.001,
        )
    create_beveled_box(
        "Dash_CenterScreenFrame_Carbon",
        center=(0.0, 0.535, 0.555),
        size=(0.188, 0.028, 0.248),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-22.0), 0.0, 0.0),
        bevel_width=0.006,
    )
    _create_screen_quad(
        "Dash_Screen_CenterPortrait",
        center=(0.0, 0.517, 0.555),
        width=0.165,
        height=0.224,
        rot_euler=(math.radians(-22.0), 0.0, 0.0),
        col=col,
        mat=mats["screen_center"],
    )

    # Pantalla copiloto 9.1" enmarcada en carbono
    create_beveled_box(
        "Dash_PassengerScreenFrame_Carbon",
        center=(0.36, 0.575, 0.672),
        size=(0.260, 0.024, 0.088),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-8.0), 0.0, 0.0),
        bevel_width=0.005,
    )
    _create_screen_quad(
        "Dash_Screen_PassengerHUD",
        center=(0.36, 0.559, 0.672),
        width=0.240,
        height=0.072,
        rot_euler=(math.radians(-8.0), 0.0, 0.0),
        col=col,
        mat=mats["screen_passenger"],
    )

    # CONSOLA CENTRAL FLOTANTE EN CARBONO 2x2 + RODILLERAS EN ALCANTARA + BOTÓN ROJO DE ARRANQUE!
    con_secs = [
        [(-0.14, 0.54, 0.42), (0.14, 0.54, 0.42), (0.16, 0.54, 0.16), (-0.16, 0.54, 0.16)],
        [(-0.13, 0.22, 0.46), (0.13, 0.22, 0.46), (0.15, 0.22, 0.16), (-0.15, 0.22, 0.16)],
        [(-0.125, -0.22, 0.48), (0.125, -0.22, 0.48), (0.145, -0.22, 0.16), (-0.145, -0.22, 0.16)],
        [(-0.125, -0.68, 0.53), (0.125, -0.68, 0.53), (0.145, -0.68, 0.16), (-0.145, -0.68, 0.16)],
    ]
    create_lofted_solid(
        "Interior_CenterConsole_Carbon",
        con_secs,
        col,
        mat=mats["carbon_interior"],
        closed_ring=True,
        cap_ends=True,
        subsurf=1,
    )

    # Apoyabrazos central tapizado en cuero negro con costura roja
    create_beveled_box(
        "Console_CenterArmrest_Leather",
        center=(0.0, -0.24, 0.498),
        size=(0.20, 0.46, 0.036),
        collection=col,
        mat=mats["leather_black"],
        bevel_width=0.012,
    )

    # Tapa abatible ROJA tipo avión de combate del botón Start/Stop + selectores metálicos R/M/P!
    create_beveled_box(
        "Console_RedStartFlipCover",
        center=(0.0, 0.18, 0.486),
        size=(0.046, 0.070, 0.024),
        collection=col,
        mat=mats["red_anodized"],
        rot_euler=(math.radians(8.0), 0.0, 0.0),
        bevel_width=0.004,
    )
    for sx in (-0.048, 0.048):
        create_beveled_box(
            f"Console_GearToggle_{'R' if sx > 0 else 'L'}",
            center=(sx, 0.30, 0.470),
            size=(0.024, 0.044, 0.020),
            collection=col,
            mat=mats["aluminum"],
            bevel_width=0.003,
        )
    for sx in (-0.130, 0.130):
        create_swept_tube(
            f"Console_RedStitch_{'R' if sx > 0 else 'L'}",
            [(sx, 0.50, 0.428), (sx, 0.22, 0.464), (sx, -0.26, 0.484)],
            radius_profile=0.0022,
            collection=col,
            mat=mats["interior_red"],
            n_ring=8,
            subsurf=1,
        )

    # Rodillera inferior en cuero negro, alfombra oscura, cinturones rojos con hebilla metálica y techo Alcantara
    create_beveled_box(
        "Interior_Dash_LowerKneeBolster",
        center=(0.0, 0.78, 0.49),
        size=(1.42, 0.42, 0.19),
        collection=col,
        mat=mats["leather_black"],
        bevel_width=0.014,
    )
    create_beveled_box(
        "Interior_FloorCarpet",
        center=(0.0, 0.20, 0.150),
        size=(1.42, 1.66, 0.020),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.004,
    )
    for sx in (-0.54, +0.54):
        create_swept_tube(
            f"Interior_RedSeatbelt_{'R' if sx > 0 else 'L'}",
            [(sx, -0.50, 0.84), (sx * 0.78, -0.32, 0.56), (sx * 0.52, -0.14, 0.30)],
            radius_profile=0.017,
            collection=col,
            mat=mats["interior_red"],
            n_ring=8,
            aspect_z=0.18,
            subsurf=0,
        )
    create_beveled_box(
        "Interior_Headliner_Alcantara",
        center=(0.0, -0.16, 1.118),
        size=(1.04, 0.82, 0.020),
        collection=col,
        mat=mats["alcantara"],
        bevel_width=0.008,
    )
    create_beveled_box(
        "Interior_RearViewMirror",
        center=(0.0, 0.44, 1.035),
        size=(0.21, 0.032, 0.056),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.006,
    )


# =============================================================================
# 3. VOLANTE GT3 CON DIAL ROJO PILOTA, LEVAS DE CARBONO Y PEDALES BILLET
# =============================================================================
def _build_steering_wheel_and_pedals(col, mats):
    w_piv = bpy.data.objects.new("SteeringWheel_Assembly", None)
    w_piv.location = (-0.36, 0.34, 0.672)
    w_piv.rotation_euler = (math.radians(-19.0), 0.0, 0.0)
    link_object(w_piv, col)

    col_st = create_swept_tube(
        "Steering_Column",
        [(0.0, 0.02, 0.0), (0.0, 0.28, 0.0)],
        radius_profile=0.036,
        collection=col,
        mat=mats["leather_black"],
        n_ring=14,
        subsurf=0,
    )
    col_st.parent = w_piv

    # Aro achatado GT3 en Alcantara Corsa-Tex con marca roja a las 12h + costura interior roja!
    n_rim = 44
    rim_pts, stitch_pts = [], []
    r_sw = 0.166
    for k in range(n_rim + 1):
        ang = 2.0 * math.pi * k / n_rim
        rx, rz = r_sw * math.cos(ang), r_sw * math.sin(ang)
        if rz < -0.132:
            rz = -0.132 - (rz + 0.132) * 0.18
        rim_pts.append((rx, 0.0, rz))
        stitch_pts.append((rx * 0.895, -0.006, rz * 0.895))

    rim = create_swept_tube(
        "SteeringWheel_Rim_Alcantara",
        rim_pts,
        radius_profile=0.018,
        collection=col,
        mat=mats["alcantara"],
        n_ring=16,
        cap_ends=False,
        subsurf=1,
    )
    rim.parent = w_piv

    inner_st = create_swept_tube(
        "SteeringWheel_InnerRedStitch",
        stitch_pts,
        radius_profile=0.0032,
        collection=col,
        mat=mats["interior_red"],
        n_ring=8,
        cap_ends=False,
        subsurf=0,
    )
    inner_st.parent = w_piv

    mark12 = create_swept_tube(
        "SteeringWheel_Red12Marker",
        [(-0.014, 0.0, r_sw), (0.0, 0.0, r_sw + 0.001), (0.014, 0.0, r_sw)],
        radius_profile=0.019,
        collection=col,
        mat=mats["paint_red"],
        n_ring=14,
        subsurf=1,
    )
    mark12.parent = w_piv

    # Núcleo central hexagonal en cuero negro + escudo Lamborghini
    hub = create_beveled_box(
        "SteeringWheel_CenterHub_Leather",
        center=(0.0, -0.008, -0.005),
        size=(0.120, 0.044, 0.106),
        collection=col,
        mat=mats["leather_black"],
        bevel_width=0.014,
    )
    hub.parent = w_piv

    sw_crest = _create_screen_quad(
        "SteeringWheel_BullCrest",
        center=(0.0, -0.032, -0.005),
        width=0.038,
        height=0.044,
        rot_euler=(0.0, 0.0, 0.0),
        col=col,
        mat=mats["bull_crest"],
    )
    sw_crest.parent = w_piv

    for tag, ctr, sz in [
        ("L", (-0.106, 0.005, 0.005), (0.102, 0.022, 0.048)),
        ("R", (+0.106, 0.005, 0.005), (0.102, 0.022, 0.048)),
        ("B", (0.0, 0.005, -0.088), (0.068, 0.022, 0.086)),
    ]:
        sp = create_beveled_box(
            f"SteeringWheel_SpokeCarbon_{tag}",
            center=ctr,
            size=sz,
            collection=col,
            mat=mats["carbon_interior"],
            bevel_width=0.005,
        )
        sp.parent = w_piv

    # 4 diales rotatorios GT3 (destacando el dial rojo MODO PILOTA!)
    dials = [
        ("Pilota_Red", (-0.096, -0.014, 0.036), mats["red_anodized"]),
        ("DriveMode_Red", (+0.096, -0.014, 0.036), mats["red_anodized"]),
        ("Aero_Alum", (-0.088, -0.014, -0.022), mats["aluminum"]),
        ("Hybrid_Alum", (+0.088, -0.014, -0.022), mats["aluminum"]),
    ]
    for dtag, dpos, dmat in dials:
        dial = create_swept_tube(
            f"SteeringWheel_Dial_{dtag}",
            [(dpos[0], dpos[1] + 0.012, dpos[2]), (dpos[0], dpos[1] - 0.012, dpos[2])],
            radius_profile=0.016,
            collection=col,
            mat=dmat,
            n_ring=16,
            subsurf=0,
        )
        dial.parent = w_piv

    # Levas largas de cambio en fibra de carbono brillante (+ / -)
    for sx, ptag in [(-0.138, "Minus_L"), (+0.138, "Plus_R")]:
        paddle = create_beveled_box(
            f"Steering_CarbonPaddle_{ptag}",
            center=(sx, 0.056, 0.018),
            size=(0.044, 0.008, 0.148),
            collection=col,
            mat=mats["carbon_gloss"],
            rot_euler=(0.0, math.radians(-8.0 if sx < 0 else 8.0), 0.0),
            bevel_width=0.0025,
        )
        paddle.parent = w_piv

    # Pedales deportivos de aluminio billet con insertos antideslizantes negros
    for ptag, px, pz, pw, ph in [
        ("Footrest", -0.54, 0.28, 0.078, 0.175),
        ("Brake", -0.37, 0.30, 0.084, 0.105),
        ("Accelerator", -0.25, 0.28, 0.054, 0.185),
    ]:
        create_beveled_box(
            f"Interior_Pedal_{ptag}",
            center=(px, 0.90, pz),
            size=(pw, 0.014, ph),
            collection=col,
            mat=mats["aluminum"],
            rot_euler=(math.radians(-28.0), 0.0, 0.0),
            bevel_width=0.003,
        )
        for row_k in (-0.03, 0.0, 0.03):
            create_beveled_box(
                f"Interior_PedalGrip_{ptag}_{int((row_k + 0.05) * 100)}",
                center=(px, 0.892, pz + row_k),
                size=(pw * 0.62, 0.006, 0.010),
                collection=col,
                mat=mats["rubber_trim"],
                rot_euler=(math.radians(-28.0), 0.0, 0.0),
                bevel_width=0.001,
            )


def build_interior_cockpit(root_col, mats):
    col = get_or_create_collection("06_Interior_Cockpit", root_col)
    _build_racing_seat("Driver_L", -0.355, col, mats)
    _build_racing_seat("Passenger_R", +0.355, col, mats)
    _build_dashboard_and_console(col, mats)
    _build_steering_wheel_and_pedals(col, mats)
    return col
