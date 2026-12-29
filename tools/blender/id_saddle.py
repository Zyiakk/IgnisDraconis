"""The saddle (stage 1b): an old leather saddle with bronze fittings on the back between the shoulders, where the dorsal crest has
its gap (rig.DORSAL_X). Built by tools/blender/id_model.py on the finished body, which it hugs (shrinkwrap):
  pad      a thick blanket over the top of the back, its edge a little worn,
  seat     a narrow raised seat on the pad (the back is far too wide to straddle; the rider's legs lie over the pad), with a low
           cantle behind and a high pommel in front, two leather-wrapped grips with bronze caps at the pommel,
  straps   a girth around the ribcage behind the front legs and a breast collar around the neck base, joined to the pad's front
           corners by two straps,
  bronze   rings where the straps meet the pad, buckles on the girth, rivets along the seat's edge.
Every vertex carries the attribute `sd_part` (0 pad, 1 seat, 2 strap, 3 bronze) for the bake; material slots Leather and Bronze."""
import math
import bpy, bmesh
from mathutils import Matrix, Vector

import id_model as M
from ignisdraconis import rig as R

PAD_X = (0.70, 2.22)        # m along the back (the dorsal gap runs 0.56 .. 2.29)
PAD_ANGLE = 62.0            # degrees down each flank from the top line
SEAT_X = (1.02, 2.02)       # cantle .. pommel
SEAT_W = 0.27               # half width of the raised seat
GIRTH_X = 0.82
COLLAR_X = 2.44             # between the crest spikes at 2.29 and 2.58
STRAP_W = 0.13
PAD_T = 0.035               # m: the blanket (dragon.SEAT_LIFT counts it)
STRAP_T = 0.022
PARTS = {"pad": 0, "seat": 1, "strap": 2, "bronze": 3}


def back_point(x, ang):
    """a point on the body loft's surface at x, `ang` degrees from the top line towards the left flank (y < 0)"""
    c, tan, up, w, above, below = M.body_frame(x)
    a = math.radians(90.0 - ang)          # 90 = top
    cy, sz = math.cos(a), math.sin(a)
    e = _expo(x)
    return c + Vector((0, -1, 0)) * (w * M._se(cy, e)) + up * ((above if sz > 0 else below) * M._se(sz, e))


def _expo(x):
    S = R.BODY
    for a, b in zip(S, S[1:]):
        if a[0] <= x <= b[0]: return a[5] + (b[5] - a[5]) * (x - a[0]) / (b[0] - a[0])
    return S[-1][5]


def back_top(x):
    c, tan, up, w, above, below = M.body_frame(x); return c + up * above


def _tag(o, part):
    a = o.data.attributes.new("sd_part", "FLOAT", "POINT")
    a.data.foreach_set("value", [float(PARTS[part])] * len(o.data.vertices))
    return o


def _hug(o, body, offset):
    s = o.modifiers.new("hug", "SHRINKWRAP"); s.target = body; s.wrap_method = "NEAREST_SURFACEPOINT"
    s.wrap_mode = "OUTSIDE_SURFACE"; s.offset = offset
    M.apply_mods(o)


def _sheet(name, rows):
    """a grid mesh from rows of points (all rows equally long)"""
    bm = bmesh.new(); vs = [[bm.verts.new(p) for p in r] for r in rows]
    for i in range(len(vs) - 1):
        for j in range(len(vs[0]) - 1):
            bm.faces.new((vs[i][j], vs[i][j + 1], vs[i + 1][j + 1], vs[i + 1][j]))
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    return M.new_obj(name, me)


def _thicken(o, t):
    # no even offset and no bevel: both blew single vertices of the wrapped sheets out to metres (a strap in a crease)
    s = o.modifiers.new("thick", "SOLIDIFY"); s.thickness = t; s.offset = 1.0; s.use_quality_normals = True
    M.apply_mods(o); M.outward(o)
    return o


def pad(body):
    """the blanket: a grid over the back, rounded corners (the outer rows pulled in towards the ends), wrapped onto the body"""
    nx, na = 40, 36
    rows = []
    for i in range(nx + 1):
        u = i / nx; x = PAD_X[0] + (PAD_X[1] - PAD_X[0]) * u
        # rounded corners: the reach down the flank shrinks near both ends
        reach = PAD_ANGLE * (1.0 - 0.35 * (abs(2 * u - 1) ** 6))
        rows.append([back_point(x, -reach + 2 * reach * j / na) for j in range(na + 1)])
    o = _sheet("saddle_pad", rows)
    _hug(o, body, 0.006)
    return _tag(_thicken(o, PAD_T), "pad")


def seat():
    """the raised seat: a loft along x; low in the middle, cantle behind, pommel in front; its bottom sinks into the pad"""
    st = []
    n = 14
    for i in range(n + 1):
        u = i / n; x = SEAT_X[0] + (SEAT_X[1] - SEAT_X[0]) * u
        top = back_top(x).z + PAD_T
        rise = 0.07 + 0.16 * max(0.0, (0.25 - u) / 0.25) ** 2 + 0.28 * max(0.0, (u - 0.72) / 0.28) ** 2
        w = SEAT_W * (1.0 - 0.45 * max(0.0, (u - 0.75) / 0.25) ** 1.5) * (1.0 - 0.15 * max(0.0, (0.15 - u) / 0.15))
        h = rise + 0.05
        st.append((x, top + rise - h / 2, w, h / 2, h / 2, 3.0))
    o = M.centre_loft("saddle_seat", st, sub=3)
    sm = o.modifiers.new("smooth", "SUBSURF"); sm.levels = 1; M.apply_mods(o)
    return _tag(o, "seat")


