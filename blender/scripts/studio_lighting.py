# -*- coding: utf-8 -*-
"""
Estudio arquitectónico oscuro profesional v2 con Cycles Light Linking y Softboxes con degradado
suave (feathered automotive lightbanks):
  - CERO manchas blancas quemadas en el suelo ni en puertas/techo (Defecto #4 y #11 resueltos!)
  - Suelo de hormigón arquitectónico carbón mate-satinado con sombras de contacto realistas
  - Light Linking nativo de Blender 5.2 separando:
      * Luces de escultura especular del coche (suaves, sin quemar el suelo!)
      * Luces arquitectónicas de hormigón y sombra de contacto en suelo
      * Luces dedicadas de auditoría interior y vano motor V12 (lectura perfecta de cuero/Alcantara/V12!)
  - Suite completa de 11 cámaras (A..K) sin recortes + configuración Cycles OptiX 4K UHD.
"""
import math
import bpy
import bmesh
from mathutils import Vector

from mesh_utils import get_or_create_collection, link_object, assign_material, create_beveled_box


def _create_concrete_floor_material():
    """Hormigón arquitectónico carbón satinado-mate (Roughness 0.36..0.56, Coat=0): cero reflejos quemados!"""
    mat = bpy.data.materials.new("Studio_Architectural_Concrete_Floor")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")

    n_macro = nt.nodes.new("ShaderNodeTexNoise")
    n_macro.inputs["Scale"].default_value = 0.55
    n_macro.inputs["Detail"].default_value = 8.0
    n_macro.inputs["Roughness"].default_value = 0.62
    nt.links.new(tc.outputs["Object"], n_macro.inputs["Vector"])

    n_micro = nt.nodes.new("ShaderNodeTexNoise")
    n_micro.inputs["Scale"].default_value = 22.0
    n_micro.inputs["Detail"].default_value = 6.0
    nt.links.new(tc.outputs["Object"], n_micro.inputs["Vector"])

    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.offset = 0.0
    brick.inputs["Scale"].default_value = 0.42
    brick.inputs["Mortar Size"].default_value = 0.0035
    brick.inputs["Mortar Smooth"].default_value = 0.35
    brick.inputs["Color1"].default_value = (1.0, 1.0, 1.0, 1.0)
    brick.inputs["Color2"].default_value = (0.90, 0.90, 0.92, 1.0)
    brick.inputs["Mortar"].default_value = (0.24, 0.24, 0.26, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.inputs["A"].default_value = (0.022, 0.023, 0.026, 1.0)
    mix_c.inputs["B"].default_value = (0.056, 0.059, 0.065, 1.0)
    nt.links.new(n_macro.outputs["Fac"], mix_c.inputs["Factor"])

    mul_slab = nt.nodes.new("ShaderNodeMix")
    mul_slab.data_type = 'RGBA'
    mul_slab.blend_type = 'MULTIPLY'
    mul_slab.inputs["Factor"].default_value = 0.50
    nt.links.new(mix_c.outputs["Result"], mul_slab.inputs["A"])
    nt.links.new(brick.outputs["Color"], mul_slab.inputs["B"])
    nt.links.new(mul_slab.outputs["Result"], bsdf.inputs["Base Color"])

    # Rugosidad arquitectónica controlada (reflejo oscuro sedoso del coche, NUNCA espejo blanco de softboxes!)
    mr_r = nt.nodes.new("ShaderNodeMapRange")
    mr_r.inputs["From Min"].default_value = 0.25
    mr_r.inputs["From Max"].default_value = 0.78
    mr_r.inputs["To Min"].default_value = 0.36
    mr_r.inputs["To Max"].default_value = 0.56
    nt.links.new(n_macro.outputs["Fac"], mr_r.inputs["Value"])
    nt.links.new(mr_r.outputs["Result"], bsdf.inputs["Roughness"])

    bsdf.inputs["Specular IOR Level"].default_value = 0.38
    bsdf.inputs["Coat Weight"].default_value = 0.0

    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.055
    bump.inputs["Distance"].default_value = 0.002
    nt.links.new(n_micro.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _create_concrete_wall_material():
    mat = bpy.data.materials.new("Studio_Architectural_Concrete_Wall")
    nt = mat.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    noi = nt.nodes.new("ShaderNodeTexNoise")
    noi.inputs["Scale"].default_value = 0.72
    noi.inputs["Detail"].default_value = 8.0
    nt.links.new(tc.outputs["Object"], noi.inputs["Vector"])

    mix_c = nt.nodes.new("ShaderNodeMix")
    mix_c.data_type = 'RGBA'
    mix_c.inputs["A"].default_value = (0.018, 0.019, 0.022, 1.0)
    mix_c.inputs["B"].default_value = (0.050, 0.054, 0.062, 1.0)
    nt.links.new(noi.outputs["Fac"], mix_c.inputs["Factor"])
    nt.links.new(mix_c.outputs["Result"], bsdf.inputs["Base Color"])

    bsdf.inputs["Roughness"].default_value = 0.80
    bump = nt.nodes.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = 0.07
    bump.inputs["Distance"].default_value = 0.004
    nt.links.new(noi.outputs["Fac"], bump.inputs["Height"])
    nt.links.new(bump.outputs["Normal"], bsdf.inputs["Normal"])
    return mat


def _apply_feathered_softbox_shader(ldata, color):
    """Aplica un degradado suave de centro a borde en la luz de área (evita rectángulos duros quemados!)."""
    nt = ldata.node_tree
    if nt is None:
        return
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputLight")
    emit = nt.nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = (*color, 1.0)

    geom = nt.nodes.new("ShaderNodeNewGeometry")
    # Parametric (u, v en 0..1 sobre la cara del Area Light)
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(geom.outputs["Parametric"], sep.inputs["Vector"])

    # Distancia suave al centro (0.5, 0.5) en U y V -> caída cuadrática suave hacia los bordes!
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
                    spread_deg=80.0, vis_camera=False, vis_glossy=True, vis_transmission=False,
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
    """Crea colecciones de Light Linking (no enlazadas a la escena para mantener el Outliner limpio)."""
    car_col_names = [
        "01_Body_Exterior", "02_Doors_And_Glass", "03_Aero_Lights_SV",
        "04_Wheels_And_Brakes", "05_Engine_V12", "06_Interior_Cockpit",
    ]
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

    # 1. Suelo arquitectónico de hormigón carbón en Z = 0.000
    bm = bmesh.new()
    bmesh.ops.create_grid(bm, x_segments=8, y_segments=8, size=32.0)
    me_fl = bpy.data.meshes.new("Studio_Floor_Concrete")
    bm.to_mesh(me_fl)
    bm.free()
    floor = bpy.data.objects.new("Studio_Floor_Concrete", me_fl)
    link_object(floor, col_env)
    assign_material(floor, mat_floor)

    # 2. Estudio brutalista cerrado de hormigón oscuro (inspirado en Sant'Agata press studio)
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
        ("Studio_Pillar_A", (+7.0, -7.0, 4.5), (1.5, 2.8, 12.0), (0.0, math.radians(19.0), math.radians(-12.0))),
        ("Studio_Pillar_B", (-7.0, -7.4, 4.5), (1.7, 2.6, 12.0), (0.0, math.radians(-20.0), math.radians(14.0))),
        ("Studio_Pillar_C", (+7.4, +6.8, 4.5), (1.6, 2.8, 12.0), (0.0, math.radians(-18.0), math.radians(16.0))),
        ("Studio_Pillar_D", (-7.6, +7.2, 4.5), (1.6, 2.6, 12.0), (0.0, math.radians(18.0), math.radians(-14.0))),
        ("Studio_Pillar_SideBack", (+9.8, -1.2, 4.5), (1.4, 3.2, 12.0), (math.radians(16.0), 0.0, math.radians(8.0))),
    ]
    for pname, ploc, psz, prot in pillars:
        create_beveled_box(pname, ploc, psz, col_env, mat=mat_wall, rot_euler=prot, bevel_width=0.03)

    # Preparar colecciones de Light Linking DESPUÉS de crear 07_Studio_Environment!
    ll_car, ll_interior_v12, ll_studio_only = _build_light_linking_collections()

    # =========================================================================
    # 3. ILUMINACIÓN AUTOMOTRIZ DE ESTUDIO CON LIGHT LINKING (CERO MANCHAS QUEMADAS!)
    # =========================================================================
    # A. Tira cenital automotriz desplazada a +X=+0.40, Z=6.20:
    # FUERA del vector reflejo de la ventanilla izquierda en Render B, del capó en Render A Y del techo en Render C!
    _add_area_light(
        "Light_Overhead_MainSoftbox",
        loc=(+0.40, 0.10, 6.20),
        target=(0.0, 0.05, 0.48),
        energy=185.0,
        color=(0.98, 0.99, 1.0),
        size_x=1.25,
        size_y=5.40,
        col=col_lit,
        spread_deg=62.0,
        feathered=True,
    )
    # Relleno cenital muy suave para el suelo (garantiza sombras de contacto oscuras bajo el coche sin quemar techo!)
    _add_area_light(
        "Light_Floor_SoftCanopy",
        loc=(0.0, 0.0, 6.20),
        target=(0.0, 0.0, 0.0),
        energy=210.0,
        color=(0.96, 0.98, 1.0),
        size_x=5.0,
        size_y=8.0,
        col=col_lit,
        spread_deg=82.0,
        vis_glossy=False,
        feathered=True,
    )

    # B. Luces de escultura especular VINCULADAS SOLO AL COCHE (ll_car) — energía equilibrada, cero zonas quemadas!
    _add_area_light(
        "Light_Car_KeyFrontLeft",
        loc=(-6.3, 3.8, 2.25),
        target=(0.0, 1.05, 0.48),
        energy=295.0,
        color=(1.0, 0.98, 0.95),
        size_x=3.8,
        size_y=1.35,
        col=col_lit,
        spread_deg=60.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_SideRimLeft",
        loc=(-5.6, 0.25, 2.35),
        target=(0.0, 0.05, 0.44),
        energy=185.0,
        color=(0.95, 0.98, 1.0),
        size_x=5.2,
        size_y=0.72,
        col=col_lit,
        spread_deg=54.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_SideRimRight",
        loc=(+5.6, -0.20, 2.65),
        target=(0.0, -0.15, 0.48),
        energy=215.0,
        color=(0.95, 0.98, 1.0),
        size_x=5.4,
        size_y=0.78,
        col=col_lit,
        spread_deg=58.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_RearRimHigh",
        loc=(+2.4, -6.2, 3.15),
        target=(0.0, -1.25, 0.65),
        energy=320.0,
        color=(0.98, 0.99, 1.0),
        size_x=4.2,
        size_y=1.25,
        col=col_lit,
        spread_deg=64.0,
        feathered=True,
        receiver_col=ll_car,
    )
    # Relleno bajo frontal para revelar llantas Monolocker, pinzas CCM-R Plus y rejilla Omega
    _add_area_light(
        "Light_Car_FrontLowWheelFill",
        loc=(-2.6, 5.8, 0.92),
        target=(-0.2, 1.6, 0.36),
        energy=220.0,
        color=(0.97, 0.99, 1.0),
        size_x=3.2,
        size_y=0.80,
        col=col_lit,
        spread_deg=76.0,
        feathered=True,
        receiver_col=ll_car,
    )
    _add_area_light(
        "Light_Car_RearLowDiffuserFill",
        loc=(+2.6, -5.8, 0.92),
        target=(0.0, -1.8, 0.38),
        energy=210.0,
        color=(0.97, 0.99, 1.0),
        size_x=3.2,
        size_y=0.80,
        col=col_lit,
        spread_deg=76.0,
        feathered=True,
        receiver_col=ll_car,
    )

    # C. Luces dedicadas de auditoría INTERIOR y VANO MOTOR V12 (vinculadas solo a ll_interior_v12!)
    # Permiten leer claramente cuero, Alcantara, costuras rojas, volante GT3, pedales y motor V12!
    _add_area_light(
        "Light_Audit_CockpitSoft",
        loc=(-1.35, 0.10, 1.55),
        target=(-0.10, 0.15, 0.55),
        energy=145.0,
        color=(1.0, 0.98, 0.95),
        size_x=1.25,
        size_y=1.45,
        col=col_lit,
        spread_deg=85.0,
        vis_glossy=False,
        feathered=True,
        receiver_col=ll_interior_v12,
    )
    _add_area_light(
        "Light_Audit_V12EngineBay",
        loc=(-0.85, -1.85, 2.15),
        target=(0.0, -1.32, 0.74),
        energy=88.0,
        color=(1.0, 0.97, 0.92),
        size_x=0.95,
        size_y=1.15,
        col=col_lit,
        spread_deg=60.0,
        feathered=True,
        receiver_col=ll_interior_v12,
    )

    # D. Baño arquitectónico suave sobre muros y pilares de hormigón + sutil acento rojo en fondo (SOLO estudio!)
    _add_area_light(
        "Light_Backdrop_WashRear",
        loc=(-2.0, -7.2, 5.2),
        target=(+3.5, -13.5, 2.6),
        energy=480.0,
        color=(0.90, 0.94, 1.0),
        size_x=6.5,
        size_y=2.4,
        col=col_lit,
        spread_deg=85.0,
        vis_glossy=False,
        receiver_col=ll_studio_only,
    )
    _add_area_light(
        "Light_Backdrop_WashRight",
        loc=(+5.2, 0.0, 5.0),
        target=(+13.5, 0.0, 2.6),
        energy=440.0,
        color=(0.92, 0.95, 1.0),
        size_x=7.5,
        size_y=2.2,
        col=col_lit,
        spread_deg=85.0,
        vis_glossy=False,
        receiver_col=ll_studio_only,
    )
    _add_area_light(
        "Light_Backdrop_WashFront",
        loc=(-4.0, +6.5, 5.0),
        target=(-9.0, +13.5, 2.6),
        energy=420.0,
        color=(0.92, 0.95, 1.0),
        size_x=6.5,
        size_y=2.2,
        col=col_lit,
        spread_deg=85.0,
        vis_glossy=False,
        receiver_col=ll_studio_only,
    )
    _add_area_light(
        "Light_Backdrop_SubtleRedAccent",
        loc=(+5.2, -7.6, 2.40),
        target=(+7.8, -13.2, 2.0),
        energy=290.0,
        color=(1.0, 0.05, 0.03),
        size_x=3.2,
        size_y=1.20,
        col=col_lit,
        spread_deg=78.0,
        vis_glossy=False,
        receiver_col=ll_studio_only,
    )

    world = bpy.data.worlds.new("Studio_World_Dark")
    bpy.context.scene.world = world
    bg = world.node_tree.nodes.get("Background")
    if bg:
        bg.inputs["Color"].default_value = (0.012, 0.014, 0.018, 1.0)
        bg.inputs["Strength"].default_value = 0.16

    # =========================================================================
    # 4. SUITE COMPLETA DE CÁMARAS AUTOMOTRICES (A..K, ENCUADRES IMPECABLES!)
    # =========================================================================
    cams = {}
    # Render A — Hero Shot 3/4 delantero izquierdo
    cams["Render_A_Hero"] = _add_camera(
        "Cam_A_Hero_Front3Q",
        loc=(-4.95, +5.55, 1.22),
        target=(0.0, +0.06, 0.52),
        lens_mm=50.0,
        col=col_cam,
        fstop=5.6,
        use_dof=True,
    )
    # Render B — Side Profile limpio (teleobjetivo 65 mm sin distorsión y con margen completo!)
    cams["Render_B_Side"] = _add_camera(
        "Cam_B_Side_Profile",
        loc=(-11.20, +0.06, 0.72),
        target=(0.0, +0.06, 0.54),
        lens_mm=65.0,
        col=col_cam,
    )
    # Render C — Rear 3/4 completo (alerón biplano, escapes hexagonales, difusor Venturi, V12!)
    cams["Render_C_Rear3Q"] = _add_camera(
        "Cam_C_Rear_3Q",
        loc=(+4.75, -5.65, 1.54),
        target=(0.0, -0.20, 0.58),
        lens_mm=48.0,
        col=col_cam,
        fstop=5.6,
        use_dof=True,
    )
    # Render D — Front Detail (faros Y-LED, capó obsidiana, splitter Omega, llanta Monolocker + pinza roja)
    cams["Render_D_FrontDetail"] = _add_camera(
        "Cam_D_Front_Detail",
        loc=(-2.40, +4.35, 0.90),
        target=(-0.15, +1.85, 0.43),
        lens_mm=55.0,
        col=col_cam,
        fstop=4.5,
        use_dof=True,
    )
    # Render E — Puerta de tijera abierta completa + cockpit + motor V12 (encuadre amplio sin recortes!)
    cams["Render_E_InteriorEngine"] = _add_camera(
        "Cam_E_Interior_Engine_DoorOpen",
        loc=(-4.05, -2.45, 1.88),
        target=(-0.08, +0.05, 0.86),
        lens_mm=34.0,
        col=col_cam,
        fstop=5.6,
        use_dof=True,
    )
    # Render F — Detalle elevado motor V12 y alerón doble plano trasero
    cams["Render_F_EngineDetail"] = _add_camera(
        "Cam_F_Engine_RearAero_Detail",
        loc=(-1.78, -3.60, 2.02),
        target=(0.0, -1.42, 0.80),
        lens_mm=50.0,
        col=col_cam,
        fstop=4.5,
        use_dof=True,
    )
    # Render G — Detalle dedicado Rueda Monolocker 20", Bridgestone Potenza Race, CCM-R Plus y pinza roja!
    cams["Render_G_WheelDetail"] = _add_camera(
        "Cam_G_Wheel_Brake_Detail",
        loc=(-2.35, +1.84, 0.44),
        target=(-0.86, +1.39, 0.345),
        lens_mm=65.0,
        col=col_cam,
        fstop=5.0,
        use_dof=True,
    )
    # Render H — Detalle dedicado Faro Y-LED, ópticas matriciales, lente y splitter Omega!
    cams["Render_H_HeadlightDetail"] = _add_camera(
        "Cam_H_Headlight_Detail",
        loc=(-1.28, +3.48, 0.62),
        target=(-0.56, +2.24, 0.42),
        lens_mm=65.0,
        col=col_cam,
        fstop=4.5,
        use_dof=True,
    )
    # Render I — Detalle dedicado Interior Cockpit despejado del pilar A/C (ambos asientos, volante GT3, 3 pantallas, consola, pedales y puerta!)
    cams["Render_I_InteriorDetail"] = _add_camera(
        "Cam_I_Interior_Cockpit_Detail",
        loc=(-1.34, -0.22, 1.02),
        target=(+0.06, +0.28, 0.57),
        lens_mm=24.0,
        col=col_cam,
        fstop=5.6,
        use_dof=True,
    )
    # Render J — Detalle dedicado Escapes hexagonales, pilotos Y, difusor Venturi y matrícula REVUELTO SV!
    cams["Render_J_ExhaustDetail"] = _add_camera(
        "Cam_J_Exhaust_Diffuser_Detail",
        loc=(+0.68, -4.30, 0.72),
        target=(0.0, -2.23, 0.56),
        lens_mm=60.0,
        col=col_cam,
        fstop=5.0,
        use_dof=True,
    )
    # Render K — Detalle dedicado Motor V12 6.5L expuesto (encuadre elevado y 100% despejado del pilar trasero!)
    cams["Render_K_EngineV12Detail"] = _add_camera(
        "Cam_K_Engine_V12_Detail",
        loc=(+0.78, -2.38, 2.08),
        target=(0.0, -1.34, 0.80),
        lens_mm=54.0,
        col=col_cam,
        fstop=5.0,
        use_dof=True,
    )
    # Cámaras de inspección frontal/trasera simétricas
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
    scene.cycles.adaptive_threshold = 0.012
    scene.cycles.use_denoising = True
    scene.cycles.denoiser = 'OPENIMAGEDENOISE'
    scene.cycles.denoising_input_passes = 'RGB_ALBEDO_NORMAL'
    scene.cycles.max_bounces = 10
    scene.cycles.diffuse_bounces = 4
    scene.cycles.glossy_bounces = 6
    scene.cycles.transmission_bounces = 8
    scene.cycles.transparent_max_bounces = 8
    scene.cycles.sample_clamp_indirect = 8.0

    scene.view_settings.view_transform = 'AgX'
    scene.view_settings.look = 'AgX - Medium High Contrast'
    scene.view_settings.exposure = -0.15
    scene.view_settings.gamma = 1.0
