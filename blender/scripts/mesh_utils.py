# -*- coding: utf-8 -*-
"""
Utilidades Clase-A de modelado BMesh, fuentes TrueType de Windows, texto vectorial real
y creación limpia de paneles automotrices con topología de quads sin artefactos.
"""
import os
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix


def clear_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def get_or_create_collection(name, parent=None):
    if name in bpy.data.collections:
        return bpy.data.collections[name]
    col = bpy.data.collections.new(name)
    if parent is None:
        bpy.context.scene.collection.children.link(col)
    else:
        parent.children.link(col)
    return col


def link_object(obj, collection):
    for c in list(obj.users_collection):
        c.objects.unlink(obj)
    collection.objects.link(obj)
    return obj


def set_smooth_shading(mesh, smooth=True):
    n_polys = len(mesh.polygons)
    if n_polys > 0:
        mesh.polygons.foreach_set("use_smooth", [smooth] * n_polys)


def assign_material(obj, mat):
    if mat is None:
        return
    if len(obj.data.materials) == 0:
        obj.data.materials.append(mat)
    else:
        obj.data.materials[0] = mat


def load_system_font(filename):
    """Carga una fuente TrueType multiplataforma (Linux/macOS/Windows) con fallback seguro."""
    alias_map = {
        "bahnschrift.ttf": [
            "bahnschrift.ttf",
            "LiberationSans-Bold.ttf",
            "DejaVuSans-Bold.ttf",
            "NotoSans-Bold.ttf",
        ],
        "georgiai.ttf": [
            "georgiai.ttf",
            "LiberationSerif-Italic.ttf",
            "DejaVuSerif-Italic.ttf",
            "NotoSerif-Italic.ttf",
        ],
    }
    names = alias_map.get(filename.lower(), [filename])
    search_dirs = [
        "/usr/share/fonts/truetype/liberation",
        "/usr/share/fonts/truetype/dejavu",
        "/usr/share/fonts/truetype/noto",
        "/usr/share/fonts/truetype/freefont",
        "/Library/Fonts",
        "/System/Library/Fonts",
        r"C:\Windows\Fonts",
    ]
    for fname in names:
        for d in search_dirs:
            path = os.path.join(d, fname)
            if os.path.exists(path):
                for f in bpy.data.fonts:
                    if os.path.normcase(f.filepath) == os.path.normcase(path):
                        return f
                try:
                    return bpy.data.fonts.load(path)
                except Exception:
                    pass
    return bpy.data.fonts.get("Bfont Regular")


def create_vector_text_3d(name, body, loc, rot_euler, size, col, mat,
                          font_file="bahnschrift.ttf", extrude=0.002, bevel=0.0004,
                          space_character=1.05, align_x='CENTER', align_y='CENTER'):
    """Crea tipografía vectorial 3D con kerning real (sin roturas de espaciado!)."""
    fc = bpy.data.curves.new(type="FONT", name=f"{name}_Curve")
    fc.body = body
    fc.size = size
    fc.extrude = extrude
    fc.bevel_depth = bevel
    fc.bevel_resolution = 1
    fc.space_character = space_character
    fc.align_x = align_x
    fc.align_y = align_y
    fnt = load_system_font(font_file)
    if fnt is not None:
        fc.font = fnt
    obj = bpy.data.objects.new(name, fc)
    obj.location = loc
    obj.rotation_euler = rot_euler
    link_object(obj, col)
    assign_material(obj, mat)
    return obj


def add_standard_auto_modifiers(obj, subsurf=2, solidify=0.0, bevel_width=0.0,
                                mirror_x=False, mirror_clip=True, weighted_normal=True):
    if mirror_x:
        m = obj.modifiers.new("Mirror_X", 'MIRROR')
        m.use_axis = (True, False, False)
        m.use_clip = mirror_clip
        m.merge_threshold = 0.0005

    if subsurf > 0:
        s = obj.modifiers.new("Subsurf", 'SUBSURF')
        s.levels = max(1, subsurf - 1)
        s.render_levels = subsurf
        s.boundary_smooth = 'PRESERVE_CORNERS'

    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = -1.0
        sol.use_even_offset = True
        sol.use_rim = True

    if bevel_width > 0.0:
        bev = obj.modifiers.new("Bevel", 'BEVEL')
        bev.width = bevel_width
        bev.segments = 2
        bev.limit_method = 'WEIGHT'
        bev.harden_normals = False

    if weighted_normal:
        wn = obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
        wn.keep_sharp = True
        wn.weight = 60

    return obj


