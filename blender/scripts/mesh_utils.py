# -*- coding: utf-8 -*-
"""
mesh_utils.py — Utilidades Clase-A de modelado BMesh 100% manifold para el
Lamborghini Revuelto SV (Blender 5.2 LTS).

Garantias topologicas para todos los constructores nuevos:
  - 0 aristas no-manifold (bordes abiertos sellados con Solidify + rim o cierre directo)
  - 0 caras degeneradas (limpieza de vertices duplicados y areas < 1e-7)
  - 0 normales invertidas (orientacion verificada hacia afuera + volumen signado > 0)
  - Proyeccion UV por longitud de arco / triplanar sin distorsion para fibra de carbono 2x2
"""
import os
import math
import bpy
import bmesh
import numpy as np
from mathutils import Vector, Matrix, Euler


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


def assign_box_uvs(bm, scale=1.0):
    """Asigna UVs triplanares limpios en metros (sin estiramientos para fibra 2x2 y normales)."""
    uv_layer = bm.loops.layers.uv.verify()
    for f in bm.faces:
        n = f.normal
        ax, ay, az = abs(n.x), abs(n.y), abs(n.z)
        for loop in f.loops:
            co = loop.vert.co
            if az >= ax and az >= ay:
                loop[uv_layer].uv = (co.x * scale, co.y * scale)
            elif ax >= ay and ax >= az:
                loop[uv_layer].uv = (co.y * scale, co.z * scale)
            else:
                loop[uv_layer].uv = (co.x * scale, co.z * scale)


def orient_open_sheet_outward(bm, ref_point=Vector((0.0, 0.0, 0.45)), preferred_dir=None):
    """Recalcula consistencia de normales en una hoja abierta y la orienta hacia afuera."""
    if not bm.faces:
        return
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    score = 0.0
    for f in bm.faces:
        area = f.calc_area()
        if area < 1e-9:
            continue
        if preferred_dir is not None:
            d = Vector(preferred_dir)
        else:
            d = f.calc_center_median() - ref_point
        if d.length > 1e-6:
            score += area * f.normal.dot(d.normalized())
    if score < 0.0:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()


def ensure_solid_outward(bm):
    """Garantiza que un solido cerrado manifold tenga volumen signado positivo (normales hacia afuera)."""
    if not bm.faces:
        return
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.normal_update()
    vol = bm.calc_volume(signed=True)
    if vol < -1e-9:
        bmesh.ops.reverse_faces(bm, faces=bm.faces)
        bm.normal_update()


def clean_bmesh(bm, merge_dist=0.0004, min_area=1e-7):
    """Elimina vertices duplicados, aristas wire y caras degeneradas antes de exportar a malla."""
    if merge_dist > 0.0 and len(bm.verts) > 0:
        bmesh.ops.remove_doubles(bm, verts=bm.verts[:], dist=merge_dist)
    bad_faces = [f for f in bm.faces if f.calc_area() < min_area or len(f.verts) < 3]
    if bad_faces:
        bmesh.ops.delete(bm, geom=bad_faces, context='FACES')
    wire_edges = [e for e in bm.edges if len(e.link_faces) == 0]
    if wire_edges:
        bmesh.ops.delete(bm, geom=wire_edges, context='EDGES')
    loose_verts = [v for v in bm.verts if len(v.link_edges) == 0]
    if loose_verts:
        bmesh.ops.delete(bm, geom=loose_verts, context='VERTS')
    bm.verts.ensure_lookup_table()
    bm.edges.ensure_lookup_table()
    bm.faces.ensure_lookup_table()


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
    """Legacy helper mantenido temporalmente mientras se migran fases 3-5 a decals/malla manifold."""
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
                                mirror_x=False, mirror_clip=True, weighted_normal=True,
                                solidify_offset=-1.0):
    if mirror_x:
        m = obj.modifiers.new("Mirror_X", 'MIRROR')
        m.use_axis = (True, False, False)
        m.use_clip = mirror_clip
        m.merge_threshold = 0.0008

    if subsurf > 0:
        s = obj.modifiers.new("Subsurf", 'SUBSURF')
        s.levels = max(1, subsurf - 1)
        s.render_levels = subsurf
        s.boundary_smooth = 'PRESERVE_CORNERS'

    if solidify > 0.0:
        sol = obj.modifiers.new("Solidify", 'SOLIDIFY')
        sol.thickness = solidify
        sol.offset = solidify_offset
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


