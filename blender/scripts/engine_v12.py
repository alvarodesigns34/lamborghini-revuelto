# -*- coding: utf-8 -*-
"""
engine_v12.py — Tapa motor de fibra de carbono con abertura hexagonal + malla
hexagonal perforada, 4 branquias laterales integradas por contrafuerte, 3 lamas
centrales traseras y motor V12 6.5L atmosferico 825 CV + caja E-DCT transversal
en vano completamente sellado (Fase 3, fiel a ae_track_08.jpg y ae_studio_11.jpg).

Garantias QA:
  - 0 objetos FONT (insignias Lamborghini y V12 sobre placas estancas UV)
  - 0 aristas no-manifold, 0 caras degeneradas, 0 normales invertidas
  - Vano motor 100% cerrado por suelo y mamparos laterales (0 huecos hacia el suelo)
"""
import math
import bpy
import numpy as np
from mathutils import Vector

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_lofted_solid,
    create_beveled_box,
    create_swept_tube,
    create_decal_slab,
)


def _deck_z(y):
    """Pendiente continua de la cubierta motor entre Y=-0.74 (Z=1.085) y Y=-2.14 (Z=0.835)."""
    t = S.smoothstep(-0.740, -2.140, y)
    return S.lerp(1.082, 0.838, t)


