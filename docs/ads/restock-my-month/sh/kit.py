"""A small modelling kit on top of Blender's Python module.  Everything in the film is built from these few soft shapes."""
import bpy, bmesh, math, random
from math import pi, sin, cos, tau, hypot
from mathutils import Vector, Matrix, Euler

def lin(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c)

_M = {}
def mat(col, rough=.45, metal=0., coat=0., emit=0., sheen=0., name=None):
    k = (col, rough, metal, coat, emit, sheen)
    if k in _M: return _M[k]
    m = bpy.data.materials.new(name or f"{col}_{rough}"); m.use_nodes = True; b = m.node_tree.nodes['Principled BSDF']; c = (*lin(col), 1)
    b.inputs['Base Color'].default_value = c; b.inputs['Roughness'].default_value = rough; b.inputs['Metallic'].default_value = metal
    b.inputs['Coat Weight'].default_value = coat; b.inputs['Coat Roughness'].default_value = .12
    if sheen: b.inputs['Sheen Weight'].default_value = sheen
    if emit: b.inputs['Emission Color'].default_value = c; b.inputs['Emission Strength'].default_value = emit
    _M[k] = m; return m

def wood(a, b, axis=0, rough=.5, scale=1., seed=0.):
    """Light wood: long soft grain along one axis."""
    k = ('w', a, b, axis, rough, scale, seed)
    if k in _M: return _M[k]
    m = bpy.data.materials.new('wood'); m.use_nodes = True; t = m.node_tree; N = t.nodes; L = t.links; p = N['Principled BSDF']; p.inputs['Roughness'].default_value = rough
    tc = N.new('ShaderNodeTexCoord'); mp = N.new('ShaderNodeMapping'); nz = N.new('ShaderNodeTexNoise'); r = N.new('ShaderNodeValToRGB')
    s = [9 * scale] * 3; s[axis] = .7 * scale; mp.inputs['Scale'].default_value = s; mp.inputs['Location'].default_value = (seed, seed * 1.7, seed * .6)
    nz.inputs['Scale'].default_value = 1.6; nz.inputs['Detail'].default_value = 4; nz.inputs['Distortion'].default_value = .6
    r.color_ramp.elements[0].position = .3; r.color_ramp.elements[0].color = (*lin(a), 1); r.color_ramp.elements[1].position = .72; r.color_ramp.elements[1].color = (*lin(b), 1)
    L.new(tc.outputs['Object'], mp.inputs[0]); L.new(mp.outputs[0], nz.inputs['Vector']); L.new(nz.outputs[0], r.inputs[0]); L.new(r.outputs[0], p.inputs['Base Color'])
    _M[k] = m; return m

def link(o): bpy.context.scene.collection.objects.link(o); return o

def obj(verts, faces, m, name='o', smooth=True, fm=None):
    me = bpy.data.meshes.new(name); me.from_pydata([tuple(v) for v in verts], [], faces)
    ms = m if isinstance(m, (list, tuple)) else [m]
    for x in ms: me.materials.append(x)
    if fm: me.polygons.foreach_set('material_index', fm)
    b = bmesh.new(); b.from_mesh(me); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6); bmesh.ops.recalc_face_normals(b, faces=b.faces); b.to_mesh(me); b.free()
    me.polygons.foreach_set('use_smooth', [smooth] * len(me.polygons)); me.update()
    return link(bpy.data.objects.new(name, me))

def solid(o):
    """Apply modifiers and curves: hand back a plain mesh object with the same place."""
    dg = bpy.context.evaluated_depsgraph_get(); me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); n = link(bpy.data.objects.new(o.name, me)); n.matrix_world = o.matrix_world.copy()
    bpy.data.objects.remove(o); return n

def fil(P, closed=False, n=6):
    """Round the corners of a polyline: points are (x, y) or (x, y, radius)."""
    out = []; N = len(P)
    for i, p in enumerate(P):
        f = p[2] if len(p) > 2 else 0
        if not f or (not closed and i in (0, N - 1)): out.append((p[0], p[1])); continue
        a, b, c = Vector(P[i - 1][:2]), Vector(p[:2]), Vector(P[(i + 1) % N][:2]); u = a - b; v = c - b; lu, lv = u.length, v.length; u /= lu; v /= lv
        ang = math.acos(max(-1, min(1, u.dot(v)))); d = min(f / max(1e-4, math.tan(ang / 2)), lu * .49, lv * .49); r = d * math.tan(ang / 2); ctr = b + (u + v).normalized() * (r / max(1e-4, sin(ang / 2)))
        s, e = b + u * d - ctr, b + v * d - ctr; a0 = math.atan2(s.y, s.x); a1 = math.atan2(e.y, e.x); da = (a1 - a0 + pi) % tau - pi
        out += [(ctr.x + r * cos(a0 + da * k / n), ctr.y + r * sin(a0 + da * k / n)) for k in range(n + 1)]
    return out

