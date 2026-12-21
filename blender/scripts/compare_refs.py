# -*- coding: utf-8 -*-
"""
compare_refs.py — Genera laminas lado a lado (foto real vs render clay) y el overlay
ortografico de perfil escalado estrictamente por la batalla (2.779 m).

Uso:
  python3 blender/scripts/compare_refs.py --clay-dir blender/audit_out/baseline
"""
import os
import sys
import json
import argparse
import numpy as np
from PIL import Image, ImageDraw, ImageOps

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
DEFAULT_REFS = os.path.join(REPO_ROOT, "blender", "refs_local")

# Calibration of ae_studio_03.jpg (2400x1350, pure side profile facing RIGHT):
#   Rear center-lock hub:  x = 592.3 px,  y = 926.6 px
#   Front center-lock hub: x = 1729.2 px, y = 929.1 px
#   Wheelbase in px = 1136.9 px -> scale = 1136.9 / 2.779 = 409.1040 px/m
#   Axle midpoint x_mid = 1160.75 px (Y = 0)
#   Ground contact line y_gnd = 1068.0 px (Z = 0, average of rear 1072 and front 1063)
# When flipped horizontally so nose (+Y) is on the LEFT (matching audit_clay ortho_side):
#   x_mid_flipped = 2400 - 1160.75 = 1239.25 px
SIDE_REF_CALIB = {
    "file": "ae_studio_03.jpg",
    "flip_x": True,
    "img_w": 2400,
    "img_h": 1350,
    "wheelbase_m": 2.779,
    "rear_hub_px": (592.3, 926.6),
    "front_hub_px": (1729.2, 929.1),
    "y_gnd_px": 1068.0,
    "roof_height_m": 1.162,
    "target_length_m": 4.944,
}

# Canonical comparison pairs: (output_name, label, ref_filename, flip_ref_x, clay_filename, crop_ref_box_norm)
COMPARISON_SPECS = [
    ("cmp_01_side",        "PERFIL ORTOGRAFICO (Side)",    "ae_studio_03.jpg",  True,  "ortho_side.png",  (0.04, 0.25, 0.96, 0.88)),
    ("cmp_02_front",       "FRONTAL PURO (Front)",         "ae_studio_10.jpg",  False, "ortho_front.png", (0.12, 0.14, 0.88, 0.86)),
    ("cmp_03_rear",        "TRASERA PURA (Rear)",          "press_2026-Lamborghini-Revuelto-SV-Rear-Wallpaper.jpg", False, "ortho_rear.png", (0.04, 0.28, 0.96, 0.78)),
    ("cmp_04_hero_3q",     "HERO 3/4 DELANTERA",           "ae_studio_07.jpg",  False, "hero_3q.png",     (0.02, 0.16, 0.98, 0.88)),
    ("cmp_05_rear_3q",     "3/4 TRASERA",                  "ae_studio_22.jpg",  False, "rear_3q.png",     (0.04, 0.20, 0.96, 0.88)),
    ("cmp_06_top",         "PLANTA / CENITAL",             "press_sv_top.jpg",  False, "ortho_top.png",   (0.05, 0.18, 0.95, 0.88)),
    ("cmp_07_flank",       "FLANCO Y TOMA LATERAL",        "ae_studio_09.jpg",  False, "flank.png",       None),
    ("cmp_08_nose",        "MORRO Y OPTICA FRONTAL",       "ae_studio_05.jpg",  False, "nose.png",        (0.04, 0.18, 0.78, 0.86)),
    ("cmp_09_wheel",       "RUEDA Y FRENO CCM-R PLUS",     "ae_studio_23.jpg",  False, "wheel.png",       None),
    ("cmp_10_engine_deck", "TAPA MOTOR V12 Y ALERON",      "ae_track_08.jpg",   False, "engine_deck.png", None),
    ("cmp_11_dash",        "INTERIOR — SALPICADERO",       "ae_studio_18.jpg",  False, "interior_dash.png", None),
    ("cmp_12_seats",       "INTERIOR — ASIENTOS BAQUETS",  "ae_studio_15.jpg",  False, "interior_seats.png", None),
]