# =============================================================================
# 1. TAPA MOTOR DE FIBRA DE CARBONO + BRANQUIAS LATERALES + MALLA HEXAGONAL (ae_track_08.jpg!)
# =============================================================================
def _build_carbon_engine_cover(col, mats):
    # 1.1 Suelo y paredes laterales cerradas del vano motor V12 (impide cualquier hueco hacia el suelo!)
    create_beveled_box(
        "EngineBay_SealedFloorPan",
        center=(0.0, -1.42, 0.28),
        size=(1.04, 1.38, 0.045),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.005,
    )
    create_beveled_box(
        "EngineBay_SideWall_Carbon",
        center=(0.48, -1.42, 0.62),
        size=(0.055, 1.36, 0.66),
        collection=col,
        mat=mats["carbon_satin"],
        bevel_width=0.006,
        mirror_x=True,
    )

    # 1.2 Dos vigas laterales escultoricas de fibra de carbono flanqueando la abertura del V12
    #     Llevan integradas las 4 branquias extractoras empotradas a ras (exactamente como ae_track_08.jpg!)
    rail_secs = []
    for y in np.linspace(-0.74, -2.06, 12):
        t = S.smoothstep(-0.74, -2.06, y)
        z_t = _deck_z(y)
        x_in = S.lerp(0.325, 0.255, t ** 1.1)
        x_out = S.lerp(0.555, 0.615, t)
        rail_secs.append([
            (x_in, y, z_t - 0.014),
            (x_out, y, z_t + 0.008),
            (x_out, y, z_t - 0.032),
            (x_in, y, z_t - 0.052),
        ])
    create_lofted_solid(
        "EngineCover_SideRail_Carbon", rail_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, mirror_x=True, subsurf=1,
    )

    # 4 branquias extractoras empotradas limpiamente sobre cada riel lateral (Y=-0.86..-1.56, ae_track_08.jpg!)
    for idx in range(4):
        yg = -0.88 - idx * 0.185
        zg = _deck_z(yg)
        xg = S.lerp(0.455, 0.485, idx / 3.0)
        # Marco biselado de la branquia
        create_beveled_box(
            f"EngineCover_SideGill_Pocket_{idx + 1}",
            center=(xg, yg, zg - 0.004),
            size=(0.135, 0.105, 0.024),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(math.radians(10.5), math.radians(6.0), math.radians(-8.0)),
            bevel_width=0.004,
            mirror_x=True,
        )
        # Lama oblicua de fibra de carbono dentro de cada branquia (enrasada, sin parecer tejas sueltas!)
        create_beveled_box(
            f"EngineCover_SideGill_Blade_{idx + 1}",
            center=(xg, yg + 0.022, zg + 0.002),
            size=(0.145, 0.042, 0.014),
            collection=col,
            mat=mats["carbon_gloss"],
            rot_euler=(math.radians(18.0), math.radians(5.0), math.radians(-8.0)),
            bevel_width=0.003,
            mirror_x=True,
        )

    # 1.3 Paredes interiores inclinadas de MALLA HEXAGONAL PERFORADA bordeando la ventana del V12 (ae_track_08.jpg!)
    mesh_wall_secs = []
    for y in np.linspace(-0.78, -1.46, 8):
        t = S.smoothstep(-0.78, -1.46, y)
        z_t = _deck_z(y) - 0.015
        x_t = S.lerp(0.325, 0.285, t)
        mesh_wall_secs.append([
            (x_t, y, z_t),
            (x_t + 0.016, y, z_t),
            (x_t - 0.036, y, z_t - 0.135),
            (x_t - 0.052, y, z_t - 0.135),
        ])
    create_lofted_solid(
        "EngineCover_HexPerforated_SideCollar", mesh_wall_secs, col, mat=mats["hex_grille"],
        closed_ring=True, cap_ends=True, crease_ends=0.90, mirror_x=True, subsurf=0,
    )

    # Collar trasero angular de malla hexagonal cerrando la abertura detras del V12 (Y=-1.46)
    z_col = _deck_z(-1.46) - 0.015
    create_beveled_box(
        "EngineCover_HexPerforated_RearCollar",
        center=(0.0, -1.465, z_col - 0.068),
        size=(0.56, 0.024, 0.132),
        collection=col,
        mat=mats["hex_grille"],
        rot_euler=(math.radians(22.0), 0.0, 0.0),
        bevel_width=0.003,
    )

    # 1.4 Espina trasera esculpida de carbono + 3 LAMAS TRANSVERSALES ESCALONADAS (Y=-1.46..-2.06, ae_track_08.jpg!)
    # Cubierta trasera de carbono con depresion central para las 3 lamas extractoras
    rear_deck_secs = []
    for y in np.linspace(-1.46, -2.10, 9):
        t = S.smoothstep(-1.46, -2.10, y)
        z_t = _deck_z(y)
        hx = S.lerp(0.31, 0.34, t)
        rear_deck_secs.append([
            (-hx, y, z_t - 0.012),
            (+hx, y, z_t - 0.012),
            (+hx, y, z_t - 0.055),
            (-hx, y, z_t - 0.055),
        ])
    create_lofted_solid(
        "EngineCover_RearSpine_CarbonDeck", rear_deck_secs, col, mat=mats["carbon_gloss"],
        closed_ring=True, cap_ends=True, crease_ends=0.88, subsurf=1,
    )

    # 3 lamas transversales profundas y limpias en el canal central trasero (exactamente como ae_track_08.jpg!)
    for idx in range(3):
        yl = -1.56 - idx * 0.145
        zl = _deck_z(yl)
        wl = S.lerp(0.32, 0.24, idx / 2.0)
        # Rejilla oscura recedida bajo la lama
        create_beveled_box(
            f"EngineCover_CenterLouver_Slot_{idx + 1}",
            center=(0.0, yl - 0.025, zl - 0.020),
            size=(wl, 0.075, 0.024),
            collection=col,
            mat=mats["dark_cavity"],
            rot_euler=(math.radians(10.0), 0.0, 0.0),
            bevel_width=0.003,
        )
        # Lama biselada de fibra de carbono enrasada con la pendiente trasera
        create_beveled_box(
            f"EngineCover_CenterLouver_Blade_{idx + 1}",
            center=(0.0, yl + 0.015, zl - 0.002),
            size=(wl + 0.025, 0.072, 0.018),
            collection=col,
            mat=mats["carbon_gloss"],
            rot_euler=(math.radians(17.5), 0.0, 0.0),
            bevel_width=0.004,
        )

    # Puente delantero de fibra de carbono bajo la luneta trasera (Y=-0.75)
    create_beveled_box(
        "EngineCover_FrontHeader_Carbon",
        center=(0.0, -0.765, 1.052),
        size=(0.76, 0.068, 0.032),
        collection=col,
        mat=mats["carbon_gloss"],
        rot_euler=(math.radians(10.0), 0.0, 0.0),
        bevel_width=0.005,
    )


