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
        print(f"[Aviso Ortho] Referencia no encontrada: {img_path}")
        return None
    img = bpy.data.images.load(img_path, check_existing=True)
    img.pack()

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
    Crea los planos ortográficos calibrados a escala real (1:1 en metros) dentro de 00_Ortho_References.
    Permanecen ocultos durante los renders de estudio y se usan para verificar siluetas y generar
    Render_Ortho_Side_Overlay.png.
    """
    col = get_or_create_collection("00_Ortho_References", root_col)

    # Calibración fotogramétrica exacta de step_90_shot_2.png (1024x640):
    #   wheelbase = 459.3 px = 2.779 m -> scale = 165.275 px/m
    #   x_mid (Y=0) = 524.65 px, y_gnd (Z=0) = 439.0 px (desde arriba)
    #   Ancho total plano en Y = 1024 / 165.275 = 6.1957 m
    #   Alto total plano en Z  =  640 / 165.275 = 3.8723 m
    #   En la foto, la izquierda (u=0) es +Y (frente): Y_left = +524.65 / 165.275 = +3.1744 m
    #   La derecha (u=1) es -Y (trasera):             Y_right = -(1024 - 524.65) / 165.275 = -3.0213 m
    #   Borde inferior (v=0): Z_bot = -(640 - 439.0) / 165.275 = -1.2162 m
    #   Borde superior (v=1): Z_top = +439.0 / 165.275 = +2.6562 m
    sc_s = 459.3 / 2.779
    y_l = +524.65 / sc_s
    y_r = -(1024.0 - 524.65) / sc_s
    z_b = -(640.0 - 439.0) / sc_s
    z_t = +439.0 / sc_s
    # Colocado en X = +2.6 m (detrás del coche visto desde cámara ortográfica izquierda en X = -12 m)
    side_plane = _make_ref_plane(
        "OrthoRef_Side_Official",
        S.REF_IMG_SIDE,
        [(+2.60, y_l, z_b), (+2.60, y_r, z_b), (+2.60, y_r, z_t), (+2.60, y_l, z_t)],
        col,
        alpha=1.0,
    )

    # Plano frontal calibrado (step_97_shot_3.png: scale = 291.46 px/m, x_center = 512, y_gnd = 548)
    sc_f = 594.0 / 2.038
    xf_l = +512.0 / sc_f
    xf_r = -512.0 / sc_f
    zf_b = -(640.0 - 548.0) / sc_f
    zf_t = +548.0 / sc_f
    _make_ref_plane(
        "OrthoRef_Front_Official",
        S.REF_IMG_FRONT,
        [(xf_l, -3.5, zf_b), (xf_r, -3.5, zf_b), (xf_r, -3.5, zf_t), (xf_l, -3.5, zf_t)],
        col,
        alpha=1.0,
    )

    # Plano trasero calibrado (step_90_shot_1.png: scale = 301.28 px/m, x_center = 512, y_gnd = 558)
    sc_r = 614.0 / 2.038
    xr_l = -512.0 / sc_r
    xr_r = +512.0 / sc_r
    zr_b = -(640.0 - 558.0) / sc_r
    zr_t = +558.0 / sc_r
    _make_ref_plane(
        "OrthoRef_Rear_Official",
        S.REF_IMG_REAR,
        [(xr_l, +3.5, zr_b), (xr_r, +3.5, zr_b), (xr_r, +3.5, zr_t), (xr_l, +3.5, zr_t)],
        col,
        alpha=1.0,
    )

    # Cámara ortográfica lateral exacta centrada en el vehículo para superposición de silueta!
    cdata = bpy.data.cameras.new("Cam_Ortho_Side_Check")
    cdata.type = 'ORTHO'
    cdata.ortho_scale = 5.95
    cdata.clip_start = 0.1
    cdata.clip_end = 100.0
    cobj = bpy.data.objects.new("Cam_Ortho_Side_Check", cdata)
    cobj.location = (-10.0, +0.05, 0.65)
    # Mirando hacia +X con +Z arriba (izquierda = +Y frente, derecha = -Y trasera!)
    cobj.rotation_euler = (math.radians(90.0), 0.0, math.radians(-90.0))
    link_object(cobj, col)

    return col, cobj, side_plane


def render_ortho_side_overlay(cam_ortho, out_path, res_x=1920, res_y=1080):
    """
    Renderiza la silueta exacta de nuestro modelo 3D en vista ortográfica lateral (con fondo
    transparente sobre la fotografía oficial step_90_shot_2.png) y compone una imagen de
    auditoría ultra-nítida:
      - Fondo: foto oficial lateral calibrada a escala real (batalla 2,779 m)
      - Superposición: modelo 3D translúcido (52%) + contorno cian neón brillante (2 px)
        + ejes de rueda y cotas oficiales (1,162 m techo, 2,779 m batalla, arcos 20"/21")!
    """
    scene = bpy.context.scene
    prev_cam = scene.camera
    prev_res = (scene.render.resolution_x, scene.render.resolution_y)
    prev_samples = scene.cycles.samples
    prev_transp = scene.render.film_transparent
    prev_cm = (scene.view_settings.view_transform, scene.view_settings.look)

    # Ocultar temporalmente el estudio y activar solo el coche con fondo transparente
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

    tmp_car = out_path.replace(".png", "_tmp_car.png")
    scene.render.filepath = tmp_car
    bpy.ops.render.render(write_still=True)

    # Restaurar estudio y ajustes
    for obj in hidden_objs:
        obj.hide_render = False
    scene.camera = prev_cam
    scene.render.resolution_x, scene.render.resolution_y = prev_res
    scene.cycles.samples = prev_samples
    scene.render.film_transparent = prev_transp
    scene.render.image_settings.color_mode = 'RGB'
    scene.view_settings.view_transform, scene.view_settings.look = prev_cm

    # Componer con NumPy: proyectar exactamente la referencia oficial al mismo campo ortográfico!
    img_car = bpy.data.images.load(tmp_car)
    cw, ch = img_car.size
    car_rgba = np.flipud(np.array(img_car.pixels[:], dtype=np.float32).reshape((ch, cw, 4)))
    bpy.data.images.remove(img_car)

    # Cargar foto oficial lateral y muestrear al plano exacto de la cámara ortográfica!
    # Cámara ortográfica: centro (Y=+0.05, Z=0.65), ortho_scale=5.95 m en horizontal (cw)
    # -> px_per_m = cw / 5.95
    # En step_90_shot_2.png (1024x640): sc_s = 459.3 / 2.779 px/m, x_mid=524.65, y_gnd=439.0
    img_ref = bpy.data.images.load(S.REF_IMG_SIDE, check_existing=True)
    rw, rh = img_ref.size
    ref_rgba = np.flipud(np.array(img_ref.pixels[:], dtype=np.float32).reshape((rh, rw, 4)))

    px_per_m = cw / 5.95
    sc_s = 459.3 / 2.779
    yy, xx = np.mgrid[0:ch, 0:cw].astype(np.float32)
    # Coordenadas mundo (Y, Z) de cada píxel de la cámara ortográfica:
    # Izquierda (xx=0) es +Y, derecha (xx=cw-1) es -Y
    y_world = 0.05 - (xx - cw * 0.5) / px_per_m
    z_world = 0.65 - (yy - ch * 0.5) / px_per_m

    # Mapear (y_world, z_world) a píxeles de la foto oficial step_90_shot_2.png
    rx = np.clip(np.round(524.65 - y_world * sc_s).astype(np.int32), 0, rw - 1)
    ry = np.clip(np.round(439.0 - z_world * sc_s).astype(np.int32), 0, rh - 1)
    bg = ref_rgba[ry, rx, :3].copy()

    # Atenuar ligeramente el fondo oficial para resaltar el overlay
    bg = np.clip(bg * 0.92, 0.0, 1.0)

    # Extraer máscara alfa y contorno exacto (borde de 3 px!) de nuestro modelo 3D
    alpha = car_rgba[:, :, 3]
    mask = alpha > 0.35
    # Detección de borde mediante desplazamiento 4-vecinos
    edge = np.zeros_like(mask)
    for dy, dx in [(-2, 0), (2, 0), (0, -2), (0, 2), (-1, -1), (1, 1), (-1, 1), (1, -1)]:
        shifted = np.roll(np.roll(mask, dy, axis=0), dx, axis=1)
        edge |= (mask != shifted)
    edge &= mask

    # Mezclar: 50% foto oficial + 50% render 3D dentro de la silueta + contorno cian brillante!
    comp = bg.copy()
    car_rgb = np.clip(car_rgba[:, :, :3], 0.0, 1.0)
    a3 = (alpha * 0.48)[:, :, None]
    comp = comp * (1.0 - a3) + car_rgb * a3
    comp[edge] = [0.05, 0.96, 1.0]  # Contorno exacto de nuestro 3D en CIAN NEÓN!

    # Dibujar líneas de verificación oficial: suelo Z=0 (amarillo), techo Z=1.162 (verde), ejes (rojo)
    def hline(z_m, col):
        py = int(round(ch * 0.5 - (z_m - 0.65) * px_per_m))
        if 1 <= py < ch - 1:
            comp[py - 1:py + 1, :] = comp[py - 1:py + 1, :] * 0.35 + np.array(col) * 0.65

    def vline(y_m, col):
        px = int(round(cw * 0.5 - (y_m - 0.05) * px_per_m))
        if 1 <= px < cw - 1:
            comp[:, px - 1:px + 1] = comp[:, px - 1:px + 1] * 0.35 + np.array(col) * 0.65

    hline(0.000, [1.0, 0.9, 0.1])
    hline(1.162, [0.1, 1.0, 0.25])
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
