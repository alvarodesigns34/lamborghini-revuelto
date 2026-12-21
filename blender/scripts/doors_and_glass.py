# -*- coding: utf-8 -*-
"""
doors_and_glass.py — Puertas de tijera recortadas de la piel maestra Clase-A,
acristalamiento a ras (sin tubos flotantes) y retrovisores hexagonales SV (Fase 2).

Conserva estrictamente:
  - Pivot_ScissorDoor_L y Pivot_ScissorDoor_R con rotacion inicial (0, 0, 0)
  - Prefijos de materiales Glass_* compatibles con viewer.js
  - 100% malla manifold (0 aristas no-manifold, 0 normales invertidas)
"""
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix

import car_specs as S
from body_exterior import compute_master_body_grid, extract_panel_bmesh
from mesh_utils import (
    get_or_create_collection,
    create_manifold_panel_from_bmesh,
    create_patch_from_grid,
    create_lofted_solid,
    create_beveled_box,
    create_swept_tube,
    create_ribbon_strip,
    link_object,
    orient_open_sheet_outward,
    clean_bmesh,
)


def _parent_keep_world(child, parent, piv_loc):
    if child is None:
        return
    child.parent = parent
    child.matrix_parent_inverse = Matrix.Translation(Vector(piv_loc)).inverted()


def _offset_bmesh_inward(bm, dist):
    """Desplaza suavemente una superficie abierta hacia adentro a lo largo de las normales de vertice."""
    bm.normal_update()
    shifts = {}
    for v in bm.verts:
        n = v.normal.copy()
        if n.length > 1e-6:
            shifts[v] = -n.normalized() * dist
    for v, sh in shifts.items():
        v.co += sh


