# -*- coding: utf-8 -*-
"""
materials.py — Sistema de materiales PBR fisicamente precisos + mapas de normales
RGB tangent-space (OpenGL +Y, media ~(128,128,255), Non-Color) + texturas decal
2D de alta nitidez para el Lamborghini Revuelto SV (Fase 6, Blender 5.2 LTS).

Garantias tecnicas:
  - Paint_Obsidian_Black: base dielectrica oscura con micro-flake sutil (metallic=0.14,
    NO 0.52!) + clearcoat liquido (Coat Weight=1.0) + mapa normal RGB tangent-space real
  - TODOS los normal maps se generan en NumPy (gradiente Scharr tileable -> RGB OpenGL +Y
    centrado en (128, 128, 255)), se escriben como PNG 8-bit reales, se cargan con
    colorspace='Non-Color' y se conectan exclusivamente via ShaderNodeNormalMap (0 Bump!)
  - Cero texturas negras, cero mapas de altura en escala de grises en normalTexture
  - Decals nitidos con tipografia real PIL (placa REVUELTO SV, flanco Bridgestone Potenza
    Race R, pinza Lamborghini, escudo Bull Crest y 3 pantallas digitales de cabina).
"""
import os
import math
import tempfile
import bpy
import numpy as np
from PIL import Image, ImageDraw, ImageFont

TEX_CACHE_DIR = os.path.join(tempfile.gettempdir(), "revuelto_sv_tex_cache")
os.makedirs(TEX_CACHE_DIR, exist_ok=True)


# =============================================================================
# 1. UTILIDADES DE GENERACION PNG 8-BIT + NORMAL MAPS TANGENT-SPACE RGB (OpenGL +Y)
# =============================================================================
def _find_ttf(candidates):
    search_dirs = [
        "/usr/share/fonts/truetype/liberation",
        "/usr/share/fonts/truetype/dejavu",
        "/usr/share/fonts/truetype/noto",
        "/usr/share/fonts/truetype/freefont",
        "/Library/Fonts",
        r"C:\Windows\Fonts",
    ]
    for name in candidates:
        for d in search_dirs:
            p = os.path.join(d, name)
            if os.path.exists(p):
                return p
    return None


def _load_pil_font(bold=True, italic=False, size=48):
    if italic:
        cands = ["LiberationSerif-BoldItalic.ttf", "LiberationSerif-Italic.ttf", "DejaVuSerif-BoldItalic.ttf", "georgiai.ttf"]
    elif bold:
        cands = ["LiberationSans-Bold.ttf", "DejaVuSans-Bold.ttf", "NotoSans-Bold.ttf", "bahnschrift.ttf"]
    else:
        cands = ["LiberationSans-Regular.ttf", "DejaVuSans.ttf", "NotoSans-Regular.ttf"]
    p = _find_ttf(cands)
    if p:
        try:
            return ImageFont.truetype(p, size=size)
        except Exception:
            pass
    return ImageFont.load_default()


def _save_and_load_png(name, pil_im, non_color=False):
    """
    Escribe un PNG 8-bit real en disco, lo carga en Blender y lo empaqueta en el .blend.
    Garantiza exportacion glTF 100% fiel (evita el fallo de texturas negras de Generated+pack).
    """
    fname = f"{name}.png"
    fpath = os.path.join(TEX_CACHE_DIR, fname)
    if pil_im.mode not in ("RGB", "RGBA"):
        pil_im = pil_im.convert("RGBA")
    pil_im.save(fpath, format="PNG")

    if name in bpy.data.images:
        bpy.data.images.remove(bpy.data.images[name])
    img = bpy.data.images.load(fpath, check_existing=False)
    img.name = name
    img.colorspace_settings.name = "Non-Color" if non_color else "sRGB"
    img.pack()
    return img


