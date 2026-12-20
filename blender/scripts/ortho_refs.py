# -*- coding: utf-8 -*-
"""
Planos ortográficos calibrados en Blender (Lateral, Frontal, Trasero) basados en las fotos
oficiales del Lamborghini Revuelto SV (lamborghini.com), más generador automático de
Render_Ortho_Side_Overlay.png superponiendo el contorno exacto de nuestro modelo 3D sobre
la fotografía lateral oficial escalada a milímetros exactos (batalla 2,779 m).
"""
import os
import math
import bpy
import bmesh
import numpy as np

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
    # En la foto sin voltear, u=0 es trasera (-Y) y u=1 es frente (+Y); invertimos esquinas X/Y para alinear +Y a la izquierda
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


def render_ortho_side_overlay(cam_ortho, out_path, res_x=1920, res_y=1080):
    """
    Renderiza la silueta del modelo 3D en vista ortografica lateral y la compone sobre
    la foto lateral local escalada por la batalla (2.779 m) con lineas de ejes, suelo y techo.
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
    scene.cycles.samples = 32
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

    img_car = bpy.data.images.load(tmp_car)
    cw, ch = img_car.size
    car_rgba = np.flipud(np.array(img_car.pixels[:], dtype=np.float32).reshape((ch, cw, 4)))
    bpy.data.images.remove(img_car)

    img_ref = bpy.data.images.load(S.REF_IMG_SIDE, check_existing=False)
    rw, rh = img_ref.size
    # Flip horizontally so nose (+Y) is on the LEFT, matching Cam_Ortho_Side_Check
    ref_rgba = np.fliplr(np.flipud(np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4))))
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
    bg = np.clip(ref_rgba[ry, rx, :3].copy() * 0.92, 0.0, 1.0)

    alpha = car_rgba[:, :, 3]
    mask = alpha > 0.35
    edge = np.zeros_like(mask)
    for dy, dx in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
        shifted = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
        edge |= (mask != shifted)
    edge &= mask

    comp = bg.copy()
    car_rgb = np.clip(car_rgba[:, :, :3], 0.0, 1.0)
    a3 = (alpha * 0.48)[:, :, None]
    comp = comp * (1.0 - a3) + car_rgb * a3
    comp[edge] = [0.05, 0.96, 1.0]

    def hline(z_m, col):
        py = int(round(ch * 0.5 - (z_m - 0.65) * px_per_m))
        if 1 <= py < ch - 1:
            comp[py - 1:py + 1, :] = comp[py - 1:py + 1, :] * 0.35 + np.array(col) * 0.65

    def vline(y_m, col):
        px = int(round(cw * 0.5 - (y_m - 0.05) * px_per_m))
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
    print(f"[Ortho Overlay] Guardado: {out_path}")