def create_patch_from_grid(
    name,
    grid,
    collection,
    mat=None,
    crease_u=None,
    crease_v=None,
    crease_border=0.0,
    flange_depth=0.0,
    flange_sides=None,
    flip_normals=False,
    mirror_x=False,
    mirror_clip=True,
    subsurf=2,
    solidify=0.004,
    weighted_normal=True,
    uv_scale=1.0,
):
    nu = len(grid)
    nv = len(grid[0])
    crease_u = crease_u or {}
    crease_v = crease_v or {}

    bm = bmesh.new()
    cl = bm.edges.layers.float.new("crease_edge")
    uv_layer = bm.loops.layers.uv.new("UVMap")

    verts = [[None] * nv for _ in range(nu)]
    for i in range(nu):
        for j in range(nv):
            p = grid[i][j]
            verts[i][j] = bm.verts.new((float(p[0]), float(p[1]), float(p[2])))
    bm.verts.ensure_lookup_table()

    # Calcular longitudes de arco acumuladas en U y V para UV sin distorsión en fibra de carbono!
    u_arc = np.zeros((nu, nv), dtype=float)
    v_arc = np.zeros((nu, nv), dtype=float)
    for i in range(1, nu):
        for j in range(nv):
            u_arc[i, j] = u_arc[i - 1, j] + np.linalg.norm(np.array(grid[i][j]) - np.array(grid[i - 1][j]))
    for i in range(nu):
        for j in range(1, nv):
            v_arc[i, j] = v_arc[i, j - 1] + np.linalg.norm(np.array(grid[i][j]) - np.array(grid[i][j - 1]))

    faces = []
    for i in range(nu - 1):
        for j in range(nv - 1):
            quad_idx = [(i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1)]
            if flip_normals:
                quad_idx = list(reversed(quad_idx))
            quad = [verts[a][b] for a, b in quad_idx]
            try:
                f = bm.faces.new(quad)
                faces.append((f, quad_idx))
            except ValueError:
                pass

    bm.edges.ensure_lookup_table()
    for f, qidx in faces:
        for loop, (a, b) in zip(f.loops, qidx):
            loop[uv_layer].uv = (v_arc[a, b] * uv_scale, u_arc[a, b] * uv_scale)

    for row_idx, cval in crease_u.items():
        r = row_idx if row_idx >= 0 else nu + row_idx
        if 0 <= r < nu:
            for j in range(nv - 1):
                e = bm.edges.get((verts[r][j], verts[r][j + 1]))
                if e is not None:
                    e[cl] = max(e[cl], float(cval))

    for col_idx, cval in crease_v.items():
        c = col_idx if col_idx >= 0 else nv + col_idx
        if 0 <= c < nv:
            for i in range(nu - 1):
                e = bm.edges.get((verts[i][c], verts[i + 1][c]))
                if e is not None:
                    e[cl] = max(e[cl], float(cval))

    if crease_border > 0.0:
        for e in bm.edges:
            if e.is_boundary:
                e[cl] = max(e[cl], float(crease_border))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    if flange_depth > 0.0 and flange_sides:
        side_edges = []
        if 'u0' in flange_sides:
            for j in range(nv - 1):
                e = bm.edges.get((verts[0][j], verts[0][j + 1]))
                if e:
                    side_edges.append(e)
        if 'u1' in flange_sides:
            for j in range(nv - 1):
                e = bm.edges.get((verts[nu - 1][j], verts[nu - 1][j + 1]))
                if e:
                    side_edges.append(e)
        if 'v0' in flange_sides:
            for i in range(nu - 1):
                e = bm.edges.get((verts[i][0], verts[i + 1][0]))
                if e:
                    side_edges.append(e)
        if 'v1' in flange_sides:
            for i in range(nu - 1):
                e = bm.edges.get((verts[i][nv - 1], verts[i + 1][nv - 1]))
                if e:
                    side_edges.append(e)
        side_edges = list(set(side_edges))
        if side_edges:
            for e in side_edges:
                e[cl] = max(e[cl], 0.88)
            res = bmesh.ops.extrude_edge_only(bm, edges=side_edges)
            new_verts = [g for g in res['geom'] if isinstance(g, bmesh.types.BMVert)]
            for v in new_verts:
                center = Vector((0.0, v.co.y * 0.85, 0.42))
                inward = center - v.co
                if inward.length > 1e-5:
                    inward.normalize()
                v.co += inward * flange_depth

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    link_object(obj, collection)
    assign_material(obj, mat)
    add_standard_auto_modifiers(
        obj,
        subsurf=subsurf,
        solidify=solidify,
        mirror_x=mirror_x,
        mirror_clip=mirror_clip,
        weighted_normal=weighted_normal,
    )
    return obj


