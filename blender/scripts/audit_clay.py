# -*- coding: utf-8 -*-
"""
audit_clay.py — Renders de auditoria en Workbench (clay neutro, sin materiales ni estudio).

Genera las 10 vistas obligatorias (+ 2 vistas interiores opcionales con puerta abierta):
  Ortograficas: ortho_front, ortho_rear, ortho_side, ortho_top
  Perspectivas: hero_3q, rear_3q, flank, nose, wheel, engine_deck
  (+ interior_dash, interior_seats cuando se pasa --include-interior)

Uso:
  xvfb-run -a -s "-screen 0 1280x720x24" env LIBGL_ALWAYS_SOFTWARE=1 \
    blender -b blender/Lamborghini_Revuelto_SV_Black_Red.blend \
    -P blender/scripts/audit_clay.py -- --out blender/audit_out/baseline
"""
import os
import sys
import math
import time
import argparse
import bpy
from mathutils import Vector

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
REPO_ROOT = os.path.abspath(os.path.join(SCRIPT_DIR, "..", ".."))
if SCRIPT_DIR not in sys.path:
    sys.path.insert(0, SCRIPT_DIR)

EXCLUDE_COLLECTIONS = {
    "00_Ortho_References",
    "07_Studio_Environment",
    "08_Studio_Lighting",
    "09_Cameras",
}


def parse_args():
    argv = sys.argv
    if "--" in argv:
        argv = argv[argv.index("--") + 1:]
    else:
        argv = []
    p = argparse.ArgumentParser(description="Workbench clay audit renderer")
    p.add_argument("--out", default=os.path.join(REPO_ROOT, "blender", "audit_out", "baseline"))
    p.add_argument("--width", type=int, default=1280)
    p.add_argument("--height", type=int, default=720)
    p.add_argument("--include-interior", action="store_true")
    p.add_argument("--views", default="", help="Comma-separated subset of view names")
    return p.parse_args(argv)


def _is_excluded(obj):
    return any(c.name in EXCLUDE_COLLECTIONS for c in obj.users_collection)


def _hide_non_vehicle():
    """Hide studio environment, lights, ortho ref planes, and cameras so only the vehicle renders."""
    for col in bpy.data.collections:
        if col.name in EXCLUDE_COLLECTIONS:
            col.hide_render = True
            col.hide_viewport = True
    for obj in bpy.data.objects:
        if _is_excluded(obj) or obj.type in ("LIGHT", "CAMERA"):
            obj.hide_render = True
        else:
            obj.hide_render = False
            obj.hide_viewport = False


def _configure_workbench_clay(width, height):
    scene = bpy.context.scene
    scene.render.engine = "BLENDER_WORKBENCH"
    scene.render.resolution_x = width
    scene.render.resolution_y = height
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.image_settings.color_mode = "RGBA"
    scene.render.image_settings.color_depth = "8"
    scene.render.film_transparent = False

    # Neutral light-gray background so pass-through gaps and silhouette edges are glaringly visible
    if scene.world is None:
        scene.world = bpy.data.worlds.new("Audit_Clay_World")
    scene.world.color = (0.86, 0.87, 0.89)
    if scene.world.node_tree:
        bg = scene.world.node_tree.nodes.get("Background")
        if bg:
            bg.inputs["Color"].default_value = (0.86, 0.87, 0.89, 1.0)
            bg.inputs["Strength"].default_value = 1.0

    shading = scene.display.shading
    shading.light = "STUDIO"
    shading.studio_light = "studio.sl"
    shading.color_type = "SINGLE"
    shading.single_color = (0.64, 0.65, 0.68)
    shading.show_specular_highlight = True
    shading.show_backface_culling = False
    shading.show_shadows = True
    shading.shadow_intensity = 0.45
    shading.show_cavity = True
    shading.cavity_type = "BOTH"
    shading.cavity_ridge_factor = 0.85
    shading.cavity_valley_factor = 1.05
    shading.curvature_ridge_factor = 0.90
    shading.curvature_valley_factor = 0.95

    scene.display.render_aa = "8"
    scene.view_settings.view_transform = "Standard"
    scene.view_settings.look = "None"
    scene.view_settings.exposure = 0.0
    scene.view_settings.gamma = 1.0


def _make_camera(name, loc, target, ortho_scale=None, lens_mm=50.0, up_axis="Z"):
    cdata = bpy.data.cameras.new(name=name)
    cdata.sensor_width = 36.0
    cdata.clip_start = 0.03
    cdata.clip_end = 100.0
    if ortho_scale is not None:
        cdata.type = "ORTHO"
        cdata.ortho_scale = ortho_scale
    else:
        cdata.type = "PERSP"
        cdata.lens = lens_mm
    cobj = bpy.data.objects.new(name=name, object_data=cdata)
    cobj.location = Vector(loc)
    direction = Vector(target) - Vector(loc)
    if up_axis == "Y":
        # Top-down camera: +Y (nose) up or right; use +Y up
        cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    else:
        cobj.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(cobj)
    return cobj