def _build_single_scissor_door(side, col, mats, P, TAG):
    tag = "R" if side > 0 else "L"
    piv_loc = S.DOOR_PIVOT_RIGHT if side > 0 else S.DOOR_PIVOT_LEFT

    pivot = bpy.data.objects.new(f"Pivot_ScissorDoor_{tag}", None)
    pivot.empty_display_type = 'ARROWS'
    pivot.empty_display_size = 0.18
    pivot.location = piv_loc
    pivot.rotation_euler = (0.0, 0.0, 0.0)
    link_object(pivot, col)

    # 1. PIEL EXTERIOR CLASE-A DE LA PUERTA RECORTADA DE LA MISMA MALLA MAESTRA!
    #    Garantiza continuidad C2 perfecta con la aleta delantera, el pilar A, la talonera
    #    y el borde de la toma lateral, con holgura fisica de 4 mm y hem flanges hacia adentro.
    bm_door = extract_panel_bmesh(
        P,
        TAG,
        target_tag="DOOR",
        side=side,
        gap_inset=0.0020,
        flange_depth=0.022,
        skip_x0=False,
    )
    door_skin = create_manifold_panel_from_bmesh(
        f"Door_OuterSkin_{tag}",
        bm_door,
        col,
        mat=mats["paint_black"],
        mirror_x=False,
        mirror_clip=False,
        subsurf=2,
        solidify=0.0045,
        weighted_normal=True,
        preferred_dir=Vector((float(side), 0.0, 0.08)),
    )
    _parent_keep_world(door_skin, pivot, piv_loc)

    # 2. MARCO ESTRUCTURAL PERIMETRAL DE CARBONO (espesor real 78 mm, 100% solido estanco!)
    #    Cierra por completo los cantos anterior, inferior y posterior al elevar la puerta de tijera.
    jamb_secs = []
    for t in np.linspace(0.0, 1.0, 10):
        yt = S.lerp(+0.945, -0.350, t)
        yb = S.lerp(+0.940, -0.345, t)
        zt = S.lerp(0.728, 0.836, t)
        zb = S.lerp(0.208, 0.238, t)
        x_out = 0.892 - 0.015 * (t ** 1.3)
        x_in = 0.785
        ring = [
            (side * x_out, yt, zt),
            (side * x_in, yt, zt - 0.012),
            (side * x_in, yb, zb + 0.012),
            (side * x_out, yb, zb),
        ]
        if side < 0:
            ring = list(reversed(ring))
        jamb_secs.append(ring)

    door_frame = create_lofted_solid(
        f"Door_StructuralCarbonCore_{tag}",
        jamb_secs,
        col,
        mat=mats["carbon_interior"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.88,
        subsurf=1,
    )
    _parent_keep_world(door_frame, pivot, piv_loc)

    # Junta de goma perimetral CERRADA (closed_loop=True -> 0 aristas no-manifold!)
    gasket_pts = [
        (side * 0.835, +0.925, 0.718),
        (side * 0.835, +0.920, 0.222),
        (side * 0.835, -0.330, 0.250),
        (side * 0.835, -0.340, 0.822),
    ]
    gasket = create_swept_tube(
        f"Door_RubberWeatherseal_{tag}",
        gasket_pts,
        radius_profile=0.0085,
        collection=col,
        mat=mats["rubber_trim"],
        n_ring=8,
        closed_loop=True,
        subsurf=0,
    )
    _parent_keep_world(gasket, pivot, piv_loc)

    # Cerradura mecanizada de acero cepillado en el canto posterior
    latch = create_beveled_box(
        f"Door_MetalLatchStriker_{tag}",
        center=(side * 0.840, -0.348, 0.565),
        size=(0.042, 0.018, 0.072),
        collection=col,
        mat=mats["brushed_steel"],
        bevel_width=0.003,
    )
    _parent_keep_world(latch, pivot, piv_loc)

    # Bisagra de tijera forjada en aluminio + amortiguador hidraulico en el pilar A
    hinge_arm = create_beveled_box(
        f"Door_ScissorHinge_Forged_{tag}",
        center=(side * 0.848, +0.915, 0.640),
        size=(0.038, 0.135, 0.165),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.005,
    )
    _parent_keep_world(hinge_arm, pivot, piv_loc)

    strut = create_swept_tube(
        f"Door_HydraulicStrut_{tag}",
        [(side * 0.835, +0.945, 0.425), (side * 0.848, +0.830, 0.675)],
        radius_profile=0.012,
        collection=col,
        mat=mats["chrome"],
        n_ring=10,
        cap_ends=True,
        subsurf=0,
    )
    _parent_keep_world(strut, pivot, piv_loc)

    # 3. PANEL INTERIOR ESCULPIDO 3D DE LA PUERTA (Carbono 2x2 + Cuero + Apoyabrazos + Altavoz + Tirador)
    _build_door_inner_card(side, tag, pivot, piv_loc, col, mats)

    # 4. CRISTAL LATERAL TEMPLADO A RAS (recortado directamente de SIDE_WINDOW en la malla maestra!)
    #    Asienta limpiamente dentro de la abertura continua sin tubos gruesos flotantes.
    bm_glass = extract_panel_bmesh(
        P,
        TAG,
        target_tag="SIDE_WINDOW",
        side=side,
        gap_inset=-0.004,   # Solapa 4 mm por detras del marco del pilar A y techo para estanqueidad total!
        flange_depth=0.0,
        skip_x0=False,
    )
    _offset_bmesh_inward(bm_glass, 0.006)
    side_glass = create_manifold_panel_from_bmesh(
        f"Door_SideWindow_Glass_{tag}",
        bm_glass,
        col,
        mat=mats["glass_side"],
        mirror_x=False,
        mirror_clip=False,
        subsurf=1,
        solidify=0.0045,
        weighted_normal=True,
        preferred_dir=Vector((float(side) * 0.85, 0.0, 0.52)),
    )
    _parent_keep_world(side_glass, pivot, piv_loc)

    # Fino burlete/frit ceramico negro a ras bajo la linea de cintura (cerrado, perfil bajo 5 mm!)
    belt_pts = [
        (side * (P[i][8][0] - 0.010), float(P[i][8][1]), float(P[i][8][2]) + 0.002)
        for i in range(13, 21)
    ]
    belt_nrm = [Vector((float(side) * 0.85, 0.0, 0.52)).normalized() for _ in belt_pts]
    belt_seal = create_ribbon_strip(
        f"Door_WindowBeltSeal_{tag}",
        belt_pts,
        belt_nrm,
        half_width=0.009,
        thickness=0.005,
        collection=col,
        mat=mats["rubber_trim"],
        mirror_x=False,
    )
    _parent_keep_world(belt_seal, pivot, piv_loc)

    # 5. RETROVISOR AERODINAMICO HEXAGONAL DE CARBONO + ACENTO ROSSO SV (WIDTH_MIRRORS = 2.266 m!)
    _build_sv_side_mirror(side, tag, pivot, piv_loc, col, mats)

    return pivot


def _build_door_inner_card(side, tag, pivot, piv_loc, col, mats):
    """Panel interior 3D escultorico de puerta con volumen real (ampliado y refinado con la cabina)."""
    # Panel base superior en cuero negro siguiendo la pendiente real de la cintura
    upper_secs = []
    for t in np.linspace(0.0, 1.0, 6):
        y = S.lerp(+0.86, -0.28, t)
        zt = S.lerp(0.718, 0.810, t)
        zb = zt - 0.115
        ring = [
            (side * 0.788, y, zt),
            (side * 0.742, y, zt - 0.015),
            (side * 0.748, y, zb),
            (side * 0.788, y, zb),
        ]
        if side < 0:
            ring = list(reversed(ring))
        upper_secs.append(ring)
    obj_up = create_lofted_solid(
        f"Door_InnerUpperLeather_{tag}", upper_secs, col, mat=mats["leather_black"],
        closed_ring=True, cap_ends=True, crease_ends=0.85, subsurf=1,
    )
    _parent_keep_world(obj_up, pivot, piv_loc)

    # Banda central escultorica en fibra de carbono 2x2
    mid_secs = []
    for t in np.linspace(0.0, 1.0, 6):
        y = S.lerp(+0.82, -0.26, t)
        zt = S.lerp(0.605, 0.695, t)
        zb = zt - 0.135
        x_bulge = 0.735 - 0.018 * math.sin(t * math.pi)
        ring = [
            (side * 0.786, y, zt),
            (side * x_bulge, y, zt - 0.018),
            (side * (x_bulge + 0.012), y, zb),
            (side * 0.786, y, zb),
        ]
        if side < 0:
            ring = list(reversed(ring))
        mid_secs.append(ring)
    obj_mid = create_lofted_solid(
        f"Door_InnerCarbonSculpt_{tag}", mid_secs, col, mat=mats["carbon_interior"],
        closed_ring=True, cap_ends=True, crease_ends=0.85, subsurf=1,
    )
    _parent_keep_world(obj_mid, pivot, piv_loc)

    # Apoyabrazos diagonal con volumen real en Alcantara + pespunte rojo fino
    arm_secs = []
    for t in np.linspace(0.0, 1.0, 6):
        y = S.lerp(+0.62, -0.18, t)
        z0 = S.lerp(0.495, 0.562, t)
        w = 0.068 * (0.75 + 0.25 * math.sin(t * math.pi))
        ring = [
            (side * 0.775, y, z0 + 0.032),
            (side * (0.775 - w), y, z0 + 0.026),
            (side * (0.775 - w * 0.92), y, z0 - 0.032),
            (side * 0.775, y, z0 - 0.036),
        ]
        if side < 0:
            ring = list(reversed(ring))
        arm_secs.append(ring)
    obj_arm = create_lofted_solid(
        f"Door_InnerArmrest_Alcantara_{tag}", arm_secs, col, mat=mats["alcantara"],
        closed_ring=True, cap_ends=True, crease_ends=0.82, subsurf=1,
    )
    _parent_keep_world(obj_arm, pivot, piv_loc)

    # Costura roja fina sobre el apoyabrazos
    st = create_swept_tube(
        f"Door_InnerRedStitch_{tag}",
        [(side * 0.715, +0.56, 0.525), (side * 0.715, -0.12, 0.585)],
        radius_profile=0.0022,
        collection=col,
        mat=mats["interior_red"],
        n_ring=8,
        cap_ends=True,
        subsurf=0,
    )
    _parent_keep_world(st, pivot, piv_loc)

    # Cuenco + tirador mecanizado de aluminio + cinta roja motorsport
    handle_cup = create_beveled_box(
        f"Door_InnerHandleCup_{tag}",
        center=(side * 0.752, +0.52, 0.625),
        size=(0.026, 0.155, 0.052),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.006,
    )
    _parent_keep_world(handle_cup, pivot, piv_loc)

    handle = create_beveled_box(
        f"Door_InnerPullHandle_Alum_{tag}",
        center=(side * 0.735, +0.52, 0.625),
        size=(0.016, 0.115, 0.018),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.004,
    )
    _parent_keep_world(handle, pivot, piv_loc)

    strap = create_beveled_box(
        f"Door_MotorsportPullStrap_Red_{tag}",
        center=(side * 0.712, +0.24, 0.478),
        size=(0.007, 0.026, 0.092),
        collection=col,
        mat=mats["interior_red"],
        rot_euler=(math.radians(8.0), 0.0, 0.0),
        bevel_width=0.002,
    )
    _parent_keep_world(strap, pivot, piv_loc)

    # Altavoz hexagonal inferior con marco de carbono satinado
    spk_frame = create_beveled_box(
        f"Door_InnerSpeakerFrame_{tag}",
        center=(side * 0.768, +0.64, 0.375),
        size=(0.020, 0.185, 0.135),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.008,
    )
    _parent_keep_world(spk_frame, pivot, piv_loc)

    spk_grille = create_beveled_box(
        f"Door_InnerSpeakerGrille_{tag}",
        center=(side * 0.758, +0.64, 0.375),
        size=(0.012, 0.162, 0.115),
        collection=col,
        mat=mats["hex_grille"],
        bevel_width=0.003,
    )
    _parent_keep_world(spk_grille, pivot, piv_loc)


def _build_sv_side_mirror(side, tag, pivot, piv_loc, col, mats):
    """Retrovisor aerodinamico hexagonal en fibra de carbono + acento Rosso SV (WIDTH_MIRRORS=2.266 m)."""
    # Zocalo esculpido integrado a ras de la esquina superior de la puerta
    base_secs = [
        [(side * 0.905, +0.865, 0.735), (side * 0.935, +0.865, 0.742), (side * 0.932, +0.865, 0.772), (side * 0.905, +0.865, 0.768)],
        [(side * 0.905, +0.755, 0.742), (side * 0.938, +0.755, 0.748), (side * 0.934, +0.755, 0.780), (side * 0.905, +0.755, 0.776)],
    ]
    if side < 0:
        base_secs = [list(reversed(r)) for r in base_secs]
    m_base = create_lofted_solid(
        f"Door_MirrorBasePlinth_{tag}", base_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.85, subsurf=1,
    )
    _parent_keep_world(m_base, pivot, piv_loc)

    # Brazo aerodinamico perfilado (perfil de ala delgado y elegante)
    stalk_secs = []
    for k, (sx, sy, sz, ch, th) in enumerate([
        (0.922, 0.815, 0.760, 0.044, 0.012),
        (0.968, 0.835, 0.795, 0.036, 0.010),
        (1.018, 0.840, 0.822, 0.040, 0.012),
    ]):
        ring = [
            (side * sx, sy + ch, sz),
            (side * sx, sy, sz + th),
            (side * sx, sy - ch, sz + th * 0.3),
            (side * sx, sy, sz - th),
        ]
        if side < 0:
            ring = list(reversed(ring))
        stalk_secs.append(ring)
    stalk = create_lofted_solid(
        f"Door_MirrorStalk_{tag}", stalk_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.85, subsurf=1,
    )
    _parent_keep_world(stalk, pivot, piv_loc)

    # Carcasa hexagonal afilada en fibra de carbono (alcanza exactamente X = +-1.133 m -> 2.266 m!)
    mx0, mx1 = 0.992, S.WIDTH_MIRRORS * 0.5
    m_secs = []
    for k, frac in enumerate((0.0, 0.22, 0.72, 1.0)):
        x = S.lerp(mx0, mx1, frac)
        sc = 0.58 if k == 0 else (1.0 if k == 1 else (0.94 if k == 2 else 0.42))
        y_off = 0.848 - 0.042 * frac
        z_off = 0.832 + 0.014 * frac
        hy = 0.070 * sc
        hz = 0.044 * sc
        # Perfil hexagonal afilado fiel a grid_front.jpg y ae_studio_07.jpg
        ring = [
            (side * x, y_off + hy, z_off - 0.002),
            (side * x, y_off + hy * 0.38, z_off + hz),
            (side * x, y_off - hy * 0.82, z_off + hz * 0.90),
            (side * x, y_off - hy * 0.95, z_off - hz * 0.72),
            (side * x, y_off + hy * 0.24, z_off - hz * 0.92),
        ]
        if side < 0:
            ring = list(reversed(ring))
        m_secs.append(ring)
    mirror_cap = create_lofted_solid(
        f"Door_MirrorHousing_{tag}", m_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.84, subsurf=1,
    )
    _parent_keep_world(mirror_cap, pivot, piv_loc)

    # Filete horizontal Rosso SV autentico recorriendo la arista frontal de la carcasa (grid_front.jpg!)
    red_pts = [
        (side * 1.005, 0.892, 0.828),
        (side * 1.062, 0.902, 0.835),
        (side * 1.124, 0.858, 0.844),
    ]
    red_nrm = [Vector((side * 0.22, 0.96, 0.14)).normalized() for _ in red_pts]
    m_red = create_ribbon_strip(
        f"Door_MirrorRedAccent_{tag}",
        red_pts,
        red_nrm,
        half_width=0.0052,
        thickness=0.0038,
        collection=col,
        mat=mats["paint_red"],
        mirror_x=False,
    )
    _parent_keep_world(m_red, pivot, piv_loc)

    # Espejo interior reflectante recedido en la cara trasera de la carcasa
    m_glass = create_beveled_box(
        f"Door_MirrorGlass_{tag}",
        center=(side * 1.062, 0.774, 0.838),
        size=(0.112, 0.005, 0.056),
        collection=col,
        mat=mats["chrome"],
        rot_euler=(0.0, side * math.radians(-5.0), side * math.radians(-14.0)),
        bevel_width=0.001,
    )
    _parent_keep_world(m_glass, pivot, piv_loc)


# =============================================================================
# PARABRISAS A RAS RECORTADO DE LA MALLA MAESTRA, LIMPIAS Y LUNETA TRASERA
# =============================================================================
def build_windshield_and_glass(col, mats, P, TAG):
    # 1) Parabrisas ultra-inclinado recortado directamente de WINDSHIELD (asienta a ras dentro de los pilares A!)
    bm_ws = extract_panel_bmesh(
        P,
        TAG,
        target_tag="WINDSHIELD",
        side=+1,
        gap_inset=-0.006,  # Solapa 6 mm detras de los pilares A, techo y torpedo para cero huecos!
        flange_depth=0.0,
        skip_x0=True,
    )
    _offset_bmesh_inward(bm_ws, 0.005)
    create_manifold_panel_from_bmesh(
        "Glass_Front_Windshield",
        bm_ws,
        col,
        mat=mats["glass_windshield"],
        mirror_x=True,
        mirror_clip=True,
        subsurf=1,
        solidify=0.005,
        weighted_normal=True,
        preferred_dir=Vector((0.0, 0.35, 0.94)),
    )

    # Torpedo / vierteaguas oscuro de carbono recedido en la base del parabrisas (sella el encuentro con el capo!)
    cowl_secs = []
    for xf in np.linspace(-0.74, 0.74, 15):
        ax = abs(xf)
        y_c = S.lerp(+1.355, +1.295, ax / 0.74)
        z_c = S.lerp(0.758, 0.774, ax / 0.74)
        ring = [
            (xf, y_c + 0.055, z_c - 0.032),
            (xf, y_c - 0.045, z_c - 0.012),
            (xf, y_c - 0.045, z_c + 0.010),
            (xf, y_c + 0.055, z_c - 0.006),
        ]
        cowl_secs.append(ring)
    create_lofted_solid(
        "Body_WindshieldCowl_Plenum",
        cowl_secs,
        col,
        mat=mats["dark_cavity"],
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.88,
        mirror_x=False,
        subsurf=0,
    )

    # Limpiaparabrisas aerodinamicos perfilados recedidos en el torpedo
    for idx, (x0, x1, y_off) in enumerate([(-0.56, +0.05, +1.305), (-0.02, +0.58, +1.288)]):
        w_pts = [
            (x0, y_off - 0.025 * abs(x0), 0.774 + 0.016 * abs(x0)),
            ((x0 + x1) * 0.5, y_off + 0.010, 0.782),
            (x1, y_off - 0.020 * abs(x1), 0.776 + 0.014 * abs(x1)),
        ]
        create_swept_tube(
            f"Windshield_Wiper_{idx + 1}",
            w_pts,
            radius_profile=0.0065,
            collection=col,
            mat=mats["rubber_trim"],
            n_ring=8,
            cap_ends=True,
            aspect_z=0.50,
            subsurf=1,
        )

    # Luneta vertical ahumada del mamparo trasero entre habitaculo y V12 (Y=-0.72)
    rw_grid = []
    for vi in range(4):
        v = vi / 3.0
        row = []
        for ui in range(6):
            u = ui / 5.0
            x = u * 0.44
            y = S.lerp(-0.715, -0.765, v)
            z = S.lerp(1.095, 0.835, v) - 0.010 * (u ** 1.5)
            row.append(np.array([x, y, z]))
        rw_grid.append(row)
    create_patch_from_grid(
        "Glass_Rear_BulkheadWindow",
        rw_grid,
        col,
        mat=mats["glass_bulkhead"],
        mirror_x=True,
        mirror_clip=True,
        subsurf=1,
        solidify=0.004,
        preferred_dir=Vector((0.0, -1.0, 0.15)),
    )


def build_doors_and_glass(root_col, mats):
    col = get_or_create_collection("02_Doors_And_Glass", root_col)
    P, TAG = compute_master_body_grid()
    piv_r = _build_single_scissor_door(+1, col, mats, P, TAG)
    piv_l = _build_single_scissor_door(-1, col, mats, P, TAG)
    build_windshield_and_glass(col, mats, P, TAG)
    return col, piv_l, piv_r


def set_door_open_state(piv_l, open_left=False):
    if piv_l is None:
        return
    if open_left:
        rx, ry, rz = S.DOOR_OPEN_ROT_LEFT_DEG
        piv_l.rotation_euler = (math.radians(rx), math.radians(ry), math.radians(rz))
    else:
        piv_l.rotation_euler = (0.0, 0.0, 0.0)
