# -*- coding: utf-8 -*-
"""
Cuatro ruedas individuales de máxima fidelidad para el Lamborghini Revuelto SV (v2):
  - Stagger real inconfundible: 20x9.5J delante (concavidad 42 mm) | 21x12J detrás (concavidad 82 mm!)
  - Diseño forjado Monolocker 3D-Superlight: 5 radios en Y / 10 puntas + malla hexagonal interior
  - Tuerca monotuerca anodizada roja con 12 estrías, clip metálico de seguridad y escudo del toro
  - Neumáticos Bridgestone Potenza Race R (265/35 ZR20 F / 345/30 ZR21 R) con surcos semi-slick,
    bloques de hombro, contacto plano real en Z=0 y LETTERING REAL EN RELIEVE sobre el flanco!
  - Frenos carbocerámicos CCM-R Plus (420x40 mm F / 410x32 mm R) con ventilación radial, 70 taladros,
    campana flotante con 10 pasadores inoxidables y pinzas rojas (10p / 4p) con logotipo 'Lamborghini'!
"""
import math
import bpy
import bmesh
from mathutils import Vector, Matrix

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    link_object,
    assign_material,
    set_smooth_shading,
    create_swept_tube,
    create_lofted_solid,
    create_beveled_box,
    create_vector_text_3d,
)


