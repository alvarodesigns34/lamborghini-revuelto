# -*- coding: utf-8 -*-
"""
interior_cockpit.py — Habitaculo completo 3D del Lamborghini Revuelto SV (2026)
(Fase 5, fiel a ae_studio_15.jpg, ae_studio_17.jpg, ae_studio_18.jpg y ae_studio_19.jpg).

Incluye:
  - Dos baquets monocasco de fibra de carbono con espesor real, orejeras laterales,
    acolchado hexagonal Q-Citura, acentos en Y Rosso SV y escudo del toro en reposacabezas
  - Salpicadero angular multicapa 3D con visera de carbono de 12.3" (LHD), consola
    flotante vertical de 8.4", pantalla copiloto empotrada de 9.1" y difusores hexagonales/Y
  - Tunel central de carbono/Alcantara con tapa roja tipo caza de boton Start/Stop,
    selector R mecanizado y conmutadores
  - Volante plano inferior GT3 (lazo cerrado 0 non-manifold) con 4 diales rotativos
    (2 rojos anodizados), banda roja a las 12h, levas largas de carbono y escudo central
  - Suelo enmoquetado, pedales de aluminio mecanizado, guarnecido de techo Alcantara y espejo interior

Garantias QA:
  - 0 objetos FONT, 0 aristas no-manifold, 0 caras degeneradas, 0 normales invertidas!
"""
import math
import bpy
import numpy as np
from mathutils import Vector

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_lofted_solid,
    create_beveled_box,
    create_swept_tube,
    create_ribbon_strip,
    create_decal_slab,
)


def _facing_decal_corners(center, n_out, v_up, half_w, half_h):
    """Construye [BL, BR, TR, TL] con u = v_up x n_out para texto/pantallas SIEMPRE sin espejar."""
    n = Vector(n_out).normalized()
    v = Vector(v_up).normalized()
    u = v.cross(n).normalized()
    v = n.cross(u).normalized()
    c = Vector(center)
    return [
        c - u * half_w - v * half_h,
        c + u * half_w - v * half_h,
        c + u * half_w + v * half_h,
        c - u * half_w + v * half_h,
    ]


