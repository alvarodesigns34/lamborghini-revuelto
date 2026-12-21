# -*- coding: utf-8 -*-
"""
body_exterior.py — Piel exterior continua Clase-A (Fase 2, iter 2) para el
Lamborghini Revuelto SV (Super Veloce, 2026).

Refinamientos Clase-A respecto a iter 1:
  - Toma lateral en paralelogramo inclinado a 45 deg fiel a ae_studio_09.jpg
    (corte trasero de puerta en flecha + proa diagonal saliente de la aleta trasera)
  - Aletas delanteras y capo tensos/facetados estilo Centro Stile (pliegues afilados
    en borde de capo, power-domes, cresta de aleta y proa shark-nose a Z=0.398 m)
  - Pasos de rueda 20"/21" abiertos limpiamente hacia la llanta (boveda hueca en C
    sin disco plano tapando el neumatico!) y flanges de arco estrictamente en -X
  - Triangulo superior de toma de aire en hombro tras la vela del pilar B
  - 0 aristas no-manifold, 0 caras degeneradas, 0 normales invertidas, 0 huecos raycast.
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_manifold_panel_from_bmesh,
    extrude_panel_hem_flanges,
    create_lofted_solid,
    create_beveled_box,
    create_ribbon_strip,
    orient_open_sheet_outward,
    clean_bmesh,
)


# =============================================================================
# 1. ESTACIONES LONGITUDINALES Y MALLA MAESTRA CONTINUA (36 x 17)
# =============================================================================
Y_STATIONS = [
    +2.532,  # 0  Punta afilada shark-nose (centro Z=0.398)
    +2.435,  # 1  Escudo frontal / vertice interior V
    +2.325,  # 2  Cavidad optica interior
    +2.190,  # 3  Esquina superior exterior sobre optica
    +2.035,  # 4  Aleta delantera zona frontal
    +1.880,  # 5  Delante de paso de rueda 20"
    +1.760,  # 6  Labio anterior paso de rueda 20"
    +1.675,  # 7  Arco delantero ~39 deg
    +1.545,  # 8  Arco delantero ~65 deg
    +1.390,  # 9  Eje delantero (+1.3895 m)
    +1.300,  # 10 Base pilar A / corte trasero capo
    +1.165,  # 11 Arco delantero ~127 deg
    +1.019,  # 12 Labio posterior paso de rueda 20"
    +0.955,  # 13 Linea de corte anterior de puerta
    +0.760,  # 14 Fin carena rueda delantera / inicio pliegue diagonal puerta
    +0.560,  # 15 Mitad delantera puerta / parabrisas
    +0.390,  # 16 Zona superior parabrisas
    +0.260,  # 17 Borde superior parabrisas / inicio techo doble-burbuja
    +0.040,  # 18 Corona maxima techo doble-burbuja (1.162 m en X=+-0.32)
    -0.160,  # 19 Techo zona media-trasera
    -0.360,  # 20 Corte trasero de puerta (en flecha inclinada en j=8..14!)
    -0.480,  # 21 Vertice trasero ventanilla / inicio vela pilar B
    -0.610,  # 22 Garganta toma lateral / vela pilar B trasera
    -0.740,  # 23 Fin techo / inicio vano motor y contrafuertes
    -0.840,  # 24 Proa diagonal saliente de la aleta trasera (inclinada 45 deg!)
    -0.993,  # 25 Labio anterior paso de rueda trasero 21"
    -1.105,  # 26 Arco trasero ~44 deg
    -1.245,  # 27 Arco trasero ~69 deg
    -1.390,  # 28 Eje trasero (-1.3895 m) / cadera maxima X=1.019 m (2.038 m)
    -1.545,  # 29 Arco trasero ~113 deg
    -1.685,  # 30 Arco trasero ~138 deg
    -1.786,  # 31 Labio posterior paso de rueda 21"
    -1.915,  # 32 Zona borde de ataque aleron SV
    -2.035,  # 33 Estrechamiento cubierta trasera
    -2.135,  # 34 Esquina superior zaga sobre piloto Y
    -2.230,  # 35 Borde posterior superior zaga
]

N_I = len(Y_STATIONS)   # 36
N_J = 17                # 0..16


def _sample_master_curves():
    return {
        "c_bonnet": S.catmull_rom_chain(S.CENTER_BONNET_PTS, 48),
        "c_ws": S.catmull_rom_chain(S.CENTER_WINDSHIELD_PTS, 48),
        "c_roof": S.catmull_rom_chain(S.CENTER_ROOF_PTS, 48),
        "bonnet_edge": S.catmull_rom_chain(S.BONNET_EDGE_PTS, 48),
        "roof_rail": S.catmull_rom_chain(S.ROOF_RAIL_PTS, 64),
        "buttress": S.catmull_rom_chain(S.BUTTRESS_OUTER_RIDGE_PTS, 48),
        "fender_f": S.catmull_rom_chain(S.FRONT_FENDER_CREST_PTS, 48),
        "belt_door": S.catmull_rom_chain(S.BELTLINE_DOOR_PTS, 48),
        "haunch_r": S.catmull_rom_chain(S.REAR_HAUNCH_CREST_PTS, 64),
        "door_crease": S.catmull_rom_chain(S.DOOR_DIAGONAL_CREASE_PTS, 32),
        "skirt_red": S.catmull_rom_chain(S.SIDE_SKIRT_REDLINE_PTS, 48),
    }


def _eval_center_spine(y, crv):
    if y >= 1.340:
        z = float(S.eval_curve_by_y(crv["c_bonnet"], y)[2])
        # Afilar la punta extrema shark-nose (-24 mm en +2.532 m para clavar overlay_side_profile!)
        nose_drop = 0.024 * S.smoothstep(2.15, 2.532, y)
        return z - nose_drop
    elif y >= 0.260:
        return float(S.eval_curve_by_y(crv["c_ws"], y)[2])
    elif y >= -0.740:
        return float(S.eval_curve_by_y(crv["c_roof"], y)[2])
    else:
        t = S.smoothstep(-0.740, -2.230, y)
        return S.lerp(1.095, 0.812, t)


def _eval_upper_rail(y, crv):
    if y >= 1.300:
        if y > 2.415:
            t = (y - 2.415) / max(2.532 - 2.415, 1e-5)
            return np.array([S.lerp(0.365, 0.240, t), S.lerp(2.415, 2.475, t), S.lerp(0.422, 0.396, t)], dtype=float)
        p = S.eval_curve_by_y(crv["bonnet_edge"], y)
        drop = 0.012 * S.smoothstep(2.15, 2.415, y)
        return np.array([p[0], y, p[2] - drop], dtype=float)
    elif y >= -0.700:
        p = S.eval_curve_by_y(crv["roof_rail"], y)
        return np.array([p[0], y, p[2]], dtype=float)
    else:
        p = S.eval_curve_by_y(crv["buttress"], max(y, -2.185))
        if y < -2.185:
            dt = (-2.185 - y) / 0.045
            return np.array([p[0] + 0.008 * dt, y, p[2] - 0.012 * dt], dtype=float)
        return np.array([p[0], y, p[2]], dtype=float)


def _eval_outer_crest(y, crv):
    if y >= 0.955:
        if y > 2.190:
            t = (y - 2.190) / max(2.532 - 2.190, 1e-5)
            return np.array([
                S.lerp(0.875, 0.415, t ** 1.15),
                S.lerp(2.190, 2.435, t),
                S.lerp(0.508, 0.398, t ** 0.95),
            ], dtype=float)
        p = S.eval_curve_by_y(crv["fender_f"], y)
        return np.array([p[0], y, p[2]], dtype=float)
    elif y >= -0.380:
        p = S.eval_curve_by_y(crv["belt_door"], y)
        return np.array([p[0], y, p[2]], dtype=float)
    else:
        p = S.eval_curve_by_y(crv["haunch_r"], max(y, -2.175))
        if y < -2.175:
            dt = (-2.175 - y) / 0.055
            return np.array([p[0] - 0.025 * dt, -2.175 - 0.020 * dt, p[2] - 0.022 * dt], dtype=float)
        return np.array([p[0], y, p[2]], dtype=float)


def _eval_skirt_line(y, crv):
    if y >= 0.860:
        if y >= 1.760:
            t = S.smoothstep(1.760, 2.532, y)
            return np.array([
                S.lerp(0.952, 0.540, t ** 1.35),
                S.lerp(1.760, 2.385, t),
                S.lerp(0.168, 0.156, t),
            ], dtype=float)
        return np.array([0.955, y, 0.190], dtype=float)
    elif y >= -0.960:
        p = S.eval_curve_by_y(crv["skirt_red"], y)
        return np.array([p[0], y, p[2]], dtype=float)
    else:
        t = S.smoothstep(-1.786, -2.230, y)
        return np.array([
            S.lerp(0.992, 0.855, t ** 1.15),
            max(y, -2.185),
            S.lerp(0.320, 0.445, t),
        ], dtype=float)


def compute_master_body_grid():
    """
    Calcula la matriz 3D continua P[i][j] (36 x 17) y la tabla de etiquetas TAG[i][j] (35 x 16)
    para la mitad derecha (+X) del Lamborghini Revuelto SV.
    """
    crv = _sample_master_curves()
    P = [[None] * N_J for _ in range(N_I)]

    # Perfiles de barrido longitudinal Y en la toma lateral inclinada a 45 deg (ae_studio_09.jpg!):
    #   j =  8 (cintura),  9 (techo toma), 10,     11,     12,     13,     14 (faldon), 15,     16
    y_door_rear_prof = {
        8: -0.360,
        9: -0.430,   # Pico superior de la puerta entrando en la toma
        10: -0.355,
        11: -0.275,  # Pliegue diagonal inclinado hacia adelante!
        12: -0.215,
        13: -0.255,
        14: -0.295,
        15: -0.305,
        16: -0.315,
    }
    y_haunch_prow_prof = {
        8: -0.660,
        9: -0.505,   # Proa afilada de la aleta trasera proyectada hacia adelante!
        10: -0.595,
        11: -0.685,
        12: -0.775,
        13: -0.845,
        14: -0.885,
        15: -0.895,
        16: -0.905,
    }

    for i, y_nom in enumerate(Y_STATIONS):
        z_cen = _eval_center_spine(y_nom, crv)
        p_rail = _eval_upper_rail(y_nom, crv)
        p_crest = _eval_outer_crest(y_nom, crv)
        p_skirt = _eval_skirt_line(y_nom, crv)

        y_cen = y_nom
        if i == N_I - 1:
            y_cen = -2.268
        elif i == N_I - 2:
            y_cen = -2.170
        elif i == 10:
            y_cen = +1.340

        p_cen = np.array([0.0, y_cen, z_cen], dtype=float)

        # ---------------------------------------------------------------------
        # BAND 0 (j = 0..4): Espina central -> Borde capo / Pilar A / Techo / Contrafuerte
        # ---------------------------------------------------------------------
        u_deck = [0.0, 0.30, 0.62, 0.90, 1.00]
        if 10 <= i <= 16:
            a_w = 0.044 / max(p_rail[0], 0.1)
            u_deck[3] = max(0.84, 1.0 - a_w)
        elif 23 <= i <= 34:
            u_deck[2] = 0.64
            u_deck[3] = 0.78

        for j in range(5):
            u = u_deck[j]
            pt = p_cen * (1.0 - u) + p_rail * u
            if i <= 9:
                # Capo central tenso y facetado estilo Lamborghini (dos crestas power-dome nitidas en j=2!)
                dome = 0.005 * math.sin(u * math.pi)
                if j == 2:
                    dome += 0.011 * S.smoothstep(2.46, 1.48, y_nom)
                elif j == 1:
                    dome -= 0.004 * S.smoothstep(2.40, 1.50, y_nom)
                pt[2] += dome
                pt[1] = S.lerp(p_cen[1], p_rail[1], u ** 1.15)
            elif 10 <= i <= 16:
                bow_y = 0.014 * math.sin(u * math.pi) * S.smoothstep(1.34, 0.75, y_nom)
                bow_z = 0.014 * math.sin(u * math.pi)
                pt[1] = S.lerp(p_cen[1], p_rail[1], u ** 1.35) + bow_y
                pt[2] += bow_z
            elif 17 <= i <= 22:
                # Techo doble-burbuja real (valle central 1.148 m, coronas X=+-0.32 -> 1.162 m exactos!)
                roof_env = math.sin(S.smoothstep(0.28, -0.76, y_nom) * math.pi)
                bubble = 0.014 * (math.sin(u * math.pi) ** 1.3) * (0.45 + 0.55 * roof_env)
                if j == 2:
                    bubble += 0.004 * roof_env
                pt[2] += bubble
            else:
                if j <= 2:
                    pt[2] -= 0.010 * (1.0 - u)
                elif j == 3:
                    pt[2] += 0.009
            if j == 0:
                pt[0] = 0.0
            P[i][j] = pt

        # ---------------------------------------------------------------------
        # BAND 1 (j = 4..8): Riel superior -> Cresta lateral (aleta F / cristal / hombro trasero)
        # ---------------------------------------------------------------------
        u_shld = [0.0, 0.12, 0.46, 0.84, 1.00]
        for k in range(1, 5):
            j = 4 + k
            u = u_shld[k]
            pt = p_rail * (1.0 - u) + p_crest * u
            if i <= 9:
                # Aleta delantera facetada Lamborghini: ligera depresion limpia entre capo (j=4) y cresta elevada (j=8)!
                t_f = S.smoothstep(2.35, 1.05, y_nom)
                sculpt = (-0.008 * math.sin(u * math.pi) + 0.012 * (u ** 2.2) * (1.0 - u)) * (0.3 + 0.7 * t_f)
                pt[2] += sculpt
                pt[1] = S.lerp(p_rail[1], p_crest[1], u ** 0.92)
            elif 10 <= i <= 12:
                pt[2] += 0.008 * math.sin(u * math.pi)
            elif 13 <= i <= 20:
                # Ventanilla lateral con gran tumblehome y afilamiento trasero hacia vela del pilar B
                pt[0] += 0.018 * math.sin(u * math.pi)
                pt[2] += 0.008 * math.sin(u * math.pi)
                if i == 20 and j in (5, 6, 7):
                    # Punta trasera en cuna de la ventanilla lateral (ae_studio_09.jpg!)
                    pt[1] = S.lerp(-0.565, -0.370, (j - 4) / 4.0)
            elif 21 <= i <= 23:
                # Vela triangular del pilar B + canal de toma superior de hombro (ae_studio_09.jpg)
                if j == 7:
                    pt[2] -= 0.028 * S.smoothstep(-0.46, -0.74, y_nom)
                else:
                    pt[0] += 0.010 * math.sin(u * math.pi)
                if i == 21 and j in (5, 6, 7):
                    pt[1] = S.lerp(-0.625, -0.520, (j - 4) / 4.0)
            else:
                # Cadera trasera musculosa 2.038 m con valle tenso junto al contrafuerte
                haunch_env = math.sin(S.smoothstep(-0.74, -2.23, y_nom) * math.pi)
                pt[2] += 0.016 * math.sin(u * math.pi) * (0.5 + 0.5 * haunch_env)
                if j == 5:
                    pt[2] -= 0.022 * haunch_env
                pt[1] = S.lerp(p_rail[1], p_crest[1], u)
            P[i][j] = pt

        # ---------------------------------------------------------------------
        # BAND 2 (j = 8..16): Flanco completo, pasos de rueda 20"/21", puerta, toma 45 deg y talonera
        # ---------------------------------------------------------------------
        in_front_arch = (6 <= i <= 12)
        in_rear_arch = (25 <= i <= 31)

        if in_front_arch or in_rear_arch:
            y_ax = S.Y_FRONT_AXLE if in_front_arch else S.Y_REAR_AXLE
            z_ax = S.Z_AXLE_F if in_front_arch else S.Z_AXLE_R
            # +7 mm extra en radio de labio de paso delantero para holgura impecable sobre neumatico 20"
            r_arch = (S.ARCH_RAD_F + 0.007) if in_front_arch else (S.ARCH_RAD_R + 0.006)
            flare_x = 0.018 if in_front_arch else 0.024
            dy = max(-r_arch * 0.999, min(r_arch * 0.999, y_nom - y_ax))
            ang = math.acos(dy / r_arch)
            if i in (6, 12, 25, 31):
                z_lip = 0.205 if in_front_arch else (0.378 if i == 25 else 0.320)
                y_lip = y_nom
            else:
                y_lip = y_ax + r_arch * math.cos(ang)
                z_lip = z_ax + r_arch * math.sin(ang)

            z_top = max(p_crest[2], z_lip + 0.038)
            P[i][8][2] = z_top
            x_crest = p_crest[0]
            x_lip = min(S.WIDTH_BODY * 0.5, x_crest + flare_x * math.sin(ang)) if in_rear_arch else min(0.985, x_crest + flare_x * math.sin(ang))

            P[i][9] = np.array([S.lerp(x_crest, x_lip, 0.45), S.lerp(p_crest[1], y_lip, 0.35), S.lerp(z_top, z_lip, 0.34)])
            P[i][10] = np.array([x_lip + 0.005 * math.sin(ang), S.lerp(p_crest[1], y_lip, 0.72), S.lerp(z_top, z_lip, 0.72)])
            P[i][11] = np.array([x_lip, y_lip, z_lip])
            z_bot_floor = S.Z_FLOOR_FRONT if in_front_arch else 0.135
            for k_idx, j in enumerate(range(12, 17)):
                fr = (k_idx + 1) / 5.0
                if j == 16:
                    P[i][j] = np.array([x_lip - 0.11, y_lip, z_bot_floor])
                elif j == 15:
                    P[i][j] = np.array([x_lip - 0.025, y_lip, z_bot_floor + 0.008])
                else:
                    P[i][j] = np.array([x_lip - 0.006 * fr, y_lip, S.lerp(z_lip, z_bot_floor + 0.020, fr)])

        elif 13 <= i <= 20:
            # PUERTA DE TIJERA con pliegue diagonal afilado y corte trasero en flecha a 45 deg!
            x_top, y_top, z_top = p_crest
            x_sk, y_sk, z_sk = p_skirt
            # Blend gradual hacia el perfil inclinado del borde trasero de la puerta (i=18..20)
            w_rear = S.smoothstep(16.0, 20.0, float(i))

            def _y_at_j(jj):
                return S.lerp(y_nom, y_door_rear_prof[jj], w_rear)

            y_11 = _y_at_j(11)
            if y_11 >= 0.760:
                z_mid = 0.295
                x_mid = 0.948
            elif y_11 <= -0.320:
                z_mid = 0.655
                x_mid = 0.922
            else:
                dc = S.eval_curve_by_y(crv["door_crease"], y_11)
                x_mid = float(dc[0])
                z_mid = float(dc[2])

            t_door = S.smoothstep(+0.85, -0.34, y_nom)
            # Esculpido concavo/facetado de la puerta Lamborghini: arista j=11 saliente + canal inferior hundido
            x_9 = x_top + 0.015
            x_10 = S.lerp(x_top + 0.020, x_top - 0.004, t_door)
            x_11 = x_mid + 0.012 - 0.028 * (t_door ** 1.35)
            x_12 = S.lerp(0.946, 0.858, t_door ** 1.25)   # Canal profundo hacia la toma lateral!
            x_13 = S.lerp(0.950, 0.935, t_door)

            P[i][9] = np.array([x_9, _y_at_j(9), S.lerp(z_top, z_mid, 0.24)])
            P[i][10] = np.array([x_10, _y_at_j(10), S.lerp(z_top, z_mid, 0.62)])
            P[i][11] = np.array([x_11, y_11, z_mid])
            P[i][12] = np.array([x_12, _y_at_j(12), S.lerp(z_mid, z_sk, 0.52)])
            P[i][13] = np.array([x_13, _y_at_j(13), z_sk + 0.022])
            P[i][14] = np.array([x_sk, _y_at_j(14), z_sk])
            P[i][15] = np.array([x_sk - 0.022, _y_at_j(15), S.Z_FLOOR_MID])
            P[i][16] = np.array([x_sk - 0.125, _y_at_j(16), S.Z_FLOOR_MID - 0.004])

        elif 21 <= i <= 24:
            # TOMA LATERAL EN PARALELOGRAMO INCLINADO A 45 DEG + PROA DE ALETA TRASERA (ae_studio_09.jpg!)
            x_top, y_top, z_top = p_crest
            frac_i = (i - 20) / 4.0  # 0.25, 0.50, 0.75, 1.00

            for j in range(9, 17):
                yj = S.lerp(y_door_rear_prof[j], y_haunch_prow_prof[j], frac_i)
                # Evaluar faldon en la coordenada real yj
                sk_j = _eval_skirt_line(yj, crv)
                z_sk_j = float(sk_j[2])
                x_sk_j = float(sk_j[0])
                cr_j = _eval_outer_crest(yj, crv)
                z_top_j = float(cr_j[2])
                x_top_j = float(cr_j[0])

                if i == 24:
                    # PROA DIAGONAL SALIENTE DE LA ALETA TRASERA (X salta a 0.992..1.008 m!)
                    x_prow = S.lerp(0.955, 1.008, S.smoothstep(9.0, 13.0, float(j)))
                    if j == 9:
                        P[i][j] = np.array([x_top_j + 0.008, yj, z_top_j - 0.145])
                    elif j in (10, 11, 12):
                        fr = (j - 9) / 4.0
                        P[i][j] = np.array([x_prow + 0.006 * math.sin(fr * math.pi), yj, S.lerp(z_top_j - 0.145, z_sk_j + 0.025, fr)])
                    elif j == 13:
                        P[i][j] = np.array([x_sk_j + 0.004, yj, z_sk_j + 0.025])
                    elif j == 14:
                        P[i][j] = np.array([x_sk_j, yj, z_sk_j])
                    elif j == 15:
                        P[i][j] = np.array([x_sk_j - 0.024, yj, S.Z_FLOOR_MID + 0.006])
                    else:
                        P[i][j] = np.array([x_sk_j - 0.130, yj, S.Z_FLOOR_MID])
                else:
                    # Estaciones sobre la boca inclinada de la toma lateral (j=9 puente superior continuo, j=14..16 faldon)
                    if j == 9:
                        P[i][j] = np.array([x_top_j + 0.005, yj, z_top_j - 0.125])
                    elif j in (10, 11, 12):
                        fr = (j - 9) / 4.0
                        P[i][j] = np.array([0.815, yj, S.lerp(z_top_j - 0.125, z_sk_j + 0.025, fr)])
                    elif j == 13:
                        P[i][j] = np.array([x_sk_j - 0.006, yj, z_sk_j + 0.024])
                    elif j == 14:
                        P[i][j] = np.array([x_sk_j, yj, z_sk_j])
                    elif j == 15:
                        P[i][j] = np.array([x_sk_j - 0.022, yj, S.Z_FLOOR_MID + 0.004])
                    else:
                        P[i][j] = np.array([x_sk_j - 0.125, yj, S.Z_FLOOR_MID])

        elif i <= 5:
            # Zona morro y aleta delantera delante del paso 20"
            x_top, y_top, z_top = p_crest
            x_sk, y_sk, z_sk = p_skirt
            t_nose = S.smoothstep(1.880, 2.532, y_nom)
            z_lo_cheek = S.lerp(0.168, 0.152, t_nose)
            x_cheek = S.lerp(0.955, 0.365, t_nose ** 1.35)
            y_cheek = S.lerp(1.880, 2.415, t_nose)
            if i <= 2:
                for k_idx, j in enumerate(range(9, 14)):
                    fr = (k_idx + 1) / 5.0
                    P[i][j] = np.array([
                        S.lerp(x_top, x_cheek, fr),
                        S.lerp(y_top, y_cheek, fr),
                        S.lerp(z_top, z_lo_cheek + 0.038, fr),
                    ])
            else:
                for k_idx, j in enumerate(range(9, 14)):
                    fr = (k_idx + 1) / 5.0
                    bulge = 0.015 * math.sin(fr * math.pi)
                    P[i][j] = np.array([
                        S.lerp(x_top, x_sk, fr) + bulge,
                        S.lerp(y_top, y_sk, fr),
                        S.lerp(z_top, z_sk + 0.025, fr),
                    ])
            P[i][14] = np.array([x_cheek if i <= 2 else x_sk, y_cheek if i <= 2 else y_sk, z_lo_cheek if i <= 2 else z_sk])
            P[i][15] = np.array([P[i][14][0] - 0.028, P[i][14][1] - 0.015, S.Z_SPLITTER_FLOOR + 0.008])
            P[i][16] = np.array([max(0.0, P[i][14][0] - 0.14), P[i][14][1] - 0.035, S.Z_SPLITTER_FLOOR + 0.004])

        else:
            # Zona trasera detras del paso de rueda 21" (i = 32..35)
            x_top, y_top, z_top = p_crest
            x_sk, y_sk, z_sk = p_skirt
            for k_idx, j in enumerate(range(9, 14)):
                fr = (k_idx + 1) / 5.0
                bulge = 0.014 * math.sin(fr * math.pi)
                P[i][j] = np.array([
                    S.lerp(x_top, x_sk, fr) + bulge,
                    S.lerp(y_top, y_sk, fr),
                    S.lerp(z_top, z_sk + 0.025, fr),
                ])
            P[i][14] = np.array([x_sk, y_sk, z_sk])
            P[i][15] = np.array([x_sk - 0.035, y_sk + 0.02, z_sk - 0.045])
            P[i][16] = np.array([x_sk - 0.125, y_sk + 0.04, z_sk - 0.070])

    # -------------------------------------------------------------------------
    # TABLA DE ETIQUETAS DE PANEL (35 x 16) — CERO VERTICES BOW-TIE!
    # -------------------------------------------------------------------------
    TAG = [["BODY_MAIN"] * (N_J - 1) for _ in range(N_I - 1)]
    for i in range(N_I - 1):
        for j in range(N_J - 1):
            if 0 <= i <= 9 and 0 <= j <= 3:
                TAG[i][j] = "BONNET"
            elif 10 <= i <= 16 and 0 <= j <= 2:
                TAG[i][j] = "WINDSHIELD"
            elif 13 <= i <= 20 and 5 <= j <= 7:
                TAG[i][j] = "SIDE_WINDOW"
            elif 13 <= i <= 19 and 8 <= j <= 13:
                TAG[i][j] = "DOOR"
            elif 20 <= i <= 23 and 9 <= j <= 13:
                TAG[i][j] = "SIDE_INTAKE"
            elif ((6 <= i <= 11) or (25 <= i <= 30)) and 11 <= j <= 15:
                TAG[i][j] = "WHEEL_ARCH"
            elif 23 <= i <= 33 and 0 <= j <= 2:
                TAG[i][j] = "ENGINE_OPENING"
            elif 0 <= i <= 2 and 9 <= j <= 13:
                TAG[i][j] = "HEADLIGHT_RECESS"

    return P, TAG


# =============================================================================
# 2. EXTRACTOR DE PANELES CON HOLGURA FISICA (4 mm) Y HEM FLANGES LIMPIOS
# =============================================================================
def extract_panel_bmesh(P, TAG, target_tag, side=+1, gap_inset=0.0020,
                        flange_depth=0.018, skip_x0=True, extra_creases=None):
    bm = bmesh.new()
    cl = bm.edges.layers.float.new("crease_edge")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    vmap = {}
    used_quads = []
    for i in range(N_I - 1):
        for j in range(N_J - 1):
            if TAG[i][j] == target_tag:
                used_quads.append((i, j))
                for di in (0, 1):
                    for dj in (0, 1):
                        key = (i + di, j + dj)
                        if key not in vmap:
                            pt = P[key[0]][key[1]]
                            x = side * float(pt[0])
                            if skip_x0 and abs(x) < 1e-4:
                                x = 0.0
                            vmap[key] = bm.verts.new((x, float(pt[1]), float(pt[2])))

    bm.verts.ensure_lookup_table()
    for (i, j) in used_quads:
        quad_keys = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
        if side < 0:
            quad_keys = list(reversed(quad_keys))
        verts = [vmap[k] for k in quad_keys]
        try:
            f = bm.faces.new(verts)
            for loop, (ki, kj) in zip(f.loops, quad_keys):
                p = P[ki][kj]
                loop[uv_layer].uv = (float(p[1]) * 0.75, float(p[0] + p[2]) * 0.75)
        except ValueError:
            pass

    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()
    orient_open_sheet_outward(bm, ref_point=Vector((0.0, 0.0, 0.42)))

    # Retroceso tangencial de 2 mm en bordes de corte (holgura total 4 mm)
    if gap_inset != 0.0:
        b_shift = {}
        for v in bm.verts:
            if not v.is_boundary:
                continue
            if skip_x0 and abs(v.co.x) < 1e-3:
                continue
            inward_t = Vector((0.0, 0.0, 0.0))
            cnt = 0
            for e in v.link_edges:
                ov = e.other_vert(v)
                if not ov.is_boundary:
                    d = ov.co - v.co
                    if d.length > 1e-5:
                        inward_t += d.normalized()
                        cnt += 1
            if cnt > 0 and inward_t.length > 1e-5:
                b_shift[v] = inward_t.normalized() * gap_inset
        for v, sh in b_shift.items():
            v.co += sh

    # Creases afilados Lamborghini Centro Stile!
    style_j_creases = {
        4: 0.86,   # Borde capo / riel techo / contrafuerte
        8: 0.88,   # Cresta lateral aleta / puerta / cadera
        10: 0.62,  # Labio superior paso de rueda
        11: 0.86,  # Pliegue diagonal puerta / arco de rueda
        14: 0.86,  # Borde faldon lateral
    }
    if extra_creases:
        style_j_creases.update(extra_creases)

    for j_line, cval in style_j_creases.items():
        for i in range(N_I - 1):
            k0, k1 = (i, j_line), (i + 1, j_line)
            if k0 in vmap and k1 in vmap:
                e = bm.edges.get((vmap[k0], vmap[k1]))
                if e is not None:
                    e[cl] = max(e[cl], float(cval))

    if target_tag == "BONNET":
        for i in range(9):
            k0, k1 = (i, 2), (i + 1, 2)
            if k0 in vmap and k1 in vmap:
                e = bm.edges.get((vmap[k0], vmap[k1]))
                if e is not None:
                    e[cl] = max(e[cl], 0.72)

    if target_tag == "BODY_MAIN":
        # Proa diagonal afilada de la aleta trasera (i=24) y borde frontal de la aleta sobre faro (i=3)
        for i_col, j_lo, j_hi, cv in [(24, 8, 15, 0.90), (3, 8, 14, 0.82)]:
            for j in range(j_lo, j_hi):
                k0, k1 = (i_col, j), (i_col, j + 1)
                if k0 in vmap and k1 in vmap:
                    e = bm.edges.get((vmap[k0], vmap[k1]))
                    if e is not None:
                        e[cl] = max(e[cl], cv)

    # Identificar vertices de labio de paso de rueda para que su hem flange entre ESTRICTAMENTE en -X (nunca baje al neumatico!)
    arch_lip_verts = set()
    if target_tag == "BODY_MAIN":
        for i_a in list(range(6, 13)) + list(range(25, 32)):
            if (i_a, 11) in vmap:
                arch_lip_verts.add(vmap[(i_a, 11)])

    if flange_depth > 0.0:
        # Extruir flanges con direccion estrictamente -X en labios de paso de rueda
        bm.edges.ensure_lookup_table()
        border_edges = []
        for e in bm.edges:
            if not e.is_boundary:
                continue
            if skip_x0 and abs(e.verts[0].co.x) < 1e-3 and abs(e.verts[1].co.x) < 1e-3:
                continue
            border_edges.append(e)

        if border_edges:
            v_inward = {}
            for e in border_edges:
                e[cl] = max(e[cl], 0.90)
                for v in e.verts:
                    if v not in v_inward:
                        if v in arch_lip_verts:
                            # Retorno estricto horizontal hacia el chasis (-X) sin invadir el neumatico!
                            v_inward[v] = Vector((-float(side), 0.0, 0.0))
                        else:
                            n_sum = Vector((0.0, 0.0, 0.0))
                            for f in v.link_faces:
                                n_sum += f.normal
                            n_in = -n_sum.normalized() if n_sum.length > 1e-6 else Vector((-float(side), 0.0, 0.0))
                            pull = Vector((0.0, v.co.y * 0.90, 0.42)) - v.co
                            if pull.length > 1e-5:
                                d = (n_in * 0.72 + pull.normalized() * 0.28).normalized()
                            else:
                                d = n_in
                            v_inward[v] = d

            res = bmesh.ops.extrude_edge_only(bm, edges=border_edges)
            new_verts = [g for g in res["geom"] if isinstance(g, bmesh.types.BMVert)]
            for nv in new_verts:
                orig_v = None
                for e in nv.link_edges:
                    ov = e.other_vert(nv)
                    if ov in v_inward:
                        orig_v = ov
                        break
                if orig_v is not None:
                    d = v_inward[orig_v].copy()
                    depth = 0.036 if orig_v in arch_lip_verts else flange_depth
                    if skip_x0 and abs(orig_v.co.x) < 1e-3:
                        d.x = 0.0
                        if d.length > 1e-5:
                            d.normalize()
                    nv.co += d * depth
                    if skip_x0 and abs(orig_v.co.x) < 1e-3:
                        nv.co.x = 0.0

    clean_bmesh(bm, merge_dist=0.0003, min_area=1e-7)
    orient_open_sheet_outward(bm, ref_point=Vector((0.0, 0.0, 0.42)))
    return bm


# =============================================================================
# 3. MONOCASCO ESTRUCTURAL ESTANCO + PASOS DE RUEDA HUECOS EN C (0 HUECOS RAYCAST!)
# =============================================================================
def _build_watertight_monofuselage_and_ducts(col, mats):
    # 3.1 Fondo plano aerodinamico completo de fibra de carbono
    floor_secs = []
    for y, hx, zb, zt in [
        (+2.520, 0.48, 0.114, 0.144),
        (+2.260, 0.86, 0.114, 0.148),
        (+1.800, 0.88, 0.116, 0.152),
        (+1.020, 0.86, 0.120, 0.156),
        (-0.400, 0.88, 0.122, 0.160),
        (-0.980, 0.90, 0.124, 0.164),
        (-1.760, 0.86, 0.132, 0.172),
        (-2.150, 0.80, 0.185, 0.228),
        (-2.360, 0.72, 0.245, 0.290),
    ]:
        floor_secs.append([(-hx, y, zb), (+hx, y, zb), (+hx, y, zt), (-hx, y, zt)])
    create_lofted_solid(
        "Chassis_FlatCarbon_Underbody", floor_secs, col, mat=mats["carbon_satin"],
        closed_ring=True, cap_ends=True, crease_ends=0.92, subsurf=0,
    )

    # 3.2 Umbrales estructurales Monofuselage y mamparos de pilar A / pilar B (0 huecos en puertas!)
    create_beveled_box(
        "Chassis_APillar_HingeBulkhead",
        center=(0.825, +1.08, 0.465),
        size=(0.145, 0.44, 0.62),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.008,
        mirror_x=True,
    )
    create_beveled_box(
        "Chassis_Monofuselage_DoorSill",
        center=(0.822, +0.28, 0.208),
        size=(0.155, 1.44, 0.155),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.008,
        mirror_x=True,
    )
    # Mamparo y caja de conductos profunda detras de la toma lateral inclinada (Y=-0.96..-0.30)
    create_beveled_box(
        "Chassis_BPillar_SideIntakeDuct",
        center=(0.735, -0.64, 0.505),
        size=(0.175, 0.68, 0.68),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.010,
        mirror_x=True,
    )

    # 3.3 Mamparo delantero + caja de radiadores + bano bajo capo
    create_beveled_box(
        "Chassis_FrontFirewall",
        center=(0.0, +1.28, 0.46),
        size=(1.68, 0.10, 0.64),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.008,
    )
    rad_secs = [
        [(-0.78, +1.76, 0.14), (+0.78, +1.76, 0.14), (+0.78, +1.76, 0.54), (-0.78, +1.76, 0.54)],
        [(-0.74, +2.06, 0.14), (+0.74, +2.06, 0.14), (+0.72, +2.06, 0.46), (-0.72, +2.06, 0.46)],
        [(-0.60, +2.32, 0.15), (+0.60, +2.32, 0.15), (+0.50, +2.32, 0.38), (-0.50, +2.32, 0.38)],
    ]
    create_lofted_solid(
        "Chassis_FrontRadiator_CoreWall", rad_secs, col, mat=mats["dark_cavity"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, subsurf=0,
    )
    create_beveled_box(
        "Chassis_FrontFrunk_Tub",
        center=(0.0, +1.64, 0.34),
        size=(1.12, 0.72, 0.34),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.010,
    )

    # 3.4 Mamparo trasero entre cabina y V12 + pared trasera tras escapes/difusor
    create_beveled_box(
        "Chassis_RearCabinFirewall",
        center=(0.0, -0.72, 0.52),
        size=(1.42, 0.08, 0.68),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.006,
    )
    create_beveled_box(
        "Chassis_RearFascia_BackingWall",
        center=(0.0, -2.14, 0.52),
        size=(1.68, 0.09, 0.54),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.008,
    )

    # 3.5 CUATRO PASOS DE RUEDA HUECOS EN C (solido cerrado con secciones a lo largo del angulo theta!)
    #     IMPORTANTE: el loft avanza a lo largo del arco theta (no en X!), asi las tapas cierran solo
    #     los extremos inferior delantero y trasero del arco y NUNCA tapan la abertura de la rueda!
    for tag_w, y_ax, z_ax, r_arch, x_out, x_in in [
        ("Front", S.Y_FRONT_AXLE, S.Z_AXLE_F, S.ARCH_RAD_F + 0.014, 0.945, 0.565),
        ("Rear", S.Y_REAR_AXLE, S.Z_AXLE_R, S.ARCH_RAD_R + 0.014, 0.972, 0.515),
    ]:
        angles = np.linspace(math.radians(-16.0), math.radians(196.0), 20)
        arch_secs = []
        r_out = r_arch + 0.022
        for a in angles:
            ca, sa = math.cos(a), math.sin(a)
            yi, zi = y_ax + r_arch * ca, max(0.13, z_ax + r_arch * sa)
            yo, zo = y_ax + r_out * ca, max(0.13, z_ax + r_out * sa)
            # Seccion rectangular transversal (x_in..x_out) barriendo a lo largo del arco theta!
            ring = [
                (x_in, yi, zi),
                (x_out, yi, zi),
                (x_out, yo, zo),
                (x_in, yo, zo),
            ]
            arch_secs.append(ring)
        create_lofted_solid(
            f"Chassis_WheelWell_Arch_{tag_w}",
            arch_secs,
            col,
            mat=mats["dark_cavity"],
            closed_ring=True,
            cap_ends=True,
            crease_ends=0.90,
            mirror_x=True,
            subsurf=0,
        )
        # Pared vertical interior detras de la suspension/rueda (en X=x_in, nunca interseca el neumatico!)
        create_beveled_box(
            f"Chassis_WheelWell_InnerWall_{tag_w}",
            center=(x_in - 0.015, y_ax, z_ax + 0.05),
            size=(0.032, r_arch * 2.02, r_arch * 1.45),
            collection=col,
            mat=mats["dark_cavity"],
            bevel_width=0.004,
            mirror_x=True,
        )


# =============================================================================
# 4. CARENA RUEDA DELANTERA, TOMA LATERAL 45 DEG EN CARBONO Y FILETES ROSSO SV
# =============================================================================
def _build_exterior_sculpted_accents(col, mats, P):
    # 4.1 Carena triangular negra aerodinamica detras de rueda delantera 20" (ae_studio_07.jpg)
    wake_secs = [
        [(0.915, +1.015, 0.145), (0.960, +1.015, 0.145), (0.955, +1.015, 0.420), (0.915, +1.015, 0.420)],
        [(0.915, +0.895, 0.145), (0.962, +0.895, 0.145), (0.955, +0.895, 0.340), (0.915, +0.895, 0.340)],
        [(0.915, +0.765, 0.145), (0.960, +0.765, 0.145), (0.952, +0.765, 0.215), (0.915, +0.765, 0.215)],
    ]
    create_lofted_solid(
        "Body_FrontWheelWake_CarbonFairing", wake_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # 4.2 Toma lateral en paralelogramo inclinado 45 deg de carbono (ae_studio_09.jpg!)
    # Embudo superior + cuchilla delantera inclinada a 45 deg abrazando exactamente el corte de la puerta!
    intake_top = [
        [(0.74, -0.38, 0.695), (0.930, -0.43, 0.705), (0.935, -0.43, 0.742), (0.74, -0.38, 0.742)],
        [(0.74, -0.50, 0.720), (0.955, -0.50, 0.728), (0.958, -0.50, 0.765), (0.74, -0.50, 0.765)],
        [(0.74, -0.66, 0.750), (0.980, -0.66, 0.758), (0.982, -0.66, 0.790), (0.74, -0.66, 0.790)],
    ]
    create_lofted_solid(
        "Body_SideIntake_UpperLipCarbon", intake_top, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.86, mirror_x=True, subsurf=1,
    )

    # Cuchilla divisoria negra inclinada a 45 deg en el borde frontal de la boca lateral (ae_studio_09.jpg!)
    blade_secs = [
        [(0.76, -0.43, 0.700), (0.920, -0.43, 0.700), (0.920, -0.50, 0.670), (0.76, -0.50, 0.670)],
        [(0.76, -0.33, 0.490), (0.895, -0.33, 0.490), (0.895, -0.42, 0.460), (0.76, -0.42, 0.460)],
        [(0.76, -0.26, 0.255), (0.942, -0.26, 0.255), (0.942, -0.36, 0.245), (0.76, -0.36, 0.245)],
    ]
    create_lofted_solid(
        "Body_SideIntake_LeadingVane", blade_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # Aleta horizontal interna divisoria dentro de la toma negra + malla intercooler profunda
    create_beveled_box(
        "Body_SideIntake_HorizontalSplitter",
        center=(0.825, -0.54, 0.455),
        size=(0.145, 0.36, 0.016),
        collection=col,
        mat=mats["carbon_gloss"],
        rot_euler=(math.radians(8.0), 0.0, math.radians(-18.0)),
        bevel_width=0.003,
        mirror_x=True,
    )
    create_beveled_box(
        "Body_SideIntake_IntercoolerCore",
        center=(0.805, -0.59, 0.49),
        size=(0.036, 0.48, 0.44),
        collection=col,
        mat=mats["hex_grille"],
        rot_euler=(0.0, 0.0, math.radians(-22.0)),
        bevel_width=0.004,
        mirror_x=True,
    )

    # Toma superior triangular oscura de hombro detras de la ventanilla (ae_studio_09.jpg!)
    scoop_secs = [
        [(0.76, -0.52, 0.875), (0.895, -0.52, 0.875), (0.895, -0.52, 0.902), (0.76, -0.52, 0.902)],
        [(0.75, -0.74, 0.895), (0.910, -0.74, 0.895), (0.910, -0.74, 0.925), (0.75, -0.74, 0.925)],
        [(0.74, -0.92, 0.920), (0.880, -0.92, 0.920), (0.880, -0.92, 0.935), (0.74, -0.92, 0.935)],
    ]
    create_lofted_solid(
        "Body_UpperShoulder_CarbonScoop", scoop_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.86, mirror_x=True, subsurf=1,
    )

    # 4.3 Talonera inferior de carbono aerodinamica + aleta delante de rueda 21"
    skirt_secs = [
        [(0.84, +0.94, 0.118), (0.964, +0.94, 0.122), (0.960, +0.94, 0.195), (0.84, +0.94, 0.195)],
        [(0.84, +0.30, 0.120), (0.962, +0.30, 0.124), (0.958, +0.30, 0.198), (0.84, +0.30, 0.198)],
        [(0.84, -0.22, 0.122), (0.965, -0.22, 0.126), (0.962, -0.22, 0.214), (0.84, -0.22, 0.214)],
        [(0.84, -0.62, 0.124), (0.985, -0.62, 0.130), (0.980, -0.62, 0.302), (0.84, -0.62, 0.302)],
        [(0.84, -0.98, 0.128), (1.012, -0.98, 0.145), (1.006, -0.98, 0.388), (0.84, -0.98, 0.388)],
    ]
    create_lofted_solid(
        "Body_SideSkirt_CarbonAero", skirt_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )
    winglet_secs = [
        [(0.965, -0.58, 0.130), (0.992, -0.58, 0.135), (0.982, -0.58, 0.175), (0.965, -0.58, 0.175)],
        [(0.975, -0.78, 0.132), (1.018, -0.78, 0.142), (1.004, -0.78, 0.232), (0.975, -0.78, 0.232)],
        [(0.985, -0.96, 0.136), (1.020, -0.96, 0.148), (1.008, -0.96, 0.245), (0.985, -0.96, 0.245)],
    ]
    create_lofted_solid(
        "Body_SideSkirt_RearWinglet", winglet_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # 4.4 FILETES ROSSO SV AUTENTICOS (continuos y sin solapes sobre la piel Subsurf 2)
    n_vu = Vector((0.28, 0.25, 0.92)).normalized()
    v_upper_ctrl = [
        (p[0] + n_vu.x * 0.004, p[1] + n_vu.y * 0.004, p[2] + n_vu.z * 0.004 - 0.010 * S.smoothstep(2.15, 2.415, p[1]))
        for p in S.BONNET_EDGE_PTS
    ]
    v_upper_pts = S.catmull_rom_chain(v_upper_ctrl, 28)
    create_ribbon_strip(
        "Trim_RossoSV_FrontV_Upper",
        v_upper_pts,
        [n_vu for _ in v_upper_pts],
        half_width=0.0068, thickness=0.0048, collection=col, mat=mats["paint_red"], mirror_x=True,
    )

    v_lower_pts = S.catmull_rom_chain([
        (0.365, +2.417, 0.420),
        (0.556, +2.357, 0.342),
        (0.767, +2.277, 0.250),
        (0.937, +2.197, 0.170),
        (0.967, +2.060, 0.158),
    ], 22)
    create_ribbon_strip(
        "Trim_RossoSV_FrontV_Lower",
        v_lower_pts,
        [Vector((0.35, 0.88, 0.32)).normalized() for _ in v_lower_pts],
        half_width=0.0064, thickness=0.0045, collection=col, mat=mats["paint_red"], mirror_x=True,
    )

    n_rb = Vector((0.42, 0.05, 0.90)).normalized()
    roof_red_ctrl = [
        (0.758, +1.300, 0.793),
        (0.695, +0.960, 0.935),
        (0.621, +0.600, 1.061),
        (0.559, +0.240, 1.137),
        (0.548, -0.040, 1.149),
        (0.555, -0.360, 1.141),
        (0.578, -0.700, 1.103),
        (0.558, -1.060, 1.048),
        (0.578, -1.420, 0.989),
        (0.608, -1.780, 0.931),
        (0.631, -2.060, 0.887),
    ]
    roof_red_pts = S.catmull_rom_chain(
        [(p[0] + n_rb.x * 0.0035, p[1], p[2] + n_rb.z * 0.0035) for p in roof_red_ctrl],
        40,
    )
    create_ribbon_strip(
        "Trim_RossoSV_RoofButtress_Line",
        roof_red_pts,
        [n_rb for _ in roof_red_pts],
        half_width=0.0058, thickness=0.0044, collection=col, mat=mats["paint_red"], mirror_x=True,
    )

    skirt_red_pts = S.catmull_rom_chain(S.SIDE_SKIRT_REDLINE_PTS, 28)
    create_ribbon_strip(
        "Trim_RossoSV_SideSkirt_Line",
        skirt_red_pts,
        [Vector((0.96, 0.0, 0.28)).normalized() for _ in skirt_red_pts],
        half_width=0.0052, thickness=0.0038, collection=col, mat=mats["paint_red"], mirror_x=True,
    )

    rear_slash_pts = S.catmull_rom_chain([
        (0.998, -1.790, 0.565),
        (0.955, -1.965, 0.618),
        (0.892, -2.145, 0.662),
    ], 12)
    create_ribbon_strip(
        "Trim_RossoSV_RearCorner_Slash",
        rear_slash_pts,
        [Vector((0.86, -0.48, 0.16)).normalized() for _ in rear_slash_pts],
        half_width=0.0048, thickness=0.0035, collection=col, mat=mats["paint_red"], mirror_x=True,
    )


# =============================================================================
# 5. PUNTO DE ENTRADA PRINCIPAL DE FASE 2
# =============================================================================
def build_exterior_body(root_col, mats):
    col = get_or_create_collection("01_Body_Exterior", root_col)
    P, TAG = compute_master_body_grid()

    bm_main = extract_panel_bmesh(
        P, TAG, target_tag="BODY_MAIN", side=+1,
        gap_inset=0.0020, flange_depth=0.020, skip_x0=True,
    )
    create_manifold_panel_from_bmesh(
        "Body_Continuous_ClassA_Shell", bm_main, col, mat=mats["paint_black"],
        mirror_x=True, mirror_clip=True, subsurf=2, solidify=0.0045, weighted_normal=True,
    )

    bm_bonnet = extract_panel_bmesh(
        P, TAG, target_tag="BONNET", side=+1,
        gap_inset=0.0020, flange_depth=0.015, skip_x0=True,
    )
    create_manifold_panel_from_bmesh(
        "Body_Bonnet_Arrow_Panel", bm_bonnet, col, mat=mats["paint_black"],
        mirror_x=True, mirror_clip=True, subsurf=2, solidify=0.0040, weighted_normal=True,
        preferred_dir=Vector((0.0, 0.25, 0.96)),
    )

    _build_watertight_monofuselage_and_ducts(col, mats)
    _build_exterior_sculpted_accents(col, mats, P)
    return col