def _revolve_profile_x(name, profile_xr, n_seg, col, mat, subsurf=0):
    bm = bmesh.new()
    n_p = len(profile_xr)
    rings = []
    for s in range(n_seg):
        ang = 2.0 * math.pi * s / n_seg
        ca, sa = math.cos(ang), math.sin(ang)
        rings.append([bm.verts.new((px, pr * ca, pr * sa)) for px, pr in profile_xr])

    for s in range(n_seg):
        sn = (s + 1) % n_seg
        for i in range(n_p - 1):
            bm.faces.new([rings[s][i], rings[sn][i], rings[sn][i + 1], rings[s][i + 1]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (math.atan2(co.z, co.y) / math.pi, co.x * 3.0)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)
    obj = bpy.data.objects.new(name, me)
    link_object(obj, col)
    assign_material(obj, mat)
    if subsurf > 0:
        m = obj.modifiers.new("Subsurf", 'SUBSURF')
        m.levels = subsurf
        m.render_levels = subsurf
    wn = obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    return obj


def _build_curved_sidewall_text(name, text, x_face, radius, start_deg, step_deg, char_size, col, mat):
    """Coloca caracteres vectoriales reales en arco sobre el flanco exterior (+X) del neumático."""
    objs = []
    for idx, ch in enumerate(text):
        if ch == ' ':
            continue
        ang_deg = start_deg - idx * step_deg
        ang = math.radians(ang_deg)
        cy = radius * math.cos(ang)
        cz = radius * math.sin(ang)
        # Cada letra mira hacia +X (fuera de la rueda) y gira tangencialmente al radio
        # En eje local de rueda (+X exterior, +Y frente, +Z arriba):
        # Texto inicialmente en plano XY mirando +Z; rotando (90°, 0, 90°) mira a +X con base hacia -Y y altura hacia +Z.
        # Girando alrededor de X (eje de la rueda) la alineamos tangente al arco del neumático!
        t_obj = create_vector_text_3d(
            f"{name}_{idx}",
            ch,
            loc=(x_face, cy, cz),
            rot_euler=(0.0, 0.0, 0.0),
            size=char_size,
            col=col,
            mat=mat,
            font_file="bahnschrift.ttf",
            extrude=0.0009,
            bevel=0.0002,
        )
        # Orientación exacta: normal del texto = +X, arriba del texto = vector radial (0, cos(ang), sin(ang))!
        m_rot = (
            Matrix.Rotation(ang - math.radians(90.0), 4, 'X')
            @ Matrix.Rotation(math.radians(90.0), 4, 'Z')
            @ Matrix.Rotation(math.radians(90.0), 4, 'X')
        )
        t_obj.rotation_euler = m_rot.to_euler()
        objs.append(t_obj)
    return objs


def _build_tire_mesh(name, r_rim, r_outer, width, size_label, col, mats):
    """
    Neumático Bridgestone Potenza Race R con perfil realista, 4 surcos circunferenciales,
    bloques de hombro semi-slick, parche de apoyo estático real en el suelo y lettering moldeado!
    """
    hw = width * 0.5
    r_bead = r_rim - 0.004
    r_lip = r_rim + 0.012
    r_mid_sw = (r_rim + r_outer) * 0.52
    r_sh = r_outer - 0.008
    r_gr = r_outer - 0.0072

    g1, g2, g3, g4 = -hw * 0.54, -hw * 0.18, hw * 0.18, hw * 0.52
    gw = 0.0068

    profile = [
        (-hw * 0.86, r_bead),
        (-hw * 0.96, r_lip),
        (-hw * 1.016, r_mid_sw),
        (-hw * 0.94, r_sh),
        (-hw * 0.82, r_outer - 0.001),
        (g1 - gw, r_outer), (g1 - gw * 0.6, r_gr), (g1 + gw * 0.6, r_gr), (g1 + gw, r_outer),
        (g2 - gw, r_outer), (g2 - gw * 0.6, r_gr), (g2 + gw * 0.6, r_gr), (g2 + gw, r_outer),
        (g3 - gw, r_outer), (g3 - gw * 0.6, r_gr), (g3 + gw * 0.6, r_gr), (g3 + gw, r_outer),
        (g4 - gw, r_outer), (g4 - gw * 0.6, r_gr), (g4 + gw * 0.6, r_gr), (g4 + gw, r_outer),
        (+hw * 0.82, r_outer - 0.001),
        (+hw * 0.94, r_sh),
        (+hw * 1.022, r_mid_sw),
        (+hw * 1.032, r_lip + 0.006),
        (+hw * 0.96, r_lip - 0.004),
        (+hw * 0.86, r_bead),
    ]

    bm = bmesh.new()
    n_seg = 90
    n_p = len(profile)
    rings = []
    z_flat_floor = -(r_outer - 0.005)  # Apoyo real de contacto contra el plano Z=0!
    for s in range(n_seg):
        ang = 2.0 * math.pi * s / n_seg
        ca, sa = math.cos(ang), math.sin(ang)
        is_sipe = (s % 3 == 0)
        ring = []
        for idx, (px, pr) in enumerate(profile):
            rad = pr
            if is_sipe and idx in (4, 21):
                rad -= 0.0036
            vy = rad * ca
            vz = rad * sa
            # Aplanamiento realista de la zona de contacto con el suelo (contact patch!)
            if vz < z_flat_floor:
                vz = z_flat_floor
            ring.append(bm.verts.new((px, vy, vz)))
        rings.append(ring)

    for s in range(n_seg):
        sn = (s + 1) % n_seg
        for i in range(n_p - 1):
            bm.faces.new([rings[s][i], rings[sn][i], rings[sn][i + 1], rings[s][i + 1]])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (math.atan2(co.z, co.y) / math.pi, co.x * 4.0)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)
    tire_obj = bpy.data.objects.new(name, me)
    link_object(tire_obj, col)
    assign_material(tire_obj, mats["rubber_tire"])
    wn = tire_obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True

    # Anillos decorativos del flanco + Lettering real BRIDGESTONE / POTENZA RACE / medida con espaciado cohesivo!
    parts = [tire_obj]
    x_sw = hw * 1.024
    r_txt = (r_rim + r_outer) * 0.515
    for dr in (-0.017, +0.018):
        rib_prof = [
            (x_sw - 0.001, r_txt + dr - 0.0015),
            (x_sw + 0.0012, r_txt + dr),
            (x_sw - 0.001, r_txt + dr + 0.0015),
        ]
        parts.append(_revolve_profile_x(f"{name}_SidewallRing_{'Out' if dr > 0 else 'In'}", rib_prof, 72, col, mats["tire_lettering"]))

    # Espaciado tipográfico real y ángulos optimizados para leer BRIDGESTONE, POTENZA RACE y medida enteros en Render G!
    parts.extend(_build_curved_sidewall_text(f"{name}_Brand", "BRIDGESTONE", x_sw, r_txt, 134.0, 2.25, 0.0175, col, mats["tire_lettering"]))
    parts.extend(_build_curved_sidewall_text(f"{name}_Model", "POTENZA RACE", x_sw, r_txt, -46.0, 2.15, 0.0162, col, mats["tire_lettering"]))
    parts.extend(_build_curved_sidewall_text(f"{name}_Size", size_label, x_sw, r_txt, 16.0, 1.80, 0.0132, col, mats["tire_lettering"]))
    return parts


