# -*- coding: utf-8 -*-
"""
Orquestador maestro reproducible v2:
  LAMBORGHINI REVUELTO SV — BLACK & RED (v2 — Máxima Calidad y Fidelidad)

Modos:
  --mode cycle --tag c1   -> Renderiza 10+ vistas de auditoría (1280x720, 48 spp) + Ortho Side Overlay!
  --mode final            -> Renderiza las 11 vistas finales en 4K UHD (3840x2160, 288 spp) + Ortho Overlay 4K + .blend + .glb!
  --mode build_only       -> Construye y guarda .blend únicamente.
"""
import os
import sys
import time
import argparse
import bpy

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

OUT_DIR = os.path.dirname(SCRIPT_DIR)
RENDERS_DIR = os.path.join(OUT_DIR, "renders")
CYCLES_DIR = os.path.join(RENDERS_DIR, "cycles")
BLEND_PATH = os.path.join(OUT_DIR, "Lamborghini_Revuelto_SV_Black_Red.blend")
GLB_PATH = os.path.join(OUT_DIR, "Lamborghini_Revuelto_SV_Black_Red.glb")

from mesh_utils import clear_scene, get_or_create_collection
from ortho_refs import build_ortho_reference_planes, render_ortho_side_overlay
from materials import create_all_materials
from body_exterior import build_exterior_body
from doors_and_glass import build_doors_and_glass, set_door_open_state
from aero_sv import build_aero_sv
from wheels_brakes import build_all_wheels_and_brakes
from engine_v12 import build_v12_engine_bay
from interior_cockpit import build_interior_cockpit
from studio_lighting import build_studio_and_cameras, configure_cycles_render


def build_complete_scene():
    t0 = time.time()
    print("=" * 74)
    print("CONSTRUYENDO LAMBORGHINI REVUELTO SV — BLACK & RED (v2)")
    print("=" * 74)

    clear_scene()
    root_col = get_or_create_collection("Lamborghini_Revuelto_SV_v2")

    print("[0/7] Generando planos ortográficos calibrados a escala 1:1...")
    _, cam_ortho, _ = build_ortho_reference_planes(root_col)

    print("[1/7] Creando materiales PBR v2 y texturas empaquetadas...")
    mats = create_all_materials()

    print("[2/7] Modelando carrocería Clase-A cab-forward en Negro Obsidiana...")
    build_exterior_body(root_col, mats)

    print("[3/7] Modelando puertas de tijera multicapa, cristales 5 mm y espejos...")
    _, piv_l, piv_r = build_doors_and_glass(root_col, mats)

    print("[4/7] Modelando frontal Y-LED, splitter Omega, alerón biplano, escapes hex y difusor...")
    build_aero_sv(root_col, mats)

    print("[5/7] Modelando 4 llantas Monolocker 20\"/21\", lettering Bridgestone y frenos CCM-R Plus...")
    build_all_wheels_and_brakes(root_col, mats)

    print("[6/7] Modelando motor V12 6.5L detallado e interior Pilota diferenciado...")
    build_v12_engine_bay(root_col, mats)
    build_interior_cockpit(root_col, mats)

    print("[7/7] Configurando estudio arquitectónico con Light Linking, softboxes y cámaras A..K...")
    cams = build_studio_and_cameras(root_col)

    set_door_open_state(piv_l, open_left=False)
    try:
        bpy.ops.file.pack_all()
    except Exception as e:
        print(f"[Aviso] pack_all: {e}")

    print(f"Escena v2 construida en {time.time() - t0:.2f} s | Objetos: {len(bpy.data.objects)}")
    return cams, cam_ortho, piv_l, piv_r


def save_blend(path=BLEND_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=path)
    print(f"[Guardado] {path}")


def render_views(cams, piv_l, out_folder, views_list, res_x, res_y, samples):
    os.makedirs(out_folder, exist_ok=True)
    configure_cycles_render(res_x=res_x, res_y=res_y, samples=samples, use_gpu=True)
    scene = bpy.context.scene

    for vname, open_door, filename in views_list:
        if vname not in cams:
            print(f"[Aviso] Cámara no encontrada: {vname}")
            continue
        set_door_open_state(piv_l, open_left=open_door)
        scene.camera = cams[vname]
        fpath = os.path.join(out_folder, filename)
        scene.render.filepath = fpath
        t1 = time.time()
        print(f"[Render] {filename} ({res_x}x{res_y}, {samples} spp, puerta={open_door})...")
        bpy.ops.render.render(write_still=True)
        print(f"         Listo en {time.time() - t1:.1f} s")

    set_door_open_state(piv_l, open_left=False)
    scene.camera = cams["Render_A_Hero"]


