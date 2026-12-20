# -*- coding: utf-8 -*-
"""
mesh_qa.py — Auditoria cuantitativa de malla evaluada y deteccion de huecos pasantes por raycast.

Evalua cada objeto del vehiculo (con modificadores aplicados via depsgraph):
  - Aristas no-manifold (boundary + complex/wire)
  - Caras degeneradas (area < 1e-8 m^2)
  - Normales invertidas / inconsistentes (comparacion con recalculo consistente + volumen negativo en solidos)
  - Objetos con escala negativa (scale < 0 o det(matrix_world) < 0)
  - Objetos FONT (prohibido usar decenas de FONTs para rotulado de neumaticos)
  - Conteo real de triangulos y Bounding Box total (L x W x H en metros)
  - Raycast anti-huecos pasantes desde el exterior hacia habitaculo y vano motor
    (zonas de puerta, junta inferior de puerta, toma lateral, morro/capo y vano motor)

Devuelve exit code != 0 si se supera cualquier umbral definido.
"""
import os
import sys
import json
import math
import argparse
import bpy
import bmesh
from mathutils import Vector
from mathutils.bvhtree import BVHTree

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
    p = argparse.ArgumentParser(description="Quantitative mesh & gap QA for Lamborghini Revuelto SV")
    p.add_argument("--json", default="", help="Optional path to write full JSON report")
    p.add_argument("--max-non-manifold", type=int, default=0)
    p.add_argument("--max-degenerate", type=int, default=0)
    p.add_argument("--max-inverted", type=int, default=0)
    p.add_argument("--max-neg-scale", type=int, default=0)
    p.add_argument("--max-fonts", type=int, default=0)
    p.add_argument("--max-gap-rays", type=int, default=0)
    p.add_argument("--top-offenders", type=int, default=15)
    p.add_argument("--no-fail", action="store_true", help="Exit 0 even if thresholds exceeded (baseline capture)")
    return p.parse_args(argv)


def _is_vehicle_obj(obj):
    if any(c.name in EXCLUDE_COLLECTIONS for c in obj.users_collection):
        return False
    return obj.type in ("MESH", "FONT", "CURVE", "EMPTY")


def _col_names(obj):
    return [c.name for c in obj.users_collection]


def _is_transparent_glass(obj):
    if obj.name.startswith("Glass_") or "Lens" in obj.name or "Window" in obj.name:
        return True
    for m in getattr(obj.data, "materials", []):
        if m and m.name.startswith("Glass_") and m.name != "Glass_Projector_Optic":
            return True
    return False


def _analyze_evaluated_mesh(obj, depsgraph):
    obj_eval = obj.evaluated_get(depsgraph)
    me = obj_eval.to_mesh()
    if me is None:
        return None
    bm = bmesh.new()
    bm.from_mesh(me)
    bm.transform(obj_eval.matrix_world)
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()

    # Non-manifold edges breakdown
    nm_boundary = 0
    nm_complex = 0
    nm_wire = 0
    for e in bm.edges:
        lf = len(e.link_faces)
        if lf == 1:
            nm_boundary += 1
        elif lf == 0:
            nm_wire += 1
        elif lf > 2:
            nm_complex += 1
    non_manifold = nm_boundary + nm_complex + nm_wire

    # Degenerate faces & triangle count
    degenerate = 0
    tri_count = 0
    for f in bm.faces:
        n_v = len(f.verts)
        tri_count += max(0, n_v - 2)
        area = f.calc_area()
        if area < 1e-8 or any(e.calc_length() < 1e-6 for e in f.edges):
            degenerate += 1

    # Inverted normals detection:
    # 1) Compare face normals before vs after bmesh.ops.recalc_face_normals on a copy
    #    (catches inconsistent winding and inside-out closed solids!)
    bm_check = bm.copy()
    orig_normals = [f.normal.copy() for f in bm.faces]
    bmesh.ops.recalc_face_normals(bm_check, faces=bm_check.faces)
    bm_check.faces.ensure_lookup_table()
    flipped_count = 0
    for n0, f1 in zip(orig_normals, bm_check.faces):
        if n0.length > 1e-6 and f1.normal.length > 1e-6:
            if n0.dot(f1.normal) < -0.5:
                flipped_count += 1
    # For closed manifold solids, also check signed volume directly
    signed_vol = 0.0
    if non_manifold == 0 and len(bm.faces) >= 4:
        signed_vol = bm.calc_volume(signed=True)
        if signed_vol < -1e-9 and flipped_count == 0:
            flipped_count = len(bm.faces)
    bm_check.free()

    # World bbox + triangle list for BVH
    xs = [v.co.x for v in bm.verts]
    ys = [v.co.y for v in bm.verts]
    zs = [v.co.z for v in bm.verts]
    bbox = None
    if xs:
        bbox = ((min(xs), min(ys), min(zs)), (max(xs), max(ys), max(zs)))

    # Collect triangulated faces for raycast BVH
    verts_world = [v.co.copy() for v in bm.verts]
    bmesh.ops.triangulate(bm, faces=bm.faces[:])
    bm.verts.ensure_lookup_table()
    verts_world = [v.co.copy() for v in bm.verts]
    tris = [(f.verts[0].index, f.verts[1].index, f.verts[2].index) for f in bm.faces if len(f.verts) == 3]

    bm.free()
    obj_eval.to_mesh_clear()

    return {
        "name": obj.name,
        "collections": _col_names(obj),
        "triangles": tri_count,
        "non_manifold": non_manifold,
        "nm_boundary": nm_boundary,
        "nm_complex": nm_complex,
        "nm_wire": nm_wire,
        "degenerate": degenerate,
        "inverted_normals": flipped_count,
        "signed_volume": signed_vol,
        "bbox": bbox,
        "is_glass": _is_transparent_glass(obj),
        "verts_world": verts_world,
        "tris": tris,
    }