def lathe(P, m, seg=48, mod=None, n=6, name='lathe', mi=None):
    """Turn a profile of (r, z[, fillet]) around the z axis; mod(angle, r, z) may shape it."""
    P = fil(P, n=n); V = []; F = []; FM = []
    for r, z in P:
        for k in range(seg):
            a = tau * k / seg; q, w = (mod(a, r, z) if mod else (r, z)); V.append((q * cos(a), q * sin(a), w))
    for i in range(len(P) - 1):
        for k in range(seg): F.append((i * seg + k, i * seg + (k + 1) % seg, (i + 1) * seg + (k + 1) % seg, (i + 1) * seg + k)); FM.append(mi(k, seg, P[i]) if mi else 0)
    return obj(V, F, m, name, fm=FM)

def ext(P, h, m, b=.015, n=6, z=0., name='ext'):
    """An outline (closed, corners may carry a radius) with thickness h and softly rounded edges, lying on z."""
    P = fil(P, closed=True, n=n); cu = bpy.data.curves.new(name, 'CURVE'); cu.dimensions = '2D'; cu.fill_mode = 'BOTH'; b = min(b, h / 2 * .98); cu.extrude = h / 2 - b; cu.bevel_depth = b; cu.bevel_resolution = 3; cu.offset = -b
    s = cu.splines.new('POLY'); s.points.add(len(P) - 1); s.use_cyclic_u = True
    for q, p in zip(s.points, P): q.co = (p[0], p[1], 0, 1)
    cu.materials.append(m); o = link(bpy.data.objects.new(name, cu)); o.location.z = z + h / 2; bpy.context.view_layer.update(); o = solid(o); return smooth(o)

def smooth(o, ang=40):
    o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); b = bmesh.new(); b.from_mesh(o.data); bmesh.ops.remove_doubles(b, verts=b.verts, dist=1e-6)
    for e in b.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(ang))
    b.to_mesh(o.data); b.free(); w = o.modifiers.new('w', 'WEIGHTED_NORMAL'); w.keep_sharp = True; bpy.context.view_layer.update(); return solid(o)

def box(sx, sy, sz, m, f=.03, at=(0, 0, 0), rot=(0, 0, 0), seg=4, name='box'):
    """A box with rounded edges standing on z = at.z."""
    me = bpy.data.meshes.new(name); b = bmesh.new(); bmesh.ops.create_cube(b, size=1); bmesh.ops.scale(b, vec=(sx, sy, sz), verts=b.verts); b.to_mesh(me); b.free(); me.materials.append(m)
    me.polygons.foreach_set('use_smooth', [True] * len(me.polygons)); o = link(bpy.data.objects.new(name, me)); v = o.modifiers.new('b', 'BEVEL'); v.width = min(f, min(sx, sy, sz) * .49); v.segments = seg; v.limit_method = 'NONE'; v.harden_normals = True
    bpy.context.view_layer.update(); o = solid(o); return at_(o, at[0], at[1], at[2] + sz / 2, *rot)