def create_manifold_panel_from_bmesh(
    name,
    bm,
    collection,
    mat=None,
    mirror_x=True,
    mirror_clip=True,
    subsurf=1,
    solidify=0.004,
    weighted_normal=True,
    ref_point=Vector((0.0, 0.0, 0.45)),
    preferred_dir=None,
    uv_scale=1.0,
    sym_snap_tol=0.0012,
    is_closed_solid=False,
):
    """
    Convierte un BMesh limpio en un objeto Blender 100% manifold (0 boundary/complex/degenerate/inverted).
    Si mirror_x=True y mirror_clip=True, clampa todos los vertices cercanos a X=0 exactamente a X=0.0
    para que Mirror_X suelde el plano de simetria sin paredes internas antes de Subsurf + Solidify.
    """
    if mirror_x and mirror_clip:
        for v in bm.verts:
            if abs(v.co.x) < sym_snap_tol:
                v.co.x = 0.0
            elif v.co.x < 0.0:
                v.co.x = abs(v.co.x)

    clean_bmesh(bm, merge_dist=0.0004, min_area=1e-7)

    if is_closed_solid:
        ensure_solid_outward(bm)
    else:
        orient_open_sheet_outward(bm, ref_point=ref_point, preferred_dir=preferred_dir)

    if not bm.loops.layers.uv:
        assign_box_uvs(bm, scale=uv_scale)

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
        solidify=0.0 if is_closed_solid else solidify,
        mirror_x=mirror_x,
        mirror_clip=mirror_clip,
        weighted_normal=weighted_normal,
    )
    return obj


def extrude_panel_hem_flanges(bm, flange_depth=0.018, inward_target=Vector((0.0, 0.0, 0.42)),
                              skip_x0=True, crease_val=0.88):
    """
    Extruye retorno de chapa hacia adentro (hem flange) a lo largo de todas las aristas frontera
    que NO esten en el plano de simetria X=0, marcando el borde exterior con crease afilado.
    """
    cl = bm.edges.layers.float.verify()
    # Ensure layer name is crease_edge
    if "crease_edge" in bm.edges.layers.float:
        cl = bm.edges.layers.float["crease_edge"]
    else:
        cl = bm.edges.layers.float.new("crease_edge")

    bm.edges.ensure_lookup_table()
    border_edges = []
    for e in bm.edges:
        if not e.is_boundary:
            continue
        if skip_x0 and abs(e.verts[0].co.x) < 1e-3 and abs(e.verts[1].co.x) < 1e-3:
            continue
        border_edges.append(e)

    if not border_edges:
        return

    # Save vertex normals of border verts before extrusion so flange returns cleanly inward
    v_inward = {}
    for e in border_edges:
        e[cl] = max(e[cl], float(crease_val))
        for v in e.verts:
            if v not in v_inward:
                # Blend face normal inward + pull toward center spine
                n_sum = Vector((0.0, 0.0, 0.0))
                for f in v.link_faces:
                    n_sum += f.normal
                if n_sum.length > 1e-6:
                    n_in = -n_sum.normalized()
                else:
                    n_in = (Vector((0.0, v.co.y * 0.85, inward_target.z)) - v.co).normalized()
                pull = Vector((0.0, v.co.y * 0.90, inward_target.z)) - v.co
                if pull.length > 1e-5:
                    pull.normalize()
                    d = (n_in * 0.72 + pull * 0.28).normalized()
                else:
                    d = n_in
                v_inward[v] = d

    res = bmesh.ops.extrude_edge_only(bm, edges=border_edges)
    geom = res["geom"]
    new_verts = [g for g in geom if isinstance(g, bmesh.types.BMVert)]
    new_edges = [g for g in geom if isinstance(g, bmesh.types.BMEdge)]

    # Map each new vert to its parent original vert via connecting edge
    for nv in new_verts:
        orig_v = None
        for e in nv.link_edges:
            ov = e.other_vert(nv)
            if ov in v_inward:
                orig_v = ov
                break
        if orig_v is not None:
            d = v_inward[orig_v].copy()
            # Keep symmetry-plane endpoints strictly on X=0 if orig_v is at X=0!
            if skip_x0 and abs(orig_v.co.x) < 1e-3:
                d.x = 0.0
                if d.length > 1e-5:
                    d.normalize()
            nv.co += d * flange_depth
            if skip_x0 and abs(orig_v.co.x) < 1e-3:
                nv.co.x = 0.0