def export_glb(path=GLB_PATH):
    print(f"[Export] Exportando vehículo v2 a GLB: {path}")
    bpy.ops.object.select_all(action='DESELECT')
    exclude_cols = {"00_Ortho_References", "07_Studio_Environment", "08_Studio_Lighting", "09_Cameras"}
    for obj in bpy.data.objects:
        if any(c.name in exclude_cols for c in obj.users_collection):
            continue
        if obj.type in ('MESH', 'EMPTY', 'FONT'):
            obj.select_set(True)
    try:
        bpy.ops.export_scene.gltf(
            filepath=path,
            export_format='GLB',
            use_selection=True,
            export_apply=True,
            export_materials='EXPORT',
        )
        print(f"[Export] GLB v2 generado correctamente: {path}")
    except Exception as e:
        print(f"[Aviso] Error exportando GLB: {e}")


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["build_only", "cycle", "final"], default="cycle")
    p.add_argument("--tag", default="c1")
    p.add_argument("--only", default="", help="Lista separada por comas de letras de vista (ej. B,G,K) para verificación rápida")
    return p.parse_args(argv)


def main():
    args = parse_args()
    cams, cam_ortho, piv_l, piv_r = build_complete_scene()

    if args.mode == "build_only":
        configure_cycles_render(res_x=3840, res_y=2160, samples=288, use_gpu=True)
        save_blend(BLEND_PATH)
        return

    if args.mode == "cycle":
        configure_cycles_render(res_x=1280, res_y=720, samples=48, use_gpu=True)
        save_blend(BLEND_PATH)
        # Mínimo 11 vistas por ciclo + superposición ortográfica lateral exacta!
        cycle_views = [
            ("Render_A_Hero", False, f"{args.tag}_A_Hero.png"),
            ("Render_B_Side", False, f"{args.tag}_B_Side.png"),
            ("Render_C_Rear3Q", False, f"{args.tag}_C_Rear3Q.png"),
            ("Render_D_FrontDetail", False, f"{args.tag}_D_FrontDetail.png"),
            ("Render_E_InteriorEngine", True, f"{args.tag}_E_DoorOpen.png"),
            ("Render_G_WheelDetail", False, f"{args.tag}_G_WheelDetail.png"),
            ("Render_H_HeadlightDetail", False, f"{args.tag}_H_HeadlightDetail.png"),
            ("Render_I_InteriorDetail", True, f"{args.tag}_I_InteriorDetail.png"),
            ("Render_J_ExhaustDetail", False, f"{args.tag}_J_ExhaustDetail.png"),
            ("Render_K_EngineV12Detail", False, f"{args.tag}_K_EngineV12Detail.png"),
        ]
        if args.only:
            wanted = {s.strip().upper() for s in args.only.split(",") if s.strip()}
            cycle_views = [v for v in cycle_views if v[2].split("_")[1].upper() in wanted]
            render_views(cams, piv_l, CYCLES_DIR, cycle_views, res_x=1280, res_y=720, samples=48)
        else:
            render_views(cams, piv_l, CYCLES_DIR, cycle_views, res_x=1280, res_y=720, samples=48)
            render_ortho_side_overlay(cam_ortho, os.path.join(CYCLES_DIR, f"{args.tag}_Ortho_Side_Overlay.png"), res_x=1600, res_y=900)
        save_blend(BLEND_PATH)

    elif args.mode == "final":
        configure_cycles_render(res_x=3840, res_y=2160, samples=256, use_gpu=True)
        save_blend(BLEND_PATH)
        final_views = [
            ("Render_A_Hero", False, "Render_A_Hero_Front_3Q.png"),
            ("Render_B_Side", False, "Render_B_Side_Profile.png"),
            ("Render_C_Rear3Q", False, "Render_C_Rear_3Q.png"),
            ("Render_D_FrontDetail", False, "Render_D_Front_Detail.png"),
            ("Render_E_InteriorEngine", True, "Render_E_Interior_Engine_DoorOpen.png"),
            ("Render_F_EngineDetail", False, "Render_F_Engine_RearAero_Detail.png"),
            ("Render_G_WheelDetail", False, "Render_G_Wheel_Brake_Detail.png"),
            ("Render_H_HeadlightDetail", False, "Render_H_Headlight_Detail.png"),
            ("Render_I_InteriorDetail", True, "Render_I_Interior_Cockpit_Detail.png"),
            ("Render_J_ExhaustDetail", False, "Render_J_Exhaust_Diffuser_Detail.png"),
            ("Render_K_EngineV12Detail", False, "Render_K_Engine_V12_Detail.png"),
        ]
        render_views(cams, piv_l, RENDERS_DIR, final_views, res_x=3840, res_y=2160, samples=256)
        render_ortho_side_overlay(cam_ortho, os.path.join(RENDERS_DIR, "Render_Ortho_Side_Overlay.png"), res_x=3840, res_y=2160)
        save_blend(BLEND_PATH)
        export_glb(GLB_PATH)


if __name__ == "__main__":
    main()