def _run_raycast_gap_checks(mesh_records):
    """
    Cast rays from outside the car toward the cabin and engine bay through critical seam/intake zones.
    A pass-through gap is detected if:
      (a) A ray aimed across the lower body/door/intake/bonnet-nose completely misses all solid vehicle geometry
          (passes straight through to empty space on the other side), OR
      (b) A ray aimed at an exterior-sealed zone (door seam, under-door sill, side intake, bonnet-nose seam)
          first hits an interior-only object (06_Interior_Cockpit) or passes directly into the cabin/engine void
          without hitting exterior bodywork, a closed duct wall, or a grille.
    """
    all_verts = []
    all_tris = []
    tri_meta = []  # (obj_name, category)

    for rec in mesh_records:
        if rec["is_glass"] or not rec["tris"]:
            continue
        cols = set(rec["collections"])
        if "06_Interior_Cockpit" in cols:
            cat = "interior"
        elif "05_Engine_V12" in cols:
            cat = "engine_internal"
        else:
            cat = "exterior_or_chassis"
        base = len(all_verts)
        all_verts.extend(rec["verts_world"])
        for a, b, c in rec["tris"]:
            all_tris.append((base + a, base + b, base + c))
            tri_meta.append((rec["name"], cat))

    if not all_tris:
        return {"total_rays": 0, "gap_hits": 0, "zones": {}}

    bvh = BVHTree.FromPolygons(all_verts, all_tris)

    zones = {}

    def test_zone(zone_name, rays, disallow_cats, max_dist=2.8):
        gaps = []
        for origin, direction in rays:
            d = Vector(direction).normalized()
            loc, normal, idx, dist = bvh.ray_cast(Vector(origin), d, max_dist)
            if idx is None:
                gaps.append({
                    "origin": [round(v, 3) for v in origin],
                    "dir": [round(v, 3) for v in d],
                    "reason": "pass_through_void",
                    "hit_obj": None,
                })
            else:
                h_name, h_cat = tri_meta[idx]
                if h_cat in disallow_cats:
                    gaps.append({
                        "origin": [round(v, 3) for v in origin],
                        "dir": [round(v, 3) for v in d],
                        "reason": f"exposed_{h_cat}",
                        "hit_obj": h_name,
                        "hit_pos": [round(v, 3) for v in loc],
                    })
        zones[zone_name] = {
            "rays": len(rays),
            "gaps": len(gaps),
            "samples": gaps[:8],
        }
        return len(gaps)

    # 1. Door rear seam & flank behind door (both sides, below glass beltline Z in [0.24..0.72], Y in [-0.52..-0.28])
    rays_rear_door = []
    for side in (-1.0, +1.0):
        for yi in range(7):
            y = -0.52 + yi * (0.24 / 6.0)
            for zi in range(7):
                z = 0.24 + zi * (0.48 / 6.0)
                rays_rear_door.append(((side * 1.40, y, z), (-side, 0.0, 0.0)))

    # 2. Under-door & door sill seam (both sides, Y in [-0.25..+0.92], Z in [0.16..0.28])
    rays_under_door = []
    for side in (-1.0, +1.0):
        for yi in range(10):
            y = -0.25 + yi * (1.17 / 9.0)
            for zi in range(4):
                z = 0.16 + zi * (0.12 / 3.0)
                rays_under_door.append(((side * 1.40, y, z), (-side, 0.0, 0.0)))

    # 3. Side intake aperture (both sides, Y in [-0.88..-0.36], Z in [0.26..0.74])
    # Must hit exterior bodywork, closed duct wall, intercooler, or grille — never pass through to cabin or void!
    rays_side_intake = []
    for side in (-1.0, +1.0):
        for yi in range(8):
            y = -0.88 + yi * (0.52 / 7.0)
            for zi in range(7):
                z = 0.26 + zi * (0.48 / 6.0)
                rays_side_intake.append(((side * 1.40, y, z), (-side, -0.15, 0.0)))

    # 4. Door front seam & A-pillar lower triangle (both sides, Y in [+0.86..+1.26], Z in [0.24..0.80])
    rays_front_door = []
    for side in (-1.0, +1.0):
        for yi in range(7):
            y = 0.86 + yi * (0.40 / 6.0)
            for zi in range(7):
                z = 0.24 + zi * (0.54 / 6.0)
                # Stay below the slanted windshield/A-pillar line (approx z_max = 0.76 + (1.26 - y)*0.32)
                if z < 0.74 + max(0.0, 1.24 - y) * 0.26:
                    rays_front_door.append(((side * 1.40, y, z), (-side, 0.0, 0.0)))

    # 5. Bonnet-to-nose & front intakes (looking from +Y toward -Y across X in [-0.82..+0.82], Z in [0.18..0.52])
    rays_front_nose = []
    for xi in range(11):
        x = -0.80 + xi * (1.60 / 10.0)
        for zi in range(6):
            z = 0.18 + zi * (0.32 / 5.0)
            rays_front_nose.append(((x, +2.80, z), (0.0, -1.0, 0.0)))

    # 6. Bonnet top downward check (Y in [+1.35..+2.35], X in [-0.65..+0.65] -> must not pass straight through to ground)
    rays_bonnet_top = []
    for xi in range(9):
        x = -0.60 + xi * (1.20 / 8.0)
        for yi in range(6):
            y = 1.38 + yi * (0.95 / 5.0)
            rays_bonnet_top.append(((x, y, +1.30), (0.0, 0.0, -1.0)))

    # 7. Rear fascia & engine bay horizontal check (from -Y looking +Y into tail)
    rays_rear_fascia = []
    for xi in range(9):
        x = -0.78 + xi * (1.56 / 8.0)
        for zi in range(5):
            z = 0.34 + zi * (0.40 / 4.0)
            rays_rear_fascia.append(((x, -2.80, z), (0.0, +1.0, 0.0)))

    total_gaps = 0
    total_gaps += test_zone("door_rear_seam", rays_rear_door, {"interior", "engine_internal"})
    total_gaps += test_zone("door_sill_under", rays_under_door, {"interior", "engine_internal"})
    total_gaps += test_zone("side_intake", rays_side_intake, {"interior", "engine_internal"})
    total_gaps += test_zone("door_front_apillar", rays_front_door, {"interior", "engine_internal"})
    total_gaps += test_zone("front_nose_intakes", rays_front_nose, {"interior"})
    total_gaps += test_zone("bonnet_top_seal", rays_bonnet_top, {"interior"})
    total_gaps += test_zone("rear_fascia_seal", rays_rear_fascia, {"interior"})

    total_rays = sum(z["rays"] for z in zones.values())
    return {"total_rays": total_rays, "gap_hits": total_gaps, "zones": zones}