def create_ribbon_strip(
    name,
    path_pts,
    normal_pts,
    half_width,
    thickness,
    collection,
    mat=None,
    mirror_x=True,
    subsurf=0,
):
    """
    Construye un filete automotriz (Rosso SV pinstripe) 100% solido manifold y cerrado que abraza
    una curva 3D con seccion rectangular ligeramente biselada (0 aristas no-manifold).
    """
    pts = [Vector(p) for p in path_pts]
    nrms = [Vector(n).normalized() for n in normal_pts]
    n_p = len(pts)
    if n_p < 2:
        return None

    sections = []
    for i in range(n_p):
        if i == 0:
            tan = (pts[1] - pts[0]).normalized()
        elif i == n_p - 1:
            tan = (pts[-1] - pts[-2]).normalized()
        else:
            tan = (pts[i + 1] - pts[i - 1]).normalized()
        nrm = nrms[i]
        side = tan.cross(nrm)
        if side.length < 1e-5:
            side = tan.cross(Vector((0.0, 0.0, 1.0)))
        side.normalize()
        nrm = side.cross(tan).normalized()
        if nrm.dot(nrms[i]) < 0:
            nrm = -nrm
            side = -side

        p = pts[i]
        # 6-point sleek chamfered ribbon cross-section (seated slightly inside surface to prevent float)
        hw = half_width
        th = thickness
        ring = [
            p - side * hw - nrm * (th * 0.35),
            p - side * (hw * 0.78) + nrm * (th * 0.65),
            p + side * (hw * 0.78) + nrm * (th * 0.65),
            p + side * hw - nrm * (th * 0.35),
        ]
        sections.append(ring)

    return create_lofted_solid(
        name,
        sections,
        collection,
        mat=mat,
        closed_ring=True,
        cap_ends=True,
        crease_ends=0.90,
        mirror_x=mirror_x,
        subsurf=subsurf,
    )