def create_extruded_profile(
    name,
    points_3d,
    thickness_vec,
    collection,
    mat=None,
    bevel_width=0.002,
    subsurf=1,
    mirror_x=False,
    closed=True,
    crease_caps=0.78,
):
    bm = bmesh.new()
    cl = bm.edges.layers.float.new("crease_edge")
    bl = bm.edges.layers.float.new("bevel_weight_edge")

    front_verts = [bm.verts.new((float(p[0]), float(p[1]), float(p[2]))) for p in points_3d]
    tv = Vector(thickness_vec)
    back_verts = [bm.verts.new(v.co + tv) for v in front_verts]

    n = len(front_verts)
    if closed and n >= 3:
        try:
            bm.faces.new(front_verts)
            bm.faces.new(list(reversed(back_verts)))
        except ValueError:
            pass
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new([front_verts[i], front_verts[j], back_verts[j], back_verts[i]])
    else:
        for i in range(n - 1):
            bm.faces.new([front_verts[i], front_verts[i + 1], back_verts[i + 1], back_verts[i]])

    bm.edges.ensure_lookup_table()
    for e in bm.edges:
        e[cl] = crease_caps
        e[bl] = 1.0

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.y + co.x * 0.5, co.z + co.x * 0.5)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    link_object(obj, collection)
    assign_material(obj, mat)
    add_standard_auto_modifiers(
        obj,
        subsurf=subsurf,
        solidify=0.0,
        bevel_width=bevel_width,
        mirror_x=mirror_x,
        mirror_clip=False,
        weighted_normal=True,
    )
    return obj


def create_swept_tube(
    name,
    path_pts,
    radius_profile,
    collection,
    mat=None,
    n_ring=14,
    cap_ends=True,
    mirror_x=False,
    subsurf=1,
    aspect_z=1.0,
):
    bm = bmesh.new()
    pts = [Vector(p) for p in path_pts]
    n_path = len(pts)
    if callable(radius_profile):
        radii = [radius_profile(i / max(1, n_path - 1)) for i in range(n_path)]
    elif isinstance(radius_profile, (list, tuple)):
        radii = radius_profile
    else:
        radii = [float(radius_profile)] * n_path

    rings = []
    prev_up = Vector((0.0, 0.0, 1.0))
    for i, p in enumerate(pts):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == n_path - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        if tan.length < 1e-6:
            tan = Vector((0.0, 1.0, 0.0))
        side = tan.cross(prev_up)
        if side.length < 1e-4:
            side = tan.cross(Vector((1.0, 0.0, 0.0)))
        side.normalize()
        up = side.cross(tan).normalized()
        prev_up = up

        r = radii[i]
        ring = []
        for k in range(n_ring):
            ang = 2.0 * math.pi * k / n_ring
            offset = side * (math.cos(ang) * r) + up * (math.sin(ang) * r * aspect_z)
            ring.append(bm.verts.new(p + offset))
        rings.append(ring)

    for i in range(n_path - 1):
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            bm.faces.new([rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]])

    if cap_ends and len(rings) >= 2:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.y * 2.0, co.z * 2.0)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    link_object(obj, collection)
    assign_material(obj, mat)
    add_standard_auto_modifiers(obj, subsurf=subsurf, solidify=0.0, mirror_x=mirror_x, mirror_clip=False)
    return obj