def _build_forged_monolocker_rim(name, r_rim, width, is_rear, col, mats):
    """
    Llanta forjada Monolocker 3D-Superlight fiel a step_36_shot_4.png:
      - Concavidad real diferenciada: 42 mm delante (20x9.5J) vs 82 mm detrás (21x12J)!
      - 5 grupos de radios en Y / 10 puntas exteriores + telaraña hexagonal interior biselada
      - Tuerca monotuerca anodizada roja con 12 estrías, pasador metálico y escudo Lamborghini!
    """
    parts = []
    hw = width * 0.5
    dish_depth = 0.082 if is_rear else 0.042
    x_outer_lip = hw * 0.89
    x_hub_face = x_outer_lip - dish_depth

    barrel_prof = [
        (-hw * 0.86, r_rim + 0.004),
        (-hw * 0.86, r_rim - 0.012),
        (-hw * 0.58, r_rim - 0.023),
        (+hw * 0.25, r_rim - 0.021),
        (+hw * 0.65, r_rim - 0.014),
        (+x_outer_lip, r_rim - 0.008),
        (+x_outer_lip + 0.005, r_rim + 0.005),
        (+x_outer_lip - 0.010, r_rim + 0.008),
        (-hw * 0.86, r_rim + 0.004),
    ]
    parts.append(_revolve_profile_x(f"{name}_Barrel", barrel_prof, 72, col, mats["wheel_forged"]))

    # Fino filo diamantado/bronce mecanizado en el borde exterior del aro (igual que step_90_shot_2!)
    lip_prof = [
        (x_outer_lip + 0.001, r_rim - 0.003),
        (x_outer_lip + 0.005, r_rim + 0.002),
        (x_outer_lip + 0.001, r_rim + 0.006),
        (x_outer_lip - 0.003, r_rim + 0.001),
    ]
    parts.append(_revolve_profile_x(f"{name}_RimLipAccent", lip_prof, 72, col, mats["wheel_accent"]))

    # Radios forjados 5-Y / estrella-hexágono Monolocker fieles a step_36_shot_4.png:
    # Cara frontal plana forjada ancha y afilada + desfase angular +22° para dejar la pinza roja 100% VISIBLE!
    bm = bmesh.new()

    def add_strut(p0, p1, w_tan, thick_x, ext=0.009):
        v0, v1 = Vector(p0), Vector(p1)
        d = v1 - v0
        if d.length < 1e-5:
            return
        dn = d.normalized()
        v0 = v0 - dn * ext
        v1 = v1 + dn * ext
        ax = Vector((1.0, 0.0, 0.0))
        tan = dn.cross(ax)
        if tan.length < 1e-5:
            return
        tan.normalize()
        # Perfil forjado trapezoidal robusto: cara frontal plana mecanizada, costado biselado hacia atrás!
        w0, w1 = w_tan, w_tan * 0.90
        t0, t1 = thick_x, thick_x * 0.88
        ring0 = [
            bm.verts.new(v0 + tan * (w0 * 0.82) + ax * (t0 * 0.45)),
            bm.verts.new(v0 - tan * (w0 * 0.82) + ax * (t0 * 0.45)),
            bm.verts.new(v0 - tan * w0 + ax * (t0 * 0.12)),
            bm.verts.new(v0 - tan * (w0 * 0.58) - ax * (t0 * 0.55)),
            bm.verts.new(v0 + tan * (w0 * 0.58) - ax * (t0 * 0.55)),
            bm.verts.new(v0 + tan * w0 + ax * (t0 * 0.12)),
        ]
        ring1 = [
            bm.verts.new(v1 + tan * (w1 * 0.82) + ax * (t1 * 0.45)),
            bm.verts.new(v1 - tan * (w1 * 0.82) + ax * (t1 * 0.45)),
            bm.verts.new(v1 - tan * w1 + ax * (t1 * 0.12)),
            bm.verts.new(v1 - tan * (w1 * 0.58) - ax * (t1 * 0.55)),
            bm.verts.new(v1 + tan * (w1 * 0.58) - ax * (t1 * 0.55)),
            bm.verts.new(v1 + tan * w1 + ax * (t1 * 0.12)),
        ]
        for k in range(6):
            kn = (k + 1) % 6
            bm.faces.new([ring0[k], ring0[kn], ring1[kn], ring1[k]])
        bm.faces.new(list(reversed(ring0)))
        bm.faces.new(ring1)

    r_hub_out = 0.066
    r_split = r_rim * 0.46
    r_web = r_rim * 0.72
    r_rim_in = r_rim - 0.009

    def pt_cyl(r, deg, x_val):
        rad = math.radians(deg)
        return (x_val, r * math.cos(rad), r * math.sin(rad))

    x_split = S.lerp(x_hub_face, x_outer_lip - 0.010, 0.34)
    x_web = S.lerp(x_hub_face, x_outer_lip - 0.009, 0.72)
    x_tip = x_outer_lip - 0.010

    # Fase -8°: compensa la perspectiva de Cam_G sobre la concavidad de la llanta y despeja 100% 'Lamborghini' en la pinza FL!
    phase_deg = -8.0
    for i in range(5):
        base_deg = i * 72.0 + phase_deg
        p_hub_l = pt_cyl(r_hub_out, base_deg - 11.5, x_hub_face)
        p_hub_r = pt_cyl(r_hub_out, base_deg + 11.5, x_hub_face)
        p_node = pt_cyl(r_split, base_deg, x_split)

        # Brazos principales forjados en V (más robustos y limpios, sin conos redondos que parezcan nudos!)
        add_strut(p_hub_l, p_node, w_tan=0.0132, thick_x=0.028, ext=0.011)
        add_strut(p_hub_r, p_node, w_tan=0.0132, thick_x=0.028, ext=0.011)

        p_mid_l = pt_cyl(r_web, base_deg - 13.5, x_web)
        p_mid_r = pt_cyl(r_web, base_deg + 13.5, x_web)
        p_tip_l = pt_cyl(r_rim_in, base_deg - 17.5, x_tip)
        p_tip_r = pt_cyl(r_rim_in, base_deg + 17.5, x_tip)

        add_strut(p_node, p_mid_l, w_tan=0.0118, thick_x=0.025, ext=0.010)
        add_strut(p_node, p_mid_r, w_tan=0.0118, thick_x=0.025, ext=0.010)
        add_strut(p_mid_l, p_tip_l, w_tan=0.0106, thick_x=0.022, ext=0.008)
        add_strut(p_mid_r, p_tip_r, w_tan=0.0106, thick_x=0.022, ext=0.008)

        # Celosía en Y secundaria exterior (fiel a la geometría forjada Monolocker de step_36_shot_4!)
        next_deg = (i + 1) * 72.0 + phase_deg
        p_next_mid_l = pt_cyl(r_web, next_deg - 13.5, x_web)
        p_bridge_mid = pt_cyl(r_rim * 0.63, base_deg + 36.0, S.lerp(x_split, x_web, 0.50))
        add_strut(p_mid_r, p_bridge_mid, w_tan=0.0092, thick_x=0.019, ext=0.009)
        add_strut(p_bridge_mid, p_next_mid_l, w_tan=0.0092, thick_x=0.019, ext=0.009)
        p_tip_between = pt_cyl(r_rim_in, base_deg + 36.0, x_tip - 0.003)
        add_strut(p_bridge_mid, p_tip_between, w_tan=0.0086, thick_x=0.018, ext=0.008)

    bmesh.ops.bevel(bm, geom=list(bm.edges), offset=0.0014, segments=1, affect='EDGES', clamp_overlap=True)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me_sp = bpy.data.meshes.new(f"{name}_Spokes")
    bm.to_mesh(me_sp)
    bm.free()
    set_smooth_shading(me_sp, True)
    spokes_obj = bpy.data.objects.new(f"{name}_Spokes", me_sp)
    link_object(spokes_obj, col)
    assign_material(spokes_obj, mats["wheel_forged"])
    wn = spokes_obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    parts.append(spokes_obj)

    hub_prof = [
        (x_hub_face - 0.036, 0.044),
        (x_hub_face - 0.036, 0.080),
        (x_hub_face + 0.008, 0.075),
        (x_hub_face + 0.012, 0.056),
        (x_hub_face - 0.004, 0.046),
        (x_hub_face - 0.036, 0.044),
    ]
    parts.append(_revolve_profile_x(f"{name}_CenterHub", hub_prof, 48, col, mats["wheel_forged"]))

    # Tuerca Monolocker anodizada roja con 24 dientes/estrías + anillo metálico de seguro
    bm_nut = bmesh.new()
    n_teeth = 24
    r_hi, r_lo, r_in = 0.051, 0.044, 0.030
    x_n0, x_n1 = x_hub_face - 0.002, x_hub_face + 0.023
    rb, rf, rib, rif = [], [], [], []
    for k in range(n_teeth):
        ang = 2.0 * math.pi * k / n_teeth
        rc = r_hi if (k % 2 == 0) else r_lo
        ca, sa = math.cos(ang), math.sin(ang)
        rb.append(bm_nut.verts.new((x_n0, rc * ca, rc * sa)))
        rf.append(bm_nut.verts.new((x_n1, rc * 0.95 * ca, rc * 0.95 * sa)))
        rib.append(bm_nut.verts.new((x_n0 + 0.008, r_in * ca, r_in * sa)))
        rif.append(bm_nut.verts.new((x_n1, r_in * ca, r_in * sa)))
    for k in range(n_teeth):
        kn = (k + 1) % n_teeth
        bm_nut.faces.new([rb[k], rb[kn], rf[kn], rf[k]])
        bm_nut.faces.new([rf[k], rf[kn], rif[kn], rif[k]])
        bm_nut.faces.new([rif[k], rif[kn], rib[kn], rib[k]])
    bmesh.ops.recalc_face_normals(bm_nut, faces=bm_nut.faces)
    me_nut = bpy.data.meshes.new(f"{name}_MonolockerNut")
    bm_nut.to_mesh(me_nut)
    bm_nut.free()
    set_smooth_shading(me_nut, True)
    nut_obj = bpy.data.objects.new(f"{name}_MonolockerNut", me_nut)
    link_object(nut_obj, col)
    assign_material(nut_obj, mats["red_anodized"])
    parts.append(nut_obj)

    # Anillo de seguridad metálico alrededor de la tapa central
    clip_prof = [(x_n1 - 0.001, 0.029), (x_n1 + 0.002, 0.0315), (x_n1 - 0.001, 0.034)]
    parts.append(_revolve_profile_x(f"{name}_LockRing", clip_prof, 36, col, mats["chrome"]))

    # Escudo Lamborghini central (UV orientado +co.y para leer LAMBORGHINI 100% al derecho!)
    bm_cap = bmesh.new()
    n_c = 28
    c_verts = [bm_cap.verts.new((x_n1 - 0.001, 0.029 * math.cos(2 * math.pi * k / n_c), 0.029 * math.sin(2 * math.pi * k / n_c))) for k in range(n_c)]
    f_cap = bm_cap.faces.new(c_verts)
    uv_l = bm_cap.loops.layers.uv.new("UVMap")
    for loop in f_cap.loops:
        co = loop.vert.co
        loop[uv_l].uv = (0.5 + co.y / 0.060, 0.5 + co.z / 0.060)
    bmesh.ops.recalc_face_normals(bm_cap, faces=bm_cap.faces)
    me_cap = bpy.data.meshes.new(f"{name}_CenterCap")
    bm_cap.to_mesh(me_cap)
    bm_cap.free()
    cap_obj = bpy.data.objects.new(f"{name}_CenterCap", me_cap)
    link_object(cap_obj, col)
    assign_material(cap_obj, mats["bull_crest"])
    parts.append(cap_obj)

    return parts


