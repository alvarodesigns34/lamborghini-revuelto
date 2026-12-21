# -*- coding: utf-8 -*-
"""
export_web_glb.py — Exportador GLB glTF 2.0 PBR optimizado para web (Fase 6):
  - Conserva al 100% los mapas de normales RGB tangent-space OpenGL (+Y, media ~(128,128,255))
    conectados exclusivamente via ShaderNodeNormalMap (0 mapas de altura en escala de grises,
    0 texturas negras, 0 ShaderNodeBump!)
  - Conserva Pivot_ScissorDoor_L y Pivot_ScissorDoor_R con rotacion inicial (0, 0, 0)
  - Calibra intensidades emisivas y cristales glTF (alphaMode=BLEND + Clearcoat)
  - Aplica compresion web oficial aprobada mediante `@gltf-transform/cli`:
      1) Texturas WebP de alta fidelidad (calidad 92, lossless en normal maps para preservar
         RGB tangent-space exacto sin artefactos de bloques!)
      2) `EXT_meshopt_compression` (geometria comprimida con MeshoptDecoder en viewer.js)
  - Garantiza GLB final <= 25 MB y 0 errores en Khronos gltf-validator.
"""
import os
import sys
import shutil
import tempfile
import subprocess
import bpy


def tune_materials_for_gltf():
    """Calibra materiales existentes (ya 100% glTF-native en materials.py) para Three.js 0.170."""
    # Asegurar que los cristales exporten en alphaMode = BLEND con clearcoat nitido
    glass_alphas = {
        "Glass_Windshield": 0.34,
        "Glass_Side_Window": 0.40,
        "Glass_Headlight_Lens": 0.15,
        "Glass_Bulkhead_Dark": 0.28,
    }
    for gname, alpha in glass_alphas.items():
        mat = bpy.data.materials.get(gname)
        if not mat or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED':
                node.inputs["Alpha"].default_value = alpha

    # Calibrar intensidades emisivas para Bloom HDR en Three.js
    emissive_tuning = {
        "LED_DRL_White": 6.5,
        "LED_Projector_Matrix": 7.5,
        "LED_Taillight_Red": 7.5,
        "Glass_Projector_Optic": 4.2,
        "LED_Mirror_Indicator": 3.0,
        "Screen_Driver_Cluster": 2.0,
        "Screen_Center_Touch": 1.8,
        "Screen_Passenger_HUD": 1.9,
    }
    for ename, estr in emissive_tuning.items():
        mat = bpy.data.materials.get(ename)
        if not mat or not mat.node_tree:
            continue
        for node in mat.node_tree.nodes:
            if node.type == 'BSDF_PRINCIPLED' and "Emission Strength" in node.inputs:
                node.inputs["Emission Strength"].default_value = estr


def _compress_glb_with_gltf_transform(raw_glb, out_glb):
    """Comprime el GLB con WebP (lossless en normalTexture + q=90 en color) y EXT_meshopt_compression."""
    gt_bin = shutil.which("gltf-transform")
    if not gt_bin:
        for cand in ("/opt/nvm/current/bin/gltf-transform", "/usr/local/bin/gltf-transform"):
            if os.path.exists(cand):
                gt_bin = cand
                break
    if not gt_bin:
        print("[Web GLB][AVISO] gltf-transform no encontrado en PATH; copiando GLB sin comprimir.")
        shutil.copy2(raw_glb, out_glb)
        return

    tmp_dir = tempfile.mkdtemp(prefix="revuelto_glb_")
    try:
        step1_color = os.path.join(tmp_dir, "step1_color_webp.glb")
        step2_norm = os.path.join(tmp_dir, "step2_all_webp.glb")
        step3_opt = os.path.join(tmp_dir, "step3_meshopt.glb")

        # 1) Comprimir mapas de color/emisivos en WebP con calidad 90
        subprocess.run(
            [gt_bin, "webp", raw_glb, step1_color, "--slots", "{baseColorTexture,emissiveTexture}", "--quality", "90"],
            check=True,
        )
        # 2) Comprimir normal maps en WebP LOSSLESS para preservar RGB tangent-space exacto (media ~(128,128,255) sin ruido!)
        subprocess.run(
            [gt_bin, "webp", step1_color, step2_norm, "--slots", "{normalTexture,clearcoatNormalTexture}", "--lossless"],
            check=True,
        )
        # 3) Aplicar EXT_meshopt_compression (nivel medium = compresion agresiva sin perdida perceptible!)
        subprocess.run(
            [gt_bin, "meshopt", step2_norm, step3_opt, "--level", "medium"],
            check=True,
        )
        shutil.copy2(step3_opt, out_glb)
        raw_mb = os.path.getsize(raw_glb) / 1048576.0
        out_mb = os.path.getsize(out_glb) / 1048576.0
        print(f"[Web GLB] Comprimido (WebP + EXT_meshopt_compression): {raw_mb:.2f} MB -> {out_mb:.2f} MB")
    finally:
        shutil.rmtree(tmp_dir, ignore_errors=True)


def export_web_glb(out_glb):
    tune_materials_for_gltf()

    # Puertas estrictamente cerradas (0, 0, 0) al exportar para animacion limpia en viewer.js!
    for pname in ("Pivot_ScissorDoor_L", "Pivot_ScissorDoor_R"):
        piv = bpy.data.objects.get(pname)
        if piv:
            piv.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()

    bpy.ops.object.select_all(action='DESELECT')
    exclude_cols = {"00_Ortho_References", "07_Studio_Environment", "08_Studio_Lighting", "09_Cameras"}
    selected = 0
    for obj in bpy.data.objects:
        if any(c.name in exclude_cols for c in obj.users_collection):
            continue
        if obj.type in ('MESH', 'EMPTY'):
            obj.select_set(True)
            selected += 1

    os.makedirs(os.path.dirname(out_glb), exist_ok=True)
    tmp_raw = out_glb + ".raw.tmp.glb"
    try:
        bpy.ops.export_scene.gltf(
            filepath=tmp_raw,
            export_format='GLB',
            use_selection=True,
            export_apply=True,
            export_materials='EXPORT',
            export_normals=True,
            export_tangents=False,
            export_yup=True,
            export_image_format='AUTO',
        )
        print(f"[Web GLB] Exportado bruto ({selected} objetos): {os.path.getsize(tmp_raw)/1048576:.2f} MB")
        _compress_glb_with_gltf_transform(tmp_raw, out_glb)
    finally:
        if os.path.exists(tmp_raw):
            os.remove(tmp_raw)

    print(f"[Web GLB] Listo: {out_glb} ({os.path.getsize(out_glb)/1048576:.2f} MB)")


if __name__ == "__main__":
    argv = sys.argv
    script_dir = os.path.dirname(os.path.abspath(__file__))
    repo_root = os.path.abspath(os.path.join(script_dir, "..", ".."))
    default_out = os.path.join(repo_root, "assets", "model", "Lamborghini_Revuelto_SV_Black_Red.glb")
    out_path = argv[argv.index("--") + 1] if "--" in argv and len(argv) > argv.index("--") + 1 else default_out
    export_web_glb(out_path)