def create_lofted_solid(
    name,
    sections,
    collection,
    mat=None,
    closed_ring=True,
    cap_ends=True,
    crease_ends=0.85,
    crease_rings=None,
    mirror_x=False,
    subsurf=1,
    bevel_width=0.0,
    uv_scale=1.0,
):
    bm = bmesh.new()
    cl = bm.edges.layers.float.new("crease_edge")
    crease_rings = crease_rings or {}

    rings = []
    for sec in sections:
        ring = [bm.verts.new((float(p[0]), float(p[1]), float(p[2]))) for p in sec]
        rings.append(ring)

    n_sec = len(rings)
    n_pts = len(rings[0])

    for i in range(n_sec - 1):
        lim = n_pts if closed_ring else n_pts - 1
        for k in range(lim):
            kn = (k + 1) % n_pts
            try:
                bm.faces.new([rings[i][k], rings[i][kn], rings[i + 1][kn], rings[i + 1][k]])
            except ValueError:
                pass

    if cap_ends and closed_ring and n_pts >= 3:
        try:
            bm.faces.new(list(reversed(rings[0])))
        except ValueError:
            pass
        try:
            bm.faces.new(rings[-1])
        except ValueError:
            pass
        for r_idx in (0, n_sec - 1):
            for k in range(n_pts):
                e = bm.edges.get((rings[r_idx][k], rings[r_idx][(k + 1) % n_pts]))
                if e:
                    e[cl] = max(e[cl], crease_ends)

    for r_idx, cval in crease_rings.items():
        ri = r_idx if r_idx >= 0 else n_sec + r_idx
        if 0 <= ri < n_sec:
            lim = n_pts if closed_ring else n_pts - 1
            for k in range(lim):
                e = bm.edges.get((rings[ri][k], rings[ri][(k + 1) % n_pts]))
                if e:
                    e[cl] = max(e[cl], float(cval))

    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = ((co.x + co.y * 0.7) * uv_scale, (co.z + co.y * 0.7) * uv_scale)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    link_object(obj, collection)
    assign_material(obj, mat)
    add_standard_auto_modifiers(
        obj,
        subsurf=subsurf,
        solidify=0.0,
        bevel_width=bevel_width,
        mirror_x=mirror_x,
        mirror_clip=False,
    )
    return obj


def create_beveled_box(name, center, size, collection, mat=None, rot_euler=(0, 0, 0),
                       bevel_width=0.004, segments=2, mirror_x=False):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    sx, sy, sz = size
    for v in bm.verts:
        v.co.x *= sx
        v.co.y *= sy
        v.co.z *= sz
    if bevel_width > 0:
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=bevel_width,
            segments=segments,
            affect='EDGES',
            clamp_overlap=True,
        )
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for loop in f.loops:
            co = loop.vert.co
            loop[uv_layer].uv = (co.x + co.y, co.z + co.y)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    obj.location = center
    obj.rotation_euler = rot_euler
    link_object(obj, collection)
    assign_material(obj, mat)
    if mirror_x:
        m = obj.modifiers.new("Mirror_X", 'MIRROR')
        m.use_axis = (True, False, False)
        m.use_clip = False
    wn = obj.modifiers.new("WeightedNormal", 'WEIGHTED_NORMAL')
    wn.keep_sharp = True
    return obj


def create_textured_quad(name, corners_4, col, mat):
    """corners_4 = [bottom-left, bottom-right, top-right, top-left] vistos desde el observador."""
    bm = bmesh.new()
    vs = [bm.verts.new(c) for c in corners_4]
    f = bm.faces.new(vs)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    for loop, uv in zip(f.loops, [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]):
        loop[uv_layer].uv = uv
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    obj = bpy.data.objects.new(name, me)
    link_object(obj, col)
    assign_material(obj, mat)
    return obj