def parse_args():
    p = argparse.ArgumentParser(description="Generate side-by-side comparison sheets and wheelbase-calibrated side overlay")
    p.add_argument("--clay-dir", required=True, help="Directory with audit_clay.py PNG outputs")
    p.add_argument("--refs-dir", default=DEFAULT_REFS, help="Directory with local reference photos")
    p.add_argument("--out-dir", default="", help="Output directory (defaults to <clay-dir>/comparisons)")
    p.add_argument("--tag", default="", help="Label tag shown in headers")
    p.add_argument("--qa-json", default="", help="Optional mesh_qa JSON to annotate measured dimensions on overlay")
    return p.parse_args()


def _fit_panel(im, target_w, target_h, bg=(220, 222, 226)):
    im = im.convert("RGB")
    scale = min(target_w / im.width, target_h / im.height)
    nw = max(1, int(round(im.width * scale)))
    nh = max(1, int(round(im.height * scale)))
    resized = im.resize((nw, nh), Image.Resampling.LANCZOS)
    canvas = Image.new("RGB", (target_w, target_h), bg)
    canvas.paste(resized, ((target_w - nw) // 2, (target_h - nh) // 2))
    return canvas


def _make_side_by_side(ref_path, flip_ref, crop_norm, clay_path, title, tag, out_path, panel_w=960, panel_h=540):
    ref_im = Image.open(ref_path).convert("RGB")
    if crop_norm is not None:
        rw, rh = ref_im.size
        x0, y0, x1, y1 = crop_norm
        ref_im = ref_im.crop((int(x0 * rw), int(y0 * rh), int(x1 * rw), int(y1 * rh)))
    if flip_ref:
        ref_im = ImageOps.mirror(ref_im)

    clay_im = Image.open(clay_path).convert("RGB")

    p_ref = _fit_panel(ref_im, panel_w, panel_h, bg=(26, 28, 32))
    p_clay = _fit_panel(clay_im, panel_w, panel_h, bg=(218, 221, 226))

    header_h = 38
    gap = 6
    total_w = panel_w * 2 + gap
    total_h = header_h + panel_h
    out = Image.new("RGB", (total_w, total_h), (18, 20, 24))
    out.paste(p_ref, (0, header_h))
    out.paste(p_clay, (panel_w + gap, header_h))

    draw = ImageDraw.Draw(out)
    draw.rectangle([0, 0, total_w, header_h], fill=(20, 22, 28))
    flip_note = " [ref volteada H]" if flip_ref else ""
    draw.text((14, 11), f"REAL — {title}{flip_note}  ({os.path.basename(ref_path)})", fill=(235, 238, 245))
    tag_txt = f" [{tag}]" if tag else ""
    draw.text((panel_w + gap + 14, 11), f"CLAY 3D{tag_txt} — {os.path.basename(clay_path)}", fill=(110, 225, 255))
    out.save(out_path)
    return out


def _generate_side_overlay(refs_dir, clay_dir, out_path, tag="", qa_info=None):
    clay_path = os.path.join(clay_dir, "ortho_side.png")
    ref_path = os.path.join(refs_dir, SIDE_REF_CALIB["file"])
    if not (os.path.exists(clay_path) and os.path.exists(ref_path)):
        print("[compare_refs] Skipping side overlay (missing ortho_side.png or side ref)")
        return None

    clay_im = Image.open(clay_path).convert("RGB")
    cw, ch = clay_im.size
    clay_arr = np.array(clay_im, dtype=np.float32) / 255.0

    # In audit_clay.py: ortho_side camera is centered at (Y=+0.05, Z=+0.65), ortho_scale=5.95 m horizontally
    # Left (x=0) is +Y (nose), Right (x=cw-1) is -Y (tail)
    cam_y_center = 0.05
    cam_z_center = 0.65
    ortho_scale = 5.95
    px_per_m = cw / ortho_scale

    # Detect clay vehicle mask from uniform background color sampled at top corners
    bg_rgb = np.median(np.vstack([clay_arr[:20, :20].reshape(-1, 3), clay_arr[:20, -20:].reshape(-1, 3)]), axis=0)
    dist_bg = np.linalg.norm(clay_arr - bg_rgb[None, None, :], axis=2)
    mask = dist_bg > 0.035

    # Silhouette edge (2px)
    edge = np.zeros_like(mask)
    for dy, dx in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
        edge |= (mask != np.roll(np.roll(mask, dy, axis=0), dx, axis=1))
    edge &= mask

    # Load and horizontally flip ae_studio_03.jpg so nose (+Y) is on the LEFT
    ref_im = Image.open(ref_path).convert("RGB")
    if SIDE_REF_CALIB["flip_x"]:
        ref_im = ImageOps.mirror(ref_im)
    rw, rh = ref_im.size
    ref_arr = np.array(ref_im, dtype=np.float32) / 255.0

    rear_x, rear_y = SIDE_REF_CALIB["rear_hub_px"]
    front_x, front_y = SIDE_REF_CALIB["front_hub_px"]
    wb_px = abs(front_x - rear_x)
    sc_ref = wb_px / SIDE_REF_CALIB["wheelbase_m"]  # px/m
    x_mid_orig = 0.5 * (rear_x + front_x)
    x_mid_ref = (rw - x_mid_orig) if SIDE_REF_CALIB["flip_x"] else x_mid_orig
    y_gnd_ref = SIDE_REF_CALIB["y_gnd_px"]

    # Map every pixel of ortho_side (cw x ch) -> world (Y, Z) -> pixel in flipped reference photo
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    y_world = cam_y_center - (xx - cw * 0.5) / px_per_m
    z_world = cam_z_center - (yy - ch * 0.5) / px_per_m

    rx = np.clip(np.round(x_mid_ref - y_world * sc_ref).astype(np.int32), 0, rw - 1)
    ry = np.clip(np.round(y_gnd_ref - z_world * sc_ref).astype(np.int32), 0, rh - 1)
    ref_warped = ref_arr[ry, rx]

    # Blend: real photo + translucent clay silhouette + bright cyan 2px contour
    comp = ref_warped.copy()
    alpha = mask.astype(np.float32)[:, :, None] * 0.48
    comp = comp * (1.0 - alpha) + clay_arr * alpha
    comp[edge] = np.array([0.0, 0.95, 1.0], dtype=np.float32)

    out_im = Image.fromarray(np.clip(comp * 255.0, 0, 255).astype(np.uint8))
    draw = ImageDraw.Draw(out_im)

    def y_to_px(y_m):
        return int(round(cw * 0.5 - (y_m - cam_y_center) * px_per_m))

    def z_to_px(z_m):
        return int(round(ch * 0.5 - (z_m - cam_z_center) * px_per_m))

    # Reference metric lines: Ground Z=0, Roof Z=1.162, Front/Rear Axles (+/-1.3895), Official 4.944m length bounds
    z0_py = z_to_px(0.0)
    z_roof_py = z_to_px(SIDE_REF_CALIB["roof_height_m"])
    x_fa = y_to_px(+SIDE_REF_CALIB["wheelbase_m"] * 0.5)
    x_ra = y_to_px(-SIDE_REF_CALIB["wheelbase_m"] * 0.5)
    x_nose = y_to_px(+2.548)
    x_tail = y_to_px(-2.396)

    draw.line([(0, z0_py), (cw, z0_py)], fill=(255, 225, 40), width=2)
    draw.line([(0, z_roof_py), (cw, z_roof_py)], fill=(50, 240, 90), width=2)
    draw.line([(x_fa, 44), (x_fa, ch - 10)], fill=(255, 65, 65), width=2)
    draw.line([(x_ra, 44), (x_ra, ch - 10)], fill=(255, 65, 65), width=2)
    draw.line([(x_nose, 68), (x_nose, z0_py)], fill=(255, 140, 255), width=1)
    draw.line([(x_tail, 68), (x_tail, z0_py)], fill=(255, 140, 255), width=1)

    # Top banner with calibration readout
    draw.rectangle([0, 0, cw, 40], fill=(16, 18, 24))
    extra = ""
    if qa_info and "dimensions_m" in qa_info:
        d = qa_info["dimensions_m"]
        extra = f" | Modelo BBox: L={d['length_Y']:.3f}m W={d['width_X']:.3f}m H={d['height_Z']:.3f}m"
    tag_s = f"[{tag}] " if tag else ""
    draw.text(
        (12, 12),
        f"{tag_s}OVERLAY PERFIL BATALLA 2.779m | Cian=3D | Amarillo=Z0 | Verde=1.162m | Rojo=Ejes | Magenta=4.944m{extra}",
        fill=(240, 244, 250),
    )
    draw.text((x_fa + 6, 46), "Eje Del (+1.3895m)", fill=(255, 95, 95))
    draw.text((x_ra + 6, 46), "Eje Tras (-1.3895m)", fill=(255, 95, 95))
    draw.text((max(4, x_nose - 85), 68), "+2.548m", fill=(255, 155, 255))
    draw.text((x_tail + 4, 68), "-2.396m", fill=(255, 155, 255))
    draw.text((12, max(44, z_roof_py - 18)), "Techo oficial 1.162 m", fill=(70, 245, 110))
    draw.text((12, min(ch - 20, z0_py + 4)), "Suelo Z = 0.000 m", fill=(255, 230, 60))

    out_im.save(out_path)
    print(f"[compare_refs] Side overlay saved -> {out_path}")
    return out_im


def _make_overview_grid(sheets, out_path):
    if not sheets:
        return
    cols = 2
    rows = (len(sheets) + cols - 1) // cols
    cell_w, cell_h = 960, 290
    grid = Image.new("RGB", (cols * cell_w, rows * cell_h), (14, 16, 20))
    for i, im in enumerate(sheets):
        r, c = divmod(i, cols)
        tile = _fit_panel(im, cell_w - 8, cell_h - 8, bg=(14, 16, 20))
        grid.paste(tile, (c * cell_w + 4, r * cell_h + 4))
    grid.save(out_path, quality=92)
    print(f"[compare_refs] Overview grid saved -> {out_path}")


def main():
    args = parse_args()
    out_dir = args.out_dir or os.path.join(args.clay_dir, "comparisons")
    os.makedirs(out_dir, exist_ok=True)
    tag = args.tag or os.path.basename(os.path.normpath(args.clay_dir))

    qa_info = None
    if args.qa_json and os.path.exists(args.qa_json):
        with open(args.qa_json, "r", encoding="utf-8") as f:
            qa_info = json.load(f)

    generated = {}
    for out_name, label, ref_file, flip_x, clay_file, crop_box in COMPARISON_SPECS:
        ref_path = os.path.join(args.refs_dir, ref_file)
        clay_path = os.path.join(args.clay_dir, clay_file)
        if not os.path.exists(clay_path):
            continue
        if not os.path.exists(ref_path):
            print(f"[compare_refs] Missing reference {ref_path} for {out_name}")
            continue
        out_path = os.path.join(out_dir, f"{out_name}.png")
        im = _make_side_by_side(ref_path, flip_x, crop_box, clay_path, label, tag, out_path)
        generated[out_name] = im
        print(f"[compare_refs] Saved {out_path}")

    _generate_side_overlay(args.refs_dir, args.clay_dir, os.path.join(out_dir, "overlay_side_profile.png"), tag=tag, qa_info=qa_info)

    overview_keys = ["cmp_01_side", "cmp_02_front", "cmp_03_rear", "cmp_04_hero_3q", "cmp_05_rear_3q", "cmp_10_engine_deck"]
    ov_imgs = [generated[k] for k in overview_keys if k in generated]
    if ov_imgs:
        _make_overview_grid(ov_imgs, os.path.join(out_dir, "cmp_overview_6views.png"))

    detail_keys = ["cmp_07_flank", "cmp_08_nose", "cmp_09_wheel", "cmp_06_top", "cmp_11_dash", "cmp_12_seats"]
    det_imgs = [generated[k] for k in detail_keys if k in generated]
    if det_imgs:
        _make_overview_grid(det_imgs, os.path.join(out_dir, "cmp_overview_details.png"))


if __name__ == "__main__":
    main()