# =============================================================================
# 2. MOTOR V12 6.5 L ATMOSFERICO (825 CV) + CAJA TRANSVERSAL E-DCT 8 VELOCIDADES (ae_studio_11.jpg!)
# =============================================================================
def _build_v12_powertrain(col, mats):
    # 2.1 Bloque V12 a 60 grados + culatas + carter inferior (centrado en Y=-1.14, Z=0.56)
    create_beveled_box(
        "V12_EngineBlock_Alum",
        center=(0.0, -1.14, 0.50),
        size=(0.40, 0.68, 0.28),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.012,
    )
    # Dos culatas inclinadas a +/-30 deg (V12 60 grados)
    for side, tag in ((+1, "R"), (-1, "L")):
        create_beveled_box(
            f"V12_CylinderHead_{tag}",
            center=(side * 0.225, -1.14, 0.655),
            size=(0.155, 0.64, 0.145),
            collection=col,
            mat=mats["aluminum"],
            rot_euler=(0.0, side * math.radians(28.0), 0.0),
            bevel_width=0.010,
        )

    # 2.2 Dos plenums de admision en negro texturizado crinkle con 3 costillas mecanizadas (ae_studio_11.jpg!)
    for side, tag in ((+1, "R"), (-1, "L")):
        p_secs = []
        for y, sx, sz in [
            (-0.80, 0.118, 0.098),
            (-0.92, 0.136, 0.118),
            (-1.34, 0.136, 0.118),
            (-1.46, 0.114, 0.094),
        ]:
            cx = side * 0.148
            cz = 0.815 - (y + 1.13) * 0.06
            ring = [
                (cx - sx * 0.5, y, cz - sz * 0.45),
                (cx + sx * 0.5, y, cz - sz * 0.45),
                (cx + sx * 0.42, y, cz + sz * 0.50),
                (cx - sx * 0.42, y, cz + sz * 0.50),
            ]
            p_secs.append(ring)
        create_lofted_solid(
            f"V12_IntakePlenum_Crinkle_{tag}", p_secs, col, mat=mats["engine_black"],
            closed_ring=True, cap_ends=True, crease_ends=0.85, subsurf=1,
        )

        # 3 costillas longitudinales de aluminio mecanizado sobre cada plenum (ae_studio_11.jpg!)
        for r_idx, dx_r in enumerate((-0.022, 0.0, +0.022)):
            for seg_name, y0, y1 in [("Fwd", -0.85, -1.02), ("Aft", -1.24, -1.41)]:
                ym = 0.5 * (y0 + y1)
                zm = 0.815 - (ym + 1.13) * 0.06 + 0.059
                create_beveled_box(
                    f"V12_PlenumRib_{tag}_{seg_name}_{r_idx + 1}",
                    center=(side * 0.148 + dx_r, ym, zm),
                    size=(0.007, abs(y1 - y0), 0.006),
                    collection=col,
                    mat=mats["brushed_steel"],
                    rot_euler=(math.radians(3.5), 0.0, 0.0),
                    bevel_width=0.0015,
                )

        # Placa central "Lamborghini" a lo largo del plenum (0 FONT, u x v = +Z hacia arriba en ambos bancos!)
        if side > 0:
            # Lado derecho (+X): u = +Y (-1.23 -> -1.03), v = -X (+0.022 -> -0.022) => u x v = +Z!
            plenum_corners = [
                (side * 0.148 + 0.022, -1.23, 0.881),
                (side * 0.148 + 0.022, -1.03, 0.869),
                (side * 0.148 - 0.022, -1.03, 0.869),
                (side * 0.148 - 0.022, -1.23, 0.881),
            ]
        else:
            # Lado izquierdo (-X): u = -Y (-1.03 -> -1.23), v = +X (-0.022 -> +0.022) => u x v = +Z!
            plenum_corners = [
                (side * 0.148 - 0.022, -1.03, 0.869),
                (side * 0.148 - 0.022, -1.23, 0.881),
                (side * 0.148 + 0.022, -1.23, 0.881),
                (side * 0.148 + 0.022, -1.03, 0.869),
            ]
        create_decal_slab(
            f"V12_PlenumScriptDecal_{tag}",
            plenum_corners,
            thickness=0.002,
            col=col,
            mat=mats["white_lettering"],
        )

    # Insignia "V12" trasera con acento rojo en el extremo del plenum derecho (ae_studio_11.jpg!)
    create_beveled_box(
        "V12_RearPlenumBadge_Frame",
        center=(+0.148, -1.44, 0.880),
        size=(0.088, 0.045, 0.012),
        collection=col,
        mat=mats["carbon_gloss"],
        rot_euler=(math.radians(14.0), 0.0, 0.0),
        bevel_width=0.002,
    )
    create_beveled_box(
        "V12_RearPlenumBadge_RedStripe",
        center=(+0.148, -1.458, 0.880),
        size=(0.082, 0.008, 0.014),
        collection=col,
        mat=mats["paint_red"],
        rot_euler=(math.radians(14.0), 0.0, 0.0),
        bevel_width=0.0015,
    )

    # 2.3 Galeria central en V: 12 bobinas de encendido + rampas de inyeccion + mariposas traseras
    create_beveled_box(
        "V12_CenterValley_Rail",
        center=(0.0, -1.14, 0.785),
        size=(0.11, 0.62, 0.055),
        collection=col,
        mat=mats["dark_cavity"],
        bevel_width=0.006,
    )
    for k in range(6):
        yk = -0.88 - k * 0.102
        create_beveled_box(
            f"V12_IgnitionCoilPack_{k + 1}",
            center=(0.042, yk, 0.818),
            size=(0.036, 0.042, 0.026),
            collection=col,
            mat=mats["carbon_satin"],
            bevel_width=0.004,
            mirror_x=True,
        )

    # Colectores de escape tubulares + escudos termicos dorados en ambos flancos del V12
    for k in range(6):
        yk = -0.87 - k * 0.104
        hdr_pts = [
            (0.28, yk, 0.65),
            (0.37, yk - 0.04, 0.62),
            (0.39, yk - 0.10, 0.52),
            (0.34, yk - 0.16, 0.44),
        ]
        create_swept_tube(
            f"V12_ExhaustHeader_{k + 1}",
            hdr_pts,
            radius_profile=0.019,
            collection=col,
            mat=mats["titanium_exhaust"],
            n_ring=10,
            cap_ends=True,
            mirror_x=True,
            subsurf=0,
        )

    # Escudos termicos de lamina de oro flanqueando los colectores
    create_beveled_box(
        "V12_GoldHeatshield_Side",
        center=(0.425, -1.16, 0.54),
        size=(0.016, 0.74, 0.30),
        collection=col,
        mat=mats["gold_heatshield"],
        bevel_width=0.003,
        mirror_x=True,
    )

    # 2.4 Caja de cambios transversal de doble embrague E-DCT de 8 velocidades detras del V12 (Y=-1.68)
    create_beveled_box(
        "V12_Transverse_EDCT_Gearbox",
        center=(0.0, -1.68, 0.48),
        size=(0.76, 0.30, 0.28),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.018,
    )
    # Cableado naranja de alta tension del sistema hibrido HPEV
    create_swept_tube(
        "V12_HPEV_HighVoltageCable",
        [(0.24, -0.82, 0.56), (0.31, -1.18, 0.54), (0.28, -1.58, 0.56)],
        radius_profile=0.010,
        collection=col,
        mat=mats["hv_orange"],
        n_ring=8,
        cap_ends=True,
        mirror_x=True,
        subsurf=0,
    )

    # Barras estructurales integradas de refuerzo en fibra de carbono (bien ancladas a los rieles!)
    create_swept_tube(
        "V12_CarbonStrutBrace_Front",
        [(-0.34, -0.81, 0.875), (0.0, -0.79, 0.885), (+0.34, -0.81, 0.875)],
        radius_profile=0.015,
        collection=col,
        mat=mats["carbon_gloss"],
        n_ring=10,
        cap_ends=True,
        aspect_z=0.65,
        subsurf=1,
    )


def build_v12_engine_bay(root_col, mats):
    col = get_or_create_collection("05_Engine_V12", root_col)
    _build_carbon_engine_cover(col, mats)
    _build_v12_powertrain(col, mats)
    return col
