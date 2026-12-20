# -*- coding: utf-8 -*-
"""
Motor V12 6.5L atmosférico expuesto en el vano trasero abierto del Lamborghini Revuelto SV (v2).
Detalle mecánico de exposición para auditar en Render F y Render K:
  - Bloque V12 a 60° en aluminio mecanizado, culatas nervadas con 24 tornillos metálicos
  - Doble pleno de admisión negro rugoso con 12 conductos individuales y doble mariposa mecanizada
  - Placas metálicas en relieve 'Lamborghini' (cursiva) y 'V12 6.5' sobre el puente central de carbono
  - 12 bobinas de encendido en rojo anodizado + raíles de inyección en aluminio + latiguillos trenzados
  - Prominentes colectores de escape con escudos térmicos dorados y 12 tubos primarios
  - Caja transversal E-DCT de 8 velocidades con cableado naranja HV, amortiguadores pushrod traseros
    y tirantes estructurales en X/V de fibra de carbono brillante
"""
import math
import bpy
import numpy as np

import car_specs as S
from mesh_utils import (
    get_or_create_collection,
    create_beveled_box,
    create_lofted_solid,
    create_swept_tube,
    create_vector_text_3d,
)


def build_v12_engine_bay(root_col, mats):
    col = get_or_create_collection("05_Engine_V12", root_col)

    # 1. Bloque principal V12 6.5L de aluminio fundido + cárter delantero de distribución
    create_beveled_box(
        "V12_MainBlock_Alum",
        center=(0.0, -1.30, 0.56),
        size=(0.38, 0.84, 0.24),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.014,
    )
    create_beveled_box(
        "V12_TimingCover_Front",
        center=(0.0, -0.86, 0.64),
        size=(0.44, 0.08, 0.28),
        collection=col,
        mat=mats["brushed_steel"],
        bevel_width=0.010,
    )

    # 2. Bancadas de 6 cilindros a 60° (izquierda y derecha)
    for side in (1, -1):
        tag = "R" if side > 0 else "L"
        ang_bank = side * math.radians(28.0)

        # Culata de aluminio fundido + aletas de disipación
        create_beveled_box(
            f"V12_CylinderHead_{tag}",
            center=(side * 0.215, -1.30, 0.69),
            size=(0.175, 0.82, 0.14),
            collection=col,
            mat=mats["aluminum"],
            rot_euler=(0.0, ang_bank, 0.0),
            bevel_width=0.010,
        )

        # Tapa de balancines en negro motor rugoso + 6 tornillos mecanizados visibles por bancada
        create_beveled_box(
            f"V12_ValveCover_{tag}",
            center=(side * 0.262, -1.30, 0.755),
            size=(0.135, 0.79, 0.056),
            collection=col,
            mat=mats["engine_black"],
            rot_euler=(0.0, ang_bank, 0.0),
            bevel_width=0.008,
        )

        for cyl in range(6):
            yc = -0.96 - cyl * 0.132
            # Base de sujeción de bobina en aluminio anodizado oscuro + tapa superior roja + conector!
            create_beveled_box(
                f"V12_CoilBase_{tag}_{cyl + 1}",
                center=(side * 0.278, yc, 0.782),
                size=(0.048, 0.056, 0.014),
                collection=col,
                mat=mats["grille_dark"],
                rot_euler=(0.0, ang_bank, 0.0),
                bevel_width=0.003,
            )
            create_beveled_box(
                f"V12_CoilPack_{tag}_{cyl + 1}",
                center=(side * 0.284, yc, 0.796),
                size=(0.032, 0.036, 0.018),
                collection=col,
                mat=mats["red_anodized"],
                rot_euler=(0.0, ang_bank, 0.0),
                bevel_width=0.003,
            )
            create_beveled_box(
                f"V12_HeadBolt_{tag}_{cyl + 1}",
                center=(side * 0.312, yc + 0.032, 0.772),
                size=(0.012, 0.012, 0.012),
                collection=col,
                mat=mats["chrome"],
                rot_euler=(0.0, ang_bank, 0.0),
                bevel_width=0.002,
            )
        # Mazo de cableado de encendido negro recorriendo las 6 bobinas de cada bancada!
        create_swept_tube(
            f"V12_IgnitionHarnessBus_{tag}",
            [(side * 0.304, -0.90, 0.786), (side * 0.304, -1.72, 0.780)],
            radius_profile=0.0095,
            collection=col,
            mat=mats["rubber_trim"],
            n_ring=10,
            subsurf=0,
        )

        # Raíl de inyección en aluminio pulido + manguito flexible de combustible
        create_swept_tube(
            f"V12_FuelRail_{tag}",
            [(side * 0.192, -0.88, 0.795), (side * 0.192, -1.70, 0.785)],
            radius_profile=0.012,
            collection=col,
            mat=mats["aluminum"],
            n_ring=12,
            subsurf=0,
        )
        create_swept_tube(
            f"V12_BraidedFuelLine_{tag}",
            [(side * 0.192, -0.88, 0.795), (side * 0.145, -0.80, 0.78), (side * 0.05, -0.78, 0.75)],
            radius_profile=0.008,
            collection=col,
            mat=mats["brushed_steel"],
            n_ring=10,
            subsurf=1,
        )

        # 3. DOBLE PLENO DE ADMISIÓN EN NEGRO RUGOSO CON NERVADURAS Y TORNILLERÍA ALLEN (fiel a step_34_shot_2!)
        plenum_secs = []
        for k, y_p in enumerate([-0.88, -1.04, -1.32, -1.60, -1.76]):
            t = k / 4.0
            scale = 0.76 if k in (0, 4) else 1.0
            cx = side * (0.128 + 0.018 * math.sin(t * math.pi))
            cz = 0.872 - 0.024 * t
            w, h = 0.106 * scale, 0.060 * scale
            ring = [
                (cx - side * w * 0.88, y_p, cz + h * 0.68),
                (cx + side * w * 0.92, y_p, cz + h * 0.28),
                (cx + side * w * 0.88, y_p, cz - h * 0.65),
                (cx - side * w * 0.82, y_p, cz - h * 0.55),
            ]
            if side < 0:
                ring = list(reversed(ring))
            plenum_secs.append(ring)

        create_lofted_solid(
            f"V12_IntakePlenum_{tag}",
            plenum_secs,
            col,
            mat=mats["engine_black"],
            closed_ring=True,
            cap_ends=True,
            crease_ends=0.82,
            subsurf=1,
        )

        # 6 nervaduras bajas integradas en fundición oscura + 6 tornillos Allen mecanizados sobre cada plénum!
        for r_i in range(6):
            yr = -0.97 - r_i * 0.128
            zr = 0.896 - r_i * 0.0044
            create_beveled_box(
                f"V12_IntakeRib_{tag}_{r_i + 1}",
                center=(side * 0.140, yr, zr),
                size=(0.145, 0.024, 0.011),
                collection=col,
                mat=mats["carbon_satin"],
                rot_euler=(0.0, side * math.radians(15.0), 0.0),
                bevel_width=0.003,
            )
            create_swept_tube(
                f"V12_PlenumAllenBolt_{tag}_{r_i + 1}",
                [(side * 0.210, yr, zr - 0.016), (side * 0.214, yr, zr - 0.005)],
                radius_profile=0.0052,
                collection=col,
                mat=mats["aluminum"],
                n_ring=8,
                subsurf=0,
            )

        # Fino hilo longitudinal de acento rojo Rosso en la moldura del plénum
        create_swept_tube(
            f"V12_PlenumAccent_Red_{tag}",
            [(side * 0.068, -0.92, 0.908), (side * 0.068, -1.68, 0.880)],
            radius_profile=0.0032,
            collection=col,
            mat=mats["paint_red"],
            n_ring=8,
            subsurf=0,
        )

        # Cuerpos de mariposa en aluminio mecanizado + conductos de admisión de carbono + abrazaderas
        create_swept_tube(
            f"V12_ThrottleBody_Alum_{tag}",
            [(side * 0.12, -0.89, 0.865), (side * 0.16, -0.81, 0.868)],
            radius_profile=0.048,
            collection=col,
            mat=mats["aluminum"],
            n_ring=16,
            subsurf=0,
        )
        create_swept_tube(
            f"V12_IntakeAirboxTube_Carbon_{tag}",
            [(side * 0.16, -0.81, 0.868), (side * 0.27, -0.78, 0.855), (side * 0.38, -0.82, 0.805)],
            radius_profile=0.044,
            collection=col,
            mat=mats["carbon_gloss"],
            n_ring=14,
            subsurf=1,
        )

        # 4. COLECTORES DE ESCAPE CON ESCUDO TÉRMICO DORADO (icónicos en step_34_shot_2.png!)
        header_pts = S.catmull_rom_chain([
            (side * 0.345, -0.94, 0.69),
            (side * 0.365, -1.22, 0.68),
            (side * 0.355, -1.52, 0.67),
            (side * 0.285, -1.80, 0.68),
            (side * 0.220, -2.12, 0.695),
        ], 14)
        create_swept_tube(
            f"V12_GoldHeatshield_Header_{tag}",
            header_pts,
            radius_profile=[0.048, 0.056, 0.062, 0.066, 0.070, 0.072, 0.072, 0.070, 0.066, 0.062, 0.058, 0.054, 0.050, 0.048],
            collection=col,
            mat=mats["gold_heatshield"],
            n_ring=16,
            subsurf=1,
        )
        for cyl in range(6):
            yc = -0.96 - cyl * 0.132
            create_swept_tube(
                f"V12_HeaderPrimary_{tag}_{cyl + 1}",
                [(side * 0.295, yc, 0.72), (side * 0.355, yc - 0.02, 0.68)],
                radius_profile=0.022,
                collection=col,
                mat=mats["gold_heatshield"],
                n_ring=10,
                subsurf=0,
            )

        # Amortiguadores traseros pasivos ajustables tipo GT3 (visibles junto a la caja trasera!)
        create_swept_tube(
            f"Rear_GT3Damper_Body_{tag}",
            [(side * 0.38, -1.68, 0.76), (side * 0.26, -1.78, 0.74)],
            radius_profile=0.024,
            collection=col,
            mat=mats["red_anodized"],
            n_ring=14,
            subsurf=0,
        )
        create_swept_tube(
            f"Rear_GT3Damper_Shaft_{tag}",
            [(side * 0.26, -1.78, 0.74), (side * 0.16, -1.84, 0.72)],
            radius_profile=0.011,
            collection=col,
            mat=mats["chrome"],
            n_ring=12,
            subsurf=0,
        )

    # 5. PUENTE CENTRAL DE CARBONO 2x2 CON INSIGNIA CURSIVA REAL 'Lamborghini' AL DERECHO (rot_z = +90°!)
    create_beveled_box(
        "V12_CenterBridge_Carbon",
        center=(0.0, -1.30, 0.900),
        size=(0.128, 0.66, 0.018),
        collection=col,
        mat=mats["carbon_gloss"],
        rot_euler=(math.radians(-2.2), 0.0, 0.0),
        bevel_width=0.004,
    )
    # Tapón mecanizado de aceite + abrazaderas metálicas en los conductos de admisión
    create_swept_tube(
        "V12_MachinedOilCap",
        [(0.22, -0.84, 0.78), (0.22, -0.84, 0.815)],
        radius_profile=0.024,
        collection=col,
        mat=mats["aluminum"],
        n_ring=18,
        subsurf=0,
    )
    # Orientación rot_z = +90° -> se lee 100% AL DERECHO desde Render K (+X, -Y) y Render F (-X, -Y)!
    create_vector_text_3d(
        "V12_PlenumBadge_Lamborghini",
        "Lamborghini",
        loc=(0.0, -1.24, 0.914),
        rot_euler=(math.radians(-2.2), 0.0, math.radians(+90.0)),
        size=0.040,
        col=col,
        mat=mats["aluminum"],
        font_file="georgiai.ttf",
        extrude=0.0018,
        bevel=0.00022,
        space_character=1.06,
    )
    create_vector_text_3d(
        "V12_PlenumBadge_V12",
        "V12 6.5",
        loc=(0.0, -1.52, 0.921),
        rot_euler=(math.radians(-2.2), 0.0, math.radians(+90.0)),
        size=0.030,
        col=col,
        mat=mats["paint_red"],
        font_file="bahnschrift.ttf",
        extrude=0.0018,
        bevel=0.00025,
        space_character=1.05,
    )

    # 6. CAJA TRANSVERSAL E-DCT DE 8 VELOCIDADES + CABLEADO NARANJA HV (idéntico al render oficial!)
    create_beveled_box(
        "Gearbox_EDCT_Transverse_Alum",
        center=(0.0, -1.90, 0.56),
        size=(0.64, 0.30, 0.30),
        collection=col,
        mat=mats["aluminum"],
        bevel_width=0.018,
    )
    for idx, xo in enumerate([-0.08, -0.04, 0.0, 0.04, 0.08]):
        create_swept_tube(
            f"Hybrid_HV_OrangeCable_{idx + 1}",
            [(xo, -1.78, 0.74), (xo + 0.03, -1.88, 0.76), (xo + 0.08, -1.96, 0.70)],
            radius_profile=0.009,
            collection=col,
            mat=mats["hv_orange"],
            n_ring=10,
            subsurf=1,
        )

    # 7. TIRANTES ESTRUCTURALES EN V + CRUCETA EN X DE CARBONO 2x2 SOBRE EL VANO MOTOR
    for side in (1, -1):
        tag = "R" if side > 0 else "L"
        brace_pts = [
            (side * 0.42, -0.82, 0.965),
            (side * 0.36, -1.40, 0.895),
            (side * 0.38, -1.92, 0.858),
        ]
        create_swept_tube(
            f"EngineBay_StructuralCarbonBrace_{tag}",
            brace_pts,
            radius_profile=0.020,
            collection=col,
            mat=mats["carbon_gloss"],
            n_ring=10,
            aspect_z=0.55,
            subsurf=1,
        )
        # Tirante diagonal en X detrás de los plénums V12 (sobre la caja E-DCT!)
        x_pts = [
            (side * 0.36, -1.66, 0.885),
            (0.0, -1.78, 0.880),
            (-side * 0.36, -1.90, 0.865),
        ]
        create_swept_tube(
            f"EngineBay_CrossStrutCarbon_{tag}",
            x_pts,
            radius_profile=0.013,
            collection=col,
            mat=mats["carbon_gloss"],
            n_ring=10,
            aspect_z=0.55,
            subsurf=1,
        )

    for k in range(3):
        y_sh = -1.74 - k * 0.095
        z_sh = 0.865 - k * 0.010
        create_beveled_box(
            f"EngineBay_RearShroudVent_{k + 1}",
            center=(0.0, y_sh, z_sh),
            size=(0.56 - k * 0.04, 0.058, 0.013),
            collection=col,
            mat=mats["carbon_satin"],
            rot_euler=(math.radians(14.0), 0.0, 0.0),
            bevel_width=0.003,
        )

    return col