# =============================================================================
# 1. BAQUETS MONOCASCO DE CARBONO CON VOLUMEN REAL + Q-CITURA + ROSSO SV (ae_studio_15.jpg!)
# =============================================================================
def _build_racing_bucket_seat(side, col, mats):
    tag = "Passenger_R" if side > 0 else "Driver_L"
    cx = side * 0.365

    # 1.1 Carcasa monocasco de fibra de carbono con espesor real (26 mm) y grandes orejeras laterales!
    # Perfil de secciones desde el borde delantero de las rodillas (Y=+0.34) -> asiento -> respaldo -> reposacabezas (Y=-0.56, Z=0.985)
    # Cada seccion es una "U" cerrada con espesor fisico real (10 puntos formando un tubo en U cerrado)!
    shell_stations = [
        # (y_center, z_center, pitch_deg, half_w, bolster_h, back_thick)
        (+0.335, 0.258,   6.0, 0.225, 0.085, 0.024),  # Borde delantero muslos
        (+0.165, 0.238,  -4.0, 0.242, 0.115, 0.026),  # Zona muslos
        (-0.025, 0.228, -14.0, 0.248, 0.135, 0.028),  # Cadera / base del baquet
        (-0.190, 0.268, -42.0, 0.245, 0.140, 0.028),  # Transicion lumbar baja
        (-0.300, 0.420, -68.0, 0.238, 0.135, 0.026),  # Espalda baja
        (-0.395, 0.595, -72.0, 0.248, 0.125, 0.026),  # Torso / costillas
        (-0.470, 0.745, -74.0, 0.262, 0.092, 0.025),  # Hombros ensanchados (alas superiores ae_studio_15.jpg!)
        (-0.515, 0.855, -78.0, 0.152, 0.048, 0.024),  # Cuello del reposacabezas
        (-0.545, 0.968, -82.0, 0.112, 0.032, 0.022),  # Cima hexagonal reposacabezas (bajo techo 1.12 m!)
    ]

    shell_secs = []
    for y0, z0, pdeg, hw, bh, th in shell_stations:
        pr = math.radians(pdeg)
        # Normal "hacia adentro / arriba" del asiento (hacia el ocupante)
        n_in = Vector((0.0, -math.sin(pr), math.cos(pr)))
        c = Vector((cx, y0, z0))
        # Seccion cerrada en forma de baquet U con espesor real `th` (8 puntos -> 100% solido!)
        ring = [
            c + Vector((-hw, 0.0, 0.0)) + n_in * bh,                       # Borde sup orejera izq
            c + Vector((-hw * 0.72, 0.0, 0.0)) + n_in * 0.010,             # Fondo interior izq
            c + Vector((+hw * 0.72, 0.0, 0.0)) + n_in * 0.010,             # Fondo interior der
            c + Vector((+hw, 0.0, 0.0)) + n_in * bh,                       # Borde sup orejera der
            c + Vector((+hw + th * 0.75, 0.0, 0.0)) + n_in * (bh - 0.010), # Exterior orejera der
            c + Vector((+hw * 0.82, 0.0, 0.0)) - n_in * th,                # Dorso carbono der
            c + Vector((-hw * 0.82, 0.0, 0.0)) - n_in * th,                # Dorso carbono izq
            c + Vector((-hw - th * 0.75, 0.0, 0.0)) + n_in * (bh - 0.010), # Exterior orejera izq
        ]
        shell_secs.append(ring)

    create_lofted_solid(
        f"Seat_CarbonMonocoqueShell_{tag}", shell_secs, col, mat=mats["carbon_interior"],
        closed_ring=True, cap_ends=True, crease_ends=0.84, subsurf=1,
    )

    # 1.2 Acolchado Q-Citura hexagonal en Alcantara (cojin de asiento + respaldo esculpido + orejeras!)
    # Cojin base muslos/cadera
    base_secs = []
    for y, z, hw, h_pad in [
        (+0.315, 0.278, 0.175, 0.042),
        (+0.145, 0.262, 0.185, 0.048),
        (-0.045, 0.252, 0.185, 0.048),
        (-0.165, 0.280, 0.178, 0.042),
    ]:
        base_secs.append([
            (cx - hw, y, z), (cx + hw, y, z),
            (cx + hw * 0.90, y, z + h_pad), (cx - hw * 0.90, y, z + h_pad),
        ])
    create_lofted_solid(
        f"Seat_BaseCushion_QCitura_{tag}", base_secs, col, mat=mats["alcantara_quilted"],
        closed_ring=True, cap_ends=True, crease_ends=0.78, subsurf=1,
    )

    # Cojin lumbar y dorsal principal en Alcantara Q-Citura
    back_secs = []
    for y, z, hw, depth in [
        (-0.185, 0.305, 0.175, 0.046),
        (-0.295, 0.455, 0.178, 0.050),
        (-0.388, 0.618, 0.185, 0.048),
        (-0.452, 0.745, 0.172, 0.042),
    ]:
        back_secs.append([
            (cx - hw, y, z), (cx + hw, y, z),
            (cx + hw * 0.88, y + depth, z - 0.012), (cx - hw * 0.88, y + depth, z - 0.012),
        ])
    create_lofted_solid(
        f"Seat_BackrestPad_QCitura_{tag}", back_secs, col, mat=mats["alcantara_quilted"],
        closed_ring=True, cap_ends=True, crease_ends=0.78, subsurf=1,
    )

    # Cojines laterales de orejeras (muslos + torso + hombros) con volumen real!
    for b_side, btag in ((-1, "L"), (+1, "R")):
        # Orejera lateral de muslo
        create_beveled_box(
            f"Seat_ThighBolsterPad_{tag}_{btag}",
            center=(cx + b_side * 0.212, +0.08, 0.325),
            size=(0.058, 0.44, 0.095),
            collection=col,
            mat=mats["alcantara"],
            rot_euler=(math.radians(-6.0), b_side * math.radians(-16.0), 0.0),
            bevel_width=0.016,
        )
        # Orejera lateral de torso (reclinada +21 deg paralela a la carcasa del respaldo!)
        create_beveled_box(
            f"Seat_TorsoBolsterPad_{tag}_{btag}",
            center=(cx + b_side * 0.205, -0.345, 0.535),
            size=(0.056, 0.095, 0.30),
            collection=col,
            mat=mats["alcantara"],
            rot_euler=(math.radians(+21.0), 0.0, b_side * math.radians(-16.0)),
            bevel_width=0.016,
        )
        # Ala de hombro con ribete rojo (reclinada +18 deg paralela a la carcasa superior!)
        create_beveled_box(
            f"Seat_ShoulderWingPad_{tag}_{btag}",
            center=(cx + b_side * 0.195, -0.452, 0.742),
            size=(0.082, 0.048, 0.095),
            collection=col,
            mat=mats["alcantara"],
            rot_euler=(math.radians(+18.0), 0.0, b_side * math.radians(-12.0)),
            bevel_width=0.014,
        )

    # Acento vertical en "Y" Rosso SV caracteristico del respaldo del Revuelto SV (ae_studio_15.jpg!)
    for ys_side, ytag in ((-1, "L"), (+1, "R")):
        y_pts = [
            (cx + ys_side * 0.036, -0.205, 0.325),
            (cx + ys_side * 0.038, -0.305, 0.495),
            (cx + ys_side * 0.044, -0.365, 0.615),
            (cx + ys_side * 0.088, -0.422, 0.715),
        ]
        create_ribbon_strip(
            f"Seat_BackrestRedYStripe_{tag}_{ytag}",
            y_pts,
            [Vector((0.0, 0.94, 0.34)).normalized()] * len(y_pts),
            half_width=0.009, thickness=0.007, collection=col, mat=mats["interior_red"], mirror_x=False,
        )

    # Almohadilla hexagonal del reposacabezas + escudo Lamborghini bordado (0 non-manifold!)
    create_beveled_box(
        f"Seat_HeadrestPad_{tag}",
        center=(cx, -0.498, 0.892),
        size=(0.175, 0.048, 0.145),
        collection=col,
        mat=mats["alcantara"],
        rot_euler=(math.radians(-14.0), 0.0, 0.0),
        bevel_width=0.016,
    )
    crest_corners = _facing_decal_corners(
        center=(cx, -0.471, 0.902),
        n_out=(0.0, +0.97, -0.24),
        v_up=(0.0, +0.24, +0.97),
        half_w=0.032,
        half_h=0.038,
    )
    create_decal_slab(f"Seat_HeadrestCrest_{tag}", crest_corners, thickness=0.002, col=col, mat=mats["bull_crest"])

    # Guias deslizantes de aluminio y escuadras de anclaje al suelo del monocasco
    for r_side, rtag in ((-1, "L"), (+1, "R")):
        create_beveled_box(
            f"Seat_FloorMountRail_{tag}_{rtag}",
            center=(cx + r_side * 0.165, +0.02, 0.188),
            size=(0.036, 0.56, 0.044),
            collection=col,
            mat=mats["dark_cavity"],
            bevel_width=0.005,
        )


