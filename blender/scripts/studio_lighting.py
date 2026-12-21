# -*- coding: utf-8 -*-
"""
studio_lighting.py — Estudio arquitectonico editorial Sant'Agata para Cycles 4K UHD (Blender 5.2 LTS).

Caracteristicas clave:
  - Pintura Negro Obsidiana profunda y realista (entorno grafito oscuro controlado + tiras especulares
    automotrices degradadas que dibujan las aristas sin lavar la pintura a gris).
  - Bano arquitectonico graduado sobre muros y pilares de hormigon (vis_glossy=False) para separar
    nitidamente la silueta negra del fondo sin convertir el coche en silueta negra sobre negro.
  - Light Linking nativo de Blender 5.2 cubriendo TODAS las colecciones del vehiculo (01..06):
      * LL_Car_Only (01_Body_Exterior, 02_Doors_And_Glass, 03_Aero_SV_Optics, 04_Wheels_Brakes, 05_Engine_V12, 06_Interior_Cockpit)
      * LL_Interior_And_V12 (02_Doors_And_Glass, 05_Engine_V12, 06_Interior_Cockpit)
      * LL_Studio_Environment_Only (07_Studio_Environment)
  - Suite completa de 11 camaras calibradas a cotas reales 4.944 x 2.266 x 1.162 m (Render_A..K).
"""
import math
import bpy
import bmesh
from mathutils import Vector

from mesh_utils import get_or_create_collection, link_object, assign_material, create_beveled_box


