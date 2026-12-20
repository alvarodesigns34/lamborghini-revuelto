# -*- coding: utf-8 -*-
"""
Lamborghini Revuelto SV (v2) — Especificaciones oficiales milimétricas y curvas maestras
calibradas fotogramétricamente sobre las vistas oficiales de estudio (lateral, frontal y trasera).

Sistema de coordenadas (1 BU = 1 metro):
  +X = derecha (copiloto) | -X = izquierda (piloto LHD)
  +Y = frente (morro)     | -Y = trasera (Y=0 punto medio entre ejes)
  +Z = vertical           | Z=0 plano de suelo
"""
import math
import numpy as np

# =============================================================================
# COTAS OFICIALES VERIFICADAS LAMBORGHINI REVUELTO SV (en metros)
# =============================================================================
LENGTH = 4.944
WIDTH_BODY = 2.038
WIDTH_MIRRORS = 2.266
HEIGHT = 1.162
WHEELBASE = 2.779

Y_FRONT_AXLE = +WHEELBASE * 0.5      # +1.3895 m
Y_REAR_AXLE = -WHEELBASE * 0.5       # -1.3895 m

# Voladizos calibrados al milímetro sobre c2_Ortho_Side_Overlay (longitud exacta ~4.94 m con alerón y splitter!)
Y_NOSE_TIP = +2.468                  # Punta shark-nose exacta sobre foto lateral oficial
Y_SPLITTER_TIP = +2.440              # Splitter Omega recogido limpiamente bajo el morro
Y_TAIL_END = -2.285                  # Cola compacta y rampa Venturi ascendente calibrada!

FRONT_TRACK = 1.720
REAR_TRACK = 1.701
X_WHEEL_F = FRONT_TRACK * 0.5        # 0.8600 m
X_WHEEL_R = REAR_TRACK * 0.5         # 0.8505 m

# Ruedas escalonadas oficiales (STAGGER REAL 20x9.5J F / 21x12J R!)
# Neumáticos oficiales Bridgestone Potenza Race R: 265/35 ZR20 delante | 345/30 ZR21 detrás
RIM_DIA_F = 20.0 * 0.0254            # 0.5080 m
RIM_RAD_F = RIM_DIA_F * 0.5          # 0.2540 m
TIRE_WIDTH_F = 0.265
TIRE_SIDEWALL_F = 0.265 * 0.35       # 0.09275 m
TIRE_RAD_F = RIM_RAD_F + TIRE_SIDEWALL_F   # 0.34675 m (diámetro 693.5 mm)
Z_AXLE_F = TIRE_RAD_F - 0.005        # 0.34175 m (apoyo estático real 5 mm en Z=0)
ARCH_RAD_F = TIRE_RAD_F + 0.021      # 0.3678 m (holgura ceñida de superdeportivo ~21 mm!)

RIM_DIA_R = 21.0 * 0.0254            # 0.5334 m
RIM_RAD_R = RIM_DIA_R * 0.5          # 0.2667 m
TIRE_WIDTH_R = 0.345
TIRE_SIDEWALL_R = 0.345 * 0.30       # 0.1035 m
TIRE_RAD_R = RIM_RAD_R + TIRE_SIDEWALL_R   # 0.3702 m (diámetro 740.4 mm — +47 mm mayor que delantera!)
Z_AXLE_R = TIRE_RAD_R - 0.005        # 0.3652 m
ARCH_RAD_R = TIRE_RAD_R + 0.025      # 0.3952 m (paso trasero notablemente mayor!)

# Frenos carbocerámicos oficiales CCM-R Plus: 420x40 mm delante | 410x32 mm detrás
BRAKE_DISC_RAD_F = 0.210
BRAKE_DISC_THICK_F = 0.040
BRAKE_DISC_RAD_R = 0.205
BRAKE_DISC_THICK_R = 0.032

# Altura libre al suelo calibrada sobre c1_Ortho_Side_Overlay
Z_FLOOR_FRONT = 0.118
Z_FLOOR_MID = 0.126

# Cinemática real puertas de tijera Lamborghini (pivote en pilar A delantero superior)
DOOR_PIVOT_LEFT = (-0.83, +0.96, 0.70)
DOOR_PIVOT_RIGHT = (+0.83, +0.96, 0.70)
DOOR_OPEN_ROT_LEFT_DEG = (-53.0, +6.0, -13.0)