def height_to_normal_pil(height_2d, strength=2.0):
    """
    Convierte un campo de altura 2D float32 [0..1] tileable en un mapa de normales
    RGB tangent-space OpenGL (+X derecha, +Y arriba, +Z fuera), media ~(128, 128, 255).
    """
    h = np.asarray(height_2d, dtype=np.float32)
    # Gradiente Scharr 3x3 periodico (suave, isotropico y 100% tileable!)
    dx = (
        3.0 * (np.roll(h, -1, axis=1) - np.roll(h, 1, axis=1))
        + 10.0 * (np.roll(np.roll(h, -1, axis=1), 0, axis=0) - np.roll(np.roll(h, 1, axis=1), 0, axis=0))
        + 3.0 * (np.roll(np.roll(h, -1, axis=1), -1, axis=0) - np.roll(np.roll(h, 1, axis=1), -1, axis=0))
        + 3.0 * (np.roll(np.roll(h, -1, axis=1), 1, axis=0) - np.roll(np.roll(h, 1, axis=1), 1, axis=0))
    ) / 32.0
    # Eje Y de imagen crece hacia abajo -> invertir signo para OpenGL +Y hacia arriba!
    dy = -(
        3.0 * (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0))
        + 10.0 * (np.roll(h, -1, axis=0) - np.roll(h, 1, axis=0))
        + 3.0 * (np.roll(np.roll(h, -1, axis=0), -1, axis=1) - np.roll(np.roll(h, 1, axis=0), -1, axis=1))
        + 3.0 * (np.roll(np.roll(h, -1, axis=0), 1, axis=1) - np.roll(np.roll(h, 1, axis=0), 1, axis=1))
    ) / 32.0

    nx = -dx * float(strength)
    ny = -dy * float(strength)
    nz = np.ones_like(h, dtype=np.float32)
    inv_len = 1.0 / np.sqrt(nx * nx + ny * ny + nz * nz + 1e-12)
    nx *= inv_len
    ny *= inv_len
    nz *= inv_len

    rgb = np.zeros((h.shape[0], h.shape[1], 3), dtype=np.uint8)
    rgb[:, :, 0] = np.clip(np.round((nx * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    rgb[:, :, 1] = np.clip(np.round((ny * 0.5 + 0.5) * 255.0), 0, 255).astype(np.uint8)
    rgb[:, :, 2] = np.clip(np.round((nz * 0.5 + 0.5) * 255.0), 128, 255).astype(np.uint8)
    return Image.fromarray(rgb, mode="RGB")


def _tileable_fbm(n=512, octaves=4, base_freq=8, seed=17):
    rng = np.random.default_rng(seed)
    acc = np.zeros((n, n), dtype=np.float32)
    w_tot = 0.0
    for k in range(octaves):
        freq = base_freq * (2 ** k)
        grid = rng.random((freq, freq), dtype=np.float32)
        yy, xx = np.mgrid[0:n, 0:n].astype(np.float32) * (freq / float(n))
        x0 = np.floor(xx).astype(np.int32) % freq
        y0 = np.floor(yy).astype(np.int32) % freq
        x1 = (x0 + 1) % freq
        y1 = (y0 + 1) % freq
        fx = xx - np.floor(xx)
        fy = yy - np.floor(yy)
        # Smoothstep hermite interpolation for organic gradients
        fx = fx * fx * (3.0 - 2.0 * fx)
        fy = fy * fy * (3.0 - 2.0 * fy)
        v = (
            grid[y0, x0] * (1 - fx) * (1 - fy)
            + grid[y0, x1] * fx * (1 - fy)
            + grid[y1, x0] * (1 - fx) * fy
            + grid[y1, x1] * fx * fy
        )
        w = 0.5 ** k
        acc += v * w
        w_tot += w
    return acc / max(w_tot, 1e-6)


# =============================================================================
# 2. GENERADORES DE TEXTURAS PBR DE ALTA RESOLUCION (1K-2K)
# =============================================================================
def _gen_paint_microflake_normal(n=512, seed=42):
    """Micro-flakes metalicos finos bajo el clearcoat de Paint_Obsidian_Black (media ~(128,128,255))."""
    rng = np.random.default_rng(seed)
    # Campo suave de micro-facetas de aluminio metalizado
    raw = rng.normal(0.0, 1.0, (n, n)).astype(np.float32)
    # Suavizado ligero 3x3 para evitar aliasing y dar brillo fino realista
    sm = (raw + np.roll(raw, 1, 0) + np.roll(raw, -1, 0) + np.roll(raw, 1, 1) + np.roll(raw, -1, 1)) / 5.0
    h = np.clip(0.5 + 0.16 * sm, 0.0, 1.0)
    return _save_and_load_png("Tex_Paint_Microflake_NRM", height_to_normal_pil(h, strength=1.4), non_color=True)


def _gen_carbon_2x2_textures(n=512):
    """Tejido real de fibra de carbono 2x2 twill (Albedo + Normal Map RGB tangent-space)."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    cells = 16.0  # 16 hilos por mosaico
    u = xx / n * cells
    v = yy / n * cells
    iu = np.floor(u).astype(np.int32)
    iv = np.floor(v).astype(np.int32)
    fu = u - iu
    fv = v - iv

    # Patron twill 2x2: (iu + iv) % 4 < 2 => trama horizontal, si no urdimbre vertical
    is_h = ((iu + iv) % 4) < 2
    arch_h = np.sin(fu * math.pi) * (0.45 + 0.55 * np.sin(fv * math.pi))
    arch_v = np.sin(fv * math.pi) * (0.45 + 0.55 * np.sin(fu * math.pi))
    h = np.where(is_h, arch_h, arch_v).astype(np.float32)
    # Micro-estriado de filamentos dentro de cada mecha
    fil_h = 0.06 * np.sin(fv * math.pi * 12.0)
    fil_v = 0.06 * np.sin(fu * math.pi * 12.0)
    h = np.clip(h + np.where(is_h, fil_h, fil_v), 0.0, 1.0)

    # Albedo sRGB realista: contraste entre mechas horizontales y verticales bajo barniz
    tone = np.where(is_h, 0.11 + 0.13 * h, 0.055 + 0.075 * h)
    rgb = np.zeros((n, n, 3), dtype=np.uint8)
    rgb[:, :, 0] = np.clip(tone * 255.0 * 0.96, 0, 255).astype(np.uint8)
    rgb[:, :, 1] = np.clip(tone * 255.0 * 0.98, 0, 255).astype(np.uint8)
    rgb[:, :, 2] = np.clip(tone * 255.0 * 1.04, 0, 255).astype(np.uint8)

    img_col = _save_and_load_png("Tex_Carbon_2x2_COL", Image.fromarray(rgb, "RGB"), non_color=False)
    img_nrm = _save_and_load_png("Tex_Carbon_2x2_NRM", height_to_normal_pil(h, strength=3.6), non_color=True)
    return img_col, img_nrm


def _gen_hex_grille_textures(n=512):
    """Malla hexagonal Lamborghini (panal oscuro perforado) con albedo y normal map RGB real."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    # Rejilla hexagonal periodica tileable (nx=16, ny=18 aproximando sqrt(3))
    sx = 16.0
    sy = 16.0 / math.sqrt(3.0) * 2.0  # ~18.47 -> usar 18 para tileado perfecto!
    gx = xx / n * sx
    gy = yy / n * 18.0
    # Distancia al centro del hexagono mas cercano (2 sub-rejillas desplazadas)
    def hex_dist(px, py):
        fx = np.abs((px % 1.0) - 0.5)
        fy = np.abs((py % 1.0) - 0.5)
        return np.maximum(fx * 2.0, fx + fy * 1.732)

    d1 = hex_dist(gx, gy)
    d2 = hex_dist(gx + 0.5, gy + 0.5)
    d = np.minimum(d1, d2)
    # Alambre hexagonal en d > 0.72, hueco profundo en d < 0.68
    wire = np.clip((d - 0.66) / 0.14, 0.0, 1.0)
    rgb = np.zeros((n, n, 3), dtype=np.uint8)
    v_col = (0.012 + 0.15 * wire) * 255.0
    rgb[:, :, 0] = np.clip(v_col * 0.96, 0, 255).astype(np.uint8)
    rgb[:, :, 1] = np.clip(v_col * 0.98, 0, 255).astype(np.uint8)
    rgb[:, :, 2] = np.clip(v_col * 1.04, 0, 255).astype(np.uint8)

    img_col = _save_and_load_png("Tex_HexGrille_COL", Image.fromarray(rgb, "RGB"), non_color=False)
    img_nrm = _save_and_load_png("Tex_HexGrille_NRM", height_to_normal_pil(wire, strength=4.2), non_color=True)
    return img_col, img_nrm


def _gen_brake_ccmr_textures(n=1024):
    """Disco carboceramico CCM-R Plus con taladros cruzados reales, veta SiC y surcos concentricos."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    u = (xx / n - 0.5) * 2.0
    v = (yy / n - 0.5) * 2.0
    r = np.sqrt(u * u + v * v)
    ang = np.arctan2(v, u)

    # Anillos de friccion + grano micro-cristalino SiC
    rings = 0.5 + 0.5 * np.sin(r * 220.0)
    grain = _tileable_fbm(n=n, octaves=4, base_freq=32, seed=7)
    base_h = 0.65 + 0.12 * rings + 0.18 * grain

    # Patron autentico de perforaciones curvas CCM-R Plus (24 grupos de 4 taladros radiales!)
    holes = np.zeros((n, n), dtype=np.float32)
    for k in range(24):
        a0 = 2.0 * math.pi * k / 24.0
        for j, rr in enumerate((0.60, 0.70, 0.80, 0.90)):
            aa = a0 + j * 0.055
            hx = rr * math.cos(aa)
            hy = rr * math.sin(aa)
            dist = np.sqrt((u - hx) ** 2 + (v - hy) ** 2)
            holes = np.maximum(holes, np.clip(1.0 - (dist - 0.011) / 0.006, 0.0, 1.0))

    h = np.clip(base_h * (1.0 - 0.88 * holes), 0.0, 1.0)
    col_val = (0.16 + 0.18 * base_h) * (1.0 - 0.92 * holes)
    rgb = np.zeros((n, n, 3), dtype=np.uint8)
    rgb[:, :, 0] = np.clip(col_val * 255.0 * 0.96, 0, 255).astype(np.uint8)
    rgb[:, :, 1] = np.clip(col_val * 255.0 * 0.98, 0, 255).astype(np.uint8)
    rgb[:, :, 2] = np.clip(col_val * 255.0 * 1.04, 0, 255).astype(np.uint8)

    img_col = _save_and_load_png("Tex_BrakeCCM_COL", Image.fromarray(rgb, "RGB"), non_color=False)
    img_nrm = _save_and_load_png("Tex_BrakeCCM_NRM", height_to_normal_pil(h, strength=3.8), non_color=True)
    return img_col, img_nrm


def _gen_qcitura_hex_textures(n=512):
    """Alcantara acolchada Q-Citura hexagonal Lamborghini con pespunte rojo sutil + normal RGB."""
    yy, xx = np.mgrid[0:n, 0:n].astype(np.float32)
    gx = xx / n * 8.0
    gy = yy / n * 9.0

    def hex_dist(px, py):
        fx = np.abs((px % 1.0) - 0.5)
        fy = np.abs((py % 1.0) - 0.5)
        return np.maximum(fx * 2.0, fx + fy * 1.732)

    d = np.minimum(hex_dist(gx, gy), hex_dist(gx + 0.5, gy + 0.5))
    # Almohadilla abombada en el centro del hexagono, costura hundida en el borde d ~ 0.95
    pillow = np.clip(1.0 - (d / 0.98) ** 2.4, 0.0, 1.0)
    stitch = np.clip((d - 0.90) / 0.08, 0.0, 1.0)
    # Pespunte discontinuo fino en rojo oscuro Rosso SV
    dash = (np.sin((xx + yy) * 0.55) > 0.15).astype(np.float32) * stitch

    noise = _tileable_fbm(n=n, octaves=3, base_freq=32, seed=51)
    h = np.clip(0.15 + 0.78 * pillow + 0.07 * noise, 0.0, 1.0)

    rgb = np.zeros((n, n, 3), dtype=np.uint8)
    base = 0.048 + 0.025 * pillow + 0.012 * noise
    r_ch = base * (1.0 - dash) + 0.58 * dash
    g_ch = base * (1.0 - dash) + 0.025 * dash
    b_ch = base * 1.08 * (1.0 - dash) + 0.022 * dash
    rgb[:, :, 0] = np.clip(r_ch * 255.0, 0, 255).astype(np.uint8)
    rgb[:, :, 1] = np.clip(g_ch * 255.0, 0, 255).astype(np.uint8)
    rgb[:, :, 2] = np.clip(b_ch * 255.0, 0, 255).astype(np.uint8)

    img_col = _save_and_load_png("Tex_QCitura_Hex_COL", Image.fromarray(rgb, "RGB"), non_color=False)
    img_nrm = _save_and_load_png("Tex_QCitura_Hex_NRM", height_to_normal_pil(h, strength=4.0), non_color=True)
    return img_col, img_nrm


def _gen_tire_sidewall_textures(n=1024):
    """
    Flanco radial de alta resolucion Bridgestone Potenza Race R para la malla anular unica por rueda
    (0 objetos FONT!). Genera albedo moldeado en caucho + mapa normal RGB en relieve!
    """
    im = Image.new("RGB", (n, n), (18, 19, 21))
    h_im = Image.new("L", (n, n), 120)
    d_col = ImageDraw.Draw(im)
    d_h = ImageDraw.Draw(h_im)

    cx, cy = n // 2, n // 2
    # Anillos moldeados concentricos finos en el flanco del neumatico
    for frac, lw, c_rgb, c_h in [
        (0.465, 3, (28, 29, 32), 165),
        (0.452, 2, (12, 13, 15), 85),
        (0.390, 2, (25, 26, 29), 150),
    ]:
        rr = int(n * frac)
        d_col.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=c_rgb, width=lw)
        d_h.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], outline=c_h, width=lw)

    # Rotulado radial nitido "BRIDGESTONE", "POTENZA RACE R" y medidas a lo largo de la circunferencia
    f_big = _load_pil_font(bold=True, italic=True, size=34)
    f_med = _load_pil_font(bold=True, italic=False, size=24)

    def draw_arc_text(text, radius_px, start_deg, step_deg, font, col_rgb, h_val):
        for idx, ch in enumerate(text):
            if ch == " ":
                continue
            ang_deg = start_deg + idx * step_deg
            ang = math.radians(ang_deg)
            tx = cx + radius_px * math.cos(ang)
            ty = cy - radius_px * math.sin(ang)
            # Renderizar caracter sobre lienzo temporal y rotarlo tangencialmente al neumatico!
            tile = Image.new("L", (64, 64), 0)
            dt = ImageDraw.Draw(tile)
            dt.text((32, 32), ch, fill=255, font=font, anchor="mm")
            rot = tile.rotate(ang_deg - 90.0, resample=Image.Resampling.BICUBIC, expand=False)
            arr = np.array(rot, dtype=np.float32) / 255.0
            x0, y0 = int(tx) - 32, int(ty) - 32
            # Pegar mediante PIL composite rapido
            patch_c = Image.new("RGB", (64, 64), col_rgb)
            im.paste(patch_c, (x0, y0), rot)
            patch_h = Image.new("L", (64, 64), h_val)
            h_im.paste(patch_h, (x0, y0), rot)

    r_txt = int(n * 0.422)
    draw_arc_text("BRIDGESTONE", r_txt, 118.0, -5.2, f_big, (82, 85, 92), 225)
    draw_arc_text("POTENZA RACE R", r_txt, 250.0, -5.0, f_big, (88, 92, 98), 230)
    draw_arc_text("345/30 ZR21 (111Y)", r_txt, 338.0, -3.5, f_med, (66, 69, 74), 195)
    draw_arc_text("265/35 ZR20 (99Y)", r_txt, 174.0, -3.5, f_med, (66, 69, 74), 195)

    h_arr = np.array(h_im, dtype=np.float32) / 255.0
    img_col = _save_and_load_png("Tex_Tire_Sidewall_COL", im, non_color=False)
    img_nrm = _save_and_load_png("Tex_Tire_Sidewall_NRM", height_to_normal_pil(h_arr, strength=2.6), non_color=True)
    return img_col, img_nrm


def _gen_plate_sv_texture():
    """Matricula oficial de prensa REVUELTO SV con tricolor italiana nitida (1024x256)."""
    w, h = 1024, 256
    im = Image.new("RGB", (w, h), (14, 15, 18))
    d = ImageDraw.Draw(im)
    # Marco metalico fino plateado
    d.rectangle([10, 10, w - 10, h - 10], outline=(185, 190, 198), width=4)
    # Texto principal "REVUELTO" en blanco plateado + "SV" en cursiva grande afilada
    f_rev = _load_pil_font(bold=True, italic=True, size=94)
    f_sv = _load_pil_font(bold=True, italic=True, size=132)
    d.text((76, 116), "REVUELTO", fill=(235, 238, 244), font=f_rev, anchor="lm")
    d.text((740, 126), "SV", fill=(242, 245, 250), font=f_sv, anchor="lm")
    # Subrayado tricolor italiana bajo REVUELTO (igual que grid_front.jpg y grid_rear.jpg!)
    d.rectangle([82, 182, 272, 196], fill=(10, 145, 58))
    d.rectangle([272, 182, 462, 196], fill=(235, 238, 242))
    d.rectangle([462, 182, 652, 196], fill=(215, 22, 24))
    return _save_and_load_png("Tex_Plate_REVUELTO_SV", im, non_color=False)


def _gen_lamborghini_script_texture(name, bg_rgb, fg_rgb, w=1024, h=256):
    """Insignia nitida 'Lamborghini' en cursiva serif (para pinzas rojas, zaga y plenums V12)."""
    im = Image.new("RGB", (w, h), bg_rgb)
    d = ImageDraw.Draw(im)
    f_script = _load_pil_font(bold=True, italic=True, size=128)
    d.text((w // 2, h // 2), "Lamborghini", fill=fg_rgb, font=f_script, anchor="mm")
    return _save_and_load_png(name, im, non_color=False)


def _gen_bull_crest_texture(n=512):
    """Escudo oficial Lamborghini (escudo negro + borde dorado + texto LAMBORGHINI + toro dorado)."""
    im = Image.new("RGB", (n, n), (12, 12, 14))
    d = ImageDraw.Draw(im)
    # Contorno del escudo dorado
    shield_out = [
        (n * 0.14, n * 0.10),
        (n * 0.86, n * 0.10),
        (n * 0.88, n * 0.56),
        (n * 0.50, n * 0.92),
        (n * 0.12, n * 0.56),
    ]
    shield_in = [
        (n * 0.18, n * 0.14),
        (n * 0.82, n * 0.14),
        (n * 0.84, n * 0.54),
        (n * 0.50, n * 0.87),
        (n * 0.16, n * 0.54),
    ]
    d.polygon(shield_out, fill=(215, 172, 62))
    d.polygon(shield_in, fill=(14, 14, 16))
    # Texto LAMBORGHINI en la banda superior del escudo
    f_top = _load_pil_font(bold=True, italic=False, size=40)
    d.text((n // 2, int(n * 0.23)), "LAMBORGHINI", fill=(228, 188, 78), font=f_top, anchor="mm")
    # Silueta estilizada del toro dorado embistiendo en el centro del escudo
    bull_poly = [
        (n * 0.28, n * 0.58), (n * 0.36, n * 0.44), (n * 0.52, n * 0.40),
        (n * 0.66, n * 0.46), (n * 0.74, n * 0.40), (n * 0.72, n * 0.50),
        (n * 0.64, n * 0.58), (n * 0.70, n * 0.70), (n * 0.60, n * 0.66),
        (n * 0.50, n * 0.60), (n * 0.42, n * 0.72), (n * 0.34, n * 0.68),
    ]
    d.polygon(bull_poly, fill=(226, 182, 68))
    return _save_and_load_png("Tex_Bull_Crest_SV", im, non_color=False)


def _gen_cockpit_screens():
    """Genera las 3 pantallas digitales del Revuelto SV (12.3" piloto, 8.4" central, 9.1" copiloto)."""
    # 1) Cuadro digital 12.3" en modo CORSA (ae_studio_18.jpg)
    w, h = 1024, 384
    im1 = Image.new("RGB", (w, h), (8, 10, 14))
    d1 = ImageDraw.Draw(im1)
    # Tacometro central circular + zona roja 9250 RPM
    d1.arc([342, 34, 682, 354], start=140, end=40, fill=(40, 180, 220), width=14)
    d1.arc([342, 34, 682, 354], start=325, end=40, fill=(235, 28, 28), width=16)
    f_huge = _load_pil_font(bold=True, italic=True, size=108)
    f_sm = _load_pil_font(bold=True, italic=False, size=28)
    f_xs = _load_pil_font(bold=False, italic=False, size=22)
    d1.text((512, 175), "0", fill=(242, 248, 255), font=f_huge, anchor="mm")
    d1.text((512, 255), "KM/H  ·  CORSA", fill=(245, 52, 48), font=f_sm, anchor="mm")
    d1.text((512, 310), "P   ·   V12 1065 CV", fill=(65, 225, 165), font=f_sm, anchor="mm")
    # Telemetria izquierda (bateria HV / temperatura) y derecha (torque vectoring)
    d1.rounded_rectangle([42, 66, 285, 318], radius=18, outline=(32, 95, 120), width=3)
    d1.text((164, 118), "E-DRIVE HV", fill=(70, 215, 245), font=f_sm, anchor="mm")
    d1.rectangle([74, 168, 245, 198], fill=(35, 210, 125))
    d1.text((164, 245), "98%  ·  7.3 kWh", fill=(215, 225, 235), font=f_xs, anchor="mm")
    d1.rounded_rectangle([739, 66, 982, 318], radius=18, outline=(32, 95, 120), width=3)
    d1.text((860, 118), "AWD TORQUE", fill=(70, 215, 245), font=f_sm, anchor="mm")
    d1.rectangle([820, 162, 900, 268], outline=(65, 230, 145), width=4)
    d1.text((860, 294), "SV TRACK", fill=(235, 65, 58), font=f_xs, anchor="mm")
    img_cluster = _save_and_load_png("Tex_Screen_Cluster_12in", im1, non_color=False)

    # 2) Pantalla central vertical 8.4" (ae_studio_18.jpg)
    w2, h2 = 512, 768
    im2 = Image.new("RGB", (w2, h2), (9, 11, 15))
    d2 = ImageDraw.Draw(im2)
    d2.rounded_rectangle([24, 24, w2 - 24, h2 - 24], radius=22, outline=(45, 65, 85), width=3)
    d2.text((256, 76), "REVUELTO SV", fill=(238, 242, 248), font=_load_pil_font(bold=True, italic=True, size=42), anchor="mm")
    d2.rounded_rectangle([46, 130, 466, 360], radius=18, fill=(18, 34, 48), outline=(58, 175, 225), width=3)
    d2.text((256, 215), "DRIVE MODE", fill=(90, 210, 248), font=f_sm, anchor="mm")
    d2.text((256, 280), "CORSA SV", fill=(245, 58, 48), font=_load_pil_font(bold=True, italic=True, size=56), anchor="mm")
    # 6 botones hexagonales/redondeados inferiores
    labels = ["AERO", "NAVI", "MEDIA", "CLIMA", "TRACK", "HYBRID"]
    for idx, lbl in enumerate(labels):
        r, c = divmod(idx, 2)
        bx0, by0 = 48 + c * 218, 395 + r * 110
        d2.rounded_rectangle([bx0, by0, bx0 + 196, by0 + 92], radius=16, fill=(22, 26, 34), outline=(72, 84, 102), width=2)
        d2.text((bx0 + 98, by0 + 46), lbl, fill=(225, 232, 242), font=f_sm, anchor="mm")
    img_center = _save_and_load_png("Tex_Screen_Center_8in", im2, non_color=False)

    # 3) Pantalla copiloto panoramica 9.1" (ae_studio_19.jpg)
    w3, h3 = 1024, 256
    im3 = Image.new("RGB", (w3, h3), (8, 10, 14))
    d3 = ImageDraw.Draw(im3)
    d3.rectangle([12, 12, w3 - 12, h3 - 12], outline=(38, 135, 165), width=3)
    d3.text((190, 128), "0 KM/H", fill=(240, 245, 252), font=_load_pil_font(bold=True, italic=True, size=68), anchor="mm")
    d3.text((512, 128), "P   |   HYBRID", fill=(68, 228, 165), font=_load_pil_font(bold=True, italic=False, size=58), anchor="mm")
    d3.ellipse([780, 48, 940, 208], outline=(235, 65, 42), width=10)
    d3.text((860, 128), "0.0 G", fill=(235, 240, 248), font=f_sm, anchor="mm")
    img_pass = _save_and_load_png("Tex_Screen_Passenger_9in", im3, non_color=False)

    return img_cluster, img_center, img_pass


# =============================================================================
# 3. CONSTRUCTORES DE SHADERS PBR (CYCLES + GLTF 2.0 100% COMPATIBLE!)
# =============================================================================
def _new_mat(name):
    if name in bpy.data.materials:
        mat = bpy.data.materials[name]
    else:
        mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    out.location = (640, 0)
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    bsdf.location = (240, 0)
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])
    return mat, nt, bsdf, out


def _attach_normal_map(nt, bsdf, nrm_img, scale=10.0, strength=0.35, rot_deg=0.0):
    """Conecta un mapa de normales RGB tangent-space via ShaderNodeNormalMap (0 Bump!)."""
    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    if rot_deg != 0.0:
        mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(rot_deg))
    nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])

    ti = nt.nodes.new("ShaderNodeTexImage")
    ti.image = nrm_img
    nt.links.new(mp.outputs["Vector"], ti.inputs["Vector"])

    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.space = 'TANGENT'
    nm.inputs["Strength"].default_value = strength
    nt.links.new(ti.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return mp


def create_all_materials():
    mats = {}

    # Generar todas las texturas PNG 8-bit y mapas de normales RGB tangent-space!
    img_flake_nrm = _gen_paint_microflake_normal(512, seed=42)
    img_carbon_col, img_carbon_nrm = _gen_carbon_2x2_textures(512)
    img_hex_col, img_hex_nrm = _gen_hex_grille_textures(512)
    img_brake_col, img_brake_nrm = _gen_brake_ccmr_textures(1024)
    img_qcit_col, img_qcit_nrm = _gen_qcitura_hex_textures(512)
    img_tire_col, img_tire_nrm = _gen_tire_sidewall_textures(1024)
    img_plate_sv = _gen_plate_sv_texture()
    img_bull_crest = _gen_bull_crest_texture(512)
    img_cluster, img_center, img_pass = _gen_cockpit_screens()

    img_leather_nrm = _save_and_load_png("Tex_Leather_NRM", height_to_normal_pil(_tileable_fbm(512, 4, 24, seed=19), strength=2.0), non_color=True)
    img_rubber_nrm = _save_and_load_png("Tex_Rubber_NRM", height_to_normal_pil(_tileable_fbm(512, 3, 28, seed=37), strength=1.5), non_color=True)
    img_crinkle_nrm = _save_and_load_png("Tex_Crinkle_NRM", height_to_normal_pil(_tileable_fbm(512, 4, 48, seed=31), strength=3.4), non_color=True)
    img_gold_nrm = _save_and_load_png("Tex_GoldFoil_NRM", height_to_normal_pil(_tileable_fbm(512, 4, 14, seed=23), strength=3.2), non_color=True)

    img_lambo_caliper = _gen_lamborghini_script_texture("Tex_Caliper_Lamborghini", bg_rgb=(172, 16, 14), fg_rgb=(244, 245, 248))
    img_lambo_dark = _gen_lamborghini_script_texture("Tex_Dark_Lamborghini", bg_rgb=(16, 17, 20), fg_rgb=(228, 232, 238))

    # 1. PINTURA EXTERIOR NEGRO OBSIDIANA METALIZADO (base dielectrica oscura + micro-flake sutil + Clearcoat!)
    #    PROHIBIDO metallic 0.52; usamos metallic=0.14 + clearcoat 1.0 + normal RGB microflake!
    mat, nt, b, _ = _new_mat("Paint_Obsidian_Black")
    b.inputs["Base Color"].default_value = (0.0032, 0.0038, 0.0055, 1.0)
    b.inputs["Metallic"].default_value = 0.14
    b.inputs["Roughness"].default_value = 0.11
    b.inputs["Specular IOR Level"].default_value = 0.52
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.018
    b.inputs["Coat IOR"].default_value = 1.54
    _attach_normal_map(nt, b, img_flake_nrm, scale=26.0, strength=0.10)
    mats["paint_black"] = mat

    # 2. ROSSO SV RACING METALLIC (filetes autenticos SV y detalles aero)
    mat, nt, b, _ = _new_mat("Paint_Rosso_SV")
    b.inputs["Base Color"].default_value = (0.50, 0.014, 0.011, 1.0)
    b.inputs["Metallic"].default_value = 0.22
    b.inputs["Roughness"].default_value = 0.16
    b.inputs["Specular IOR Level"].default_value = 0.58
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.020
    b.inputs["Coat IOR"].default_value = 1.54
    mats["paint_red"] = mat

    # 3. FIBRA DE CARBONO TEJIDA 2x2 REAL (Glossy, Satin, Interior)
    def _build_carbon(cname, scale, rough, coat_w, coat_r, nrm_str):
        m, nt_c, bc, _ = _new_mat(cname)
        mp = _attach_normal_map(nt_c, bc, img_carbon_nrm, scale=scale, strength=nrm_str, rot_deg=15.0)
        tc = nt_c.nodes.new("ShaderNodeTexImage")
        tc.image = img_carbon_col
        nt_c.links.new(mp.outputs["Vector"], tc.inputs["Vector"])
        nt_c.links.new(tc.outputs["Color"], bc.inputs["Base Color"])
        bc.inputs["Metallic"].default_value = 0.15
        bc.inputs["Roughness"].default_value = rough
        bc.inputs["Specular IOR Level"].default_value = 0.55
        bc.inputs["Coat Weight"].default_value = coat_w
        bc.inputs["Coat Roughness"].default_value = coat_r
        bc.inputs["Coat IOR"].default_value = 1.52
        return m

    mats["carbon_gloss"] = _build_carbon("Carbon_Fiber_Glossy", scale=14.0, rough=0.22, coat_w=1.0, coat_r=0.024, nrm_str=0.28)
    mats["carbon_satin"] = _build_carbon("Carbon_Fiber_Satin", scale=16.0, rough=0.38, coat_w=0.28, coat_r=0.18, nrm_str=0.36)
    mats["carbon_interior"] = _build_carbon("Carbon_Fiber_Interior", scale=18.0, rough=0.30, coat_w=0.52, coat_r=0.10, nrm_str=0.32)

    # 4. REJILLA HEXAGONAL DE PANAL
    mat, nt, b, _ = _new_mat("Hex_Grille_Mesh")
    mp = _attach_normal_map(nt, b, img_hex_nrm, scale=14.0, strength=0.65)
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = img_hex_col
    nt.links.new(mp.outputs["Vector"], tc.inputs["Vector"])
    nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.35
    b.inputs["Roughness"].default_value = 0.42
    mats["hex_grille"] = mat

    # 5. CRISTALES AUTOMOTRICES TEMPLADOS (Principled BSDF con Transmission + Alpha limpio para Cycles Y glTF!)
    def _build_glass(gname, tint, alpha, rough, coat_w):
        m, nt_g, bg, _ = _new_mat(gname)
        bg.inputs["Base Color"].default_value = (*tint, 1.0)
        bg.inputs["Metallic"].default_value = 0.04
        bg.inputs["Roughness"].default_value = rough
        bg.inputs["IOR"].default_value = 1.52
        bg.inputs["Alpha"].default_value = alpha
        bg.inputs["Specular IOR Level"].default_value = 0.85
        bg.inputs["Coat Weight"].default_value = coat_w
        bg.inputs["Coat Roughness"].default_value = 0.012
        return m

    mats["glass_windshield"] = _build_glass("Glass_Windshield", (0.035, 0.050, 0.068), alpha=0.34, rough=0.018, coat_w=1.0)
    mats["glass_side"] = _build_glass("Glass_Side_Window", (0.025, 0.034, 0.048), alpha=0.40, rough=0.018, coat_w=1.0)
    mats["glass_headlight"] = _build_glass("Glass_Headlight_Lens", (0.85, 0.92, 1.00), alpha=0.14, rough=0.012, coat_w=1.0)
    mats["glass_bulkhead"] = _build_glass("Glass_Bulkhead_Dark", (0.020, 0.026, 0.036), alpha=0.28, rough=0.022, coat_w=0.85)

    # Optica de proyector Matrix
    mat, nt, b, _ = _new_mat("Glass_Projector_Optic")
    b.inputs["Base Color"].default_value = (0.88, 0.94, 1.0, 1.0)
    b.inputs["Roughness"].default_value = 0.04
    b.inputs["Emission Color"].default_value = (0.90, 0.95, 1.0, 1.0)
    b.inputs["Emission Strength"].default_value = 5.0
    mats["projector_optic"] = mat

    # 6. LEDS EMISIVOS
    def _build_led(lname, col_rgb, strength):
        m, _, bl, _ = _new_mat(lname)
        bl.inputs["Base Color"].default_value = (*col_rgb, 1.0)
        bl.inputs["Roughness"].default_value = 0.12
        bl.inputs["Emission Color"].default_value = (*col_rgb, 1.0)
        bl.inputs["Emission Strength"].default_value = strength
        return m

    mats["led_drl"] = _build_led("LED_DRL_White", (0.95, 0.98, 1.0), 8.5)
    mats["led_projector"] = _build_led("LED_Projector_Matrix", (0.90, 0.96, 1.0), 10.0)
    mats["led_tail"] = _build_led("LED_Taillight_Red", (1.0, 0.001, 0.001), 2.0)
    mats["led_turn"] = _build_led("LED_Mirror_Indicator", (1.0, 0.45, 0.04), 4.0)
    mats["reflector_red"] = _build_led("Rear_Reflector_Red", (0.55, 0.012, 0.010), 0.35)

    # 7. LLANTAS DROMOS, FRENOS CCM-R PLUS Y NEUMATICOS BRIDGESTONE POTENZA RACE R
    mat, nt, b, _ = _new_mat("Wheel_Forged_GlossBlack")
    b.inputs["Base Color"].default_value = (0.016, 0.017, 0.021, 1.0)
    b.inputs["Metallic"].default_value = 0.78
    b.inputs["Roughness"].default_value = 0.16
    b.inputs["Coat Weight"].default_value = 0.90
    b.inputs["Coat Roughness"].default_value = 0.035
    mats["wheel_forged"] = mat

    mat, nt, b, _ = _new_mat("Wheel_Machined_Accent")
    b.inputs["Base Color"].default_value = (0.72, 0.74, 0.78, 1.0)
    b.inputs["Metallic"].default_value = 0.95
    b.inputs["Roughness"].default_value = 0.18
    mats["wheel_accent"] = mat

    mat, nt, b, _ = _new_mat("Metal_Red_Anodized")
    b.inputs["Base Color"].default_value = (0.58, 0.020, 0.016, 1.0)
    b.inputs["Metallic"].default_value = 0.84
    b.inputs["Roughness"].default_value = 0.22
    b.inputs["Coat Weight"].default_value = 0.70
    mats["red_anodized"] = mat

    mat, nt, b, _ = _new_mat("Caliper_Rosso_Red")
    b.inputs["Base Color"].default_value = (0.52, 0.014, 0.012, 1.0)
    b.inputs["Metallic"].default_value = 0.15
    b.inputs["Roughness"].default_value = 0.18
    b.inputs["Coat Weight"].default_value = 1.0
    b.inputs["Coat Roughness"].default_value = 0.025
    mats["caliper_red"] = mat

    mat, nt, b, _ = _new_mat("Brake_Disc_Ceramic")
    mp = _attach_normal_map(nt, b, img_brake_nrm, scale=1.0, strength=0.55)
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = img_brake_col
    nt.links.new(mp.outputs["Vector"], tc.inputs["Vector"])
    nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Metallic"].default_value = 0.68
    b.inputs["Roughness"].default_value = 0.32
    mats["brake_ceramic"] = mat

    mat, nt, b, _ = _new_mat("Rubber_Tire")
    b.inputs["Base Color"].default_value = (0.0085, 0.0090, 0.0105, 1.0)
    b.inputs["Roughness"].default_value = 0.68
    b.inputs["Specular IOR Level"].default_value = 0.18
    _attach_normal_map(nt, b, img_rubber_nrm, scale=18.0, strength=0.18)
    mats["rubber_tire"] = mat

    # Flanco decal Bridgestone Potenza Race R (1 sola malla por rueda, 0 FONT!)
    mat, nt, b, _ = _new_mat("Tire_Sidewall_Lettering")
    mp = _attach_normal_map(nt, b, img_tire_nrm, scale=1.0, strength=0.45)
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = img_tire_col
    tc.extension = 'CLIP'
    nt.links.new(mp.outputs["Vector"], tc.inputs["Vector"])
    nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.66
    b.inputs["Specular IOR Level"].default_value = 0.18
    mats["tire_lettering"] = mat

    mat, nt, b, _ = _new_mat("Rubber_Weatherseal")
    b.inputs["Base Color"].default_value = (0.008, 0.008, 0.010, 1.0)
    b.inputs["Roughness"].default_value = 0.72
    b.inputs["Specular IOR Level"].default_value = 0.18
    mats["rubber_trim"] = mat

    # 8. METALES, ESCAPES TITANIO, MOTOR V12 Y CAVIDADES OSCURAS
    def _build_metal(mname, rgb, met, rough, spec=0.50):
        m, _, bm, _ = _new_mat(mname)
        bm.inputs["Base Color"].default_value = (*rgb, 1.0)
        bm.inputs["Metallic"].default_value = met
        bm.inputs["Roughness"].default_value = rough
        bm.inputs["Specular IOR Level"].default_value = spec
        return m

    mats["aluminum"] = _build_metal("Metal_Aluminum_Machined", (0.68, 0.70, 0.74), 0.92, 0.24)
    mats["brushed_steel"] = _build_metal("Metal_Brushed_Steel", (0.58, 0.60, 0.64), 0.90, 0.28)
    mats["titanium_exhaust"] = _build_metal("Metal_Titanium_Exhaust", (0.28, 0.27, 0.28), 0.88, 0.26)
    mats["exhaust_inner"] = _build_metal("Metal_Exhaust_Soot", (0.008, 0.008, 0.009), 0.30, 0.80, spec=0.20)
    mats["chrome"] = _build_metal("Metal_Chrome_Mirror", (0.90, 0.92, 0.95), 0.98, 0.04)
    mats["hv_orange"] = _build_metal("Engine_HV_Orange", (0.85, 0.22, 0.01), 0.05, 0.35)
    mats["dark_cavity"] = _build_metal("Chassis_Dark_Cavity", (0.0045, 0.0048, 0.0060), 0.08, 0.78, spec=0.22)
    mats["grille_dark"] = _build_metal("Grille_Dark_Satin", (0.0065, 0.0072, 0.0090), 0.18, 0.60, spec=0.28)

    mat, nt, b, _ = _new_mat("Metal_Gold_Heatshield")
    b.inputs["Base Color"].default_value = (0.72, 0.55, 0.20, 1.0)
    b.inputs["Metallic"].default_value = 0.94
    b.inputs["Roughness"].default_value = 0.28
    _attach_normal_map(nt, b, img_gold_nrm, scale=10.0, strength=0.45)
    mats["gold_heatshield"] = mat

    mat, nt, b, _ = _new_mat("Engine_Crinkle_Black")
    b.inputs["Base Color"].default_value = (0.012, 0.013, 0.016, 1.0)
    b.inputs["Metallic"].default_value = 0.20
    b.inputs["Roughness"].default_value = 0.60
    b.inputs["Specular IOR Level"].default_value = 0.32
    _attach_normal_map(nt, b, img_crinkle_nrm, scale=22.0, strength=0.48)
    mats["engine_black"] = mat

    # 9. INTERIOR: CUERO NEGRO, ALCANTARA CORSA-TEX, Q-CITURA HEXAGONAL Y COSTURAS ROJAS
    mat, nt, b, _ = _new_mat("Interior_Leather_Black")
    b.inputs["Base Color"].default_value = (0.022, 0.023, 0.027, 1.0)
    b.inputs["Roughness"].default_value = 0.42
    b.inputs["Specular IOR Level"].default_value = 0.34
    _attach_normal_map(nt, b, img_leather_nrm, scale=18.0, strength=0.22)
    mats["leather_black"] = mat

    mat, nt, b, _ = _new_mat("Interior_Alcantara_Black")
    b.inputs["Base Color"].default_value = (0.018, 0.019, 0.023, 1.0)
    b.inputs["Roughness"].default_value = 0.88
    b.inputs["Specular IOR Level"].default_value = 0.14
    b.inputs["Sheen Weight"].default_value = 0.04
    b.inputs["Sheen Roughness"].default_value = 0.72
    if "Sheen Tint" in b.inputs:
        b.inputs["Sheen Tint"].default_value = (0.10, 0.11, 0.14, 1.0)
    mats["alcantara"] = mat

    mat, nt, b, _ = _new_mat("Interior_Alcantara_Quilted")
    mp = _attach_normal_map(nt, b, img_qcit_nrm, scale=3.2, strength=0.60)
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = img_qcit_col
    nt.links.new(mp.outputs["Vector"], tc.inputs["Vector"])
    nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
    b.inputs["Roughness"].default_value = 0.86
    b.inputs["Specular IOR Level"].default_value = 0.14
    b.inputs["Sheen Weight"].default_value = 0.04
    b.inputs["Sheen Roughness"].default_value = 0.72
    if "Sheen Tint" in b.inputs:
        b.inputs["Sheen Tint"].default_value = (0.10, 0.11, 0.14, 1.0)
    mats["alcantara_quilted"] = mat

    mat, nt, b, _ = _new_mat("Interior_Red_Stitch")
    b.inputs["Base Color"].default_value = (0.50, 0.012, 0.010, 1.0)
    b.inputs["Roughness"].default_value = 0.52
    b.inputs["Specular IOR Level"].default_value = 0.28
    mats["interior_red"] = mat

    # 10. DECALS Y PANTALLAS EMPAQUETADAS (0 objetos FONT!)
    def _build_tex_mat(mname, image, emit_strength=0.0, rough=0.18, metallic=0.10, coat=0.55):
        m, nt_t, bt, _ = _new_mat(mname)
        ti = nt_t.nodes.new("ShaderNodeTexImage")
        ti.image = image
        ti.extension = 'CLIP'
        nt_t.links.new(ti.outputs["Color"], bt.inputs["Base Color"])
        bt.inputs["Roughness"].default_value = rough
        bt.inputs["Metallic"].default_value = metallic
        bt.inputs["Coat Weight"].default_value = coat
        if emit_strength > 0.0:
            nt_t.links.new(ti.outputs["Color"], bt.inputs["Emission Color"])
            bt.inputs["Emission Strength"].default_value = emit_strength
        return m

    mats["plate_bg"] = _build_tex_mat("Plate_Background_SV", img_plate_sv, emit_strength=0.0, rough=0.22, metallic=0.16, coat=0.55)
    mats["white_lettering"] = _build_tex_mat("Decal_Lamborghini_DarkScript", img_lambo_dark, emit_strength=0.0, rough=0.22, metallic=0.45, coat=0.60)
    mats["caliper_logo"] = _build_tex_mat("Decal_Caliper_Lamborghini", img_lambo_caliper, emit_strength=0.0, rough=0.18, metallic=0.15, coat=1.0)
    mats["screen_cluster"] = _build_tex_mat("Screen_Driver_Cluster", img_cluster, emit_strength=2.4, rough=0.06, metallic=0.0, coat=0.85)
    mats["screen_center"] = _build_tex_mat("Screen_Center_Touch", img_center, emit_strength=2.0, rough=0.06, metallic=0.0, coat=0.85)
    mats["screen_passenger"] = _build_tex_mat("Screen_Passenger_HUD", img_pass, emit_strength=2.2, rough=0.06, metallic=0.0, coat=0.85)
    mats["bull_crest"] = _build_tex_mat("Badge_Bull_Crest", img_bull_crest, emit_strength=0.0, rough=0.14, metallic=0.68, coat=1.0)

    return mats
