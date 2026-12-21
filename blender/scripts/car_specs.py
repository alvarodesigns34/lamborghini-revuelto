# -*- coding: utf-8 -*-
"""
car_specs.py — Cotas oficiales verificadas y curvas maestras fotogrametricas del
Lamborghini Revuelto SV (Super Veloce, 2026).

Sistema de coordenadas en Blender (1 BU = 1 metro):
  +X = derecha (copiloto)  | -X = izquierda (piloto LHD)
  +Y = frente (morro)      | -Y = trasera (Y = 0 punto medio entre ejes)
  +Z = vertical            |  Z = 0 plano de suelo

Fuentes oficiales contrastadas:
  [OFICIAL] Automobili Lamborghini / ficha tecnica Revuelto SV (MY26, 1.963 uds):
    - Longitud total:               4.944 m  (Revuelto base: 4.947 m)
    - Anchura sin retrovisores:     2.038 m  (Revuelto base: 2.033 m)
    - Anchura con retrovisores:     2.266 m
    - Altura total:                 1.162 m  (Revuelto base: 1.160 m)
    - Batalla:                      2.779 m
    - Via delantera / trasera:      1.720 m / 1.701 m
    - Llantas 3D-Superlight Dromos: 20x9.5J delante / 21x12J detras (monotuerca)
    - Neumaticos Bridgestone Potenza Race R: 265/35 ZR20 delante / 345/30 ZR21 detras
    - Frenos CCM-R Plus:            420x40 mm delante (10p) / 410x32 mm detras (4p)
    - Grupo propulsor:              V12 6.5 L (825 CV @ 9.250 rpm) + 3 motores electricos
                                    = 1.065 CV (783 kW) / 1.425 Nm, bateria 7.3 kWh, 1.772 kg seco

Fuentes fotogrametricas (medidas en blender/refs_local/, ignorada por git):
  [FOTO-PERFIL]  ae_studio_03.jpg (2400x1350):
    - Centros de tuerca roja: trasero x=592.3 px, delantero x=1729.2 px -> batalla = 1136.9 px
    - Escala en plano de rueda (X~0.92 m): s_w = 1136.9 / 2.779 = 409.104 px/m
    - Suelo y_gnd = 1068.0 px; techo y_top = 606 px (h = 462 px -> s_roof = 397.6 px/m)
    - Distancia de camara resuelta D ~ 12.6 m desde el plano central X=0
      (factor de perspectiva entre plano de rueda y plano central X=0 = 1.079x en Y, 1.033x en Z)
  [FOTO-FRONTAL] ae_studio_10.jpg (2400x1350):
    - Anchura carroceria = 1427 px (2.038 m -> 700.2 px/m), altura = 823 px (1.162 m -> 708.3 px/m)
    - Tumblehome real medido: techo 1.09 m de ancho en rieles (halfX=0.545 m) vs 2.038 m en carroceria
  [FOTO-TRASERA] press_2026-Lamborghini-Revuelto-SV-Rear-Wallpaper.jpg (2400x3000):
    - Anchura trasera = 1999 px (2.038 m -> 980.9 px/m); escapes hexagonales centrados en Z=0.68 m;
      aleron SV cuello de cisne en Z=1.045..1.095 m (por debajo de la linea de techo 1.162 m!)
"""
import os
import math
import numpy as np

# =============================================================================
# RUTAS PORTABLES DE REFERENCIAS LOCALES (NUNCA VERSIONADAS NI EMPAQUETADAS)
# =============================================================================
_SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(_SCRIPT_DIR, "..", ".."))
REFS_LOCAL_DIR = os.path.join(REPO_ROOT, "blender", "refs_local")
REF_IMG_SIDE = os.path.join(REFS_LOCAL_DIR, "ae_studio_03.jpg")
REF_IMG_FRONT = os.path.join(REFS_LOCAL_DIR, "ae_studio_10.jpg")
REF_IMG_REAR = os.path.join(REFS_LOCAL_DIR, "press_2026-Lamborghini-Revuelto-SV-Rear-Wallpaper.jpg")

# =============================================================================
# 1. COTAS OFICIALES VERIFICADAS LAMBORGHINI REVUELTO SV (2026) — [OFICIAL]
# =============================================================================
LENGTH = 4.944                       # [OFICIAL] Longitud total Revuelto SV (m)
WIDTH_BODY = 2.038                   # [OFICIAL] Anchura sin espejos (caderas traseras, halfX=1.019 m)
WIDTH_FRONT_BODY = 1.988             # [FOTO-FRONTAL] Anchura aletas delanteras (halfX=0.994 m)
WIDTH_MIRRORS = 2.266                # [OFICIAL] Anchura total con retrovisores (halfX=1.133 m)
HEIGHT = 1.162                       # [OFICIAL] Altura total en coronacion doble-burbuja del techo
WHEELBASE = 2.779                    # [OFICIAL] Distancia entre ejes