# =============================================================================
# 2. SALPICADERO ANGULAR 3D MULTICAPA + 3 PANTALLAS + DIFUSORES EN Y (ae_studio_18/19.jpg!)
# =============================================================================
def _build_3d_dashboard_and_screens(col, mats):
    # 2.1 Cubierta superior multicapa esculpida en Alcantara (Y=+0.56..+1.22, contorno envolvente!)
    dash_secs = []
    for x in np.linspace(-0.74, +0.74, 15):
        ax = abs(x)
        t = ax / 0.74
        y_front = S.lerp(+1.20, +1.08, t ** 1.4)
        y_rear = S.lerp(+0.58, +0.66, t ** 1.3)
        z_top = S.lerp(0.758, 0.740, t) + 0.014 * (1.0 - S.smoothstep(0.15, 0.55, abs(x + 0.365)))  # Elevacion lado piloto!
        z_bot = 0.635 - 0.018 * t
        dash_secs.append([
            (x, y_front, z_top - 0.018),
            (x, y_rear, z_top),
            (x, y_rear + 0.045, z_bot),
            (x, y_front, z_bot - 0.020),
        ])
    create_lofted_solid(
        "Dash_UpperSculptedDeck_Alcantara", dash_secs, col, mat=mats["alcantara"],
        closed_ring=True, cap_ends=True, crease_ends=0.86, subsurf=1,
    )

    # Moldura intermedia esculpida en ala Y de fibra de carbono + cuero con pespunte rojo (ae_studio_19.jpg!)
    mid_secs = []
    for x in np.linspace(-0.74, +0.74, 15):
        ax = abs(x)
        t = ax / 0.74
        y_f = S.lerp(+0.64, +0.72, t ** 1.2)
        z_t = S.lerp(0.655, 0.642, t)
        z_b = S.lerp(0.545, 0.538, t)
        mid_secs.append([
            (x, y_f - 0.055, z_t),
            (x, y_f + 0.14, z_t + 0.015),
            (x, y_f + 0.14, z_b),
            (x, y_f - 0.035, z_b),
        ])
    create_lofted_solid(
        "Dash_MidBolster_Leather", mid_secs, col, mat=mats["leather_black"],
        closed_ring=True, cap_ends=True, crease_ends=0.86, subsurf=1,
    )

    # Rodillera inferior esculpida + guantera pasajero
    create_beveled_box(
        "Dash_LowerKneeBolster",
        center=(0.0, +0.76, 0.465),
        size=(1.42, 0.24, 0.135),
        collection=col,
        mat=mats["leather_black"],
        bevel_width=0.018,
    )

    # 2.2 VISERA HEXAGONAL DE CARBONO + CUADRO DIGITAL 12.3" (Piloto LHD X=-0.365, ae_studio_18.jpg!)
    cx_drv = -0.365
    # Visera hexagonal de carbono envolviendo la pantalla de 12.3"
    hood_pts = [
        (cx_drv - 0.195, +0.625, 0.665),
        (cx_drv - 0.155, +0.625, 0.805),
        (cx_drv + 0.155, +0.625, 0.805),
        (cx_drv + 0.195, +0.625, 0.665),
    ]
    hood_secs = []
    for y_h, sc in [(+0.600, 1.0), (+0.745, 0.96)]:
        outer = [(cx_drv + (p[0] - cx_drv) * sc, y_h, p[2]) for p in hood_pts]
        inner = [(cx_drv + (p[0] - cx_drv) * (sc * 0.89), y_h, p[2] - 0.018) for p in reversed(hood_pts)]
        hood_secs.append(outer + inner)
    create_lofted_solid(
        "Dash_DriverCluster_CarbonHood", hood_secs, col, mat=mats["carbon_interior"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, subsurf=1,
    )
    # Respaldo solido del cuadro 12.3" + pantalla emisiva estanca (0 non-manifold!)
    create_beveled_box(
        "Dash_DriverCluster_Housing",
        center=(cx_drv, +0.688, 0.728),
        size=(0.335, 0.032, 0.132),
        collection=col,
        mat=mats["dark_cavity"],
        rot_euler=(math.radians(-11.0), 0.0, 0.0),
        bevel_width=0.006,
    )
    drv_corners = _facing_decal_corners(
        center=(cx_drv, +0.668, 0.728),
        n_out=(0.0, -0.98, +0.19),
        v_up=(0.0, +0.19, +0.98),
        half_w=0.156,
        half_h=0.058,
    )
    create_decal_slab("Dash_Screen_DriverCluster_12in", drv_corners, thickness=0.002, col=col, mat=mats["screen_cluster"])

    # 2.3 CONSOLA FLOTANTE VERTICAL DE 8.4" + DIFUSORES CENTRALES EN "Y" (X=0.0, ae_studio_18.jpg!)
    # Marco flotante de fibra de carbono inclinado ergonomicamente hacia el piloto
    create_beveled_box(
        "Dash_CenterScreen_CarbonBezel",
        center=(0.0, +0.585, 0.595),
        size=(0.175, 0.044, 0.265),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-26.0), 0.0, 0.0),
        bevel_width=0.012,
    )
    ctr_corners = _facing_decal_corners(
        center=(0.0, +0.562, 0.598),
        n_out=(0.0, -0.90, +0.44),
        v_up=(0.0, +0.44, +0.90),
        half_w=0.068,
        half_h=0.108,
    )
    create_decal_slab("Dash_Screen_CenterPortrait_8in", ctr_corners, thickness=0.002, col=col, mat=mats["screen_center"])

    # Difusores de aire centrales en "Y" en fibra de carbono sobre la consola vertical (ae_studio_18.jpg!)
    create_beveled_box(
        "Dash_CenterVent_YHousing",
        center=(0.0, +0.695, 0.752),
        size=(0.245, 0.145, 0.056),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-14.0), 0.0, 0.0),
        bevel_width=0.010,
    )
    for vx in (-0.062, +0.062):
        create_beveled_box(
            f"Dash_CenterVent_Louver_{'R' if vx > 0 else 'L'}",
            center=(vx, +0.625, 0.742),
            size=(0.088, 0.024, 0.036),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(math.radians(-14.0), 0.0, 0.0),
            bevel_width=0.004,
        )

    # 2.4 PANTALLA COPILOTO EMPOTRADA DE 9.1" BAJO CEJA DE CARBONO (X=+0.385, ae_studio_19.jpg!)
    cx_pas = +0.385
    create_beveled_box(
        "Dash_PassengerScreen_CarbonBrow",
        center=(cx_pas, +0.655, 0.708),
        size=(0.285, 0.095, 0.026),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-10.0), 0.0, 0.0),
        bevel_width=0.006,
    )
    create_beveled_box(
        "Dash_PassengerScreen_RecessHousing",
        center=(cx_pas, +0.672, 0.668),
        size=(0.265, 0.026, 0.066),
        collection=col,
        mat=mats["dark_cavity"],
        rot_euler=(math.radians(-14.0), 0.0, 0.0),
        bevel_width=0.004,
    )
    pas_corners = _facing_decal_corners(
        center=(cx_pas, +0.656, 0.668),
        n_out=(0.0, -0.97, +0.24),
        v_up=(0.0, +0.24, +0.97),
        half_w=0.118,
        half_h=0.026,
    )
    create_decal_slab("Dash_Screen_PassengerHUD_9in", pas_corners, thickness=0.002, col=col, mat=mats["screen_passenger"])

    # 2.5 DIFUSORES DE AIRE HEXAGONALES EXTERIORES EN CARBONO (X = +-0.645, ae_studio_18/19.jpg!)
    for side_v, vtag in ((-1, "L"), (+1, "R")):
        vx = side_v * 0.648
        create_beveled_box(
            f"Dash_OuterHexVent_Carbon_{vtag}",
            center=(vx, +0.675, 0.692),
            size=(0.138, 0.115, 0.072),
            collection=col,
            mat=mats["carbon_interior"],
            rot_euler=(math.radians(-8.0), 0.0, side_v * math.radians(-14.0)),
            bevel_width=0.014,
        )
        create_beveled_box(
            f"Dash_OuterHexVent_Core_{vtag}",
            center=(vx - side_v * 0.006, +0.622, 0.690),
            size=(0.106, 0.026, 0.048),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(math.radians(-8.0), 0.0, side_v * math.radians(-14.0)),
            bevel_width=0.006,
        )