def _create_concrete_floor_material():
    """Hormigon arquitectonico grafito oscuro satinado-mate con juntas limpias y bajo coste de ruido en CPU."""
    mat = bpy.data.materials.new("Studio_Architectural_Concrete_Floor")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.55
    n_macro.inputs["Detail"].default_value = 3.0
    n_macro.inputs["Roughness"].default_value = 0.58
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 0.42
    brick.inputs["Mortar Size"].default_value = 0.0032
    brick.inputs["Mortar Smooth"].default_value = 0.35
    brick.inputs["Color1"].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs["Color2"].default_value = (0.91, 0.92, 0.94, 1.0)
    brick.inputs["Mortar"].default_value = (0.24, 0.25, 0.28, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.inputs["A"].default_value = (0.026, 0.028, 0.032, 1.0)
    mix_c.inputs["B"].default_value = (0.062, 0.066, 0.075, 1.0)
    nt.links.new(n_macro.outputs["Fac"], mix_c.inputs["Factor"])

    mul_slab = nt.nodes.new("ShaderNodeMix")
    mul_slab.data_type = 'RGBA'
    mul_slab.blend_type = 'MULTIPLY'
    mul_slab.inputs["Factor"].default_value = 0.48
    nt.links.new(mix_c.outputs["Result"], mul_slab.inputs["A"])
    nt.links.new(brick.outputs["Color"], mul_slab.inputs["B"])
    nt.links.new(mul_slab.outputs["Result"], bsdf.inputs["Base Color"])

    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.25
    mr_r.inputs["From Max"].default_value = 0.78
    mr_r.inputs["To Min"].default_value = 0.36
    mr_r.inputs["To Max"].default_value = 0.54
    nt.links.new(n_macro.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Specular IOR Level"].default_value = 0.38
    bsdf.inputs["Coat Weight"].default_value = 0.0
    return mat


def _create_concrete_wall_material():
    """Muro arquitectonico pizarra oscuro: separa la silueta negra con luz graduada sin lavar el clearcoat."""
    mat = bpy.data.materials.new("Studio_Architectural_Concrete_Wall")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noi = nt.nodes.new("ShaderNodeTexNoise")
    noi.inputs["Scale"].default_value = 0.65
    noi.inputs["Detail"].default_value = 2.5
    nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.inputs["A"].default_value = (0.024, 0.026, 0.031, 1.0)
    mix_c.inputs["B"].default_value = (0.058, 0.062, 0.072, 1.0)
    nt.links.new(noi.outputs["Fac"], mix_c.inputs["Factor"])
    nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.84
    bsdf.inputs["Specular IOR Level"].default_value = 0.15
    return mat


def _apply_feathered_softbox_shader(ldata, color):
    """Degradado suave de centro a borde en la luz de area (reflejos automotrices sin rectangulo duro)."""
    nt = ldata.node_tree
    if nt is None:
        return
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputLight")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*color, 1.0)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Parametric"], sep.inputs["Vector"])

    def axis_bell(sock):
        sub = nt.nodes.new("ShaderNodeMath")
        sub.operation = 'SUBTRACT'
        sub.inputs[1].default_value = 0.5
        nt.links.new(sock, sub.inputs[0])
        ab = nt.nodes.new("ShaderNodeMath")
        ab.operation = 'ABSOLUTE'
        nt.links.new(sub.outputs["Value"], ab.inputs[0])
        mr = nt.nodes.new("ShaderNodeMapRange")
        mr.interpolation_type = 'SMOOTHERSTEP'
        mr.inputs["From Min"].default_value = 0.05
        mr.inputs["From Max"].default_value = 0.50
        mr.inputs["To Min"].default_value = 1.0
        mr.inputs["To Max"].default_value = 0.08
        nt.links.new(ab.outputs["Value"], mr.inputs["Value"])
        return mr.outputs["Result"]

    bx = axis_bell(sep.outputs["X"])
    by = axis_bell(sep.outputs["Y"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = 'MULTIPLY'
    nt.links.new(bx, mul.inputs[0])
    nt.links.new(by, mul.inputs[1])
    nt.links.new(mul.outputs["Value"], emit.inputs["Strength"])
    nt.links.new(emit.outputs["Emission"], out.inputs["Surface"])


def _add_area_light(name, loc, target, energy, color, size_x, size_y, col,
                    spread_deg=78.0, vis_camera=False, vis_glossy=True, vis_transmission=False,
                    feathered=True, receiver_col=None):
    ldata = bpy.data.lights.new(name=name, type='AREA')
    ldata.shape = 'RECTANGLE'
    ldata.size = size_x
    ldata.size_y = size_y
    ldata.energy = energy
    ldata.color = color
    if hasattr(ldata, "spread"):
        ldata.spread = math.radians(spread_deg)
    if feathered:
        _apply_feathered_softbox_shader(ldata, color)

    lobj = bpy.data.objects.new(name=name, object_data=ldata)
    lobj.location = loc
    direction = Vector(target) - Vector(loc)
    lobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    lobj.visible_camera = vis_camera
    lobj.visible_glossy = vis_glossy
    lobj.visible_transmission = vis_transmission
    if receiver_col is not None and hasattr(lobj, "light_linking"):
        lobj.light_linking.receiver_collection = receiver_col
    link_object(lobj, col)
    return lobj


def _add_camera(name, loc, target, lens_mm, col, fstop=5.6, use_dof=False):
    cdata = bpy.data.cameras.new(name=name)
    cdata.lens = lens_mm
    cdata.sensor_width = 36.0
    cdata.clip_start = 0.05
    cdata.clip_end = 200.0
    cobj = bpy.data.objects.new(name=name, object_data=cdata)
    cobj.location = loc
    direction = Vector(target) - Vector(loc)
    cobj.rotation_euler = direction.to_track_quat('-Z', 'Y').to_euler()
    if use_dof:
        cdata.dof.use_dof = True
        cdata.dof.focus_distance = direction.length
        cdata.dof.aperture_fstop = fstop
    link_object(cobj, col)
    return cobj


def _build_light_linking_collections():
    """
    Colecciones de Light Linking para iluminacion automotriz editorial.
    IMPORTANTE: incluye explicitamente TODAS las colecciones del vehiculo (01..06),
    incluyendo 03_Aero_SV_Optics y 04_Wheels_Brakes!
    """
    car_col_names = (
        "01_Body_Exterior",
        "02_Doors_And_Glass",
        "03_Aero_SV_Optics",
        "04_Wheels_Brakes",
        "05_Engine_V12",
        "06_Interior_Cockpit",
    )
    ll_car = bpy.data.collections.new("LL_Car_Only")
    for cname in car_col_names:
        c = bpy.data.collections.get(cname)
        if c:
            ll_car.children.link(c)

    ll_interior_v12 = bpy.data.collections.new("LL_Interior_And_V12")
    for cname in ("02_Doors_And_Glass", "05_Engine_V12", "06_Interior_Cockpit"):
        c = bpy.data.collections.get(cname)
        if c:
            ll_interior_v12.children.link(c)

    ll_studio_only = bpy.data.collections.new("LL_Studio_Environment_Only")
    c_env = bpy.data.collections.get("07_Studio_Environment")
    if c_env:
        ll_studio_only.children.link(c_env)

    return ll_car, ll_interior_v12, ll_studio_only


def build_studio_and_cameras(root_col):
    col_env = get_or_create_collection("07_Studio_Environment", root_col)
    col_lit = get_or_create_collection("08_Studio_Lighting", root_col)
    col_cam = get_or_create_collection("09_Cameras", root_col)

    mat_floor = _create_concrete_floor_material()
    mat_wall = _create_concrete_wall_material()

    # 1. Suelo arquitectonico de hormigon grafito en Z = 0.000
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=34.0)
    me_fl = bpy.data.meshes.new("Studio_Floor_Concrete")
    bm.to_mesh(me_fl)
    bm.free()
    floor = bpy.data.objects.new("Studio_Floor_Concrete", me_fl)
    link_object(floor, col_env)
    assign_material(floor, mat_floor)

    # 2. Estudio brutalista cerrado de hormigon oscuro (Sant'Agata press studio)
    walls = [
        ("Studio_Wall_Back_Rear", (0.0, -14.0, 5.5), (36.0, 0.5, 12.0), (0, 0, 0)),
        ("Studio_Wall_Back_Front", (0.0, +14.0, 5.5), (36.0, 0.5, 12.0), (0, 0, 0)),
        ("Studio_Wall_Right", (+14.0, 0.0, 5.5), (0.5, 36.0, 12.0), (0, 0, 0)),
        ("Studio_Wall_Left", (-14.0, 0.0, 5.5), (0.5, 36.0, 12.0), (0, 0, 0)),
        ("Studio_Ceiling", (0.0, 0.0, 10.5), (36.0, 36.0, 0.5), (0, 0, 0)),
    ]
    for wname, wloc, wsz, wrot in walls:
        create_beveled_box(wname, wloc, wsz, col_env, mat=mat_wall, rot_euler=wrot, bevel_width=0.02)

    pillars = [
        ("Studio_Pillar_A", (+7.2, -7.2, 4.5), (1.5, 2.8, 12.0), (0.0, math.radians(19.0), math.radians(-12.0))),
        ("Studio_Pillar_B", (-7.2, -7.6, 4.5), (1.7, 2.6, 12.0), (0.0, math.radians(-20.0), math.radians(14.0))),
        ("Studio_Pillar_C", (+7.6, +7.0, 4.5), (1.6, 2.8, 12.0), (0.0, math.radians(-18.0), math.radians(16.0))),
        ("Studio_Pillar_D", (-7.8, +7.4, 4.5), (1.6, 2.6, 12.0), (0.0, math.radians(18.0), math.radians(-14.0))),
        ("Studio_Pillar_SideBack", (+9.8, -1.0, 4.5), (1.4, 3.2, 12.0), (math.radians(16.0), 0.0, math.radians(8.0))),
    ]
    for pname, ploc, psz, prot in pillars:
        create_beveled_box(pname, ploc, psz, col_env, mat=mat_wall, rot_euler=prot, bevel_width=0.03)

    ll_car, ll_interior_v12, ll_studio_only = _build_light_linking_collections()

    # =========================================================================
    # 3. ILUMINACION AUTOMOTRIZ EDITORIAL PARA NEGRO OBSIDIANA PROFUNDO
    # =========================================================================
    # A. Tira cenital automotriz degradada (dibuja lineas continuas sin quemar la punta del morro)
    _add_area_light(
        "Light_Overhead_MainSoftbox",
        loc=(+0.55, -0.05, 6.20),
        target=(0.0, +0.05, 0.48),
        energy=165.0,
        color=(0.98, 0.99, 1.0),
        size_x=1.20,
        size_y=5.40,
        col=col_lit,
        spread_deg=58.0,
        feathered=True,
    )
    # Relleno cenital difuso suave para el suelo (sombras de contacto realistas sin lavar el techo)
    _add_area_light(
        "Light_Floor_SoftCanopy",
        loc=(0.0, 0.0, 6.10),
        target=(0.0, 0.0, 0.0),
        energy=210.0,
        color=(0.95, 0.97, 1.0),
        size_x=5.2,
        size_y=8.2,
        col=col_lit,
        spread_deg=82.0,
        vis_glossy=False,
        feathered=False,
    )

    # B. Luces de escultura especular vinculadas a TODO el vehiculo (01..06 en ll_car)
    _add_area_light(
        "Light_Car_KeyFrontLeft",
        loc=(-6.4, +4.2, 2.45),
        target=(0.0, +0.95, 0.48),
        energy=225.0,
        color=(1.0, 0.985, 0.96),
        size_x=3.8,
        size_y=1.15,
        col=col_lit,
        spread_deg=56.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_SideRimLeft",
        loc=(-5.8, +0.15, 2.95),
        target=(0.0, +0.05, 0.48),
        energy=145.0,
        color=(0.95, 0.98, 1.0),
        size_x=5.2,
        size_y=0.62,
        col=col_lit,
        spread_deg=50.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_SideRimRight",
        loc=(+5.8, -0.15, 2.85),
        target=(0.0, -0.10, 0.48),
        energy=175.0,
        color=(0.95, 0.98, 1.0),
        size_x=5.4,
        size_y=0.68,
        col=col_lit,
        spread_deg=52.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_RearRimHigh",
        loc=(+2.3, -6.1, 3.15),
        target=(0.0, -1.25, 0.65),
        energy=260.0,
        color=(0.98, 0.99, 1.0),
        size_x=4.2,
        size_y=1.12,
        col=col_lit,
        spread_deg=60.0,
        feathered=True,
        receiver_col=ll_car,
    )
    # Rellenos bajos: revelan llantas Dromos 20"/21", CCM-R Plus, pinzas, splitter carbono y difusor Venturi
    _add_area_light(
        "Light_Car_FrontLowWheelFill",
        loc=(-2.6, +5.6, 0.88),
        target=(-0.15, +1.65, 0.36),
        energy=235.0,
        color=(0.97, 0.99, 1.0),
        size_x=3.2,
        size_y=0.78,
        col=col_lit,
        spread_deg=72.0,
        feathered=False,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_SideLowWheelFill",
        loc=(-5.0, +0.10, 0.66),
        target=(-0.86, +0.10, 0.35),
        energy=145.0,
        color=(0.96, 0.98, 1.0),
        size_x=4.8,
        size_y=0.68,
        col=col_lit,
        spread_deg=68.0,
        vis_glossy=False,
        feathered=False,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_RearLowDiffuserFill",
        loc=(+2.5, -5.7, 0.88),
        target=(0.0, -1.85, 0.40),
        energy=215.0,
        color=(0.97, 0.99, 1.0),
        size_x=3.2,
        size_y=0.78,
        col=col_lit,
        spread_deg=74.0,
        feathered=False,
        receiver_col=ll_car,
    )

    # C. Luces dedicadas de auditoria INTERIOR y MOTOR V12 (ll_interior_v12, energia contenida)
    _add_area_light(
        "Light_Audit_CockpitSoft",
        loc=(-1.40, +0.02, 1.52),
        target=(+0.05, +0.24, 0.56),
        energy=125.0,
        color=(1.0, 0.985, 0.96),
        size_x=1.25,
        size_y=1.40,
        col=col_lit,
        spread_deg=84.0,
        vis_glossy=False,
        feathered=False,
        receiver_col=ll_interior_v12,
    )
    _add_area_light(
        "Light_Audit_V12EngineBay",
        loc=(-0.90, -1.95, 2.35),
        target=(0.0, -1.25, 0.78),
        energy=55.0,
        color=(1.0, 0.975, 0.93),
        size_x=1.05,
        size_y=1.25,
        col=col_lit,
        spread_deg=62.0,
        feathered=False,
        receiver_col=ll_interior_v12,
    )

    # D. Bano arquitectonico graduado sobre muros y pilares (vis_glossy=False -> separa silueta SIN platear la pintura!)
    _add_area_light(
        "Light_Backdrop_WashRear",
        loc=(-1.8, -6.8, 5.0),
        target=(+2.5, -13.6, 2.5),
        energy=720.0,
        color=(0.88, 0.93, 1.0),
        size_x=7.5,
        size_y=2.6,
        col=col_lit,
        spread_deg=88.0,
        vis_glossy=False,
        feathered=False,
        receiver_col=ll_studio_only,
    )
    _add_area_light(
        "Light_Backdrop_WashRight",
        loc=(+5.0, 0.0, 4.8),
        target=(+13.6, 0.0, 2.4),
        energy=660.0,
        color=(0.90, 0.94, 1.0),
        size_x=8.5,
        size_y=2.5,
        col=col_lit,
        spread_deg=88.0,
        vis_glossy=False,
        feathered=False,
        receiver_col=ll_studio_only,
    )
    _add_area_light(
        "Light_Backdrop_WashFront",
        loc=(-3.8, +6.4, 4.8),
        target=(-7.5, +13.6, 2.5),
        energy=640.0,
        color=(0.90, 0.94, 1.0),
        size_x=7.5,
        size_y=2.5,
        col=col_lit,
        spread_deg=88.0,
        vis_glossy=False,
        feathered=False,
        receiver_col=ll_studio_only,
    )
    _add_area_light(
        "Light_Backdrop_SubtleRedAccent",
        loc=(+5.2, -7.5, 2.45),
        target=(+7.8, -13.2, 2.05),
        energy=320.0,
        color=(1.0, 0.05, 0.03),
        size_x=3.2,
        size_y=1.20,
        col=col_lit,
        spread_deg=76.0,
        vis_glossy=False,
        feathered=False,
        receiver_col=ll_studio_only,
    )

    world = bpy.data.worlds.new("Studio_World_Dark")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.014, 0.016, 0.021, 1.0)
        bg.inputs["Strength"].default_value = 0.16

    # =========================================================================
    # 4. SUITE COMPLETA DE 11 CAMARAS AUTOMOTRICES (A..K, NITIDEZ TOTAL 4K)
    # =========================================================================
    cams = {}
    cams["Render_A_Hero"] = _add_camera(
        "Cam_A_Hero_Front3Q",
        loc=(-4.90, +5.50, 1.24),
        target=(0.0, +0.08, 0.52),
        lens_mm=50.0,
        col=col_cam,
    )
    cams["Render_B_Side"] = _add_camera(
        "Cam_B_Side_Profile",
        loc=(-11.50, +0.06, 0.70),
        target=(0.0, +0.06, 0.53),
        lens_mm=65.0,
        col=col_cam,
    )
    cams["Render_C_Rear3Q"] = _add_camera(
        "Cam_C_Rear_3Q",
        loc=(+4.75, -5.60, 1.48),
        target=(0.0, -0.18, 0.56),
        lens_mm=48.0,
        col=col_cam,
    )
    cams["Render_D_FrontDetail"] = _add_camera(
        "Cam_D_Front_Detail",
        loc=(-2.35, +4.45, 0.88),
        target=(-0.10, +1.95, 0.42),
        lens_mm=54.0,
        col=col_cam,
    )
    cams["Render_E_InteriorEngine"] = _add_camera(
        "Cam_E_Interior_Engine_DoorOpen",
        loc=(-4.35, -2.55, 1.94),
        target=(-0.06, +0.04, 0.84),
        lens_mm=35.0,
        col=col_cam,
    )
    cams["Render_F_EngineDetail"] = _add_camera(
        "Cam_F_Engine_RearAero_Detail",
        loc=(-1.74, -3.58, 1.98),
        target=(0.0, -1.42, 0.80),
        lens_mm=50.0,
        col=col_cam,
    )
    cams["Render_G_WheelDetail"] = _add_camera(
        "Cam_G_Wheel_Brake_Detail",
        loc=(-2.30, +1.82, 0.44),
        target=(-0.86, +1.39, 0.345),
        lens_mm=65.0,
        col=col_cam,
    )
    cams["Render_H_HeadlightDetail"] = _add_camera(
        "Cam_H_Headlight_Detail",
        loc=(-1.34, +3.55, 0.62),
        target=(-0.54, +2.22, 0.40),
        lens_mm=62.0,
        col=col_cam,
    )
    cams["Render_I_InteriorDetail"] = _add_camera(
        "Cam_I_Interior_Cockpit_Detail",
        loc=(-1.22, -0.06, 0.96),
        target=(+0.12, +0.34, 0.56),
        lens_mm=24.0,
        col=col_cam,
    )
    cams["Render_J_ExhaustDetail"] = _add_camera(
        "Cam_J_Exhaust_Diffuser_Detail",
        loc=(+0.68, -4.35, 0.72),
        target=(0.0, -2.24, 0.56),
        lens_mm=58.0,
        col=col_cam,
    )
    cams["Render_K_EngineV12Detail"] = _add_camera(
        "Cam_K_Engine_V12_Detail",
        loc=(+0.82, -2.42, 2.08),
        target=(0.0, -1.28, 0.80),
        lens_mm=52.0,
        col=col_cam,
    )
    cams["Inspect_Front"] = _add_camera(
        "Cam_Inspect_Front",
        loc=(0.0, +7.20, 0.90),
        target=(0.0, +1.0, 0.50),
        lens_mm=65.0,
        col=col_cam,
    )
    cams["Inspect_Rear"] = _add_camera(
        "Cam_Inspect_Rear",
        loc=(0.0, -7.10, 0.92),
        target=(0.0, -1.0, 0.56),
        lens_mm=65.0,
        col=col_cam,
    )

    bpy.context.scene.camera = cams["Render_A_Hero"]
    return cams