Y_FRONT_AXLE = +WHEELBASE * 0.5      # +1.3895 m [OFICIAL]
Y_REAR_AXLE = -WHEELBASE * 0.5       # -1.3895 m [OFICIAL]

# Voladizos calibrados sobre [FOTO-PERFIL] corregida a D=12.6 m para sumar EXACTAMENTE 4.944 m:
#   Voladizo delantero = 1.1585 m (splitter +2.548 m, punta morro +2.532 m)
#   Voladizo trasero   = 1.0065 m (difusor/zaga -2.396 m)
#   Longitud total     = 2.548 - (-2.396) = 4.9440 m!
Y_SPLITTER_TIP = +2.548              # [FOTO-PERFIL + OFICIAL LENGTH] Punta delantera del splitter
Y_NOSE_TIP = +2.532                  # [FOTO-PERFIL] Punta afilada shark-nose del capo
Y_TAIL_END = -2.396                  # [FOTO-PERFIL + OFICIAL LENGTH] Extremo trasero del difusor/zaga

FRONT_TRACK = 1.720                  # [OFICIAL] Via delantera
REAR_TRACK = 1.701                   # [OFICIAL] Via trasera
X_WHEEL_F = FRONT_TRACK * 0.5        # 0.8600 m
X_WHEEL_R = REAR_TRACK * 0.5         # 0.8505 m

# Ruedas 3D-Superlight Dromos (20x9.5J F / 21x12J R) + Bridgestone Potenza Race R [OFICIAL]
RIM_DIA_F = 20.0 * 0.0254            # 0.5080 m
RIM_RAD_F = RIM_DIA_F * 0.5          # 0.2540 m
TIRE_WIDTH_F = 0.265                 # 265/35 ZR20
TIRE_SIDEWALL_F = 0.265 * 0.35       # 0.09275 m
TIRE_RAD_F = RIM_RAD_F + TIRE_SIDEWALL_F   # 0.34675 m (diametro 693.5 mm)
Z_AXLE_F = TIRE_RAD_F - 0.005        # 0.34175 m (parche de apoyo 5 mm en Z=0)
ARCH_RAD_F = TIRE_RAD_F + 0.024      # 0.3708 m [FOTO-PERFIL] holgura de paso de rueda delantera

RIM_DIA_R = 21.0 * 0.0254            # 0.5334 m
RIM_RAD_R = RIM_DIA_R * 0.5          # 0.2667 m
TIRE_WIDTH_R = 0.345                 # 345/30 ZR21
TIRE_SIDEWALL_R = 0.345 * 0.30       # 0.1035 m
TIRE_RAD_R = RIM_RAD_R + TIRE_SIDEWALL_R   # 0.37020 m (diametro 740.4 mm)
Z_AXLE_R = TIRE_RAD_R - 0.005        # 0.36520 m
ARCH_RAD_R = TIRE_RAD_R + 0.026      # 0.3962 m [FOTO-PERFIL] holgura de paso de rueda trasera

# Frenos carboceramicos CCM-R Plus [OFICIAL]
BRAKE_DISC_RAD_F = 0.210             # 420 mm diametro
BRAKE_DISC_THICK_F = 0.040           # 40 mm espesor
BRAKE_DISC_RAD_R = 0.205             # 410 mm diametro
BRAKE_DISC_THICK_R = 0.032           # 32 mm espesor

# Altura libre al suelo [FOTO-PERFIL + FOTO-FRONTAL]
Z_SPLITTER_FLOOR = 0.112             # Altura libre bajo splitter delantero
Z_FLOOR_FRONT = 0.116                # Fondo plano zona delantera
Z_FLOOR_MID = 0.122                  # Fondo plano zona central/puertas

# Cinematica puertas de tijera Lamborghini [FOTO-PERFIL ae_studio_04.jpg + viewer.js]
DOOR_PIVOT_LEFT = (-0.825, +0.960, 0.725)
DOOR_PIVOT_RIGHT = (+0.825, +0.960, 0.725)
DOOR_OPEN_ROT_LEFT_DEG = (-53.0, +6.0, -13.0)

# Metadatos verificados del coche (para README / HTML)
VEHICLE_META = {
    "model": "Lamborghini Revuelto SV (2026)",
    "limited_units": 1963,
    "ice_cv": 825,
    "combined_cv": 1065,
    "combined_kw": 783,
    "combined_nm": 1425,
    "dry_weight_kg": 1772,
    "zero_100_s": 2.4,
    "zero_200_s": 6.7,
    "top_speed_kmh": 348,
}