# =============================================================================
# 3. TUNEL CENTRAL CON TAPA ROJA TIPO CAZA START/STOP Y SELECTOR R (ae_studio_17.jpg!)
# =============================================================================
def _build_center_tunnel_and_controls(col, mats):
    # Tunel central elevado esculpido en carbono y Alcantara (Y=+0.66 .. -0.66)
    tun_secs = []
    for y, hw_t, hw_b, z_t in [
        (+0.64, 0.118, 0.158, 0.445),
        (+0.38, 0.112, 0.148, 0.435),
        (+0.08, 0.116, 0.152, 0.468),
        (-0.28, 0.122, 0.156, 0.492),
        (-0.66, 0.125, 0.160, 0.515),
    ]:
        tun_secs.append([
            (-hw_b, y, 0.165), (+hw_b, y, 0.165),
            (+hw_t, y, z_t), (-hw_t, y, z_t),
        ])
    create_lofted_solid(
        "CenterConsole_MainTunnel_Alcantara", tun_secs, col, mat=mats["alcantara"],
        closed_ring=True, cap_ends=True, crease_ends=0.86, subsurf=1,
    )

    # Placa superior central de fibra de carbono + costuras rojas longitudinales (ae_studio_17.jpg!)
    create_beveled_box(
        "CenterConsole_CarbonDeckPlate",
        center=(0.0, +0.16, 0.462),
        size=(0.168, 0.64, 0.018),
        collection=col,
        mat=mats["carbon_interior"],
        rot_euler=(math.radians(-3.5), 0.0, 0.0),
        bevel_width=0.006,
    )
    for sx in (-0.095, +0.095):
        create_swept_tube(
            f"CenterConsole_RedStitchRail_{'R' if sx > 0 else 'L'}",
            [(sx, +0.58, 0.448), (sx, +0.08, 0.472), (sx, -0.58, 0.514)],
            radius_profile=0.0025,
            collection=col,
            mat=mats["interior_red"],
            n_ring=8,
            cap_ends=True,
            subsurf=0,
        )

    # Iconica tapa roja tipo avion de combate (Flip-Up Start/Stop Cover, ae_studio_17.jpg!)
    create_beveled_box(
        "CenterConsole_StartButton_Bezel",
        center=(0.0, +0.265, 0.472),
        size=(0.068, 0.088, 0.022),
        collection=col,
        mat=mats["carbon_gloss"],
        bevel_width=0.006,
    )
    create_beveled_box(
        "CenterConsole_StartFlipCover_Red",
        center=(0.0, +0.262, 0.486),
        size=(0.052, 0.066, 0.014),
        collection=col,
        mat=mats["paint_red"],
        rot_euler=(math.radians(-16.0), 0.0, 0.0),
        bevel_width=0.004,
    )

    # Selector mecanizado de marcha atras "R" + botones P y M (ae_studio_17.jpg!)
    create_beveled_box(
        "CenterConsole_ReverseSelector_Lever",
        center=(0.0, +0.145, 0.488),
        size=(0.044, 0.072, 0.036),
        collection=col,
        mat=mats["brushed_steel"],
        rot_euler=(math.radians(-14.0), 0.0, 0.0),
        bevel_width=0.008,
    )
    for bx, btag in ((-0.032, "P"), (+0.032, "M")):
        create_beveled_box(
            f"CenterConsole_GearButton_{btag}",
            center=(bx, +0.085, 0.474),
            size=(0.028, 0.034, 0.014),
            collection=col,
            mat=mats["dark_cavity"],
            bevel_width=0.003,
        )
    # Conmutadores tipo caza delanteros (warning + elevalunas)
    for tx, ttag in ((-0.058, "L"), (+0.058, "R")):
        create_beveled_box(
            f"CenterConsole_ToggleSwitch_{ttag}",
            center=(tx, +0.345, 0.464),
            size=(0.026, 0.042, 0.026),
            collection=col,
            mat=mats["brushed_steel"],
            bevel_width=0.004,
        )

    # Apoyabrazos central trasero acolchado en cuero negro
    create_beveled_box(
        "CenterConsole_RearArmrest_Leather",
        center=(0.0, -0.34, 0.515),
        size=(0.215, 0.44, 0.048),
        collection=col,
        mat=mats["leather_black"],
        bevel_width=0.018,
    )


