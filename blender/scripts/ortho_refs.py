# -*- coding: utf-8 -*-
"""
ortho_refs.py — Planos ortograficos locales (no versionados ni empaquetados) y generador de
Render_Ortho_Side_Overlay.png superponiendo la silueta ortografica 1:1 del modelo 3D sobre
la fotografia lateral de referencia (ae_studio_03.jpg) escalada estrictamente por la batalla (2.779 m).
"""
import os
import math
import bpy
import bmesh
import numpy as np

try:
    from PIL import Image, ImageDraw, ImageFont, ImageOps
    HAS_PIL = True
except ImportError:
    HAS_PIL = False

import car_specs as S
from mesh_utils import get_or_create_collection, link_object, assign_material


def _make_ref_plane(name, img_path, corners_4, col, alpha=1.0):
    if not os.path.exists(img_path):
        print(f"[Aviso Ortho] Referencia local no encontrada (ignorado): {img_path}")
        return None
    img = bpy.data.images.load(img_path, check_existing=True)
    # IMPORTANTE: nunca empaquetar fotos de prensa en el .blend (restriccion del repositorio)

    mat = bpy.data.materials.new(f"Mat_{name}")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Strength"].default_value = 1.0
    ti = nt.nodes.new("ShaderNodeTexImage")
    ti.image = img
    nt.links.new(ti.outputs["Color"], emit.inputs["Color"])
    if alpha < 0.999:
        tr = nt.nodes.new("ShaderNodeBsdfTransparent")
        mix = nt.nodes.new("ShaderNodeMixShader")
        mix.inputs["Fac"].default_value = alpha
        nt.links.new(tr.outputs["BSDF"], mix.inputs[1])
        nt.links.new(emit.outputs["Emission"], mix.inputs[2])
        nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    else:
        nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])

    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in corners_4]
    f = bm.faces.new(vs)
    uv_l = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_l].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_object(obj, col)
    assign_material(obj, mat)
    obj.hide_render = True
    obj.hide_viewport = True
    return obj


def build_ortho_reference_planes(root_col):
    """
    Crea los planos ortograficos calibrados a escala real (1:1 en metros) dentro de 00_Ortho_References
    a partir de las fotos locales en blender/refs_local/ (nunca empaquetadas ni versionadas).
    """
    col = get_or_create_collection("00_Ortho_References", root_col)

    # Calibracion de ae_studio_03.jpg (2400x1350, vista lateral mirando a derecha):
    #   batalla = 1136.9 px = 2.779 m -> sc_s = 409.104 px/m
    #   x_mid = 1160.75 px (Y=0), y_gnd = 1068.0 px (Z=0)
    sc_s = 1136.9 / S.WHEELBASE
    rw, rh = 2400.0, 1350.0
    x_mid = 1160.75
    y_gnd = 1068.0
    y_tail_edge = -x_mid / sc_s
    y_nose_edge = +(rw - x_mid) / sc_s
    z_b = -(rh - y_gnd) / sc_s
    z_t = +y_gnd / sc_s
    side_plane = _make_ref_plane(
        "OrthoRef_Side_Official",
        S.REF_IMG_SIDE,
        [(+2.60, y_tail_edge, z_b), (+2.60, y_nose_edge, z_b), (+2.60, y_nose_edge, z_t), (+2.60, y_tail_edge, z_t)],
        col,
        alpha=1.0,
    )

    cdata = bpy.data.cameras.new("Cam_Ortho_Side_Check")
    cdata.type = 'ORTHO'
    cdata.ortho_scale = 5.95
    cdata.clip_start = 0.1
    cdata.clip_end = 100.0
    cobj = bpy.data.objects.new("Cam_Ortho_Side_Check", cdata)
    cobj.location = (-10.0, +0.05, 0.65)
    cobj.rotation_euler = (math.radians(90.0), 0.0, math.radians(-90.0))
    link_object(cobj, col)

    return col, cobj, side_plane


def _load_overlay_font(size_px):
    if not HAS_PIL:
        return None
    for fp in (
        "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
        "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
        "/usr/share/fonts/truetype/freefont/FreeSansBold.ttf",
    ):
        if os.path.exists(fp):
            try:
                return ImageFont.truetype(fp, size=size_px)
            except Exception:
                pass
    return ImageFont.load_default()


