# -*- coding: utf-8 -*-
"""
wheels_brakes.py — Llantas forjadas 3D-Superlight Dromos (20x9.5J F / 21x12J R)
construidas como UNA SOLA MALLA CONTINUA MANIFOLD (buje + 10 radios dobles finos
en 5 clusters Y + aro completo soldados vertice a vertice), neumaticos Bridgestone
Potenza Race R con bombeo real de flanco + 1 sola malla decal UV por rueda (0 FONT!)
y frenos carboceramicos CCM-R Plus (420/410 mm) con pinzas rojas y texto Lamborghini
NUNCA espejado en las 4 ruedas (Fase 4).

Garantias QA:
  - 0 objetos FONT en toda la coleccion 04_Wheels_Brakes!
  - 0 aristas no-manifold, 0 caras degeneradas, 0 normales invertidas en las 4 ruedas
  - Radios continuos desde el buje hasta el aro exterior sin segmentos flotantes ni huecos
  - Orientacion UV verificada matematicamente (u = v x n_out) en FL, FR, RL y RR
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    link_object,
    assign_material,
    set_smooth_shading,
    ensure_solid_outward,
    clean_bmesh,
    assign_box_uvs,
    create_lofted_solid,
    create_swept_tube,
    create_beveled_box,
    create_decal_slab,
)


def _oriented_decal_corners(center, n_out, v_up, half_w, half_h):
    """
    Calcula [BL, BR, TR, TL] garantizando matematicamente que el texto NUNCA se vea espejado
    al mirarlo desde fuera en direccion -n_out (regla u = v_up x n_out => u x v = +n_out).
    """
    n = Vector(n_out).normalized()
    v = Vector(v_up).normalized()
    u = v.cross(n).normalized()
    v = n.cross(u).normalized()
    c = Vector(center)
    return [
        c - u * half_w - v * half_h,
        c + u * half_w - v * half_h,
        c + u * half_w + v * half_h,
        c - u * half_w + v * half_h,
    ]


# =============================================================================
# 1. LLANTA FORJADA 3D-SUPERLIGHT DROMOS — UNA SOLA MALLA CONTINUA MANIFOLD!
# =============================================================================
def _build_dromos_forged_wheel_single_mesh(name, side, wheel_center, rim_rad, rim_w, dish_depth, col, mat):
    """
    Construye la llanta forjada 3D-Superlight Dromos completa (aro exterior + aro interior +
    5 clusters de radios dobles finos en Y + puente de horquilla + collarin del buje central)
    como UNA SOLA MALLA SOLIDA CONTINUA 100% MANIFOLD con todos los vertices soldados.

    Topologia por sector de 72 deg (repetida x5 y soldada en 360 deg):
      - Anillo del aro (60 divisiones = 12 por sector de 72 deg)
      - 2 radios finos continuos por sector (10 radios en total) anclados directamente a pares
        de vertices consecutivos del aro y del buje central, con puente curvo interior en Y
        a r = 0.56..0.62 * rim_rad formando los 5 petalos caracteristicos de ae_track_04.jpg!
      - Profundidad concava real (dish) del aro hacia el buje + barril interior completo!
    """
    bm = bmesh.new()
    cl = bm.edges.layers.float.new("crease_edge")

    cx, cy, cz = wheel_center
    # Eje local de la rueda: x_loc = 0 es el plano exterior de la llanta, x_loc < 0 entra hacia el coche!
    # Para convertir a mundo: x_world = cx + side * (rim_w * 0.5 + x_loc)
    x_face_world = cx + side * (rim_w * 0.5 - 0.012)

    def to_world(x_inward, r, theta):
        # x_inward >= 0 entra hacia el coche (hacia X=0)
        return Vector((
            x_face_world - side * x_inward,
            cy + r * math.cos(theta),
            cz + r * math.sin(theta),
        ))

    n_sectors = 5
    sec_ang = 2.0 * math.pi / n_sectors  # 72 deg
    n_per_sec = 12                        # 60 segmentos alrededor del aro -> circulo impecable!
    n_tot = n_sectors * n_per_sec         # 60

    r_outer = rim_rad + 0.008            # Pestana exterior del aro
    r_lip_in = rim_rad - 0.014           # Cara interior del labio exterior donde nacen los 10 radios
    r_hub_out = rim_rad * 0.315          # Collar exterior del buje monotuerca
    r_hub_in = rim_rad * 0.215           # Orificio central del buje (donde encaja la tuerca roja)

    # -------------------------------------------------------------------------
    # A. CONSTRUCCION DEL PERFIL DEL ARO + BARRIL COMPLETO (solido cerrado de 60 segmentos)
    #    y simultaneamente reservamos los vertices del labio interior r_lip_in donde se sueldan
    #    los 10 radios dobles finos!
    # -------------------------------------------------------------------------
    # Perfil radial-axial del barril (seccion cerrada de 10 puntos por cada uno de los 60 angulos):
    # Indices en el anillo de seccion:
    #   0: labio exterior frente (0.0, r_outer)
    #   1: labio interior frente (0.006, r_lip_in)   <-- CARA FRONTAL DE UNION CON RADIOS!
    #   2: hombro interno frente (0.028, r_lip_in)   <-- CARA TRASERA DE UNION CON RADIOS!
    #   3: drop-center barril (0.065, r_lip_in - 0.012)
    #   4: barril interior fondo (rim_w - 0.025, r_lip_in - 0.010)
    #   5: pestana interior atras (rim_w - 0.008, r_outer - 0.002)
    #   6: borde exterior atras (rim_w, r_outer)
    #   7: asiento neumatico atras (rim_w - 0.018, r_outer - 0.009)
    #   8: asiento neumatico medio (rim_w * 0.5, r_outer - 0.014)
    #   9: asiento neumatico frente (0.016, r_outer - 0.006)
    barrel_prof = [
        (0.000, r_outer),
        (0.006, r_lip_in),
        (0.028, r_lip_in),
        (0.068, r_lip_in - 0.012),
        (rim_w - 0.026, r_lip_in - 0.010),
        (rim_w - 0.006, r_outer - 0.002),
        (rim_w, r_outer),
        (rim_w - 0.018, r_outer - 0.009),
        (rim_w * 0.50, r_outer - 0.014),
        (0.016, r_outer - 0.006),
    ]
    n_bp = len(barrel_prof)
    barrel_rings = []
    for k in range(n_tot):
        th = 2.0 * math.pi * k / n_tot
        ring = [bm.verts.new(to_world(xi, rr, th)) for (xi, rr) in barrel_prof]
        barrel_rings.append(ring)

    # Indices angulares (dentro de cada sector 0..11) donde se sueldan los 2 radios en Y al aro!
    # En un sector de 12 segmentos (6 deg cada uno):
    #   Radio A (brazo izquierdo del Y): se suelda al aro en segmento j = 2 (12..18 deg) -> vertices 2 y 3
    #   Radio B (brazo derecho del Y):   se suelda al aro en segmento j = 9 (54..60 deg) -> vertices 9 y 10
    #   (Separacion entre brazos del mismo cluster = 42 deg en el aro, y entre clusters vecinos = 30 deg -> fiel a ae_track_04.jpg!)
    spoke_rim_slots = set()
    for s in range(n_sectors):
        spoke_rim_slots.add(s * n_per_sec + 2)
        spoke_rim_slots.add(s * n_per_sec + 9)

    # Caras del barril: omitimos la cara interior (1->2) en los 10 slots donde se sueldan los radios!
    for k in range(n_tot):
        kn = (k + 1) % n_tot
        for p in range(n_bp):
            pn = (p + 1) % n_bp
            if p == 1 and k in spoke_rim_slots:
                continue  # Abertura exacta de 4 vertices donde entra el radio soldado!
            quad = [barrel_rings[k][p], barrel_rings[kn][p], barrel_rings[kn][pn], barrel_rings[k][pn]]
            bm.faces.new(quad)

    # -------------------------------------------------------------------------
    # B. COLLARIN DEL BUJE CENTRAL MONOTUERCA (60 divisiones, soldado a los 10 radios!)
    #    Perfil axial del buje (4 puntos por angulo):
    #      0: frente exterior (dish_depth, r_hub_out)          <-- UNION FRONTAL CON RADIOS!
    #      1: frente interior (dish_depth + 0.008, r_hub_in)
    #      2: trasero interior (dish_depth + 0.044, r_hub_in)
    #      3: trasero exterior (dish_depth + 0.036, r_hub_out) <-- UNION TRASERA CON RADIOS!
    # -------------------------------------------------------------------------
    hub_prof = [
        (dish_depth, r_hub_out),
        (dish_depth + 0.008, r_hub_in),
        (dish_depth + 0.044, r_hub_in),
        (dish_depth + 0.036, r_hub_out),
    ]
    hub_rings = []
    for k in range(n_tot):
        th = 2.0 * math.pi * k / n_tot
        hub_rings.append([bm.verts.new(to_world(xi, rr, th)) for (xi, rr) in hub_prof])

    # Slots en el buje donde se sueldan los 2 brazos de cada cluster Y (convergen hacia el centro del sector!):
    #   Radio A: segmento j = 4 (24..30 deg)
    #   Radio B: segmento j = 7 (42..48 deg)
    spoke_hub_slots = set()
    for s in range(n_sectors):
        spoke_hub_slots.add(s * n_per_sec + 4)
        spoke_hub_slots.add(s * n_per_sec + 7)

    for k in range(n_tot):
        kn = (k + 1) % n_tot
        for p in range(4):
            pn = (p + 1) % 4
            if p == 3 and k in spoke_hub_slots:
                continue  # Abertura exacta de 4 vertices (3->0) en el exterior del buje donde entra el radio!
            quad = [hub_rings[k][p], hub_rings[kn][p], hub_rings[kn][pn], hub_rings[k][pn]]
            bm.faces.new(quad)

    # -------------------------------------------------------------------------
    # C. 10 RADIOS FORJADOS FINOS Y CONTINUOS SOLDADOS DE BUJE A ARO + 5 PUENTES DE PETALO EN Y!
    #    Cada radio es un tubo cuadrangular esculpido de 5 estaciones radiales cuyos extremos
    #    comparten EXACTAMENTE los 4 vertices de la abertura del buje y los 4 vertices del aro!
    #    En la estacion radial intermedia (m = 2, r ~ 0.58 * rim_rad), un puente transversal
    #    esculpido une los dos brazos del mismo cluster formando la elegante "Y" / petalo Dromos!
    # -------------------------------------------------------------------------
    for s in range(n_sectors):
        base = s * n_per_sec
        # Dos radios por sector: brazo A (left) y brazo B (right)
        # (slot_hub, slot_rim, arm_sign)
        arm_chains = []
        for slot_h, slot_r, sgn in [(base + 4, base + 2, -1), (base + 7, base + 9, +1)]:
            sh_n = (slot_h + 1) % n_tot
            sr_n = (slot_r + 1) % n_tot

            # Anillo 0 (exactamente los 4 vertices de la abertura en el collar del buje!)
            # Orden consistente alrededor de la seccion del radio: [frente_lo, frente_hi, atras_hi, atras_lo]
            ring_hub = [
                hub_rings[slot_h][0],
                hub_rings[sh_n][0],
                hub_rings[sh_n][3],
                hub_rings[slot_h][3],
            ]
            # Anillo final (exactamente los 4 vertices de la abertura en el labio del aro!)
            ring_rim = [
                barrel_rings[slot_r][1],
                barrel_rings[sr_n][1],
                barrel_rings[sr_n][2],
                barrel_rings[slot_r][2],
            ]

            # 3 estaciones intermedias suaves trazando la curva Dromos en S / Y (ae_track_04.jpg!)
            th_h0 = 2.0 * math.pi * slot_h / n_tot
            th_h1 = 2.0 * math.pi * sh_n / n_tot
            th_r0 = 2.0 * math.pi * slot_r / n_tot
            th_r1 = 2.0 * math.pi * sr_n / n_tot
            th_hc = 0.5 * (th_h0 + th_h1)
            th_rc = 0.5 * (th_r0 + th_r1)
            if th_h1 < th_h0:
                th_hc = th_h0 + math.pi / n_tot
            if th_r1 < th_r0:
                th_rc = th_r0 + math.pi / n_tot

            mid_rings = []
            # Curva radial con cintura elegante en t=0.38 (cerca del puente Y) y apertura fina al aro!
            for t_r, dth_curve, w_rad in [
                (0.24, -sgn * 0.030, 0.0085),
                (0.46, -sgn * 0.042, 0.0072),   # Estacion del puente en Y (r ~ 0.62 * rim_rad)
                (0.74, +sgn * 0.012, 0.0068),
            ]:
                r_m = S.lerp(r_hub_out, r_lip_in, t_r)
                # Angulo interpolado + curva organica Dromos
                th_c = S.lerp(th_hc, th_rc, t_r ** 1.15) + dth_curve
                half_da = w_rad / max(r_m, 0.05)
                x_f = S.lerp(dish_depth, 0.006, t_r ** 0.85)
                x_b = S.lerp(dish_depth + 0.034, 0.028, t_r ** 0.85)
                ring_m = [
                    bm.verts.new(to_world(x_f, r_m, th_c - half_da)),
                    bm.verts.new(to_world(x_f, r_m, th_c + half_da)),
                    bm.verts.new(to_world(x_b, r_m, th_c + half_da)),
                    bm.verts.new(to_world(x_b, r_m, th_c - half_da)),
                ]
                mid_rings.append(ring_m)

            chain = [ring_hub] + mid_rings + [ring_rim]
            arm_chains.append(chain)

        # Conectar las caras longitudinales de ambos brazos (A y B), dejando 1 cara lateral abierta
        # en el segmento m=1..2 del lado interior entre A y B para soldar el puente en Y!
        for arm_idx, chain in enumerate(arm_chains):
            for m in range(len(chain) - 1):
                r0, r1 = chain[m], chain[m + 1]
                for p in range(4):
                    pn = (p + 1) % 4
                    # Cara interior del brazo A mirando hacia brazo B es p=1 (vert 1->2);
                    # Cara interior del brazo B mirando hacia brazo A es p=3 (vert 3->0)!
                    if m == 1 and ((arm_idx == 0 and p == 1) or (arm_idx == 1 and p == 3)):
                        continue  # Abertura exacta de 4 vertices donde se suelda el puente en Y!
                    bm.faces.new([r0[p], r1[p], r1[pn], r0[pn]])

        # Soldar el puente curvo interior en "Y" entre el brazo A (cara p=1 en m=1..2) y el brazo B (cara p=3 en m=1..2)!
        # Abertura en brazo A: [A[1][1], A[2][1], A[2][2], A[1][2]]
        # Abertura en brazo B: [B[1][0], B[2][0], B[2][3], B[1][3]]
        a1, a2 = arm_chains[0][1], arm_chains[0][2]
        b1, b2 = arm_chains[1][1], arm_chains[1][2]
        loop_a = [a1[1], a2[1], a2[2], a1[2]]
        loop_b = [b1[0], b2[0], b2[3], b1[3]]
        # Anillo intermedio del puente ligeramente retrasado hacia el centro del petalo para arco elegante
        loop_mid = []
        for va, vb in zip(loop_a, loop_b):
            pm = (va.co + vb.co) * 0.5
            # Desplazar suavemente hacia adentro en radio (~6 mm) para crear el arco suave del petalo Dromos
            rad_v = Vector((0.0, pm.y - cy, pm.z - cz))
            if rad_v.length > 1e-4:
                pm -= rad_v.normalized() * 0.008
            loop_mid.append(bm.verts.new(pm))

        for l0, l1 in [(loop_a, loop_mid), (loop_mid, loop_b)]:
            for p in range(4):
                pn = (p + 1) % 4
                bm.faces.new([l0[p], l1[p], l1[pn], l0[pn]])

    # Marcar creases sutiles en labios del aro y cara frontal de radios para filo CNC mecanizado Dromos!
    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        c_mid = (e.verts[0].co + e.verts[1].co) * 0.5
        r_e = math.hypot(c_mid.y - cy, c_mid.z - cz)
        if r_e > rim_rad - 0.004 or r_e < r_hub_in + 0.006:
            e[cl] = 0.78
        elif abs(e.verts[0].co.x - e.verts[1].co.x) < 0.004 and r_hub_out < r_e < r_lip_in:
            e[cl] = 0.58

    clean_bmesh(bm, merge_dist=0.0002, min_area=1e-8)
    ensure_solid_outward(bm)
    assign_box_uvs(bm, scale=2.0)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    link_object(obj, col)
    assign_material(obj, mat)
    smod = obj.modifiers.new("Subsurf", 'SUBSURF')
    smod.levels = 1
    smod.render_levels = 1
    wn = obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    return obj


# =============================================================================
# 2. NEUMATICO BRIDGESTONE POTENZA RACE R CON BOMBEO DE FLANCO + 1 DECAL UV (0 FONT!)
# =============================================================================
def _build_bulged_tire_and_decal(tag, side, wheel_center, rim_rad, tire_rad, tire_w, col, mats):
    """
    Construye:
      1) Neumatico cerrado 100% manifold (72 x 26) con bombeo real de flanco (+11 mm),
         3 surcos longitudinales reales de banda de rodadura y parche plano de apoyo en Z=0.000!
      2) UNA sola malla anular estanca UV-mapeada en el flanco exterior para el rotulado
         Bridgestone Potenza Race R (0 objetos FONT!).
    """
    cx, cy, cz = wheel_center
    hw = tire_w * 0.5
    bulge = 0.011
    r_bead = rim_rad - 0.004
    r_shld = tire_rad - 0.014
    r_mid = S.lerp(r_bead, r_shld, 0.52)

    prof = [
        (+hw - 0.008, r_bead),
        (+hw + bulge * 0.45, S.lerp(r_bead, r_mid, 0.45)),
        (+hw + bulge, r_mid),
        (+hw + bulge * 0.65, S.lerp(r_mid, r_shld, 0.58)),
        (+hw - 0.005, r_shld),
        (+hw - 0.022, tire_rad),
        (+hw * 0.46 + 0.008, tire_rad),
        (+hw * 0.46 + 0.005, tire_rad - 0.0065),
        (+hw * 0.46 - 0.005, tire_rad - 0.0065),
        (+hw * 0.46 - 0.008, tire_rad),
        (+0.008, tire_rad),
        (+0.005, tire_rad - 0.0065),
        (-0.005, tire_rad - 0.0065),
        (-0.008, tire_rad),
        (-hw * 0.46 + 0.008, tire_rad),
        (-hw * 0.46 + 0.005, tire_rad - 0.0065),
        (-hw * 0.46 - 0.005, tire_rad - 0.0065),
        (-hw * 0.46 - 0.008, tire_rad),
        (-hw + 0.022, tire_rad),
        (-hw + 0.005, r_shld),
        (-hw - bulge * 0.65, S.lerp(r_mid, r_shld, 0.58)),
        (-hw - bulge, r_mid),
        (-hw - bulge * 0.45, S.lerp(r_bead, r_mid, 0.45)),
        (-hw + 0.008, r_bead),
        (-hw + 0.024, r_bead + 0.012),
        (+hw - 0.024, r_bead + 0.012),
    ]

    n_seg = 72
    n_p = len(prof)
    bm = bmesh.new()
    uv_layer = bm.loops.layers.uv.new("UVMap")
    rings = []
    for k in range(n_seg):
        th = 2.0 * math.pi * k / n_seg
        ct, st = math.cos(th), math.sin(th)
        ring = []
        for (xl, rr) in prof:
            wx = cx + side * xl
            wy = cy + rr * ct
            wz = max(0.0, cz + rr * st)
            ring.append(bm.verts.new((wx, wy, wz)))
        rings.append(ring)

    for k in range(n_seg):
        kn = (k + 1) % n_seg
        for p in range(n_p):
            pn = (p + 1) % n_p
            f = bm.faces.new([rings[k][p], rings[kn][p], rings[kn][pn], rings[k][pn]])
            for loop in f.loops:
                vco = loop.vert.co
                ang = math.atan2(vco.z - cz, vco.y - cy)
                loop[uv_layer].uv = (ang / (2.0 * math.pi) * 6.0, (vco.x - cx) * 4.0)

    clean_bmesh(bm, merge_dist=0.0002, min_area=1e-8)
    ensure_solid_outward(bm)

    me = bpy.data.meshes.new(f"Tire_{tag}")
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)
    tire_obj = bpy.data.objects.new(f"Tire_{tag}", me)
    link_object(tire_obj, col)
    assign_material(tire_obj, mats["rubber_tire"])
    wn = tire_obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True

    # ANILLO DECAL UNICO DEL FLANCO EXTERIOR (1 sola malla estanca por rueda, 0 FONT!)
    bm_d = bmesh.new()
    uv_d = bm_d.loops.layers.uv.new("UVMap")
    r_d0 = rim_rad + 0.012
    r_d1 = tire_rad - 0.016
    n_d = 64
    front_in, front_out, back_in, back_out = [], [], [], []
    for k in range(n_d):
        th = 2.0 * math.pi * k / n_d
        ct, st = math.cos(th), math.sin(th)
        x_in_f = cx + side * (hw + bulge * 0.58 + 0.0014)
        x_out_f = cx + side * (hw + bulge * 0.62 + 0.0014)
        x_in_b = x_in_f - side * 0.0020
        x_out_b = x_out_f - side * 0.0020
        z_in = max(0.002, cz + r_d0 * st)
        z_out = max(0.002, cz + r_d1 * st)
        front_in.append(bm_d.verts.new((x_in_f, cy + r_d0 * ct, z_in)))
        front_out.append(bm_d.verts.new((x_out_f, cy + r_d1 * ct, z_out)))
        back_in.append(bm_d.verts.new((x_in_b, cy + r_d0 * ct, z_in)))
        back_out.append(bm_d.verts.new((x_out_b, cy + r_d1 * ct, z_out)))

    for k in range(n_d):
        kn = (k + 1) % n_d
        f_ext = bm_d.faces.new([front_in[k], front_out[k], front_out[kn], front_in[kn]])
        bm_d.faces.new([back_in[k], back_in[kn], back_out[kn], back_out[k]])
        bm_d.faces.new([front_out[k], back_out[k], back_out[kn], front_out[kn]])
        bm_d.faces.new([front_in[k], front_in[kn], back_in[kn], back_in[k]])
        for loop in f_ext.loops:
            co = loop.vert.co
            u = 0.5 + side * (co.y - cy) / (2.0 * r_d1)
            v = 0.5 + (co.z - cz) / (2.0 * r_d1)
            loop[uv_d].uv = (u, v)

    clean_bmesh(bm_d, merge_dist=0.0001, min_area=1e-8)
    ensure_solid_outward(bm_d)
    me_d = bpy.data.meshes.new(f"Tire_SidewallDecal_{tag}")
    bm_d.to_mesh(me_d)
    bm_d.free()
    set_smooth_shading(me_d, True)
    dec_obj = bpy.data.objects.new(f"Tire_SidewallDecal_{tag}", me_d)
    link_object(dec_obj, col)
    assign_material(dec_obj, mats["tire_lettering"])

    return tire_obj, dec_obj


# =============================================================================
# 3. MONOTUERCA ROJA + ESCUDO CIRCULAR BULL CREST + FRENOS CCM-R PLUS (TEXTO NUNCA ESPEJADO!)
# =============================================================================
def _build_centerlock_and_ccmr_brakes(tag, side, is_front, wheel_center, rim_rad, rim_w, dish_depth, col, mats):
    cx, cy, cz = wheel_center
    x_hub_face = cx + side * (rim_w * 0.5 - 0.012 - dish_depth)

    r_red = rim_rad * 0.210
    ring_pts = [
        (x_hub_face - side * 0.004, cy + r_red * math.cos(a), cz + r_red * math.sin(a))
        for a in np.linspace(0.0, 2.0 * math.pi, 32, endpoint=False)
    ]
    create_swept_tube(
        f"Rim_CenterLockRedRing_{tag}",
        ring_pts,
        radius_profile=0.0085,
        collection=col,
        mat=mats["red_anodized"],
        n_ring=10,
        closed_loop=True,
        subsurf=0,
    )

    create_swept_tube(
        f"Rim_CenterLockNut_{tag}",
        [(x_hub_face - side * 0.032, cy, cz), (x_hub_face + side * 0.004, cy, cz)],
        radius_profile=[rim_rad * 0.175, rim_rad * 0.155],
        collection=col,
        mat=mats["wheel_forged"],
        n_ring=12,
        cap_ends=True,
        subsurf=0,
    )

    # Tapa central CIRCULAR biselada con escudo del toro SIEMPRE derecho y NO espejado (0 caja cuadrada!)
    bm_cap = bmesh.new()
    uv_cap = bm_cap.loops.layers.uv.new("UVMap")
    r_cap = rim_rad * 0.145
    n_c = 24
    f_ring, b_ring = [], []
    for k in range(n_c):
        a = 2.0 * math.pi * k / n_c
        dy, dz = r_cap * math.cos(a), r_cap * math.sin(a)
        f_ring.append(bm_cap.verts.new((x_hub_face + side * 0.0065, cy + dy, cz + dz)))
        b_ring.append(bm_cap.verts.new((x_hub_face + side * 0.0020, cy + dy * 1.03, cz + dz * 1.03)))
    f_front = bm_cap.faces.new(f_ring if side > 0 else list(reversed(f_ring)))
    bm_cap.faces.new(list(reversed(b_ring)) if side > 0 else b_ring)
    for k in range(n_c):
        kn = (k + 1) % n_c
        bm_cap.faces.new([f_ring[k], b_ring[k], b_ring[kn], f_ring[kn]])
    clean_bmesh(bm_cap, merge_dist=0.0001, min_area=1e-8)
    ensure_solid_outward(bm_cap)
    for f in bm_cap.faces:
        for loop in f.loops:
            co = loop.vert.co
            u = 0.5 + side * (co.y - cy) / (2.0 * r_cap)
            v = 0.5 + (co.z - cz) / (2.0 * r_cap)
            loop[uv_cap].uv = (u, v)
    me_cap = bpy.data.meshes.new(f"Rim_CenterCapCrest_{tag}")
    bm_cap.to_mesh(me_cap)
    bm_cap.free()
    set_smooth_shading(me_cap, True)
    obj_cap = bpy.data.objects.new(f"Rim_CenterCapCrest_{tag}", me_cap)
    link_object(obj_cap, col)
    assign_material(obj_cap, mats["bull_crest"])

    # 3.2 DISCO CARBOCERAMICO CCM-R PLUS (420x40 mm delante / 410x32 mm detras)
    disc_r = S.BRAKE_DISC_RAD_F if is_front else S.BRAKE_DISC_RAD_R
    disc_th = S.BRAKE_DISC_THICK_F if is_front else S.BRAKE_DISC_THICK_R
    x_disc = cx + side * (rim_w * 0.5 - 0.012 - dish_depth - 0.048)

    # Disco ventilado cerrado (solido de revolucion con canal central de ventilacion)
    bm_disc = bmesh.new()
    n_d = 48
    r_hat = disc_r * 0.54
    d_prof = [
        (+disc_th * 0.5, r_hat),
        (+disc_th * 0.5, disc_r),
        (+disc_th * 0.16, disc_r),
        (+disc_th * 0.16, disc_r - 0.014),
        (-disc_th * 0.16, disc_r - 0.014),
        (-disc_th * 0.16, disc_r),
        (-disc_th * 0.5, disc_r),
        (-disc_th * 0.5, r_hat),
    ]
    d_rings = []
    for k in range(n_d):
        th = 2.0 * math.pi * k / n_d
        ct, st = math.cos(th), math.sin(th)
        d_rings.append([bm_disc.verts.new((x_disc + side * xl, cy + rr * ct, cz + rr * st)) for xl, rr in d_prof])
    for k in range(n_d):
        kn = (k + 1) % n_d
        for p in range(len(d_prof)):
            pn = (p + 1) % len(d_prof)
            bm_disc.faces.new([d_rings[k][p], d_rings[kn][p], d_rings[kn][pn], d_rings[k][pn]])
    clean_bmesh(bm_disc, merge_dist=0.0001, min_area=1e-8)
    ensure_solid_outward(bm_disc)
    # UV planar radial para que la textura perforada del disco CCM-R Plus quede concentrica!
    uv_disc = bm_disc.loops.layers.uv.new("UVMap")
    for f in bm_disc.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_disc].uv = (0.5 + (co.y - cy) / (2.0 * disc_r), 0.5 + (co.z - cz) / (2.0 * disc_r))
    me_disc = bpy.data.meshes.new(f"Brake_CCMR_Disc_{tag}")
    bm_disc.to_mesh(me_disc)
    bm_disc.free()
    set_smooth_shading(me_disc, True)
    obj_disc = bpy.data.objects.new(f"Brake_CCMR_Disc_{tag}", me_disc)
    link_object(obj_disc, col)
    assign_material(obj_disc, mats["brake_ceramic"])

    # Campana flotante de aluminio oscuro + 10 bobbins flotantes
    create_swept_tube(
        f"Brake_AlumHat_{tag}",
        [(x_disc - side * 0.018, cy, cz), (x_disc + side * 0.032, cy, cz)],
        radius_profile=[r_hat + 0.008, r_hat * 0.88],
        collection=col,
        mat=mats["dark_cavity"],
        n_ring=28,
        cap_ends=True,
        subsurf=0,
    )

    # 3.3 PINZA MONOBLOQUE ROJA CCM-R PLUS (10 pistones F en lado trasero -Y; 4 pistones R en lado delantero +Y!)
    #     Verificado directamente en ae_studio_23.jpg (F trasera) y ae_track_04.jpg (R delantera)!
    cal_dir_y = -1.0 if is_front else +1.0
    ang_span = math.radians(56.0 if is_front else 42.0)
    r_cal_in = disc_r * 0.64
    r_cal_out = disc_r + 0.022
    cal_w_out = disc_th * 0.5 + 0.030
    cal_w_in = disc_th * 0.5 + 0.024

    cal_secs = []
    for t in np.linspace(-0.5, 0.5, 9):
        ang = (math.pi if cal_dir_y < 0 else 0.0) + t * ang_span
        ca, sa = math.cos(ang), math.sin(ang)
        taper = 1.0 - 0.14 * (abs(t) * 2.0) ** 2
        r0 = S.lerp(r_cal_in, r_cal_out, 0.12 * (1.0 - taper))
        r1 = r_cal_out - 0.008 * (abs(t) * 2.0) ** 2
        # Seccion redondeada monobloque envolviendo ambos lados del disco
        ring = [
            (x_disc + side * (cal_w_out * taper), cy + r0 * ca, cz + r0 * sa),
            (x_disc + side * (cal_w_out * 0.92), cy + r1 * ca, cz + r1 * sa),
            (x_disc - side * (cal_w_in * 0.92), cy + r1 * ca, cz + r1 * sa),
            (x_disc - side * (cal_w_in * taper), cy + r0 * ca, cz + r0 * sa),
        ]
        if side < 0:
            ring = list(reversed(ring))
        cal_secs.append(ring)

    create_lofted_solid(
        f"Brake_Caliper_Red_{tag}", cal_secs, col, mat=mats["caliper_red"],
        closed_ring=True, cap_ends=True, crease_ends=0.82, subsurf=1,
    )

    # 3.4 PLACA DE TEXTO "Lamborghini" EN LA CARA EXTERIOR DE LA PINZA — NUNCA ESPEJADA EN LAS 4 RUEDAS!
    #     Usa _oriented_decal_corners con n_out = (side, 0, 0) (siempre apuntando hacia el observador!)
    #     y v_up apuntando radialmente hacia el centro del buje (o tangencial vertical) de forma que
    #     u x v = +n_out en FL, FR, RL y RR!
    r_logo = 0.5 * (r_cal_in + r_cal_out) + 0.004
    logo_center = (x_disc + side * (cal_w_out + 0.0025), cy + cal_dir_y * r_logo, cz)
    # En la pinza real (ae_studio_23.jpg / ae_track_04.jpg), el texto "Lamborghini" se lee a lo largo del arco vertical!
    # Elegimos v_up apuntando hacia el centro de la rueda (-cal_dir_y en Y) -> u = v_up x n_out va a lo largo del eje Z!
    # Comprobacion regla mano derecha:
    #   Rueda FR (side=+1, cal_dir_y=-1 -> v_up=(0,+1,0)): u = (0,1,0)x(1,0,0) = (0,0,-1) (lee de arriba abajo a lo largo de la pinza, NO espejado!)
    #   Rueda FL (side=-1, cal_dir_y=-1 -> v_up=(0,+1,0)): u = (0,1,0)x(-1,0,0) = (0,0,+1) (lee de abajo arriba a lo largo de la pinza, NO espejado!)
    #   En ambos lados u x v = +n_out -> NUNCA ESPEJADO!
    logo_corners = _oriented_decal_corners(
        center=logo_center,
        n_out=(side, 0.0, 0.0),
        v_up=(0.0, -cal_dir_y, 0.0),
        half_w=0.068 if is_front else 0.052,
        half_h=0.015 if is_front else 0.013,
    )
    create_decal_slab(
        f"Brake_CaliperLogoDecal_{tag}",
        logo_corners,
        thickness=0.0015,
        col=col,
        mat=mats["white_lettering"],
    )


# =============================================================================
# 4. PUNTO DE ENTRADA PRINCIPAL DE FASE 4 (LAS 4 RUEDAS + FRENOS CCM-R PLUS)
# =============================================================================
def build_all_wheels_and_brakes(root_col, mats):
    col = get_or_create_collection("04_Wheels_Brakes", root_col)

    wheel_specs = [
        # (tag, side, is_front, center, rim_rad, rim_w, dish, tire_rad, tire_w)
        ("FL", -1, True,  (-S.X_WHEEL_F, S.Y_FRONT_AXLE, S.Z_AXLE_F), S.RIM_RAD_F, 0.241, 0.028, S.TIRE_RAD_F, S.TIRE_WIDTH_F),
        ("FR", +1, True,  (+S.X_WHEEL_F, S.Y_FRONT_AXLE, S.Z_AXLE_F), S.RIM_RAD_F, 0.241, 0.028, S.TIRE_RAD_F, S.TIRE_WIDTH_F),
        ("RL", -1, False, (-S.X_WHEEL_R, S.Y_REAR_AXLE,  S.Z_AXLE_R), S.RIM_RAD_R, 0.305, 0.048, S.TIRE_RAD_R, S.TIRE_WIDTH_R),
        ("RR", +1, False, (+S.X_WHEEL_R, S.Y_REAR_AXLE,  S.Z_AXLE_R), S.RIM_RAD_R, 0.305, 0.048, S.TIRE_RAD_R, S.TIRE_WIDTH_R),
    ]

    for tag, side, is_front, ctr, r_rim, w_rim, dish, r_tire, w_tire in wheel_specs:
        _build_dromos_forged_wheel_single_mesh(
            f"Rim_DromosForged_{tag}", side, ctr, r_rim, w_rim, dish, col, mats["wheel_forged"]
        )
        _build_bulged_tire_and_decal(tag, side, ctr, r_rim, r_tire, w_tire, col, mats)
        _build_centerlock_and_ccmr_brakes(tag, side, is_front, ctr, r_rim, w_rim, dish, col, mats)

    return col