def _set_doors(open_left=False, open_right=False):
    piv_l = bpy.data.objects.get("Pivot_ScissorDoor_L")
    piv_r = bpy.data.objects.get("Pivot_ScissorDoor_R")
    if piv_l is not None:
        piv_l.rotation_euler = (
            (math.radians(-53.0), math.radians(6.0), math.radians(-13.0))
            if open_left else (0.0, 0.0, 0.0)
        )
    if piv_r is not None:
        piv_r.rotation_euler = (
            (math.radians(-53.0), math.radians(-6.0), math.radians(13.0))
            if open_right else (0.0, 0.0, 0.0)
        )


def build_audit_views(include_interior=False):
    """
    Coordinate system: +Y = nose, -Y = tail, +X = right, -X = left (driver LHD), Z = 0 ground.
    Orthographic side camera is at -X looking +X -> nose (+Y) is on the LEFT, tail (-Y) on the RIGHT.
    ortho_scale = 5.95 m horizontal at 16:9 (matches compare_refs.py side overlay calibration).
    """
    views = [
        # 4 Orthographic views
        ("ortho_side",  {"loc": (-12.0, 0.05, 0.65), "target": (0.0, 0.05, 0.65), "ortho_scale": 5.95}),
        ("ortho_front", {"loc": (0.0, +12.0, 0.62),  "target": (0.0, 0.0, 0.62),  "ortho_scale": 3.10}),
        ("ortho_rear",  {"loc": (0.0, -12.0, 0.64),  "target": (0.0, 0.0, 0.64),  "ortho_scale": 3.10}),
        ("ortho_top",   {"loc": (0.0, 0.05, +12.0),  "target": (0.0, 0.05, 0.0),  "ortho_scale": 5.95, "top_rot": True}),

        # 6 Perspective inspection views
        ("hero_3q",     {"loc": (-4.85, +5.25, 1.15), "target": (0.0, +0.05, 0.52), "lens_mm": 50.0}),
        ("rear_3q",     {"loc": (+4.55, -5.25, 1.32), "target": (0.0, -0.15, 0.56), "lens_mm": 50.0}),
        ("flank",       {"loc": (-4.40, -0.45, 0.72), "target": (-0.65, -0.55, 0.52), "lens_mm": 62.0}),
        ("nose",        {"loc": (-1.55, +4.15, 0.74), "target": (-0.15, +2.05, 0.42), "lens_mm": 55.0}),
        ("wheel",       {"loc": (-2.25, +1.55, 0.42), "target": (-0.86, +1.39, 0.35), "lens_mm": 65.0}),
        ("engine_deck", {"loc": (+1.45, -2.95, 2.20), "target": (0.0, -1.35, 0.80),   "lens_mm": 45.0}),
    ]
    if include_interior:
        views.extend([
            ("interior_dash",  {"loc": (-1.35, -0.20, 1.02), "target": (+0.05, +0.35, 0.58), "lens_mm": 26.0, "open_left": True}),
            ("interior_seats", {"loc": (-1.15, +0.12, 0.72), "target": (+0.18, -0.35, 0.56), "lens_mm": 24.0, "open_left": True}),
        ])
    return views


def main():
    args = parse_args()
    os.makedirs(args.out, exist_ok=True)
    t0 = time.time()

    _hide_non_vehicle()
    _configure_workbench_clay(args.width, args.height)

    views = build_audit_views(include_interior=args.include_interior)
    if args.views:
        wanted = {v.strip() for v in args.views.split(",") if v.strip()}
        views = [v for v in views if v[0] in wanted]

    scene = bpy.context.scene
    for name, cfg in views:
        _set_doors(open_left=cfg.get("open_left", False), open_right=cfg.get("open_right", False))
        cam = _make_camera(
            f"AuditCam_{name}",
            cfg["loc"],
            cfg["target"],
            ortho_scale=cfg.get("ortho_scale"),
            lens_mm=cfg.get("lens_mm", 50.0),
        )
        if cfg.get("top_rot"):
            # Nose (+Y) pointing LEFT in top orthographic view (consistent with ortho_side)
            cam.rotation_euler = (0.0, 0.0, math.radians(-90.0))
        scene.camera = cam
        out_path = os.path.join(args.out, f"{name}.png")
        scene.render.filepath = out_path
        t1 = time.time()
        bpy.ops.render.render(write_still=True)
        print(f"[audit_clay] {name}.png ({args.width}x{args.height}) rendered in {time.time() - t1:.2f}s")

    _set_doors(False, False)
    print(f"[audit_clay] Done {len(views)} views in {time.time() - t0:.2f}s -> {args.out}")


if __name__ == "__main__":
    main()