def main():
    args = parse_args()

    # Ensure doors are closed during QA
    for pname in ("Pivot_ScissorDoor_L", "Pivot_ScissorDoor_R"):
        piv = bpy.data.objects.get(pname)
        if piv:
            piv.rotation_euler = (0.0, 0.0, 0.0)
    bpy.context.view_layer.update()
    depsgraph = bpy.context.evaluated_depsgraph_get()

    vehicle_objs = [o for o in bpy.data.objects if _is_vehicle_obj(o)]
    font_objs = []
    neg_scale_objs = []
    mesh_records = []

    for obj in vehicle_objs:
        # Negative scale / inverted world matrix check
        sx, sy, sz = obj.scale
        det = obj.matrix_world.to_3x3().determinant()
        if sx < 0 or sy < 0 or sz < 0 or det < 0:
            neg_scale_objs.append({
                "name": obj.name,
                "scale": [round(sx, 4), round(sy, 4), round(sz, 4)],
                "det": round(det, 5),
            })

        if obj.type == "FONT":
            font_objs.append(obj.name)

        if obj.type in ("MESH", "FONT", "CURVE"):
            rec = _analyze_evaluated_mesh(obj, depsgraph)
            if rec is not None:
                rec["obj_type"] = obj.type
                mesh_records.append(rec)

    # Aggregate totals (all evaluated objects vs MESH-only excluding FONT)
    total_tris = sum(r["triangles"] for r in mesh_records)
    total_nm = sum(r["non_manifold"] for r in mesh_records)
    total_nm_boundary = sum(r["nm_boundary"] for r in mesh_records)
    total_nm_complex = sum(r["nm_complex"] for r in mesh_records)
    total_nm_wire = sum(r["nm_wire"] for r in mesh_records)
    total_deg = sum(r["degenerate"] for r in mesh_records)
    total_inv = sum(r["inverted_normals"] for r in mesh_records)

    mesh_only = [r for r in mesh_records if r["obj_type"] == "MESH"]
    mesh_only_nm = sum(r["non_manifold"] for r in mesh_only)
    mesh_only_deg = sum(r["degenerate"] for r in mesh_only)
    mesh_only_inv = sum(r["inverted_normals"] for r in mesh_only)
    mesh_only_tris = sum(r["triangles"] for r in mesh_only)

    # Global vehicle bounding box
    bboxes = [r["bbox"] for r in mesh_records if r["bbox"] is not None]
    if bboxes:
        bmin = (min(b[0][0] for b in bboxes), min(b[0][1] for b in bboxes), min(b[0][2] for b in bboxes))
        bmax = (max(b[1][0] for b in bboxes), max(b[1][1] for b in bboxes), max(b[1][2] for b in bboxes))
        width_m = bmax[0] - bmin[0]
        length_m = bmax[1] - bmin[1]
        height_m = bmax[2] - bmin[2]
    else:
        bmin = bmax = (0.0, 0.0, 0.0)
        width_m = length_m = height_m = 0.0

    # Raycast pass-through gap checks
    gap_report = _run_raycast_gap_checks(mesh_records)

    # Top offenders by non-manifold, degenerate, inverted
    per_obj_clean = [
        {
            "name": r["name"],
            "obj_type": r["obj_type"],
            "collections": r["collections"],
            "triangles": r["triangles"],
            "non_manifold": r["non_manifold"],
            "nm_boundary": r["nm_boundary"],
            "nm_complex": r["nm_complex"],
            "degenerate": r["degenerate"],
            "inverted_normals": r["inverted_normals"],
        }
        for r in mesh_records
    ]

    top_nm = sorted(per_obj_clean, key=lambda x: x["non_manifold"], reverse=True)[: args.top_offenders]
    top_nm_mesh = sorted([x for x in per_obj_clean if x["obj_type"] == "MESH"], key=lambda x: x["non_manifold"], reverse=True)[: args.top_offenders]
    top_deg = sorted([x for x in per_obj_clean if x["degenerate"] > 0], key=lambda x: x["degenerate"], reverse=True)[: args.top_offenders]
    top_inv = sorted([x for x in per_obj_clean if x["inverted_normals"] > 0], key=lambda x: x["inverted_normals"], reverse=True)[: args.top_offenders]

    failures = []
    if total_nm > args.max_non_manifold:
        failures.append(f"non_manifold_edges={total_nm} > max={args.max_non_manifold}")
    if total_deg > args.max_degenerate:
        failures.append(f"degenerate_faces={total_deg} > max={args.max_degenerate}")
    if total_inv > args.max_inverted:
        failures.append(f"inverted_normals={total_inv} > max={args.max_inverted}")
    if len(neg_scale_objs) > args.max_neg_scale:
        failures.append(f"negative_scale_objects={len(neg_scale_objs)} > max={args.max_neg_scale}")
    if len(font_objs) > args.max_fonts:
        failures.append(f"font_objects={len(font_objs)} > max={args.max_fonts}")
    if gap_report["gap_hits"] > args.max_gap_rays:
        failures.append(f"raycast_gap_hits={gap_report['gap_hits']} > max={args.max_gap_rays}")

    summary = {
        "blend_file": bpy.data.filepath,
        "vehicle_objects": len(vehicle_objs),
        "evaluated_meshes": len(mesh_records),
        "mesh_only_objects": len(mesh_only),
        "total_triangles": total_tris,
        "mesh_only_triangles": mesh_only_tris,
        "bbox_min": [round(v, 4) for v in bmin],
        "bbox_max": [round(v, 4) for v in bmax],
        "dimensions_m": {
            "length_Y": round(length_m, 4),
            "width_X": round(width_m, 4),
            "height_Z": round(height_m, 4),
        },
        "metrics": {
            "non_manifold_edges": total_nm,
            "nm_boundary": total_nm_boundary,
            "nm_complex": total_nm_complex,
            "nm_wire": total_nm_wire,
            "degenerate_faces": total_deg,
            "inverted_normals": total_inv,
            "mesh_only_non_manifold": mesh_only_nm,
            "mesh_only_degenerate": mesh_only_deg,
            "mesh_only_inverted": mesh_only_inv,
            "negative_scale_objects": len(neg_scale_objs),
            "font_objects": len(font_objs),
            "raycast_gap_hits": gap_report["gap_hits"],
            "raycast_total_rays": gap_report["total_rays"],
        },
        "gap_zones": gap_report["zones"],
        "negative_scale_list": neg_scale_objs,
        "font_sample": font_objs[:20],
        "top_non_manifold": [x for x in top_nm if x["non_manifold"] > 0],
        "top_non_manifold_mesh_only": [x for x in top_nm_mesh if x["non_manifold"] > 0],
        "top_degenerate": top_deg,
        "top_inverted": top_inv,
        "passed": len(failures) == 0,
        "failures": failures,
    }

    print("=" * 72)
    print(f"MESH QA REPORT — {os.path.basename(bpy.data.filepath) or 'unsaved'}")
    print("=" * 72)
    print(f"  Vehicle objects     : {summary['vehicle_objects']} ({len(mesh_only)} MESH + {len(font_objs)} FONT)")
    print(f"  Total triangles     : {total_tris:,} (MESH-only: {mesh_only_tris:,})")
    print(f"  BBox (L x W x H)    : {length_m:.4f} m  x  {width_m:.4f} m  x  {height_m:.4f} m")
    print(f"    Y range (tail..nose): {bmin[1]:+.4f} .. {bmax[1]:+.4f} m")
    print(f"    X range (L..R)      : {bmin[0]:+.4f} .. {bmax[0]:+.4f} m")
    print(f"    Z range (gnd..top)  : {bmin[2]:+.4f} .. {bmax[2]:+.4f} m")
    print(f"  Non-manifold (ALL)  : {total_nm:,} (boundary={total_nm_boundary:,}, complex={total_nm_complex:,}, wire={total_nm_wire:,})")
    print(f"  Non-manifold (MESH) : {mesh_only_nm:,} | Degenerate (MESH): {mesh_only_deg:,} | Inverted (MESH): {mesh_only_inv:,}")
    print(f"  Degenerate (ALL)    : {total_deg:,}")
    print(f"  Inverted (ALL)      : {total_inv:,}")
    print(f"  Negative scale objs : {len(neg_scale_objs)}")
    print(f"  FONT objects        : {len(font_objs)}")
    print(f"  Raycast gap hits    : {gap_report['gap_hits']} / {gap_report['total_rays']} rays")
    for zname, zdata in gap_report["zones"].items():
        print(f"    - {zname:20s}: {zdata['gaps']:3d} / {zdata['rays']:3d} gaps")
    if summary["top_non_manifold_mesh_only"]:
        print("  Top non-manifold MESH objects:")
        for o in summary["top_non_manifold_mesh_only"][:8]:
            print(f"    * {o['name']:36s} nm={o['non_manifold']:5d} (b={o['nm_boundary']}, c={o['nm_complex']}) deg={o['degenerate']} inv={o['inverted_normals']}")
    print("=" * 72)
    if failures:
        print("RESULT: FAIL -> " + "; ".join(failures))
    else:
        print("RESULT: PASS")

    if args.json:
        os.makedirs(os.path.dirname(os.path.abspath(args.json)), exist_ok=True)
        with open(args.json, "w", encoding="utf-8") as f:
            json.dump(summary, f, indent=2)
        print(f"[mesh_qa] JSON written -> {args.json}")

    if failures and not args.no_fail:
        sys.exit(1)


if __name__ == "__main__":
    main()