def ball(r, m, at=(0, 0, 0), s=(1, 1, 1), seg=28, rot=(0, 0, 0)):
    me = bpy.data.meshes.new('ball'); b = bmesh.new(); bmesh.ops.create_uvsphere(b, u_segments=seg, v_segments=max(6, seg // 2), radius=r); b.to_mesh(me); b.free(); me.materials.append(m); me.polygons.foreach_set('use_smooth', [True] * len(me.polygons))
    o = link(bpy.data.objects.new('ball', me)); o.scale = s; return at_(o, *at, *rot)

def ring(R, r, m, a0=0., a1=tau, seg=56, sec=20, flat=1., at=(0, 0, 0), rot=(0, 0, 0), sweep=None, rr=None):
    """A torus (or an arc of one); sweep(u) gives the range of the tube's angle, for icing."""
    full = abs(a1 - a0 - tau) < 1e-6; V = []; F = []; nu = seg if full else seg + 1
    for i in range(nu):
        u = a0 + (a1 - a0) * i / seg; lo, hi = sweep(u) if sweep else (0, tau); q = rr(u) if rr else r
        for j in range(sec + (1 if sweep else 0)):
            v = lo + (hi - lo) * j / sec; V.append(((R + q * cos(v)) * cos(u), (R + q * cos(v)) * sin(u), q * sin(v) * flat))
    c = sec + (1 if sweep else 0)
    for i in range(seg):
        for j in range(sec):
            a, b = i * c + j, i * c + (j + 1) % c; d = ((i + 1) % nu) * c; F.append((a, d + j, d + (j + 1) % c, b))
    return at_(obj(V, F, m, 'ring'), *at, *rot)

def tube(P, r, m, caps=True, closed=False, res=8):
    cu = bpy.data.curves.new('tube', 'CURVE'); cu.dimensions = '3D'; cu.bevel_depth = r; cu.bevel_resolution = 5; cu.resolution_u = res; cu.use_fill_caps = True; s = cu.splines.new('NURBS' if len(P) > 2 else 'POLY'); s.points.add(len(P) - 1)
    for q, p in zip(s.points, P): q.co = (*p, 1)
    if len(P) > 2: s.use_endpoint_u = True; s.order_u = 3
    s.use_cyclic_u = closed; cu.materials.append(m); o = link(bpy.data.objects.new('tube', cu)); bpy.context.view_layer.update(); o = solid(o); o.data.polygons.foreach_set('use_smooth', [True] * len(o.data.polygons)); parts = [o]
    if caps and not closed: parts += [ball(r, m, P[0], seg=16), ball(r, m, P[-1], seg=16)]
    return join(parts)

def text(s, size, m, font, h=.004, at=(0, 0, 0), align='LEFT', sp=1.):
    cu = bpy.data.curves.new('t', 'FONT'); cu.body = s; cu.font = font; cu.size = size; cu.extrude = h / 2; cu.align_x = align; cu.space_character = sp; cu.resolution_u = 6; cu.materials.append(m); o = link(bpy.data.objects.new('t', cu)); bpy.context.view_layer.update(); return at_(solid(o), *at)

def at_(o, x=0, y=0, z=0, rx=0, ry=0, rz=0, s=None):
    o.location = (x, y, z); o.rotation_euler = (rx, ry, rz)
    if s is not None: o.scale = (s, s, s) if isinstance(s, (int, float)) else s
    return o

def mv(o, x=0, y=0, z=0): o.location += Vector((x, y, z)); return o

def join(parts, name=None):
    """One mesh, origin at the world's origin."""
    parts = [p for p in parts if p is not None]; bpy.context.view_layer.update(); a = parts[0]
    e = link(bpy.data.objects.new(name or 'part', bpy.data.meshes.new(name or 'part')))
    with bpy.context.temp_override(active_object=e, object=e, selected_objects=[e, *parts], selected_editable_objects=[e, *parts]): bpy.ops.object.join()
    return e

def turn(o, rx=0, ry=0, rz=0, x=0, y=0, z=0, s=1., rest=None):
    """Turn, move and scale a finished model for good; rest puts its lowest point on that height."""
    o.data.transform(o.matrix_basis); o.matrix_basis = Matrix.Identity(4); o.data.transform(Matrix.Translation((x, y, z)) @ Euler((rx, ry, rz)).to_matrix().to_4x4() @ Matrix.Scale(s, 4))
    if rest is not None: o.data.transform(Matrix.Translation((0, 0, rest - min(v.co.z for v in o.data.vertices))))
    o.data.update(); return o

def star(R, r, n=5, f=.01, a0=pi / 2): return [((R if k % 2 == 0 else r) * cos(a0 + pi * k / n), (R if k % 2 == 0 else r) * sin(a0 + pi * k / n), f) for k in range(2 * n)]
def rr(w, h, r): return [(-w / 2, -h / 2, r), (w / 2, -h / 2, r), (w / 2, h / 2, r), (-w / 2, h / 2, r)]
def heart(s, n=40): return [(s * 16 * sin(tau * k / n) ** 3 / 16, s * (13 * cos(tau * k / n) - 5 * cos(2 * tau * k / n) - 2 * cos(3 * tau * k / n) - cos(4 * tau * k / n)) / 16) for k in range(n)]

def blobs(L, mats, sub=2):
    """Many small balls in one mesh: (x, y, z, r, material) or (x, y, z, r, material, (sx, sy, sz))."""
    b = bmesh.new(); bmesh.ops.create_icosphere(b, subdivisions=sub, radius=1); b.verts.index_update(); T = [v.co.copy() for v in b.verts]; Q = [[v.index for v in f.verts] for f in b.faces]; b.free(); V = []; F = []; FM = []
    for p in L:
        s = p[5] if len(p) > 5 else (1, 1, 1); n = len(V); V += [(p[0] + t.x * p[3] * s[0], p[1] + t.y * p[3] * s[1], p[2] + t.z * p[3] * s[2]) for t in T]; F += [[i + n for i in q] for q in Q]; FM += [p[4]] * len(Q)
    return obj(V, F, mats, 'blobs', fm=FM)

def pills(L, mats, seg=10):
    """Many small capsules in one mesh: (middle, direction, length, radius, material)."""
    V = []; F = []; FM = []; prof = [(sin(pi / 2 * k / 3), -cos(pi / 2 * k / 3), -1) for k in range(4)] + [(cos(pi / 2 * k / 3), sin(pi / 2 * k / 3), 1) for k in range(4)]
    for p, d, l, r, mi in L:
        q = Vector((0, 0, 1)).rotation_difference(Vector(d).normalized()); n = len(V); p = Vector(p)
        for a, z, side in prof: V += [tuple(p + q @ Vector((a * r * cos(tau * k / seg), a * r * sin(tau * k / seg), z * r + side * l / 2))) for k in range(seg)]
        for i in range(len(prof) - 1):
            for k in range(seg): F.append((n + i * seg + k, n + i * seg + (k + 1) % seg, n + (i + 1) * seg + (k + 1) % seg, n + (i + 1) * seg + k)); FM.append(mi)
    return obj(V, F, mats, 'pills', fm=FM)