def configure_cycles_render(res_x=1280, res_y=720, samples=64, use_gpu=True):
    scene = bpy.context.scene
    scene.render.engine = 'CYCLES'
    scene.render.resolution_x = res_x
    scene.render.resolution_y = res_y
    scene.render.resolution_percentage = 100
    scene.render.use_persistent_data = True
    scene.render.image_settings.file_format = 'PNG'
    scene.render.image_settings.color_mode = 'RGB'
    scene.render.image_settings.color_depth = '8'

    gpu_ready = False
    if use_gpu:
        prefs = bpy.context.preferences.addons['cycles'].preferences
        for backend in ('OPTIX', 'CUDA'):
            try:
                prefs.compute_device_type = backend
                prefs.get_devices()
                used_any = False
                for d in prefs.devices:
                    if d.type == backend:
                        d.use = True
                        used_any = True
                    else:
                        d.use = False
                if used_any:
                    scene.cycles.device = 'GPU'
                    gpu_ready = True
                    print(f"[Cycles] GPU activada mediante backend: {backend}")
                    break
            except Exception as e:
                print(f"[Cycles] Backend {backend} no disponible: {e}")

    if not gpu_ready:
        scene.cycles.device = 'CPU'
        print("[Cycles] Fallback a CPU")

    scene.cycles.samples = samples
    scene.cycles.use_adaptive_sampling = True
    scene.cycles.adaptive_threshold = 0.032
    scene.cycles.adaptive_min_samples = 6
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    if hasattr(scene.cycles, "denoising_prefilter"):
        scene.cycles.denoising_prefilter = 'FAST'
    if hasattr(scene.cycles, "use_light_tree"):
        scene.cycles.use_light_tree = True
    scene.cycles.max_bounces = 4
    scene.cycles.diffuse_bounces = 1
    scene.cycles.glossy_bounces = 2
    scene.cycles.transmission_bounces = 3
    scene.cycles.transparent_max_bounces = 3
    scene.cycles.volume_bounces = 0
    scene.cycles.caustics_reflective = False
    scene.cycles.caustics_refractive = False
    scene.cycles.sample_clamp_indirect = 8.0

    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -0.10
    scene.view_settings.gamma = 1.0