# =============================================================================
# 2. UTILIDADES PARAMETRICAS DE CURVAS Y SUPERFICIES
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


def eval_curve_by_x(pts, x_val):
    arr = np.array(pts, dtype=float)
    if arr[0, 0] > arr[-1, 0]:
        arr = arr[::-1]
    y = float(np.interp(x_val, arr[:, 0], arr[:, 1]))
    z = float(np.interp(x_val, arr[:, 0], arr[:, 2]))
    return np.array([x_val, y, z], dtype=float)


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(edge0, edge1, x):
    diff = edge1 - edge0
    if abs(diff) < 1e-6:
        return 0.0
    t = max(0.0, min(1.0, (x - edge0) / diff))
    return t * t * (3.0 - 2.0 * t)


# =============================================================================
# 3. CURVAS MAESTRAS CALIBRADAS PARA PIEL CONTINUA CLASE-A (Revuelto SV 2026)
#    Todas las coordenadas en metros (mitad derecha +X, espejada en X=0).
#    Origen anotado: [FOTO-PERFIL], [FOTO-FRONTAL], [FOTO-TRASERA].
# =============================================================================

# 3.1 Linea central del capo en cuna baja shark-nose [FOTO-PERFIL]
CENTER_BONNET_PTS = [
    (0.000, +2.532, 0.422),   # Punta afilada shark-nose (38 mm mas baja y 64 mm mas larga que v2)
    (0.000, +2.380, 0.478),   # Zona escudo del toro
    (0.000, +2.100, 0.568),
    (0.000, +1.760, 0.664),
    (0.000, +1.480, 0.738),
    (0.000, +1.340, 0.772),   # Base del parabrisas (torpedo/cowl)
]

# 3.2 Borde del capo central en forma de flecha (trazado real del filete Rosso SV) [FOTO-FRONTAL + FOTO-PERFIL]
BONNET_EDGE_PTS = [
    (0.365, +2.415, 0.432),   # Vertice interior de la gran V / esquina interior del faro
    (0.475, +2.160, 0.548),   # Borde diagonal sobre el faro
    (0.595, +1.840, 0.658),
    (0.695, +1.540, 0.742),
    (0.755, +1.300, 0.788),   # Encuentro exacto con base del pilar A
]

# 3.3 Cresta afilada de la aleta delantera (sobre paso de rueda 20", verificada en verify_side_v2.jpg) [FOTO-PERFIL + FOTO-FRONTAL]
FRONT_FENDER_CREST_PTS = [
    (0.875, +2.190, 0.515),   # Esquina superior exterior sobre la optica Y-DRL (planta en flecha)
    (0.922, +1.960, 0.605),
    (0.948, +1.690, 0.692),
    (0.962, +1.389, 0.752),   # Cima sobre eje delantero (paso 20" Z_arch_top = 0.713 m)
    (0.948, +1.120, 0.746),
    (0.928, +0.955, 0.736),   # Empalme continuo con linea de cintura de la puerta
]

# 3.4 Linea central del parabrisas (~20 deg) y techo doble-burbuja (valle central 1.148, crestas 1.162) [FOTO-PERFIL + FOTO-FRONTAL]
CENTER_WINDSHIELD_PTS = [
    (0.000, +1.340, 0.774),
    (0.000, +1.000, 0.916),
    (0.000, +0.630, 1.052),
    (0.000, +0.260, 1.146),   # Borde superior parabrisas
]

CENTER_ROOF_PTS = [
    (0.000, +0.260, 1.146),
    (0.000, +0.020, 1.150),   # Ligero valle central entre las dos burbujas del techo (crestas a X=+-0.32 alcanzan 1.162 m!)
    (0.000, -0.260, 1.144),
    (0.000, -0.580, 1.120),   # Borde trasero del techo sobre mamparo V12
    (0.000, -0.740, 1.095),
]

# 3.5 Pilar A fino y continuo + riel lateral del techo (GRAN TUMBLEHOME: halfX=0.545 m en techo!) [FOTO-FRONTAL + FOTO-PERFIL]
ROOF_RAIL_PTS = [
    (0.755, +1.300, 0.788),   # Base pilar A fundida con aleta y capo
    (0.692, +0.960, 0.930),
    (0.618, +0.600, 1.056),
    (0.556, +0.240, 1.132),   # Esquina superior parabrisas (cabina estrecha!)
    (0.545, -0.040, 1.144),   # Techo estrecho 1.09 m en rieles (vs 2.038 m carroceria!)
    (0.552, -0.360, 1.136),
    (0.578, -0.700, 1.098),   # Transicion continua a contrafuerte trasero
]