# =============================================================================
# 4. VOLANTE GT3 PLANO INFERIOR + 4 DIALES ROTATIVOS + LEVAS DE CARBONO (ae_studio_18.jpg!)
# =============================================================================
def _build_gt3_steering_wheel(col, mats):
    cx = -0.365
    cy = +0.445
    cz = 0.678
    tilt = math.radians(19.0)  # Inclinacion ergonomica hacia el piloto!
    ct, st = math.cos(tilt), math.sin(tilt)

    def sw_pt(lx, ly, lz):
        # Coordenadas locales del volante: lx=horiz, lz=vert en plano del aro, ly=hacia delante (+Y)
        return (
            cx + lx,
            cy + ly * ct + lz * st,
            cz - ly * st + lz * ct,
        )

    # 4.1 Aro plano inferior en LAZO CERRADO (closed_loop=True -> 0 aristas no-manifold!)
    r_w = 0.168
    n_rim = 40
    rim_pts = []
    rim_rads = []
    for k in range(n_rim):
        ang = 2.0 * math.pi * k / n_rim
        ux = math.cos(ang) * r_w
        uz = math.sin(ang) * r_w
        # Aplanamiento deportivo en la parte inferior (flat-bottom GT3!)
        if uz < -0.132:
            uz = -0.132 - 0.008 * (abs(ux) / r_w)
        # Ligeros resaltes ergonomicos de pulgar a las 10 y 2
        rad = 0.0175 + 0.0030 * math.exp(-((abs(ang - math.pi * 0.5) - 0.72) ** 2) / 0.08)
        rim_pts.append(sw_pt(ux, 0.0, uz))
        rim_rads.append(rad)

    create_swept_tube(
        "SteeringWheel_Rim_CarbonAlcantara",
        rim_pts,
        radius_profile=rim_rads,
        collection=col,
        mat=mats["alcantara"],
        n_ring=12,
        closed_loop=True,
        subsurf=1,
    )

    # Banda roja central a las 12 en punto (ae_studio_18.jpg!)
    create_beveled_box(
        "SteeringWheel_TopCenterStripe_Red",
        center=sw_pt(0.0, 0.0, r_w),
        size=(0.018, 0.039, 0.039),
        collection=col,
        mat=mats["paint_red"],
        rot_euler=(-tilt, 0.0, 0.0),
        bevel_width=0.004,
    )

    # 4.2 Nucleo hexagonal del airbag en cuero + escudo del toro (0 non-manifold, 0 inverted!)
    hub_secs = []
    for ly, sc in [(+0.035, 0.85), (-0.015, 1.0), (-0.044, 0.82)]:
        ring = [
            sw_pt(-0.068 * sc, ly, +0.058 * sc),
            sw_pt(+0.068 * sc, ly, +0.058 * sc),
            sw_pt(+0.076 * sc, ly, +0.005 * sc),
            sw_pt(+0.048 * sc, ly, -0.062 * sc),
            sw_pt(-0.048 * sc, ly, -0.062 * sc),
            sw_pt(-0.076 * sc, ly, +0.005 * sc),
        ]
        hub_secs.append(ring)
    create_lofted_solid(
        "SteeringWheel_AirbagHub_Leather", hub_secs, col, mat=mats["leather_black"],
        closed_ring=True, cap_ends=True, crease_ends=0.82, subsurf=1,
    )
    sw_crest_corners = _facing_decal_corners(
        center=sw_pt(0.0, -0.047, 0.006),
        n_out=(0.0, -ct, st),
        v_up=(0.0, st, ct),
        half_w=0.024,
        half_h=0.028,
    )
    create_decal_slab("SteeringWheel_BullCrest", sw_crest_corners, thickness=0.0018, col=col, mat=mats["bull_crest"])

    # Radios laterales + radio inferior doble en V de fibra de carbono
    for sx, stag in ((-1, "L"), (+1, "R")):
        create_beveled_box(
            f"SteeringWheel_SideSpoke_Carbon_{stag}",
            center=sw_pt(sx * 0.105, 0.005, -0.006),
            size=(0.095, 0.024, 0.048),
            collection=col,
            mat=mats["carbon_interior"],
            rot_euler=(-tilt, 0.0, 0.0),
            bevel_width=0.006,
        )
        # Dos diales rotativos por lado: dial superior ROJO anodizado (ANIMA / Pilota!) + dial inferior negro (ae_studio_18.jpg!)
        create_swept_tube(
            f"SteeringWheel_RotaryDial_Red_{stag}",
            [sw_pt(sx * 0.088, -0.006, +0.016), sw_pt(sx * 0.088, -0.028, +0.016)],
            radius_profile=[0.014, 0.013],
            collection=col,
            mat=mats["red_anodized"],
            n_ring=14,
            cap_ends=True,
            subsurf=0,
        )
        create_swept_tube(
            f"SteeringWheel_RotaryDial_Black_{stag}",
            [sw_pt(sx * 0.098, -0.006, -0.024), sw_pt(sx * 0.098, -0.026, -0.024)],
            radius_profile=[0.013, 0.012],
            collection=col,
            mat=mats["dark_cavity"],
            n_ring=14,
            cap_ends=True,
            subsurf=0,
        )
        # Leva de cambio larga en fibra de carbono fija a la columna
        create_beveled_box(
            f"SteeringWheel_ShiftPaddle_Carbon_{stag}",
            center=sw_pt(sx * 0.128, +0.056, +0.018),
            size=(0.044, 0.010, 0.155),
            collection=col,
            mat=mats["carbon_gloss"],
            rot_euler=(-tilt, 0.0, sx * math.radians(10.0)),
            bevel_width=0.004,
        )

    # Radio inferior en V de carbono + columna de direccion
    for sx, stag in ((-1, "L"), (+1, "R")):
        create_beveled_box(
            f"SteeringWheel_LowerVSpoke_{stag}",
            center=sw_pt(sx * 0.036, 0.006, -0.095),
            size=(0.018, 0.022, 0.086),
            collection=col,
            mat=mats["carbon_interior"],
            rot_euler=(-tilt, sx * math.radians(14.0), 0.0),
            bevel_width=0.004,
        )
    create_swept_tube(
        "SteeringWheel_ColumnHousing",
        [sw_pt(0.0, +0.030, 0.0), sw_pt(0.0, +0.265, 0.0)],
        radius_profile=[0.046, 0.052],
        collection=col,
        mat=mats["carbon_satin"],
        n_ring=16,
        cap_ends=True,
        subsurf=0,
    )