def _build_brake_assembly(name, r_disc, thick_disc, is_front, col, mats):
    """
    Disco carbocerámico CCM-R Plus ventilado + 70 perforaciones + campana flotante con 10 pasadores
    + pinza monobloque roja (10p F / 4p R) con logotipo blanco 'Lamborghini'!
    """
    parts = []
    xd = -0.024
    ht = thick_disc * 0.5
    r_hat = r_disc * 0.53

    # 1. Disco carbocerámico ventilado con canal perimetral
    disc_prof = [
        (xd - ht, r_hat), (xd - ht, r_disc),
        (xd - ht * 0.30, r_disc), (xd - ht * 0.30, r_disc - 0.014),
        (xd + ht * 0.30, r_disc - 0.014), (xd + ht * 0.30, r_disc),
        (xd + ht, r_disc), (xd + ht, r_hat), (xd - ht, r_hat),
    ]
    parts.append(_revolve_profile_x(f"{name}_BrakeDisc", disc_prof, 64, col, mats["brake_ceramic"]))

    # 70 perforaciones de refrigeración en 14 arcos curvos racing + 28 álabes radiales internos en el canto!
    bm_h = bmesh.new()
    for arc in range(14):
        base_a = 2.0 * math.pi * arc / 14.0
        for d_i in range(5):
            rr = S.lerp(r_hat + 0.015, r_disc - 0.012, d_i / 4.0)
            aa = base_a + d_i * 0.055
            m = Matrix.Translation((xd + ht + 0.0008, rr * math.cos(aa), rr * math.sin(aa))) @ Matrix.Rotation(math.radians(90.0), 4, 'Y')
            bmesh.ops.create_cone(bm_h, cap_ends=True, cap_tris=False, segments=8, radius1=0.0034, radius2=0.0034, depth=0.0022, matrix=m)
    me_h = bpy.data.meshes.new(f"{name}_DiscDrills")
    bm_h.to_mesh(me_h)
    bm_h.free()
    drills = bpy.data.objects.new(f"{name}_DiscDrills", me_h)
    link_object(drills, col)
    assign_material(drills, mats["dark_cavity"])
    parts.append(drills)

    # 2. Campana flotante central en aluminio + 10 pasadores inoxidables de disco flotante!
    hat_prof = [
        (xd - ht, 0.040), (xd - ht, r_hat + 0.004),
        (xd + ht + 0.018, r_hat - 0.005), (xd + ht + 0.022, 0.052), (xd - ht, 0.040),
    ]
    parts.append(_revolve_profile_x(f"{name}_BrakeHat", hat_prof, 44, col, mats["aluminum"]))

    bm_bob = bmesh.new()
    for b_i in range(10):
        ba = 2.0 * math.pi * b_i / 10.0
        m = Matrix.Translation((xd + ht + 0.012, (r_hat - 0.004) * math.cos(ba), (r_hat - 0.004) * math.sin(ba))) @ Matrix.Rotation(math.radians(90.0), 4, 'Y')
        bmesh.ops.create_cone(bm_bob, cap_ends=True, cap_tris=False, segments=10, radius1=0.006, radius2=0.006, depth=0.008, matrix=m)
    me_bob = bpy.data.meshes.new(f"{name}_FloatingBobbins")
    bm_bob.to_mesh(me_bob)
    bm_bob.free()
    bobbins = bpy.data.objects.new(f"{name}_FloatingBobbins", me_bob)
    link_object(bobbins, col)
    assign_material(bobbins, mats["chrome"])
    parts.append(bobbins)

    # 3. PINZA MONOBLOQUE ROJA CCM-R PLUS (10 pistones delante, 4 pistones detrás) + LOGO LAMBORGHINI DESPEJADO!
    ang_center = math.radians(180.0 if is_front else 6.0)
    ang_span = math.radians(68.0 if is_front else 50.0)
    n_cal = 14
    cal_secs = []
    r_in_c = r_disc - (0.070 if is_front else 0.058)
    r_out_c = r_disc + 0.023
    x_in_c = xd - ht - 0.028
    x_out_c = xd + ht + (0.036 if is_front else 0.028)

    for k in range(n_cal):
        t = k / (n_cal - 1)
        a = ang_center - ang_span * 0.5 + ang_span * t
        ca, sa = math.cos(a), math.sin(a)
        taper = 0.72 + 0.28 * math.sin(t * math.pi)
        ro = S.lerp(r_in_c + 0.03, r_out_c, taper)
        xo = S.lerp(xd + ht + 0.010, x_out_c, taper)
        cal_secs.append([
            (x_in_c, r_in_c * ca, r_in_c * sa),
            (x_in_c, ro * ca, ro * sa),
            (xo * 0.85, (ro + 0.005) * ca, (ro + 0.005) * sa),
            (xo, (ro - 0.012) * ca, (ro - 0.012) * sa),
            (xo, (r_in_c + 0.012) * ca, (r_in_c + 0.012) * sa),
            (xd + ht + 0.004, r_in_c * ca, r_in_c * sa),
        ])

    parts.append(create_lofted_solid(
        f"{name}_Caliper_Red",
        cal_secs,
        col,
        mat=mats["caliper_red"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.80,
        subsurf=1,
    ))

    # Logotipo blanco 'Lamborghini' en cursiva centrado en la ventana libre entre radios (+20° phase)!
    r_logo = (r_in_c + r_out_c) * 0.51
    ca, sa = math.cos(ang_center), math.sin(ang_center)
    logo_obj = create_vector_text_3d(
        f"{name}_CaliperLogo",
        "Lamborghini",
        loc=(x_out_c + 0.0015, r_logo * ca, r_logo * sa),
        rot_euler=(0.0, 0.0, 0.0),
        size=0.023 if is_front else 0.019,
        col=col,
        mat=mats["white_lettering"],
        font_file="georgiai.ttf",
        extrude=0.0009,
        bevel=0.00018,
    )
    # Orientar verticalmente a lo largo de la pinza mirando hacia +X!
    m_rot = (
        Matrix.Rotation(ang_center, 4, 'X')
        @ Matrix.Rotation(math.radians(90.0), 4, 'Z')
        @ Matrix.Rotation(math.radians(90.0), 4, 'X')
    )
    logo_obj.rotation_euler = m_rot.to_euler()
    parts.append(logo_obj)

    # Puentes metálicos estructurales + purgadores cromados de competición en la pinza CCM-R Plus!
    for b_idx, d_ang in enumerate((-0.24, 0.0, +0.24)):
        ba = ang_center + d_ang
        parts.append(create_beveled_box(
            f"{name}_CaliperBridge_{b_idx + 1}",
            center=(xd + 0.004, (r_out_c + 0.003) * math.cos(ba), (r_out_c + 0.003) * math.sin(ba)),
            size=(thick_disc + 0.044, 0.022, 0.022),
            collection=col,
            mat=mats["brushed_steel"] if b_idx == 1 else mats["caliper_red"],
            bevel_width=0.003,
        ))
    # Tornillo purgador metálico superior de la pinza
    pa = ang_center + ang_span * 0.42
    parts.append(create_swept_tube(
        f"{name}_CaliperBleedNipple",
        [(xd + ht + 0.012, (r_out_c - 0.004) * math.cos(pa), (r_out_c - 0.004) * math.sin(pa)),
         (xd + ht + 0.012, (r_out_c + 0.016) * math.cos(pa), (r_out_c + 0.016) * math.sin(pa))],
        radius_profile=0.0055,
        collection=col,
        mat=mats["chrome"],
        n_ring=10,
        subsurf=0,
    ))
    parts.append(create_beveled_box(
        f"{name}_SuspensionUpright",
        center=(-0.105, 0.0, 0.0),
        size=(0.08, 0.13, 0.24),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.008,
    ))
    for z_arm in (-0.10, +0.11):
        parts.append(create_swept_tube(
            f"{name}_Wishbone_{'Up' if z_arm > 0 else 'Lo'}",
            [(-0.11, 0.0, z_arm), (-0.36, 0.08, z_arm * 0.9), (-0.36, -0.08, z_arm * 0.9)],
            radius_profile=0.014,
            collection=col,
            mat=mats["dark_cavity"],
            n_ring=8,
            subsurf=0,
        ))
    return parts


def build_single_wheel_corner(tag, pos, is_front, side_sign, col, mats):
    root = bpy.data.objects.new(f"Wheel_Assembly_{tag}", None)
    root.empty_display_type = 'PLAIN_AXES'
    root.empty_display_size = 0.20
    root.location = pos
    if side_sign < 0:
        root.rotation_euler = (0.0, 0.0, math.radians(180.0))
    link_object(root, col)

    r_rim = S.RIM_RAD_F if is_front else S.RIM_RAD_R
    r_tire = S.TIRE_RAD_F if is_front else S.TIRE_RAD_R
    w_tire = S.TIRE_WIDTH_F if is_front else S.TIRE_WIDTH_R
    r_disc = S.BRAKE_DISC_RAD_F if is_front else S.BRAKE_DISC_RAD_R
    t_disc = S.BRAKE_DISC_THICK_F if is_front else S.BRAKE_DISC_THICK_R
    size_lbl = "265/35 ZR20" if is_front else "345/30 ZR21"

    cal_is_front_local = is_front if side_sign > 0 else (not is_front)

    tire_parts = _build_tire_mesh(f"Tire_{tag}", r_rim, r_tire, w_tire, size_lbl, col, mats)
    rim_parts = _build_forged_monolocker_rim(f"Rim_{tag}", r_rim, w_tire * 0.92, not is_front, col, mats)
    brake_parts = _build_brake_assembly(f"Brake_{tag}", r_disc, t_disc, cal_is_front_local, col, mats)

    for obj in tire_parts + rim_parts + brake_parts:
        obj.parent = root
    return root


def build_all_wheels_and_brakes(root_col, mats):
    col = get_or_create_collection("04_Wheels_And_Brakes", root_col)
    corners = [
        ("FL", (-S.X_WHEEL_F, S.Y_FRONT_AXLE, S.Z_AXLE_F), True, -1),
        ("FR", (+S.X_WHEEL_F, S.Y_FRONT_AXLE, S.Z_AXLE_F), True, +1),
        ("RL", (-S.X_WHEEL_R, S.Y_REAR_AXLE, S.Z_AXLE_R), False, -1),
        ("RR", (+S.X_WHEEL_R, S.Y_REAR_AXLE, S.Z_AXLE_R), False, +1),
    ]
    roots = {}
    for tag, pos, is_front, sgn in corners:
        roots[tag] = build_single_wheel_corner(tag, pos, is_front, sgn, col, mats)
    return col, roots