# 3.6 Contrafuertes traseros (Flying Buttresses) hasta la zaga [FOTO-PERFIL + FOTO-TRASERA]
BUTTRESS_OUTER_RIDGE_PTS = [
    (0.578, -0.700, 1.098),
    (0.625, -1.040, 1.048),
    (0.678, -1.390, 0.992),
    (0.728, -1.740, 0.936),
    (0.768, -2.010, 0.892),
    (0.795, -2.185, 0.862),   # Esquina superior trasera sobre el piloto
]

# 3.7 Linea de cintura de la puerta (ascendente, verificada en verify_side_v2.jpg) [FOTO-PERFIL]
BELTLINE_DOOR_PTS = [
    (0.928, +0.955, 0.736),
    (0.924, +0.620, 0.758),
    (0.920, +0.240, 0.786),
    (0.918, -0.120, 0.818),
    (0.916, -0.380, 0.848),
]

# 3.8 Cresta muscular de la cadera trasera (2.038 m -> halfX=1.019 m en el paso 21") [FOTO-PERFIL + FOTO-TRASERA]
REAR_HAUNCH_CREST_PTS = [
    (0.916, -0.380, 0.848),
    (0.955, -0.760, 0.890),
    (0.998, -1.120, 0.922),
    (1.016, -1.420, 0.934),   # Cadera ancha 2.038 m sobre rueda 21"
    (0.995, -1.740, 0.904),
    (0.945, -2.000, 0.858),
    (0.885, -2.175, 0.810),   # Esquina superior sobre el piloto Y trasero (zaga en flecha)
]

# 3.9 Pliegue diagonal de la puerta hacia la toma lateral triangular [FOTO-PERFIL ae_studio_03/09]
DOOR_DIAGONAL_CREASE_PTS = [
    (0.948, +0.760, 0.305),   # Nace detras de la carena triangular de rueda delantera
    (0.940, +0.420, 0.415),
    (0.930, +0.040, 0.535),
    (0.922, -0.320, 0.650),   # Apice delantero de la gran toma triangular negra
]

# 3.10 Borde ascendente del faldon lateral (filete Rosso SV real) [FOTO-PERFIL ae_studio_03/09]
SIDE_SKIRT_REDLINE_PTS = [
    (0.958, +0.860, 0.198),
    (0.956, +0.350, 0.200),
    (0.958, -0.180, 0.214),
    (0.975, -0.560, 0.285),
    (1.005, -0.960, 0.388),   # Sube diagonalmente hasta el arco trasero 21"
]

# 3.11 Geometria de opticas delanteras (cavidad triangular profunda + DRL en Y, barrido en flecha) [FOTO-PERFIL + FOTO-FRONTAL]
HEADLIGHT_Y_VERTEX = (0.835, +2.225, 0.365)
HEADLIGHT_Y_UPPER_TIP = (0.862, +2.075, 0.515)
HEADLIGHT_Y_LOWER_TIP = (0.890, +2.195, 0.198)
HEADLIGHT_Y_INNER_TIP = (0.445, +2.385, 0.372)

# 3.12 Geometria trasera: escapes hexagonales, pilotos Y, aleron SV cuello de cisne [FOTO-TRASERA + FOTO-PERFIL]
EXHAUST_HEX_CENTER_X = 0.175         # Centro de cada boca hexagonal doble (2 tubos internos por boca)
EXHAUST_HEX_CENTER_Z = 0.720
EXHAUST_HEX_Y_EXIT = -2.290
TAILLIGHT_Y_VERTEX = (0.695, -2.195, 0.722)
TAILLIGHT_INNER_START = (0.365, -2.265, 0.722)
TAILLIGHT_UPPER_TIP = (0.845, -2.135, 0.778)
TAILLIGHT_LOWER_TIP = (0.845, -2.155, 0.665)

# Aleron trasero fijo SV sobre soportes cuello de cisne (por debajo del techo 1.162 m!) [FOTO-PERFIL + FOTO-TRASERA]
WING_SPAN_HALF = 0.855               # Envergadura total 1.71 m
WING_PYLON_X = 0.388                 # Posicion X de los dos soportes cuello de cisne
WING_CENTER_Z = 1.018                # Plano central ligeramente mas bajo (tercera luz de freno integrada)
WING_OUTER_Z = 1.044                 # Tercios exteriores escalonados ranurados
WING_LE_Y = -1.915                   # Borde de ataque sobre cubierta trasera
WING_CHORD_CENTER = 0.245
WING_CHORD_OUTER = 0.225