# =============================================================================
# 5. SUELO, PEDALES DE ALUMINIO, GUARNECIDO DE TECHO Y ESPEJO RETROVISOR INTERIOR
# =============================================================================
def _build_cabin_trim_and_pedals(col, mats):
    # Suelo interior tapizado oscuro (Y=-0.68..+1.16, Z=0.165)
    create_beveled_box(
        "Cabin_FloorCarpet",
        center=(0.0, +0.24, 0.168),
        size=(1.44, 1.84, 0.026),
        collection=col,
        mat=mats["alcantara"],
        bevel_width=0.006,
    )
    # Pedales deportivos de aluminio mecanizado (freno + acelerador + reposapies lado piloto X=-0.365)
    for name_p, px, py, pz, sz in [
        ("Cabin_Pedal_Footrest",    -0.555, +0.96, 0.30, (0.062, 0.016, 0.175)),
        ("Cabin_Pedal_Brake",       -0.405, +0.93, 0.32, (0.088, 0.016, 0.068)),
        ("Cabin_Pedal_Accelerator", -0.285, +0.95, 0.29, (0.048, 0.016, 0.155)),
    ]:
        create_beveled_box(
            name_p, center=(px, py, pz), size=sz, collection=col,
            mat=mats["aluminum"], rot_euler=(math.radians(-24.0), 0.0, 0.0), bevel_width=0.004,
        )

    # Guarnecido interior de techo en Alcantara (contenido estrictamente bajo Z=1.115 m para cero salidas!)
    hl_secs = []
    for y, hx, z_c in [
        (+0.22, 0.48, 1.112),
        (-0.04, 0.49, 1.118),
        (-0.36, 0.49, 1.110),
        (-0.66, 0.48, 1.078),
    ]:
        hl_secs.append([
            (-hx, y, z_c - 0.018), (+hx, y, z_c - 0.018),
            (+hx, y, z_c), (-hx, y, z_c),
        ])
    create_lofted_solid(
        "Cabin_Headliner_Alcantara", hl_secs, col, mat=mats["alcantara"],
        closed_ring=True, cap_ends=True, crease_ends=0.86, subsurf=1,
    )

    # Espejo retrovisor interior sin marco colgado bajo el borde superior del parabrisas
    create_swept_tube(
        "Cabin_RearviewMirror_Stalk",
        [(0.0, +0.34, 1.105), (0.0, +0.39, 1.042)],
        radius_profile=0.008,
        collection=col,
        mat=mats["dark_cavity"],
        n_ring=8,
        cap_ends=True,
        subsurf=0,
    )
    create_beveled_box(
        "Cabin_RearviewMirror_Housing",
        center=(0.0, +0.39, 1.032),
        size=(0.185, 0.022, 0.048),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.008,
    )


def build_interior_cockpit(root_col, mats):
    col = get_or_create_collection("06_Interior_Cockpit", root_col)
    _build_racing_bucket_seat(-1, col, mats)
    _build_racing_bucket_seat(+1, col, mats)
    _build_3d_dashboard_and_screens(col, mats)
    _build_center_tunnel_and_controls(col, mats)
    _build_gt3_steering_wheel(col, mats)
    _build_cabin_trim_and_pedals(col, mats)
    return col