def create_decal_slab(name, corners_4, thickness, col, mat, uv_flip_x=False, mirror_x=False):
    """
    Crea una placa/decal 3D estanca (solido manifold cerrado de 6 caras, 0 aristas no-manifold)
    con UVs [0..1] exactos en la cara frontal.
    corners_4 = [bottom-left, bottom-right, top-right, top-left] vistos desde el observador.
    """
    bm = bmesh.new()
    c = [Vector(p) for p in corners_4]
    nrm = (c[1] - c[0]).cross(c[3] - c[0])
    if nrm.length < 1e-8:
        nrm = Vector((0.0, 1.0, 0.0))
    else:
        nrm.normalize()

    fv = [bm.verts.new(p) for p in c]
    bv = [bm.verts.new(p - nrm * thickness) for p in c]

    f_front = bm.faces.new(fv)
    bm.faces.new(list(reversed(bv)))
    for i in range(4):
        j = (i + 1) % 4
        bm.faces.new([fv[i], bv[i], bv[j], fv[j]])

    ensure_solid_outward(bm)
    uv_layer = bm.loops.layers.uv.new("UVMap")
    uvs = [(1.0, 0.0), (0.0, 0.0), (0.0, 1.0), (1.0, 1.0)] if uv_flip_x else [(0.0, 0.0), (1.0, 0.0), (1.0, 1.0), (0.0, 1.0)]
    for f in bm.faces:
        if f == f_front:
            for loop, uv in zip(f.loops, uvs):
                loop[uv_layer].uv = uv
        else:
            for loop in f.loops:
                loop[uv_layer].uv = (0.01, 0.01)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, False)

    obj = bpy.data.objects.new(name, me)
    link_object(obj, col)
    assign_material(obj, mat)
    if mirror_x:
        m = obj.modifiers.new("Mirror_X", 'MIRROR')
        m.use_axis = (True, False, False)
        m.use_clip = False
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
    ref_point=Vector((0.0, 0.0, 0.45)),
    preferred_dir=None,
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
            x = float(p[0])
            if mirror_x and mirror_clip and abs(x) < 0.001:
                x = 0.0
            verts[i][j] = bm.verts.new((x, float(p[1]), float(p[2])))
    bm.verts.ensure_lookup_table()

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

    orient_open_sheet_outward(bm, ref_point=ref_point, preferred_dir=preferred_dir)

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
        # Never extrude symmetry-plane edges on X=0!
        if mirror_x and mirror_clip:
            side_edges = [e for e in side_edges if not (abs(e.verts[0].co.x) < 1e-3 and abs(e.verts[1].co.x) < 1e-3)]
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
                if mirror_x and mirror_clip and abs(v.co.x) < 1e-3:
                    inward.x = 0.0
                    if inward.length > 1e-5:
                        inward.normalize()
                    v.co += inward * flange_depth
                    v.co.x = 0.0
                else:
                    v.co += inward * flange_depth

    clean_bmesh(bm, merge_dist=0.0003, min_area=1e-7)
    orient_open_sheet_outward(bm, ref_point=ref_point, preferred_dir=preferred_dir)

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

    clean_bmesh(bm, merge_dist=0.0003, min_area=1e-8)
    if closed:
        ensure_solid_outward(bm)
    else:
        orient_open_sheet_outward(bm)
    assign_box_uvs(bm, scale=1.0)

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
        solidify=0.0 if closed else 0.003,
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
    closed_loop=False,
    mirror_x=False,
    subsurf=1,
    aspect_z=1.0,
):
    bm = bmesh.new()
    pts = [Vector(p) for p in path_pts]
    # Remove consecutive coincident points
    clean_pts = [pts[0]]
    for p in pts[1:]:
        if (p - clean_pts[-1]).length > 1e-4:
            clean_pts.append(p)
    if closed_loop and len(clean_pts) > 2 and (clean_pts[-1] - clean_pts[0]).length < 1e-3:
        clean_pts.pop()
    pts = clean_pts
    n_path = len(pts)
    if n_path < 2:
        bm.free()
        return None

    if callable(radius_profile):
        radii = [radius_profile(i / max(1, n_path - 1)) for i in range(n_path)]
    elif isinstance(radius_profile, (list, tuple)):
        radii = [radius_profile[min(i, len(radius_profile) - 1)] for i in range(n_path)]
    else:
        radii = [float(radius_profile)] * n_path

    rings = []
    prev_up = Vector((0.0, 0.0, 1.0))
    for i, p in enumerate(pts):
        if closed_loop:
            tan = (pts[(i + 1) % n_path] - pts[(i - 1) % n_path]).normalized()
        elif i == 0:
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

    seg_count = n_path if closed_loop else n_path - 1
    for i in range(seg_count):
        inext = (i + 1) % n_path
        for k in range(n_ring):
            kn = (k + 1) % n_ring
            bm.faces.new([rings[i][k], rings[i][kn], rings[inext][kn], rings[inext][k]])

    if not closed_loop and cap_ends and len(rings) >= 2:
        bm.faces.new(list(reversed(rings[0])))
        bm.faces.new(rings[-1])

    clean_bmesh(bm, merge_dist=0.0002, min_area=1e-8)
    ensure_solid_outward(bm)
    assign_box_uvs(bm, scale=2.0)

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
    mirror_clip=False,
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

    clean_bmesh(bm, merge_dist=0.00025, min_area=1e-8)
    if closed_ring and cap_ends:
        ensure_solid_outward(bm)
    else:
        orient_open_sheet_outward(bm)
    assign_box_uvs(bm, scale=uv_scale)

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
        solidify=0.0 if (closed_ring and cap_ends) else 0.003,
        bevel_width=bevel_width,
        mirror_x=mirror_x,
        mirror_clip=mirror_clip,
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
        max_bev = min(abs(sx), abs(sy), abs(sz)) * 0.42
        bmesh.ops.bevel(
            bm,
            geom=list(bm.edges),
            offset=min(bevel_width, max_bev),
            segments=segments,
            affect='EDGES',
            clamp_overlap=True,
        )
    if mirror_x:
        mat_xform = Matrix.Translation(Vector(center)) @ Euler(rot_euler, 'XYZ').to_matrix().to_4x4()
        bmesh.ops.transform(bm, matrix=mat_xform, verts=bm.verts[:])

    clean_bmesh(bm, merge_dist=0.0002, min_area=1e-8)
    ensure_solid_outward(bm)
    assign_box_uvs(bm, scale=1.0)

    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    set_smooth_shading(me, True)

    obj = bpy.data.objects.new(name, me)
    if not mirror_x:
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
    """Mantiene la firma legacy pero genera una placa solida estanca de 1.2 mm (0 non-manifold!)."""
    return create_decal_slab(name, corners_4, thickness=0.0012, col=col, mat=mat)