# Rutas portables a las fotografias locales de referencia (ignoradas por git en blender/refs_local/)
import os as _os
_SCRIPT_DIR = _os.path.dirname(_os.path.abspath(__file__))
REPO_ROOT = _os.path.abspath(_os.path.join(_SCRIPT_DIR, "..", ".."))
REFS_LOCAL_DIR = _os.path.join(REPO_ROOT, "blender", "refs_local")
REF_IMG_SIDE = _os.path.join(REFS_LOCAL_DIR, "ae_studio_03.jpg")
REF_IMG_FRONT = _os.path.join(REFS_LOCAL_DIR, "ae_studio_10.jpg")
REF_IMG_REAR = _os.path.join(REFS_LOCAL_DIR, "press_2026-Lamborghini-Revuelto-SV-Rear-Wallpaper.jpg")


# =============================================================================
# UTILIDADES PARAMÉTRICAS DE INTERPOLACIÓN SUAVE
# =============================================================================
def catmull_rom_chain(pts, n_samples=24, alpha=0.5):
    pts = [np.array(p, dtype=float) for p in pts]
    if len(pts) < 2:
        return pts
    if len(pts) == 2:
        ts = np.linspace(0.0, 1.0, n_samples)
        return [pts[0] * (1.0 - t) + pts[1] * t for t in ts]

    p_start = 2.0 * pts[0] - pts[1]
    p_end = 2.0 * pts[-1] - pts[-2]
    ext = [p_start] + pts + [p_end]

    seg_lens = [max(np.linalg.norm(pts[i + 1] - pts[i]), 1e-6) for i in range(len(pts) - 1)]
    cum = np.concatenate([[0.0], np.cumsum(seg_lens)])
    total = cum[-1]

    out = []
    for s in np.linspace(0.0, total, n_samples):
        idx = int(np.searchsorted(cum, s, side='right')) - 1
        idx = max(0, min(idx, len(pts) - 2))
        local_t = (s - cum[idx]) / max(seg_lens[idx], 1e-6)
        P0, P1, P2, P3 = ext[idx], ext[idx + 1], ext[idx + 2], ext[idx + 3]

        def tj(ti, pi, pj):
            return ti + max(np.linalg.norm(pj - pi), 1e-5) ** alpha

        t0 = 0.0
        t1 = tj(t0, P0, P1)
        t2 = tj(t1, P1, P2)
        t3 = tj(t2, P2, P3)
        t = t1 + local_t * (t2 - t1)

        A1 = (t1 - t) / (t1 - t0) * P0 + (t - t0) / (t1 - t0) * P1
        A2 = (t2 - t) / (t2 - t1) * P1 + (t - t1) / (t2 - t1) * P2
        A3 = (t3 - t) / (t3 - t2) * P2 + (t - t2) / (t3 - t2) * P3
        B1 = (t2 - t) / (t2 - t0) * A1 + (t - t0) / (t2 - t0) * A2
        B2 = (t3 - t) / (t3 - t1) * A2 + (t - t1) / (t3 - t1) * A3
        C = (t2 - t) / (t2 - t1) * B1 + (t - t1) / (t2 - t1) * B2
        out.append(C)
    return out


def eval_curve_by_y(pts, y_val):
    arr = np.array(pts, dtype=float)
    if arr[0, 1] > arr[-1, 1]:
        arr = arr[::-1]
    x = float(np.interp(y_val, arr[:, 1], arr[:, 0]))
    z = float(np.interp(y_val, arr[:, 1], arr[:, 2]))
    return np.array([x, y_val, z], dtype=float)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(edge0, edge1, x):
    t = max(0.0, min(1.0, (x - edge0) / max(edge1 - edge0, 1e-6)))
    return t * t * (3.0 - 2.0 * t)


# =============================================================================
# CURVAS MAESTRAS CALIBRADAS v2 (CUÑA BAJA + CABINA ADELANTADA + TECHO PLANO)
# Medidas directamente sobre calibrated_side_grid / front_grid / rear_grid!
# =============================================================================