def render_ortho_side_overlay(cam_ortho, out_path, res_x=3840, res_y=2160):
    """
    Renderiza la silueta del modelo 3D en vista ortografica lateral (fondo transparente)
    y la compone en sRGB exacto sobre la foto lateral local escalada por la batalla (2.779 m),
    anotando ejes, suelo, altura oficial (1.162 m) y cota de longitud oficial (4.944 m).
    """
    if not os.path.exists(S.REF_IMG_SIDE):
        print(f"[Ortho Overlay] Referencia lateral local ausente ({S.REF_IMG_SIDE}); se omite overlay.")
        return

    scene = bpy.context.scene
    prev_cam = scene.camera
    prev_res = (scene.render.resolution_x, scene.render.resolution_y)
    prev_samples = scene.cycles.samples
    prev_transp = scene.render.film_transparent
    prev_cm = (scene.view_settings.view_transform, scene.view_settings.look)

    hidden_objs = []
    studio_cols = {"07_Studio_Environment", "00_Ortho_References"}
    for obj in bpy.data.objects:
        if any(c.name in studio_cols for c in obj.users_collection) and not obj.hide_render:
            obj.hide_render = True
            hidden_objs.append(obj)

    scene.camera = cam_ortho
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.cycles.samples = 24
    scene.render.film_transparent = True
    scene.render.image_settings.color_mode = 'RGBA'

    os.makedirs(os.path.dirname(out_path), exist_ok=True)
    tmp_car = out_path.replace(".png", "_tmp_car.png")
    scene.render.filepath = tmp_car
    bpy.ops.render.render(write_still=True)

    for obj in hidden_objs:
        obj.hide_render = False
    scene.camera = prev_cam
    scene.render.resolution_x, scene.render.resolution_y = prev_res
    scene.cycles.samples = prev_samples
    scene.render.film_transparent = prev_transp
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform, scene.view_settings.look = prev_cm

    if HAS_PIL:
        car_im = Image.open(tmp_car).convert("RGBA")
        cw, ch = car_im.size
        car_rgba = np.array(car_im, dtype=np.float32) / 255.0

        ref_im = ImageOps.mirror(Image.open(S.REF_IMG_SIDE).convert("RGB"))
        rw, rh = ref_im.size
        ref_rgb = np.array(ref_im, dtype=np.float32) / 255.0
    else:
        img_car = bpy.data.images.load(tmp_car)
        cw, ch = img_car.size
        car_rgba = np.flipud(np.array(img_car.pixels[:], dtype=np.float32).reshape((ch, cw, 4)))
        bpy.data.images.remove(img_car)

        img_ref = bpy.data.images.load(S.REF_IMG_SIDE, check_existing=False)
        rw, rh = img_ref.size
        ref_rgb = np.fliplr(np.flipud(np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4))))[:, :, :3]
        bpy.data.images.remove(img_ref)

    px_per_m = cw / 5.95
    sc_s = 1136.9 / S.WHEELBASE
    x_mid_flipped = rw - 1160.75
    y_gnd = 1068.0

    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    y_world = 0.05 - (xx - cw * 0.5) / px_per_m
    z_world = 0.65 - (yy - ch * 0.5) / px_per_m

    rx = np.clip(np.round(x_mid_flipped - y_world * sc_s).astype(np.int32), 0, rw - 1)
    ry = np.clip(np.round(y_gnd - z_world * sc_s).astype(np.int32), 0, rh - 1)
    bg = np.clip(ref_rgb[ry, rx, :3].copy() * 0.94, 0.0, 1.0)

    alpha = car_rgba[:, :, 3]
    mask = alpha > 0.35
    edge_px = max(2, int(round(cw / 960.0)))
    edge = np.zeros_like(mask)
    for dy, dx in [(-edge_px, 0), (edge_px, 0), (0, -edge_px), (0, edge_px),
                   (-edge_px, -edge_px), (edge_px, edge_px), (-edge_px, edge_px), (edge_px, -edge_px)]:
        shifted = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
        edge |= (mask != shifted)
    edge &= mask

    comp = bg.copy()
    car_rgb = np.clip(car_rgba[:, :, :3], 0.0, 1.0)
    a3 = (alpha * 0.46)[:, :, None]
    comp = comp * (1.0 - a3) + car_rgb * a3
    comp[edge] = [0.02, 0.96, 1.0]

    def y_to_px(y_m):
        return int(round(cw * 0.5 - (y_m - 0.05) * px_per_m))

    def z_to_px(z_m):
        return int(round(ch * 0.5 - (z_m - 0.65) * px_per_m))

    if HAS_PIL:
        out_im = Image.fromarray(np.clip(comp * 255.0, 0, 255).astype(np.uint8), mode="RGB")
        draw = ImageDraw.Draw(out_im)
        sf = cw / 1920.0
        lw_main = max(2, int(round(2.5 * sf)))
        lw_thin = max(1, int(round(1.5 * sf)))
        banner_h = int(round(62 * sf))
        f_title = _load_overlay_font(max(14, int(round(17 * sf))))
        f_lbl = _load_overlay_font(max(12, int(round(18 * sf))))

        z0_py = z_to_px(0.0)
        z_roof_py = z_to_px(S.HEIGHT)
        x_fa = y_to_px(+S.Y_FRONT_AXLE)
        x_ra = y_to_px(+S.Y_REAR_AXLE)
        x_nose = y_to_px(S.Y_SPLITTER_TIP)
        x_tail = y_to_px(S.Y_TAIL_END)

        draw.line([(0, z0_py), (cw, z0_py)], fill=(255, 226, 48), width=lw_main)
        draw.line([(0, z_roof_py), (cw, z_roof_py)], fill=(58, 240, 96), width=lw_main)
        draw.line([(x_fa, banner_h + 6), (x_fa, ch - 12)], fill=(255, 68, 68), width=lw_main)
        draw.line([(x_ra, banner_h + 6), (x_ra, ch - 12)], fill=(255, 68, 68), width=lw_main)
        draw.line([(x_nose, banner_h + int(36 * sf)), (x_nose, z0_py)], fill=(255, 138, 255), width=lw_thin)
        draw.line([(x_tail, banner_h + int(36 * sf)), (x_tail, z0_py)], fill=(255, 138, 255), width=lw_thin)

        draw.rectangle([0, 0, cw, banner_h], fill=(14, 16, 22))
        draw.text(
            (int(24 * sf), int(18 * sf)),
            "LAMBORGHINI REVUELTO SV (2026) — OVERLAY ORTOGRAFICO 1:1 (BATALLA 2.779 m)  |  CIAN: MODELO 3D  |  VERDE: 1.162 m  |  ROJO: EJES  |  MAGENTA: 4.944 m",
            fill=(240, 244, 252),
            font=f_title,
        )
        draw.text((x_fa + int(10 * sf), banner_h + int(10 * sf)), "Eje Del. (+1.3895 m)", fill=(255, 96, 96), font=f_lbl)
        draw.text((x_ra + int(10 * sf), banner_h + int(10 * sf)), "Eje Tras. (-1.3895 m)", fill=(255, 96, 96), font=f_lbl)
        draw.text((max(8, x_nose - int(155 * sf)), banner_h + int(44 * sf)), "+2.548 m", fill=(255, 155, 255), font=f_lbl)
        draw.text((x_tail + int(10 * sf), banner_h + int(44 * sf)), "-2.396 m", fill=(255, 155, 255), font=f_lbl)
        draw.text((int(22 * sf), max(banner_h + 8, z_roof_py - int(32 * sf))), "Techo oficial: 1.162 m", fill=(72, 246, 112), font=f_lbl)
        draw.text((int(22 * sf), min(ch - int(34 * sf), z0_py + int(8 * sf))), "Suelo Z = 0.000 m", fill=(255, 232, 64), font=f_lbl)

        out_im.save(out_path, optimize=True)
    else:
        def hline(z_m, col):
            py = z_to_px(z_m)
            if 1 <= py < ch - 1:
                comp[py - 1:py + 1, :] = comp[py - 1:py + 1, :] * 0.35 + np.array(col) * 0.65

        def vline(y_m, col):
            px = y_to_px(y_m)
            if 1 <= px < cw - 1:
                comp[:, px - 1:px + 1] = comp[:, px - 1:px + 1] * 0.35 + np.array(col) * 0.65

        hline(0.000, [1.0, 0.9, 0.1])
        hline(S.HEIGHT, [0.1, 1.0, 0.25])
        vline(+S.Y_FRONT_AXLE, [1.0, 0.2, 0.2])
        vline(+S.Y_REAR_AXLE, [1.0, 0.2, 0.2])
        out_rgba = np.ones((ch, cw, 4), dtype=np.float32)
        out_rgba[:, :, :3] = np.clip(comp, 0.0, 1.0)
        out_img = bpy.data.images.new("OrthoOverlayOut", width=cw, height=ch, alpha=True)
        out_img.pixels.foreach_set(np.flipud(out_rgba).ravel())
        out_img.filepath_raw = out_path
        out_img.file_format = 'PNG'
        out_img.save()
        bpy.data.images.remove(out_img)

    if os.path.exists(tmp_car):
        os.remove(tmp_car)
    print(f"[Ortho Overlay] Guardado: {out_path} ({cw}x{ch})")