def grips():
    """two grips at the pommel, leather-wrapped, rising steeply and leaning a little forward; bronze caps (returned separately).
    idr-test-8 1.1: until 2026-12-29 they curved 13 cm forward to a cap 24 cm up, and her hands stopped short of them in the game;
    now they lean 6 cm forward to a cap 27 cm up: the cap 7 cm closer to her and 3 cm higher, the upper tube where her hands are"""
    out, caps = [], []
    for sy in (-1, 1):
        x0 = SEAT_X[1] - 0.10; base = Vector((x0, sy * 0.13, back_top(x0).z + PAD_T + 0.18))
        pts = M.bezier(base, base + Vector((0.02, sy * 0.02, 0.15)), base + Vector((0.06, sy * 0.05, 0.27)), 8)
        out.append(M.tube("saddle_grip", pts, [(0.032, 0.032)] * len(pts), n=12))
        caps.append(M.ellipsoid("saddle_cap", pts[-1] + Vector((0.01, 0, 0.012)), (0.045, 0.045, 0.035)))
    return out, caps


def ring_strap(name, x, body):
    """a strap around the body at x (a ribbon along the section, STRAP_W wide along the body), wrapped onto it"""
    c, tan, up, w, above, below = M.body_frame(x)
    pts = M.ring_pts(c, Vector((0, 1, 0)), up, w * 1.08, above * 1.08, below * 1.08, _expo(x), n=96)
    rows = [[p - tan * (STRAP_W / 2) for p in pts + pts[:1]], [p + tan * (STRAP_W / 2) for p in pts + pts[:1]]]
    o = _sheet(name, rows)
    sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = 2; sub.subdivision_type = "SIMPLE"; M.apply_mods(o)
    _hug(o, body, 0.008)
    return _tag(_thicken(o, STRAP_T), "strap")


def side_strap(name, a, b, body):
    """a strap from a to b over the body surface (left side; the caller mirrors it)"""
    n = 24; d = (b - a)
    rows = []
    for k in (-1, 1):
        row = []
        for i in range(n + 1):
            p = a.lerp(b, i / n)
            c, tan, up, w, above, below = M.body_frame(p.x)
            out = (p - c); out.x = 0; out = out.normalized()
            side = d.cross(out).normalized()
            row.append(p + side * (k * STRAP_W * 0.45) + out * 0.05)
        rows.append(row)
    o = _sheet(name, rows)
    sub = o.modifiers.new("sub", "SUBSURF"); sub.levels = 1; sub.subdivision_type = "SIMPLE"; M.apply_mods(o)
    _hug(o, body, PAD_T + 0.006)
    return _tag(_thicken(o, STRAP_T), "strap")


def torus(name, centre, normal, r_major, r_minor):
    bpy.ops.mesh.primitive_torus_add(major_radius=r_major, minor_radius=r_minor, major_segments=24, minor_segments=8)
    o = bpy.context.active_object; o.name = name
    o.data.transform(Vector((0, 0, 1)).rotation_difference(Vector(normal).normalized()).to_matrix().to_4x4())
    o.data.transform(Matrix.Translation(centre))
    return o


def bronze(body):
    """rings where the front straps meet the pad, buckles on the girth, rivets along the seat edge, caps of the grips"""
    out = []
    corner = back_point(PAD_X[1] - 0.06, PAD_ANGLE * 0.70)
    c, tan, up, w, above, below = M.body_frame(corner.x)
    n = (corner - c); n.x = 0; n = n.normalized()
    out.append(torus("saddle_ring", corner + n * (PAD_T + 0.02), n, 0.065, 0.013))
    gp = back_point(GIRTH_X, 92.0); c, *_ = M.body_frame(GIRTH_X); n = (gp - c); n.x = 0; n = n.normalized()
    bk = M.ellipsoid("saddle_buckle", (0, 0, 0), (0.05, 0.012, 0.09))
    bk.data.transform(Vector((0, -1, 0)).rotation_difference(n).to_matrix().to_4x4())
    bk.data.transform(Matrix.Translation(gp + n * 0.035)); out.append(bk)
    for i in range(9):                                    # rivets down the seat's flank
        x = SEAT_X[0] + 0.08 + (SEAT_X[1] - SEAT_X[0] - 0.22) * i / 8
        top = back_top(x).z + PAD_T
        out.append(M.ellipsoid("saddle_rivet", (x, -SEAT_W * 0.93, top + 0.035), (0.018, 0.010, 0.018)))
    return out


def build(body):
    """the whole saddle as one object (slots Leather, Bronze), every vertex tagged with sd_part"""
    leather = [pad(body), seat()]
    g, caps = grips(); leather += [_tag(o, "seat") for o in g]
    leather.append(ring_strap("saddle_girth", GIRTH_X, body))
    leather.append(ring_strap("saddle_collar", COLLAR_X, body))
    a = back_point(PAD_X[1] - 0.06, PAD_ANGLE * 0.70)
    b = back_point(COLLAR_X, 55.0)
    left = [side_strap("saddle_strap_l", a, b, body)]
    leather += left + M.mirrored(left)
    metal_l = bronze(body)
    metal = metal_l + M.mirrored(metal_l) + caps
    for o in metal: _tag(o, "bronze")
    L = M.join(leather, "saddle_leather"); Bz = M.join(metal, "saddle_bronze")
    for o, m in ((L, "Leather"), (Bz, "Bronze")):
        o.data.materials.clear(); o.data.materials.append(bpy.data.materials[m])
    s = M.join([L, Bz], "saddle")
    for p in s.data.polygons: p.use_smooth = True
    return s
