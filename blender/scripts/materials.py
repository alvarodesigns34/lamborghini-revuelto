# -*- coding: utf-8 -*-
"""
Sistema de materiales PBR v2 (Blender 5.2 Cycles — AgX Medium High Contrast):
  - Negro Obsidiana Metálico unificado para TODA la carrocería (capó, techo, aletas, puertas, zaga)
    con micro-flakes metálicos reales (color + normal) y clearcoat líquido sin manchas quemadas
  - Fibra de carbono tejida 2x2 real (Glossy, Satin e Interior) reservada a splitter, aerodinámica,
    faldones, entradas, alerón, difusor e interior
  - Rojo Rosso SV sobrio y profundo para acentos estratégicos y pinzas CCM-R Plus
  - Diferenciación clara de Cuero Negro satinado vs Alcantara Corsa-Tex aterciopelada en cabina
  - Matrícula 2048x512 de alta nitidez y pantallas digitales empaquetadas (sin kerning roto!)
  - Suelo de hormigón arquitectónico carbón mate-satinado SIN reflejos blancos quemados
"""
import math
import bpy
import numpy as np


def _new_mat(name):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
        mat.node_tree.nodes.clear()
    else:
        mat = bpy.data.materials.new(name)
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (650, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def _make_numpy_image(name, arr_rgba):
    h, w, _ = arr_rgba.shape
    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.new(name, width=w, height=h, alpha=True)
    img.pixels.foreach_set(np.flipud(arr_rgba).astype(np.float32).ravel())
    img.pack()
    return img


def _draw_rect(buf, x0, y0, x1, y1, color):
    h, w, _ = buf.shape
    buf[max(0, int(y0 * h)):min(h, int(y1 * h)), max(0, int(x0 * w)):min(w, int(x1 * w))] = color


def _draw_segment_text(buf, text, x_start, y_top, char_w, char_h, color, thickness=0.0035, spacing=1.18):
    """Glifos proporcionales con anchos reales por letra (evita espacios rotos como 'REVUEL TO'!)."""
    GLYPHS = {
        'R': (0.95, [((0,0),(0,1)), ((0,0),(0.78,0)), ((0.78,0),(0.92,0.22)), ((0.92,0.22),(0.78,0.48)), ((0.78,0.48),(0,0.48)), ((0.45,0.48),(0.95,1))]),
        'E': (0.85, [((0,0),(0,1)), ((0,0),(0.85,0)), ((0,0.48),(0.70,0.48)), ((0,1),(0.85,1))]),
        'V': (0.95, [((0,0),(0.48,1)), ((0.48,1),(0.95,0))]),
        'U': (0.92, [((0,0),(0,0.82)), ((0,0.82),(0.20,1)), ((0.20,1),(0.72,1)), ((0.72,1),(0.92,0.82)), ((0.92,0.82),(0.92,0))]),
        'L': (0.78, [((0,0),(0,1)), ((0,1),(0.78,1))]),
        'T': (0.86, [((0,0),(0.86,0)), ((0.43,0),(0.43,1))]),
        'O': (0.95, [((0.18,0),(0.77,0)), ((0.77,0),(0.95,0.22)), ((0.95,0.22),(0.95,0.78)), ((0.95,0.78),(0.77,1)), ((0.77,1),(0.18,1)), ((0.18,1),(0,0.78)), ((0,0.78),(0,0.22)), ((0,0.22),(0.18,0))]),
        'S': (0.92, [((0.92,0.06),(0.16,0.06)), ((0.16,0.06),(0.0,0.44)), ((0.0,0.44),(0.92,0.54)), ((0.92,0.54),(0.82,0.95)), ((0.82,0.95),(0.0,0.95))]),
        'P': (0.88, [((0,0),(0,1)), ((0,0),(0.78,0)), ((0.78,0),(0.88,0.24)), ((0.88,0.24),(0.78,0.52)), ((0.78,0.52),(0,0.52))]),
        'I': (0.45, [((0.22,0),(0.22,1)), ((0.05,0),(0.40,0)), ((0.05,1),(0.40,1))]),
        'A': (0.95, [((0,1),(0.48,0)), ((0.48,0),(0.95,1)), ((0.20,0.62),(0.75,0.62))]),
        'B': (0.90, [((0,0),(0,1)), ((0,0),(0.72,0)), ((0.72,0),(0.86,0.20)), ((0.86,0.20),(0.70,0.48)), ((0,0.48),(0.74,0.48)), ((0.74,0.48),(0.90,0.74)), ((0.90,0.74),(0.74,1)), ((0,1),(0.74,1))]),
        'G': (0.94, [((0.88,0.14),(0.72,0)), ((0.72,0),(0.18,0)), ((0.18,0),(0,0.20)), ((0,0.20),(0,0.80)), ((0,0.80),(0.18,1)), ((0.18,1),(0.78,1)), ((0.78,1),(0.92,0.80)), ((0.92,0.80),(0.92,0.52)), ((0.50,0.52),(0.92,0.52))]),
        'H': (0.92, [((0,0),(0,1)), ((0.92,0),(0.92,1)), ((0,0.48),(0.92,0.48))]),
        'M': (1.05, [((0,1),(0,0)), ((0,0),(0.52,0.64)), ((0.52,0.64),(1.05,0)), ((1.05,0),(1.05,1))]),
        'N': (0.94, [((0,1),(0,0)), ((0,0),(0.94,1)), ((0.94,1),(0.94,0))]),
        '0': (0.88, [((0.16,0),(0.72,0)), ((0.72,0),(0.88,0.2)), ((0.88,0.2),(0.88,0.8)), ((0.88,0.8),(0.72,1)), ((0.72,1),(0.16,1)), ((0.16,1),(0,0.8)), ((0,0.8),(0,0.2)), ((0,0.2),(0.16,0))]),
        '1': (0.55, [((0.35,0),(0.35,1)), ((0.10,0.20),(0.35,0))]),
        '2': (0.88, [((0.05,0.10),(0.78,0)), ((0.78,0),(0.88,0.42)), ((0.88,0.42),(0.05,0.95)), ((0.05,0.95),(0.88,0.95))]),
        '5': (0.88, [((0.84,0.05),(0.08,0.05)), ((0.08,0.05),(0.08,0.48)), ((0.08,0.48),(0.84,0.48)), ((0.84,0.48),(0.84,0.95)), ((0.84,0.95),(0.05,0.95))]),
        '6': (0.88, [((0.84,0.05),(0.08,0.05)), ((0.08,0.05),(0.08,0.95)), ((0.08,0.95),(0.84,0.95)), ((0.84,0.95),(0.84,0.50)), ((0.84,0.50),(0.08,0.50))]),
        '9': (0.88, [((0.84,0.50),(0.08,0.50)), ((0.08,0.50),(0.08,0.05)), ((0.08,0.05),(0.84,0.05)), ((0.84,0.05),(0.84,0.95)), ((0.84,0.95),(0.12,0.95))]),
        ' ': (0.45, []),
    }
    h, w, _ = buf.shape
    cx = x_start
    rad_x = max(1, int(thickness * w))
    rad_y = max(1, int(thickness * h * (w / float(h))))
    for ch in text.upper():
        adv, segs = GLYPHS.get(ch, (0.5, []))
        for (ax, ay), (bx, by) in segs:
            skew_a = (1.0 - ay) * 0.14 * char_w
            skew_b = (1.0 - by) * 0.14 * char_w
            x0 = (cx + ax * char_w + skew_a) * w
            y0 = (y_top + ay * char_h) * h
            x1 = (cx + bx * char_w + skew_b) * w
            y1 = (y_top + by * char_h) * h
            steps = max(2, int(math.hypot(x1 - x0, y1 - y0) * 1.6))
            for s in range(steps + 1):
                t = s / steps
                px = int(x0 + (x1 - x0) * t)
                py = int(y0 + (y1 - y0) * t)
                buf[max(0, py - rad_y):min(h, py + rad_y + 1),
                    max(0, px - rad_x):min(w, px + rad_x + 1)] = color
        cx += char_w * (adv + (spacing - 1.0))


def _create_plate_bg_image():
    """Fondo negro satinado con marco fino e impecable tricolor italiana (el texto se modela en 3D con fuente Bahnschrift real!)."""
    w, h = 1024, 256
    buf = np.zeros((h, w, 4), dtype=np.float32)
    buf[:, :] = [0.008, 0.008, 0.010, 1.0]
    _draw_rect(buf, 0.012, 0.05, 0.988, 0.075, [0.14, 0.14, 0.16, 1.0])
    _draw_rect(buf, 0.012, 0.925, 0.988, 0.95, [0.14, 0.14, 0.16, 1.0])
    # Tricolor italiana sutil debajo de REVUELTO (igual que la placa oficial de prensa!)
    _draw_rect(buf, 0.09, 0.74, 0.27, 0.79, [0.01, 0.45, 0.12, 1.0])
    _draw_rect(buf, 0.27, 0.74, 0.45, 0.79, [0.90, 0.90, 0.92, 1.0])
    _draw_rect(buf, 0.45, 0.74, 0.63, 0.79, [0.80, 0.03, 0.03, 1.0])
    return _make_numpy_image("Tex_Plate_BG_SV", buf)


def _create_cluster_screen_image():
    w, h = 1024, 384
    buf = np.zeros((h, w, 4), dtype=np.float32)
    buf[:, :] = [0.008, 0.010, 0.015, 1.0]
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    nx = (xx / w - 0.5) * 2.0
    ny = (yy / h - 0.5) * 2.0
    dx = nx * (w / float(h))
    dy = ny - 0.08
    r = np.sqrt(dx * dx + dy * dy)
    ang = np.degrees(np.arctan2(-dy, dx))
    ring_mask = (r > 0.58) & (r < 0.72) & (ang > -20) & (ang < 200)
    buf[ring_mask] = [0.14, 0.16, 0.22, 1.0]
    buf[ring_mask & (ang > 35) & (ang < 195)] = [0.96, 0.97, 1.0, 1.0]
    buf[ring_mask & (ang >= -20) & (ang <= 35)] = [1.0, 0.06, 0.03, 1.0]
    for k in range(5):
        y0 = 0.22 + k * 0.115
        col = [0.96, 0.07, 0.04, 1.0] if k >= 2 else [0.22, 0.24, 0.30, 1.0]
        _draw_rect(buf, 0.05, y0, 0.16, y0 + 0.065, col)
        _draw_rect(buf, 0.84, y0, 0.95, y0 + 0.065, [0.14, 0.76, 0.96, 1.0] if k >= 1 else [0.20, 0.22, 0.28, 1.0])
    _draw_segment_text(buf, "PILOTA", 0.38, 0.75, 0.032, 0.13, [1.0, 0.08, 0.05, 1.0], thickness=0.0032, spacing=1.20)
    _draw_segment_text(buf, "9250", 0.41, 0.34, 0.042, 0.24, [1.0, 1.0, 1.0, 1.0], thickness=0.0045, spacing=1.18)
    _draw_segment_text(buf, "SV", 0.06, 0.07, 0.036, 0.12, [1.0, 0.08, 0.05, 1.0], thickness=0.0035, spacing=1.18)
    return _make_numpy_image("Tex_Screen_Cluster", buf)


def _create_center_screen_image():
    w, h = 512, 768
    buf = np.zeros((h, w, 4), dtype=np.float32)
    buf[:, :] = [0.010, 0.012, 0.018, 1.0]
    _draw_rect(buf, 0.04, 0.03, 0.96, 0.10, [0.06, 0.065, 0.085, 1.0])
    _draw_segment_text(buf, "REVUELTO SV", 0.07, 0.046, 0.062, 0.036, [0.96, 0.10, 0.07, 1.0], thickness=0.004, spacing=1.16)
    _draw_rect(buf, 0.06, 0.14, 0.94, 0.45, [0.035, 0.040, 0.055, 1.0])
    _draw_rect(buf, 0.12, 0.22, 0.88, 0.25, [0.95, 0.06, 0.04, 1.0])
    _draw_rect(buf, 0.12, 0.31, 0.74, 0.34, [0.92, 0.94, 0.98, 1.0])
    _draw_rect(buf, 0.12, 0.38, 0.62, 0.41, [0.15, 0.78, 0.96, 1.0])
    _draw_rect(buf, 0.06, 0.49, 0.47, 0.73, [0.045, 0.050, 0.068, 1.0])
    _draw_rect(buf, 0.53, 0.49, 0.94, 0.73, [0.045, 0.050, 0.068, 1.0])
    _draw_rect(buf, 0.10, 0.64, 0.42, 0.68, [0.95, 0.06, 0.04, 1.0])
    _draw_rect(buf, 0.57, 0.64, 0.88, 0.68, [0.14, 0.76, 0.96, 1.0])
    _draw_rect(buf, 0.06, 0.78, 0.94, 0.94, [0.07, 0.015, 0.020, 1.0])
    _draw_segment_text(buf, "PILOTA", 0.18, 0.82, 0.092, 0.075, [1.0, 0.09, 0.05, 1.0], thickness=0.005, spacing=1.18)
    return _make_numpy_image("Tex_Screen_Center", buf)


def _create_passenger_screen_image():
    w, h = 768, 256
    buf = np.zeros((h, w, 4), dtype=np.float32)
    buf[:, :] = [0.010, 0.012, 0.018, 1.0]
    _draw_rect(buf, 0.04, 0.14, 0.96, 0.20, [0.85, 0.05, 0.04, 1.0])
    _draw_segment_text(buf, "1065", 0.08, 0.32, 0.100, 0.42, [0.96, 0.97, 1.0, 1.0], thickness=0.006, spacing=1.18)
    _draw_segment_text(buf, "SV", 0.66, 0.32, 0.110, 0.44, [0.96, 0.07, 0.04, 1.0], thickness=0.007, spacing=1.18)
    return _make_numpy_image("Tex_Screen_Passenger", buf)


def _create_bull_crest_image():
    """Escudo heráldico Lamborghini negro/dorado con silueta anatómica agresiva del toro bravo embistiendo."""
    w, h = 512, 512
    buf = np.zeros((h, w, 4), dtype=np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    u = (xx / w - 0.5) * 2.0
    v = (yy / h - 0.5) * 2.0   # v = -1 arriba, v = +1 abajo!
    v_pos = np.maximum(v, 0.0)
    shield_w = np.where(v < 0.0, 0.74 + 0.06 * (v + 1.0), 0.80 * np.clip(1.0 - (v_pos ** 1.65), 0.0, 1.0))
    inside = (np.abs(u) < shield_w) & (v > -0.88) & (v < 0.90)
    border = inside & ((np.abs(u) > shield_w - 0.072) | (v < -0.79) | (v > 0.81))
    buf[inside] = [0.008, 0.008, 0.010, 1.0]
    buf[border] = [0.88, 0.70, 0.22, 1.0]

    # Rótulo estilizado superior dorado "LAMBORGHINI" en bloques finos (se lee fino incluso en zoom 4K)
    _draw_segment_text(buf, "LAMBORGHINI", 0.19, 0.145, 0.050, 0.068, [0.90, 0.72, 0.22, 1.0], thickness=0.0045, spacing=1.10)

    # Silueta anatómica de toro bravo embistiendo hacia la derecha-abajo:
    # cabeza baja con cuernos afilados hacia arriba-derecha, potente morrillo/giba muscular,
    # pecho profundo, pata delantera derecha levantada embistiendo, pata delantera izquierda apoyada,
    # vientre tenso, ancas potentes y patas traseras impulsando!
    poly = [
        (-0.46, 0.02),   # Base de la cola / grupa
        (-0.34, -0.08),  # Lomo trasero
        (-0.14, -0.14),  # Espalda
        (0.06, -0.26),   # Morrillo / giba muscular alta!
        (0.24, -0.22),   # Nuca
        (0.35, -0.15),   # Frente superior
        (0.45, -0.29),   # Punta cuerno superior (afilado hacia delante-arriba!)
        (0.39, -0.13),   # Base cuerno
        (0.48, -0.20),   # Punta segundo cuerno
        (0.40, -0.06),   # Testuz
        (0.47, 0.06),    # Hocico agresivo agachado
        (0.37, 0.12),    # Mandíbula
        (0.27, 0.08),    # Papada / cuello inferior
        (0.32, 0.22),    # Pecho
        (0.46, 0.34),    # Pata delantera embistiendo (rodilla/pezuña)
        (0.39, 0.40),    # Pezuña delantera
        (0.24, 0.28),    # Antebrazo
        (0.18, 0.48),    # Pata delantera apoyo (pezuña)
        (0.10, 0.48),
        (0.10, 0.24),    # Esternón
        (-0.08, 0.20),   # Vientre tenso
        (-0.18, 0.34),   # Rodilla trasera derecha
        (-0.10, 0.50),   # Pezuña trasera derecha
        (-0.19, 0.52),
        (-0.29, 0.32),   # Corvejón
        (-0.36, 0.46),   # Pezuña trasera izquierda atrás
        (-0.44, 0.44),
        (-0.38, 0.22),   # Muslo trasero
        (-0.46, 0.02),
    ]
    bull = np.zeros((h, w), dtype=bool)
    for i in range(len(poly) - 1):
        x1, y1 = poly[i]
        x2, y2 = poly[i + 1]
        cond = ((y1 > v) != (y2 > v)) & (u < (x2 - x1) * (v - y1) / (y2 - y1 + 1e-9) + x1)
        bull ^= cond

    # Cola látigo fina curvada arriba a la izquierda (clásico detalle heráldico)
    t_pts = [(-0.45, 0.01), (-0.54, -0.12), (-0.50, -0.27), (-0.38, -0.32)]
    tail = np.zeros((h, w), dtype=bool)
    for i in range(len(t_pts) - 1):
        ax, ay = t_pts[i]
        bx, by = t_pts[i + 1]
        dx, dy = bx - ax, by - ay
        l2 = dx * dx + dy * dy + 1e-9
        proj = np.clip(((u - ax) * dx + (v - ay) * dy) / l2, 0.0, 1.0)
        dist = np.hypot(u - (ax + proj * dx), v - (ay + proj * dy))
        tail |= (dist < 0.024)
    # Borla fina en la punta de la cola
    tail |= (np.hypot(u - (-0.36), v - (-0.32)) < 0.036)

    # Sombreado muscular sutil en el toro (más dorado brillante en morrillo y lomo, más bronce abajo!)
    shade = np.clip(0.84 - 0.24 * v + 0.14 * np.sin(u * 4.5), 0.65, 1.05)
    mask_bull = (bull | tail) & inside
    buf[mask_bull, 0] = 0.92 * shade[mask_bull]
    buf[mask_bull, 1] = 0.72 * shade[mask_bull]
    buf[mask_bull, 2] = 0.20 * shade[mask_bull]
    buf[mask_bull, 3] = 1.0
    return _make_numpy_image("Tex_Bull_Crest", buf)


def _create_carbon_twill_textures():
    """Sarga real 2x2 de fibra de carbono de alta definición (512x512) con contraste anisotrópico nítido."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n]
    cell = 16  # 8 repeticiones exactas por tile para tramas superfinas en 4K!
    u = (xx // cell) % 4
    v = (yy // cell) % 4
    fu = (xx % cell) / float(cell)
    fv = (yy % cell) / float(cell)
    is_warp = ((u + v) % 4) < 2

    warp_arch = np.sin(fu * math.pi) ** 0.60 * (0.85 + 0.15 * np.sin(fv * math.pi))
    weft_arch = np.sin(fv * math.pi) ** 0.60 * (0.85 + 0.15 * np.sin(fu * math.pi))
    height = np.clip(np.where(is_warp, warp_arch, weft_arch), 0.0, 1.0)

    # Contraste real entre urdimbre y trama para que el tejido sea 100% reconocible a 4K!
    albedo_val = np.where(is_warp, 0.014 + 0.030 * height, 0.004 + 0.010 * height)
    col_buf = np.ones((n, n, 4), dtype=np.float32)
    col_buf[:, :, 0] = albedo_val * 0.95
    col_buf[:, :, 1] = albedo_val * 0.98
    col_buf[:, :, 2] = albedo_val * 1.06

    h_buf = np.ones((n, n, 4), dtype=np.float32)
    h_buf[:, :, 0] = height
    h_buf[:, :, 1] = height
    h_buf[:, :, 2] = height

    img_col = _make_numpy_image("Tex_Carbon_Twill_Color", col_buf)
    img_h = _make_numpy_image("Tex_Carbon_Twill_Height", h_buf)
    img_h.colorspace_settings.name = 'Non-Color'
    return img_col, img_h


def _create_qcitura_hex_textures():
    """Tapicería hexagonal acolchada Q-Citura de Lamborghini (512x512) con costura roja finísima y relieve almohadillado."""
    n = 512
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    # 6 columnas x 8 filas de hexágonos estilizados Lamborghini Q-Citura (alargados verticalmente)
    scale_x = n / 6.0
    scale_y = n / (6.0 * 1.1547)
    sx = xx / scale_x
    sy = yy / scale_y
    # Rejilla hexagonal dual exacta (distancia exacta al borde de hexágono!)
    r1 = np.floor(sy)
    f1x = (sx + 0.5 * (r1 % 2)) % 1.0 - 0.5
    f1y = (sy % 1.0) - 0.5
    d_edge = np.maximum(np.abs(f1x), np.abs(f1x) * 0.5 + np.abs(f1y) * 0.8660254)
    # Distancia normalizada al borde del hexágono (0 en el borde de costura, 1 en el centro abombado!)
    seam_dist = np.clip((0.50 - d_edge) / 0.50, 0.0, 1.0)

    # Relieve acolchado suave (cúpula almohadillada dentro de cada hexágono!)
    height = np.clip(seam_dist ** 0.42, 0.0, 1.0)

    # Hilo rojo finísimo discontinuo (pespunte real!) exactamente en la línea de costura!
    dash = (np.sin((xx + yy) * 0.85) > -0.15)
    is_stitch = (seam_dist < 0.055) & dash

    col_buf = np.ones((n, n, 4), dtype=np.float32)
    # Alcantara antracita-negro profundo con sutil sombreado en los pliegues
    base = 0.006 + 0.006 * height
    col_buf[:, :, 0] = np.where(is_stitch, 0.34, base * 0.96)
    col_buf[:, :, 1] = np.where(is_stitch, 0.010, base * 0.98)
    col_buf[:, :, 2] = np.where(is_stitch, 0.008, base * 1.04)

    h_buf = np.ones((n, n, 4), dtype=np.float32)
    h_buf[:, :, 0] = height
    h_buf[:, :, 1] = height
    h_buf[:, :, 2] = height

    ic = _make_numpy_image("Tex_QCitura_Hex_Color", col_buf)
    ih = _make_numpy_image("Tex_QCitura_Hex_Height", h_buf)
    ih.colorspace_settings.name = 'Non-Color'
    return ic, ih


def _create_hex_grille_texture():
    n = 256
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    sx = xx / 24.0
    sy = yy / (24.0 * 0.8660254)
    row = np.floor(sy)
    fx = (sx + 0.5 * (row % 2)) % 1.0 - 0.5
    fy = (sy % 1.0) - 0.5
    d_hex = np.maximum(np.abs(fx), np.abs(fx) * 0.5 + np.abs(fy) * 0.866)
    wall = (d_hex > 0.36).astype(np.float32)
    buf = np.ones((n, n, 4), dtype=np.float32)
    val = 0.002 + 0.028 * wall
    buf[:, :, 0] = val
    buf[:, :, 1] = val
    buf[:, :, 2] = val * 1.06
    hbuf = np.ones((n, n, 4), dtype=np.float32)
    hbuf[:, :, 0] = wall
    hbuf[:, :, 1] = wall
    hbuf[:, :, 2] = wall
    ic = _make_numpy_image("Tex_HexGrille_Col", buf)
    ih = _make_numpy_image("Tex_HexGrille_H", hbuf)
    ih.colorspace_settings.name = 'Non-Color'
    return ic, ih


def create_all_materials():
    mats = {}
    img_carbon_col, img_carbon_h = _create_carbon_twill_textures()
    img_qcit_col, img_qcit_h = _create_qcitura_hex_textures()
    img_hex_col, img_hex_h = _create_hex_grille_texture()
    img_plate_bg = _create_plate_bg_image()
    img_cluster = _create_cluster_screen_image()
    img_center = _create_center_screen_image()
    img_pass = _create_passenger_screen_image()
    img_crest = _create_bull_crest_image()

    # =========================================================================
    # 1. NEGRO OBSIDIANA METÁLICO CON FLAKES REALES Y CLEARCOAT LÍQUIDO (TODA LA CARROCERÍA!)
    # =========================================================================
    mat, nt, bsdf, _ = _new_mat("Paint_Obsidian_Black")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.24

    # Micro-flakes metálicos reales bajo la laca (Voronoi ultra-fino para centelleo metálico en 4K!)
    vor_f = nt.nodes.new("ShaderNodeTexVoronoi")
    vor_f.feature = 'F1'
    vor_f.inputs["Scale"].default_value = 4200.0
    vor_f.inputs["Randomness"].default_value = 1.0
    nt.links.new(tc.outputs["Object"], vor_f.inputs["Vector"])

    # Destello sutil de flake metálico en color base (muy oscuro, sofisticado, jamás gris plano!)
    mr_flk = nt.nodes.new("ShaderNodeMapRange")
    mr_flk.inputs["From Min"].default_value = 0.0
    mr_flk.inputs["From Max"].default_value = 0.35
    mr_flk.inputs["To Min"].default_value = 1.0
    mr_flk.inputs["To Max"].default_value = 0.0
    mr_flk.clamp = True
    nt.links.new(vor_f.outputs["Distance"], mr_flk.inputs["Value"])

    mix_col = nt.nodes.new("ShaderNodeMix")
    mix_col.data_type = 'RGBA'
    mix_col.inputs["A"].default_value = (0.0014, 0.0016, 0.0022, 1.0)   # Negro obsidiana azabache profundo
    mix_col.inputs["B"].default_value = (0.0072, 0.0078, 0.0105, 1.0)   # Transición grafito obsidiana rasante
    nt.links.new(lw.outputs["Facing"], mix_col.inputs["Factor"])

    # Mezclar centelleo micro-metálico de los flakes
    mix_flk = nt.nodes.new("ShaderNodeMix")
    mix_flk.data_type = 'RGBA'
    mix_flk.inputs["B"].default_value = (0.022, 0.024, 0.032, 1.0)
    mul_flk = nt.nodes.new("ShaderNodeMath")
    mul_flk.operation = 'MULTIPLY'
    mul_flk.inputs[1].default_value = 0.25
    nt.links.new(mr_flk.outputs["Result"], mul_flk.inputs[0])
    nt.links.new(mul_flk.outputs["Value"], mix_flk.inputs["Factor"])
    nt.links.new(mix_col.outputs["Result"], mix_flk.inputs["A"])
    nt.links.new(mix_flk.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.22
    bsdf.inputs["Specular IOR Level"].default_value = 0.52

    # Rugosidad base controlada de capa metálica (bajo la laca lisa)
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["To Min"].default_value = 0.16
    mr_r.inputs["To Max"].default_value = 0.25
    nt.links.new(vor_f.outputs["Distance"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    # Normal sutil de micro-flakes en la base metálica (se percibe el brillo metálico bajo el clearcoat!)
    bump_flk = nt.nodes.new("ShaderNodeBump")
    bump_flk.inputs["Strength"].default_value = 0.045
    bump_flk.inputs["Distance"].default_value = 0.0002
    nt.links.new(vor_f.outputs["Color"], bump_flk.inputs["Height"])
    nt.links.new(bump_flk.outputs["Normal"], bsdf.inputs["Normal"])

    # Clearcoat automotriz profundo y liso (revela la escultura sin quemar a blanco!)
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.028
    bsdf.inputs["Coat IOR"].default_value = 1.50

    noise_op = nt.nodes.new("ShaderNodeTexNoise")
    noise_op.inputs["Scale"].default_value = 480.0
    noise_op.inputs["Detail"].default_value = 2.0
    nt.links.new(tc.outputs["Object"], noise_op.inputs["Vector"])
    bump_op = nt.nodes.new("ShaderNodeBump")
    bump_op.inputs["Strength"].default_value = 0.004
    bump_op.inputs["Distance"].default_value = 0.0003
    nt.links.new(noise_op.outputs["Fac"], bump_op.inputs["Height"])
    nt.links.new(bump_op.outputs["Normal"], bsdf.inputs["Coat Normal"])
    mats["paint_black"] = mat

    # 2. ROSSO SV RACING RED METALLIC (Rojo competición sobrio y profundo)
    mat, nt, bsdf, _ = _new_mat("Paint_Rosso_SV")
    lw = nt.nodes.new("ShaderNodeLayerWeight")
    lw.inputs["Blend"].default_value = 0.35
    mix_red = nt.nodes.new("ShaderNodeMix")
    mix_red.data_type = 'RGBA'
    mix_red.inputs["A"].default_value = (0.34, 0.006, 0.005, 1.0)
    mix_red.inputs["B"].default_value = (0.08, 0.002, 0.002, 1.0)
    nt.links.new(lw.outputs["Facing"], mix_red.inputs["Factor"])
    nt.links.new(mix_red.outputs["Result"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.38
    bsdf.inputs["Roughness"].default_value = 0.18
    bsdf.inputs["Specular IOR Level"].default_value = 0.54
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.020
    bsdf.inputs["Coat IOR"].default_value = 1.54
    mats["paint_red"] = mat

    # 3. FIBRA DE CARBONO 2x2 TWILL REAL (Glossy, Satin e Interior — trama visible y nítida!)
    def _build_carbon(mat_name, tile_scale, base_rough, coat_weight, coat_rough, tint_gain=1.0, bump_str=0.055):
        m, nt, b, _ = _new_mat(mat_name)
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (tile_scale, tile_scale, tile_scale)
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(15.0))
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

        tcol = nt.nodes.new("ShaderNodeTexImage")
        tcol.image = img_carbon_col
        nt.links.new(mp.outputs["Vector"], tcol.inputs["Vector"])

        th = nt.nodes.new("ShaderNodeTexImage")
        th.image = img_carbon_h
        nt.links.new(mp.outputs["Vector"], th.inputs["Vector"])

        hsv = nt.nodes.new("ShaderNodeHueSaturation")
        hsv.inputs["Value"].default_value = tint_gain
        nt.links.new(tcol.outputs["Color"], hsv.inputs["Color"])
        nt.links.new(hsv.outputs["Color"], b.inputs["Base Color"])

        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.inputs["To Min"].default_value = base_rough + 0.16
        mr.inputs["To Max"].default_value = base_rough
        nt.links.new(th.outputs["Color"], mr.inputs["Value"])
        nt.links.new(mr.outputs["Result"], b.inputs["Roughness"])

        bump = nt.nodes.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value = bump_str
        bump.inputs["Distance"].default_value = 0.0006
        nt.links.new(th.outputs["Color"], bump.inputs["Height"])
        nt.links.new(bump.outputs["Normal"], b.inputs["Normal"])

        b.inputs["Metallic"].default_value = 0.16
        b.inputs["Specular IOR Level"].default_value = 0.54
        b.inputs["Coat Weight"].default_value = coat_weight
        b.inputs["Coat Roughness"].default_value = coat_rough
        b.inputs["Coat IOR"].default_value = 1.52
        return m

    mats["carbon_gloss"] = _build_carbon("Carbon_Fiber_Glossy", tile_scale=18.0, base_rough=0.17, coat_weight=1.0, coat_rough=0.022, tint_gain=1.05, bump_str=0.05)
    mats["carbon_satin"] = _build_carbon("Carbon_Fiber_Satin", tile_scale=20.0, base_rough=0.34, coat_weight=0.25, coat_rough=0.18, tint_gain=0.95, bump_str=0.09)
    mats["carbon_interior"] = _build_carbon("Carbon_Fiber_Interior", tile_scale=22.0, base_rough=0.26, coat_weight=0.48, coat_rough=0.12, tint_gain=1.18, bump_str=0.08)

    # 4. REJILLA HEXAGONAL HONEYCOMB
    mat, nt, bsdf, _ = _new_mat("Grille_Hex_Honeycomb")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (14.0, 14.0, 14.0)
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
    tc_img = nt.nodes.new("ShaderNodeTexImage")
    tc_img.image = img_hex_col
    nt.links.new(mp.outputs["Vector"], tc_img.inputs["Vector"])
    th_img = nt.nodes.new("ShaderNodeTexImage")
    th_img.image = img_hex_h
    nt.links.new(mp.outputs["Vector"], th_img.inputs["Vector"])
    nt.links.new(tc_img.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Metallic"].default_value = 0.65
    bsdf.inputs["Roughness"].default_value = 0.36
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.55
    bump.inputs["Distance"].default_value = 0.005
    nt.links.new(th_img.outputs["Color"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["hex_grille"] = mat

    # 5. CRISTALES AUTOMOTRICES TEMPLADOS REALISTAS (sin reflexión interna blanca en caras traseras!)
    def _build_auto_glass(mat_name, tint=(0.03, 0.04, 0.05), opacity=0.45, rough=0.012, gloss_max=0.58):
        m, nt, _, _ = _new_mat(mat_name)
        nt.nodes.clear()
        out = nt.nodes.new("ShaderNodeOutputMaterial")
        transp = nt.nodes.new("ShaderNodeBsdfTransparent")
        transp.inputs["Color"].default_value = (
            1.0 - opacity * (1.0 - tint[0]),
            1.0 - opacity * (1.0 - tint[1]),
            1.0 - opacity * (1.0 - tint[2]),
            1.0,
        )
        glossy = nt.nodes.new("ShaderNodeBsdfGlossy")
        glossy.inputs["Color"].default_value = (0.90, 0.94, 0.98, 1.0)
        glossy.inputs["Roughness"].default_value = rough
        fres = nt.nodes.new("ShaderNodeFresnel")
        fres.inputs["IOR"].default_value = 1.50
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = 'MULTIPLY'
        mul.inputs[1].default_value = gloss_max
        mix = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(fres.outputs["Fac"], mul.inputs[0])
        nt.links.new(mul.outputs["Value"], mix.inputs["Fac"])
        nt.links.new(transp.outputs["BSDF"], mix.inputs[1])
        nt.links.new(glossy.outputs["BSDF"], mix.inputs[2])
        # Evitar doble reflexión interna brillante en la cara trasera del solidify
        geom = nt.nodes.new("ShaderNodeNewGeometry")
        mix_bf = nt.nodes.new("ShaderNodeMixShader")
        nt.links.new(geom.outputs["Backfacing"], mix_bf.inputs["Fac"])
        nt.links.new(mix.outputs["Shader"], mix_bf.inputs[1])
        nt.links.new(transp.outputs["BSDF"], mix_bf.inputs[2])
        nt.links.new(mix_bf.outputs["Shader"], out.inputs["Surface"])
        return m

    mats["glass_windshield"] = _build_auto_glass("Glass_Windshield", tint=(0.025, 0.035, 0.045), opacity=0.46, rough=0.010, gloss_max=0.35)
    mats["glass_side"] = _build_auto_glass("Glass_Side_Window", tint=(0.014, 0.018, 0.024), opacity=0.60, rough=0.010, gloss_max=0.09)
    mats["glass_headlight"] = _build_auto_glass("Glass_Headlight_Lens", tint=(0.90, 0.94, 0.98), opacity=0.04, rough=0.008, gloss_max=0.36)

    # Cristal ahumado del mamparo trasero (deja ver limpiamente el interior desde el V12 sin brillo blanco!)
    m_bk, nt_bk, b_bk, _ = _new_mat("Glass_Bulkhead_Dark")
    b_bk.inputs["Base Color"].default_value = (0.008, 0.009, 0.012, 1.0)
    b_bk.inputs["Roughness"].default_value = 0.04
    b_bk.inputs["Specular IOR Level"].default_value = 0.06
    b_bk.inputs["Alpha"].default_value = 0.32
    mats["glass_bulkhead"] = m_bk

    # Lente interna oscura de proyector óptico (vidrio óptico ahumado azulado)
    m_pr, nt_pr, b_pr, _ = _new_mat("Glass_Projector_Optic")
    b_pr.inputs["Base Color"].default_value = (0.04, 0.06, 0.09, 1.0)
    b_pr.inputs["Metallic"].default_value = 0.15
    b_pr.inputs["Roughness"].default_value = 0.05
    b_pr.inputs["Coat Weight"].default_value = 1.0
    b_pr.inputs["Emission Color"].default_value = (0.85, 0.92, 1.0, 1.0)
    b_pr.inputs["Emission Strength"].default_value = 6.5
    mats["projector_optic"] = m_pr

    # 6. ELEMENTOS LED EMISIVOS (calibrados para nitidez óptica, jamás bloques saturados)
    def _build_led(mat_name, color, strength, rough=0.14):
        m, nt, b, _ = _new_mat(mat_name)
        b.inputs["Base Color"].default_value = (*color, 1.0)
        b.inputs["Roughness"].default_value = rough
        b.inputs["Coat Weight"].default_value = 0.8
        b.inputs["Emission Color"].default_value = (*color, 1.0)
        b.inputs["Emission Strength"].default_value = strength
        return m

    mats["led_drl"] = _build_led("LED_DRL_White", (0.94, 0.97, 1.0), 14.0)
    mats["led_projector"] = _build_led("LED_Projector_Matrix", (0.90, 0.95, 1.0), 16.0)
    mats["led_tail"] = _build_led("LED_Taillight_Red", (1.0, 0.032, 0.010), 18.0)
    mats["led_turn"] = _build_led("LED_Mirror_Indicator", (1.0, 0.45, 0.04), 3.0)
    mats["reflector_red"] = _build_led("Rear_Reflector_Red", (0.52, 0.009, 0.007), 0.22)

    # 7. LLANTAS FORJADAS MONOLOCKER, NEUMÁTICOS BRIDGESTONE Y FRENOS CCM-R PLUS
    mat, nt, bsdf, _ = _new_mat("Wheel_Forged_Black")
    bsdf.inputs["Base Color"].default_value = (0.016, 0.017, 0.020, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.90
    bsdf.inputs["Roughness"].default_value = 0.22
    bsdf.inputs["Coat Weight"].default_value = 0.45
    bsdf.inputs["Coat Roughness"].default_value = 0.07
    mats["wheel_forged"] = mat

    mat, nt, bsdf, _ = _new_mat("Wheel_Machined_Accent")
    bsdf.inputs["Base Color"].default_value = (0.26, 0.22, 0.17, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.18
    mats["wheel_accent"] = mat

    mat, nt, bsdf, _ = _new_mat("Metal_Red_Anodized")
    bsdf.inputs["Base Color"].default_value = (0.50, 0.011, 0.009, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.86
    bsdf.inputs["Roughness"].default_value = 0.19
    bsdf.inputs["Coat Weight"].default_value = 0.35
    mats["red_anodized"] = mat

    mat, nt, bsdf, _ = _new_mat("Caliper_Rosso_Red")
    bsdf.inputs["Base Color"].default_value = (0.54, 0.008, 0.006, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.22
    bsdf.inputs["Roughness"].default_value = 0.17
    bsdf.inputs["Coat Weight"].default_value = 1.0
    bsdf.inputs["Coat Roughness"].default_value = 0.032
    mats["caliper_red"] = mat

    # Discos CCM-R Plus carbocerámicos REALISTAS (micro-grano fino de SiC + anillos concéntricos de frenada!)
    mat, nt, bsdf, _ = _new_mat("Brake_Disc_Ceramic")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    # Micro-grano carburo de silicio muy fino (escala 480, cero polígonos grandes!)
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 480.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    # Surcos radiales concéntricos de pastilla alrededor del eje X de la rueda!
    wave = nt.nodes.new("ShaderNodeTexWave")
    wave.wave_type = 'RINGS'
    wave.rings_direction = 'X'
    wave.inputs["Scale"].default_value = 65.0
    wave.inputs["Distortion"].default_value = 1.2
    wave.inputs["Detail"].default_value = 4.0
    nt.links.new(tc.outputs["Object"], wave.inputs["Vector"])

    mix_tex = nt.nodes.new("ShaderNodeMix")
    mix_tex.data_type = 'FLOAT'
    mix_tex.inputs["Factor"].default_value = 0.45
    nt.links.new(vor.outputs["Distance"], mix_tex.inputs["A"])
    nt.links.new(wave.outputs["Fac"], mix_tex.inputs["B"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.inputs["A"].default_value = (0.045, 0.048, 0.054, 1.0)
    mix_c.inputs["B"].default_value = (0.125, 0.130, 0.142, 1.0)
    nt.links.new(mix_tex.outputs["Result"], mix_c.inputs["Factor"])
    nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Metallic"].default_value = 0.72
    bsdf.inputs["Roughness"].default_value = 0.30
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.055
    bump.inputs["Distance"].default_value = 0.0005
    nt.links.new(wave.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["brake_ceramic"] = mat

    # Caucho negro profundo de competición Bridgestone
    mat, nt, bsdf, _ = _new_mat("Rubber_Tire")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noi = nt.nodes.new("ShaderNodeTexNoise")
    noi.inputs["Scale"].default_value = 560.0
    noi.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])
    bsdf.inputs["Base Color"].default_value = (0.006, 0.006, 0.007, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.62
    bsdf.inputs["Specular IOR Level"].default_value = 0.18
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.05
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(noi.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["rubber_tire"] = mat

    # Lettering moldeado en caucho satinado ligeramente más claro sobre el flanco del neumático!
    mat, nt, bsdf, _ = _new_mat("Rubber_Tire_Lettering")
    bsdf.inputs["Base Color"].default_value = (0.032, 0.033, 0.036, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Specular IOR Level"].default_value = 0.36
    mats["tire_lettering"] = mat

    mat, nt, bsdf, _ = _new_mat("Rubber_Trim_Seal")
    bsdf.inputs["Base Color"].default_value = (0.005, 0.005, 0.006, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.48
    bsdf.inputs["Specular IOR Level"].default_value = 0.22
    mats["rubber_trim"] = mat

    # 8. METALES MECÁNICOS, MOTOR V12 Y ESCAPES HEXAGONALES
    mat, nt, bsdf, _ = _new_mat("Metal_Aluminum_Machined")
    bsdf.inputs["Base Color"].default_value = (0.58, 0.60, 0.64, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.96
    bsdf.inputs["Roughness"].default_value = 0.24
    mats["aluminum"] = mat

    mat, nt, bsdf, _ = _new_mat("Metal_Brushed_Steel")
    bsdf.inputs["Base Color"].default_value = (0.42, 0.44, 0.47, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.95
    bsdf.inputs["Roughness"].default_value = 0.28
    mats["brushed_steel"] = mat

    mat, nt, bsdf, _ = _new_mat("Metal_Titanium_Exhaust")
    bsdf.inputs["Base Color"].default_value = (0.20, 0.17, 0.14, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.94
    bsdf.inputs["Roughness"].default_value = 0.25
    mats["titanium_exhaust"] = mat

    mat, nt, bsdf, _ = _new_mat("Metal_Exhaust_Inner")
    bsdf.inputs["Base Color"].default_value = (0.008, 0.008, 0.009, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.40
    bsdf.inputs["Roughness"].default_value = 0.78
    mats["exhaust_inner"] = mat

    mat, nt, bsdf, _ = _new_mat("Metal_Gold_Heatshield")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noi = nt.nodes.new("ShaderNodeTexNoise")
    noi.inputs["Scale"].default_value = 280.0
    noi.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])
    bsdf.inputs["Base Color"].default_value = (0.64, 0.49, 0.19, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.93
    bsdf.inputs["Roughness"].default_value = 0.30
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.18
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(noi.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["gold_heatshield"] = mat

    # Pintura fundición negra rugosa (crinkle coat) realista del pleno V12!
    mat, nt, bsdf, _ = _new_mat("Engine_Crinkle_Black")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noi = nt.nodes.new("ShaderNodeTexNoise")
    noi.inputs["Scale"].default_value = 680.0
    noi.inputs["Detail"].default_value = 10.0
    nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])
    bsdf.inputs["Base Color"].default_value = (0.008, 0.0085, 0.010, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.25
    bsdf.inputs["Roughness"].default_value = 0.56
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.32
    bump.inputs["Distance"].default_value = 0.0012
    nt.links.new(noi.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["engine_black"] = mat

    mat, nt, bsdf, _ = _new_mat("Hybrid_Orange_HV")
    bsdf.inputs["Base Color"].default_value = (0.72, 0.14, 0.01, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.35
    mats["hv_orange"] = mat

    mat, nt, bsdf, _ = _new_mat("Dark_Cavity_Matte")
    bsdf.inputs["Base Color"].default_value = (0.004, 0.004, 0.005, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    bsdf.inputs["Specular IOR Level"].default_value = 0.12
    mats["dark_cavity"] = mat

    mat, nt, bsdf, _ = _new_mat("Grille_Mesh_Dark")
    bsdf.inputs["Base Color"].default_value = (0.015, 0.016, 0.019, 1.0)
    bsdf.inputs["Metallic"].default_value = 0.75
    bsdf.inputs["Roughness"].default_value = 0.38
    mats["grille_dark"] = mat

    mat, nt, bsdf, _ = _new_mat("Metal_Chrome_Silver")
    bsdf.inputs["Base Color"].default_value = (0.78, 0.79, 0.82, 1.0)
    bsdf.inputs["Metallic"].default_value = 1.0
    bsdf.inputs["Roughness"].default_value = 0.12
    mats["chrome"] = mat

    # Blanco técnico satinado (logos en pinzas de freno y matrícula)
    mat, nt, bsdf, _ = _new_mat("Paint_White_Lettering")
    bsdf.inputs["Base Color"].default_value = (0.86, 0.87, 0.90, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.20
    bsdf.inputs["Coat Weight"].default_value = 0.5
    mats["white_lettering"] = mat

    # 9. INTERIOR: CUERO NEGRO SATINADO vs ALCANTARA CORSA-TEX ATERCIOPELADA (CLARA LECTURA DE MATERIALES!)
    # Cuero negro con grano natural y brillo suave satinado (sin reflejo gris plano!)
    mat, nt, bsdf, _ = _new_mat("Interior_Leather_Black")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    vor = nt.nodes.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 480.0
    nt.links.new(tc.outputs["Object"], vor.inputs["Vector"])
    bsdf.inputs["Base Color"].default_value = (0.012, 0.012, 0.014, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.40
    bsdf.inputs["Specular IOR Level"].default_value = 0.28
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.085
    bump.inputs["Distance"].default_value = 0.0008
    nt.links.new(vor.outputs["Distance"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["leather_black"] = mat

    # Alcantara / Corsa-Tex antracita-negro profundo aterciopelada (lujo oscuro, jamás gris pálido!)
    mat, nt, bsdf, _ = _new_mat("Interior_Alcantara_CorsaTex")
    tc = nt.nodes.new("ShaderNodeTexCoord")
    noi = nt.nodes.new("ShaderNodeTexNoise")
    noi.inputs["Scale"].default_value = 780.0
    noi.inputs["Detail"].default_value = 9.0
    nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])
    bsdf.inputs["Base Color"].default_value = (0.008, 0.0085, 0.010, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.92
    bsdf.inputs["Specular IOR Level"].default_value = 0.10
    bsdf.inputs["Sheen Weight"].default_value = 0.26
    bsdf.inputs["Sheen Roughness"].default_value = 0.58
    bsdf.inputs["Sheen Tint"].default_value = (0.12, 0.13, 0.15, 1.0)
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.14
    bump.inputs["Distance"].default_value = 0.001
    nt.links.new(noi.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    mats["alcantara"] = mat

    # Alcantara acolchada con auténtico patrón HEXAGONAL Q-Citura Lamborghini + pespunte rojo fino (cero cuadrícula!)
    mat_q, nt_q, bsdf_q, _ = _new_mat("Interior_Alcantara_Quilted")
    tc_q = nt_q.nodes.new("ShaderNodeTexCoord")
    mp_q = nt_q.nodes.new("ShaderNodeMapping")
    mp_q.inputs["Scale"].default_value = (2.6, 2.6, 2.6)
    nt_q.links.new(tc_q.outputs["UV"], mp_q.inputs["Vector"])

    ti_qc = nt_q.nodes.new("ShaderNodeTexImage")
    ti_qc.image = img_qcit_col
    nt_q.links.new(mp_q.outputs["Vector"], ti_qc.inputs["Vector"])

    ti_qh = nt_q.nodes.new("ShaderNodeTexImage")
    ti_qh.image = img_qcit_h
    nt_q.links.new(mp_q.outputs["Vector"], ti_qh.inputs["Vector"])

    nt_q.links.new(ti_qc.outputs["Color"], bsdf_q.inputs["Base Color"])
    bsdf_q.inputs["Roughness"].default_value = 0.90
    bsdf_q.inputs["Specular IOR Level"].default_value = 0.09
    bsdf_q.inputs["Sheen Weight"].default_value = 0.24
    bsdf_q.inputs["Sheen Roughness"].default_value = 0.56
    bsdf_q.inputs["Sheen Tint"].default_value = (0.11, 0.12, 0.14, 1.0)

    bump_q = nt_q.nodes.new("ShaderNodeBump")
    bump_q.inputs["Strength"].default_value = 0.42
    bump_q.inputs["Distance"].default_value = 0.0035
    nt_q.links.new(ti_qh.outputs["Color"], bump_q.inputs["Height"])
    nt_q.links.new(bump_q.outputs["Normal"], bsdf_q.inputs["Normal"])
    mats["alcantara_quilted"] = mat_q

    # Costuras y acentos interiores en Rojo Rosso (sobrio y realista, sin aspecto plástico brillante!)
    mat, nt, bsdf, _ = _new_mat("Interior_Red_Stitch")
    bsdf.inputs["Base Color"].default_value = (0.44, 0.009, 0.007, 1.0)
    bsdf.inputs["Roughness"].default_value = 0.56
    bsdf.inputs["Specular IOR Level"].default_value = 0.25
    bsdf.inputs["Sheen Weight"].default_value = 0.35
    mats["interior_red"] = mat

    # 10. TEXTURAS EMPAQUETADAS
    def _build_tex_mat(mat_name, image, emit_strength=0.0, rough=0.16, metallic=0.0, coat=0.45):
        m, nt, b, _ = _new_mat(mat_name)
        ti = nt.nodes.new("ShaderNodeTexImage")
        ti.image = image
        ti.extension = 'CLIP'
        nt.links.new(ti.outputs["Color"], b.inputs["Base Color"])
        b.inputs["Roughness"].default_value = rough
        b.inputs["Metallic"].default_value = metallic
        b.inputs["Coat Weight"].default_value = coat
        if emit_strength > 0.0:
            nt.links.new(ti.outputs["Color"], b.inputs["Emission Color"])
            b.inputs["Emission Strength"].default_value = emit_strength
        return m

    mats["plate_bg"] = _build_tex_mat("Plate_Background_SV", img_plate_bg, emit_strength=0.0, rough=0.22, metallic=0.15, coat=0.5)
    mats["screen_cluster"] = _build_tex_mat("Screen_Driver_Cluster", img_cluster, emit_strength=2.6, rough=0.06, coat=0.8)
    mats["screen_center"] = _build_tex_mat("Screen_Center_Touch", img_center, emit_strength=2.2, rough=0.06, coat=0.8)
    mats["screen_passenger"] = _build_tex_mat("Screen_Passenger_HUD", img_pass, emit_strength=2.4, rough=0.06, coat=0.8)
    mats["bull_crest"] = _build_tex_mat("Badge_Bull_Crest", img_crest, emit_strength=0.0, rough=0.14, metallic=0.72, coat=1.0)

    return mats