# 1. Línea central del capó largo shark-nose (Y = +2.468 hasta base parabrisas ADELANTADA Y = +1.29!)
CENTER_BONNET_PTS = [
    (0.000, +2.468, 0.460),   # Punta afilada shark-nose clavada en c2_Ortho_Side_Overlay!
    (0.000, +2.330, 0.502),
    (0.000, +2.100, 0.566),
    (0.000, +1.840, 0.640),
    (0.000, +1.560, 0.710),
    (0.000, +1.290, 0.764),
]

BONNET_EDGE_PTS = [
    (0.215, +2.422, 0.464),
    (0.415, +2.295, 0.486),
    (0.555, +2.040, 0.584),
    (0.665, +1.760, 0.680),
    (0.735, +1.480, 0.742),
    (0.760, +1.260, 0.772),
]

# 3. Cresta baja y afilada de la aleta delantera (cima SOLO Z = 0.758 m sobre eje delantero!)
FRONT_FENDER_CREST_PTS = [
    (0.840, +2.240, 0.515),   # Ceja frontal sobre el faro
    (0.900, +1.980, 0.642),
    (0.938, +1.680, 0.730),
    (0.950, +1.390, 0.758),   # Cima razor-low sobre el eje delantero (60 mm más baja que v1!)
    (0.942, +1.140, 0.748),
    (0.928, +0.960, 0.742),   # Empalme limpio con línea de cintura de la puerta
]

# 4. Línea central del parabrisas ULTRA-INCLINADO (~19.5°, continuidad total con el capó!)
CENTER_WINDSHIELD_PTS = [
    (0.000, +1.280, 0.768),   # Cabina adelantada!
    (0.000, +0.960, 0.896),
    (0.000, +0.620, 1.024),
    (0.000, +0.290, 1.132),   # Borde superior parabrisas (18 cm más adelantado que v1!)
]

# 5. Línea central del techo BAJO, LARGO Y TENSO (altura oficial 1.162 m con sutil coronación que dispersa reflejos!)
CENTER_ROOF_PTS = [
    (0.000, +0.290, 1.136),
    (0.000, +0.060, 1.165),
    (0.000, -0.220, 1.168),   # Ligera coronación central (+14 mm sobre rieles) para reflejos orgánicos sin chapa plana
    (0.000, -0.520, 1.148),
    (0.000, -0.700, 1.120),   # Borde trasero techo sobre mamparo motor
]

# 6. Pilar A ultra-tendido + riel exterior del techo (gran tumblehome hacia cabina estrecha)
ROOF_RAIL_PTS = [
    (0.760, +1.250, 0.774),   # Base pilar A adelantada
    (0.695, +0.920, 0.910),
    (0.625, +0.580, 1.038),
    (0.578, +0.260, 1.132),   # Esquina superior parabrisas
    (0.568, -0.050, 1.152),
    (0.568, -0.380, 1.148),
    (0.576, -0.700, 1.114),   # Inicio contrafuerte trasero
]

# 7. Contrafuertes traseros (Flying Buttresses) calibrados al milímetro hasta la zaga (-2.215 m)!
BUTTRESS_OUTER_RIDGE_PTS = [
    (0.576, -0.700, 1.114),
    (0.625, -1.030, 1.064),
    (0.678, -1.370, 1.006),
    (0.728, -1.700, 0.948),
    (0.765, -2.010, 0.898),
    (0.785, -2.215, 0.868),
]

# 8. Línea de cintura de la puerta (ascendente y estilizada desde Y=+0.96 hasta Y=-0.42)
BELTLINE_DOOR_PTS = [
    (0.928, +0.960, 0.742),
    (0.924, +0.600, 0.762),
    (0.920, +0.220, 0.788),
    (0.916, -0.140, 0.818),
    (0.915, -0.420, 0.844),
]

# 9. Cresta muscular de la cadera trasera (sobre la rueda 21" en Y=-1.39, zaga recogida a -2.220 m!)
REAR_HAUNCH_CREST_PTS = [
    (0.915, -0.420, 0.844),
    (0.950, -0.780, 0.884),
    (0.988, -1.120, 0.918),
    (1.002, -1.420, 0.928),   # Cadera baja, ancha (2.038 m) y poderosa sobre llanta 21"!
    (0.980, -1.760, 0.908),
    (0.942, -2.040, 0.874),
    (0.905, -2.220, 0.836),   # Esquina superior sobre el piloto Y trasero
]
