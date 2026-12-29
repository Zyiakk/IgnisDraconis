"""Blender (headless): the clay model of Ignis Draconis from scripts/ignisdraconis/rig.py (stage 1a, form only, no textures).
Armature from rig.BONES; neck, torso and tail as one loft of superellipse sections; skull and lower jaw as own lofts; legs, toes and
the wing arm as tubes; shoulder and thigh masses as ellipsoids; all of that fused by a voxel remesh (seams filleted), then reduced.
Horns, cheek and dorsal spikes, claws, teeth, eyes and the wing fingers stay crisp separate parts; the wing membrane is a patch
per finger gap with a sagging trailing edge, given thickness. Weights: each vertex to its nearest bones (own, deterministic).
Writes <out>/dragon.blend and, with --preview, posed static FBX for scripts/look.py in look space (facing -Y, standing beside
Jodi): dragon_spread.fbx (bind pose), dragon_flight.fbx (legs drawn in, tail
stretched) and dragon_folded.fbx (wings folded, a rough pose for the look; stage 2 animates it).
Prints MODEL OK <tris>.
Usage: blender -b --factory-startup --python-exit-code 1 --python tools/blender/id_model.py -- <out_dir> [--preview]"""
import math, os, sys
import bpy, bmesh
from mathutils import Matrix, Vector

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import rig as R
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; PREVIEW = "--preview" in argv
os.makedirs(OUT, exist_ok=True)
RING = 64
VOXEL = 0.022              # m: remesh resolution of the fused body
BODY_TRIS = 70000          # after reduction
CLAW_FLOOR = 0.012         # m: lowest point of a claw tip (the kit checks the mesh's lowest point; the front claws went 10 cm into the ground)
LOOK_OFFSET = (-2.4, 0.0)  # look space: the dragon's middle 2.4 m to Jodi's right, its left flank towards her


def clear():
    bpy.ops.wm.read_factory_settings(use_empty=True)


def new_obj(name, me):
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o); return o


def mat(name, colour):
    m = bpy.data.materials.get(name) or bpy.data.materials.new(name)
    m.diffuse_color = colour + (1.0,); return m


MATS = {}


# ---------------------------------------------------------------- geometry helpers
def _se(c, e):
    """superellipse factor: sign(c) * |c|^(2/e)"""
    return math.copysign(abs(c) ** (2.0 / e), c)


def ring_pts(centre, side, up, w, above, below, e, n=RING):
    pts = []
    for k in range(n):
        a = 2.0 * math.pi * k / n
        cy, sz = math.cos(a), math.sin(a)
        pts.append(centre + side * (w * _se(cy, e)) + up * ((above if sz > 0 else below) * _se(sz, e)))
    return pts


def loft_mesh(name, rings, caps=True):
    """rings: list of point lists of equal length -> closed tube mesh (end caps as fans)."""
    bm = bmesh.new(); n = len(rings[0])
    along = bm.verts.layers.float.new("id_along")         # 0 at the first ring (root), 1 at the last (tip): the horn bake reads it
    vs = [[bm.verts.new(p) for p in r] for r in rings]    # (a layer made after the verts would invalidate them)
    for i, r in enumerate(vs):
        for v in r: v[along] = i / max(len(vs) - 1, 1)
    for i in range(len(vs) - 1):
        for k in range(n):
            bm.faces.new((vs[i][k], vs[i][(k + 1) % n], vs[i + 1][(k + 1) % n], vs[i + 1][k]))
    if caps:
        for r, flip in ((vs[0], True), (vs[-1], False)):
            c = bm.verts.new(sum((v.co for v in r), Vector()) / n); c[along] = r[0][along]
            for k in range(n):
                f = (r[k], r[(k + 1) % n], c) if not flip else (r[(k + 1) % n], r[k], c)
                bm.faces.new(f)
    bm.normal_update()
    me = bpy.data.meshes.new(name); bm.to_mesh(me); bm.free()
    bmesh_recalc(me)
    return new_obj(name, me)


def bmesh_recalc(me):
    bm = bmesh.new(); bm.from_mesh(me); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(me); bm.free()


def centre_loft(name, stations, sub=4):
    """Stations (x, z, half width, above, below, exponent) on the centre plane y = 0, interpolated (Catmull-Rom) between them."""
    S = [Vector((s[0], 0.0, s[1])) for s in stations]
    vals = [s[2:] for s in stations]
    rings = []
    for i in range(len(S) - 1):
        for j in range(sub):
            t = j / sub
            p0, p1, p2, p3 = S[max(i - 1, 0)], S[i], S[i + 1], S[min(i + 2, len(S) - 1)]
            c = 0.5 * ((2 * p1) + (-p0 + p2) * t + (2 * p0 - 5 * p1 + 4 * p2 - p3) * t * t + (-p0 + 3 * p1 - 3 * p2 + p3) * t ** 3)
            # Catmull-Rom on the radii too (a smoothstep would flatten at every station: a rib there)
            q0, q1, q2, q3 = vals[max(i - 1, 0)], vals[i], vals[i + 1], vals[min(i + 2, len(vals) - 1)]
            v = [0.5 * (2 * q1[k] + (-q0[k] + q2[k]) * t + (2 * q0[k] - 5 * q1[k] + 4 * q2[k] - q3[k]) * t * t
                        + (-q0[k] + 3 * q1[k] - 3 * q2[k] + q3[k]) * t ** 3) for k in range(4)]
            v = [max(x, 0.01) for x in v]
            rings.append((c, v))
    rings.append((S[-1], list(vals[-1])))
    out = []
    for i, (c, v) in enumerate(rings):
        a = rings[max(i - 1, 0)][0]; b = rings[min(i + 1, len(rings) - 1)][0]
        t = (b - a).normalized(); side = Vector((0, 1, 0)); up = t.cross(side).normalized()
        out.append(ring_pts(c, side, up, *v))
    return loft_mesh(name, out)


def frames(pts):
    """parallel-transport frames (tangent, n1, n2) along a polyline"""
    res = []; prev = None
    for i, p in enumerate(pts):
        a = pts[max(i - 1, 0)]; b = pts[min(i + 1, len(pts) - 1)]
        t = (b - a).normalized()
        if prev is None:
            ref = Vector((0, 0, 1)) if abs(t.z) < 0.9 else Vector((1, 0, 0))
            n1 = (ref - t * ref.dot(t)).normalized()
        else:
            n1 = prev - t * prev.dot(t)
            n1 = n1.normalized() if n1.length > 1e-6 else prev
        res.append((t, n1, t.cross(n1))); prev = n1
    return res


def tube(name, pts, radii, n=24, caps=True, e=2.0):
    """pts: Vectors; radii: (r1 along n1 (up), r2 along n2) per point."""
    fr = frames(pts)
    rings = [ring_pts(p, n2, n1, r[1], r[0], r[0], e, n) for p, (t, n1, n2), r in zip(pts, fr, radii)]
    return loft_mesh(name, rings, caps)


def bezier(a, b, c, steps=12):
    a, b, c = Vector(a), Vector(b), Vector(c)
    return [(1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for t in (i / steps for i in range(steps + 1))]


def cone(name, base, tip, r, bend=(0, 0, 0), steps=8, n=12):
    base, tip = Vector(base), Vector(tip); mid = (base + tip) / 2 + Vector(bend)
    pts = bezier(base, mid, tip, steps)
    radii = [(r * (1 - i / steps) ** 1.1 + 0.002,) * 2 for i in range(steps + 1)]
    return tube(name, pts, radii, n=n)


def ellipsoid(name, centre, radii, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=32, ring_count=16, radius=1.0, location=centre)
    o = bpy.context.active_object; o.name = name; o.scale = radii; o.rotation_euler = rot
    # location into the mesh too: mirrored() mirrors mesh data, an object location would stay on the left
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    return o


def along(name, bone_name, t, half_len, perp, offset=Vector()):
    """an ellipsoid lying along a bone (muscle mass): centre at t of the bone plus offset, half length along it, perp radii"""
    a, b = B(bone_name), B(bone_name, 1); d = (b - a).normalized()
    o = ellipsoid(name, (0, 0, 0), (perp[0], perp[1], half_len))
    o.data.transform(d.to_track_quat("Z", "Y").to_matrix().to_4x4())
    o.data.transform(Matrix.Translation(a.lerp(b, t) + offset))
    return o


def join(objs, name):
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs: o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join(); o = bpy.context.active_object; o.name = name; o.data.name = name
    return o


def mirrored(objs):
    """copies of left-side parts mirrored to the right (y negated, normals fixed)"""
    out = []
    for o in objs:
        c = o.copy(); c.data = o.data.copy(); bpy.context.scene.collection.objects.link(c)
        c.data.transform(Matrix.Scale(-1, 4, (0, 1, 0))); c.data.flip_normals(); c.name = o.name[:-2] + "_r" if o.name.endswith("_l") else o.name + "_r"
        out.append(c)
    return out


def V(p): return Vector(p)


def B(name, end=0):
    b = R.bone(name); return V(b[2] if end == 0 else b[3])


# ---------------------------------------------------------------- parts
def build_armature():
    data = bpy.data.armatures.new("root"); arm = new_obj("root", data)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="EDIT")
    for name, parent, head, tail in R.BONES:
        b = data.edit_bones.new(name); b.head = head; b.tail = tail
        if parent: b.parent = data.edit_bones[parent]
        b.use_deform = name != "root"
    bpy.ops.object.mode_set(mode="OBJECT")
    return arm


def leg_left(front):
    """a leg of the left side as tubes along its bones, with joints a little thicker; feet and toes; returns (fused, crisp) parts."""
    if front:
        chain = ["upperarm_l", "forearm_l", "hand_l"]; r = [(0.44, 0.40), (0.25, 0.22), (0.18, 0.16), (0.18, 0.21)]
    else:
        chain = ["thigh_l", "calf_l", "foot_l"]; r = [(0.56, 0.50), (0.27, 0.24), (0.17, 0.15), (0.17, 0.20)]
    joints = [B(chain[0])] + [B(c, 1) for c in chain]
    pts, rad = [], []
    for i in range(len(joints) - 1):
        for k in range(6):
            t = k / 6; pts.append(joints[i].lerp(joints[i + 1], t))
            a, b = r[i], r[i + 1]; s = 3 * t * t - 2 * t ** 3
            rad.append((a[0] + (b[0] - a[0]) * s, a[1] + (b[1] - a[1]) * s))
    pts.append(joints[-1]); rad.append(r[-1])
    fused = [tube("leg", pts, rad)]
    # muscle mass: shoulder / thigh, and a pad under the foot
    if front:
        fused.append(along("deltoid", "upperarm_l", 0.40, 0.52, (0.24, 0.20), V((0.08, 0.0, 0.0))))
        fused.append(along("triceps", "upperarm_l", 0.50, 0.46, (0.20, 0.17), V((-0.22, -0.02, 0.0))))
        fused.append(along("biceps", "upperarm_l", 0.55, 0.36, (0.15, 0.13), V((0.20, -0.06, 0.0))))
        fused.append(along("forearm_mass", "forearm_l", 0.36, 0.42, (0.17, 0.14), V((0.04, -0.02, 0.0))))
    else:
        fused.append(along("thigh_mass", "thigh_l", 0.45, 0.68, (0.34, 0.28), V((0.08, 0.08, 0.0))))
        fused.append(along("hamstring", "thigh_l", 0.55, 0.56, (0.24, 0.21), V((-0.30, 0.0, 0.0))))
        fused.append(along("quad", "thigh_l", 0.58, 0.44, (0.19, 0.16), V((0.30, -0.06, 0.0))))
        fused.append(along("calf_mass", "calf_l", 0.34, 0.44, (0.17, 0.14), V((0.10, -0.02, 0.06))))
    toe_b = "fingers_l" if front else "toes_l"
    base, tip = B(toe_b), B(toe_b, 1)
    fused.append(ellipsoid("pad", base + V((-0.12, 0, 0.08)), (0.34, 0.30, 0.13)))
    crisp = []
    for k, dy in enumerate((-0.23, 0.0, 0.23)[:R.CLAWS]):    # splayed toes with gaps between them (the remesh would fill closer ones)
        a = base + V((-0.05, dy * 0.5, 0.08)); b = base.lerp(tip, 0.75) + V((0.02, dy * 1.5, 0.03))
        fused.append(tube("toe", [a, a.lerp(b, 0.5) + V((0, 0, 0.04)), b], [(0.11, 0.115), (0.10, 0.105), (0.085, 0.09)]))
        d = (b - a).normalized()
        # the claw grows out of the toe: its base sits well inside the toe's end, as wide as the toe there, curving down to the ground
        tip = b + d * 0.20 + V((0.10, dy * 0.15, -0.13)); tip.z = max(tip.z, CLAW_FLOOR)   # the tips touch the ground, never into it
        crisp.append(cone("claw", b - d * 0.09, tip, 0.075, bend=(0.03, 0, 0.09)))
    # dew claw at the back of the foot
    crisp.append(cone("claw", base + V((-0.22, 0, 0.12)), base + V((-0.38, 0, 0.02)), 0.035, bend=(0, 0, 0.02)))
    return fused, crisp


def wing_left():
    """fused: the wing root and upper arm (they melt into the shoulder); crisp: forearm, hand, fingers, thumb claw; membrane."""
    sh, el, wr = B("wing_upper_l"), B("wing_upper_l", 1), B("wing_fore_l", 1)
    fused = [tube("wing_root", [B("wing_root_l"), sh], [(0.40, 0.36), (0.32, 0.30)]),
             tube("wing_upper", [sh.lerp(el, t / 6) for t in range(7)], [(0.32 - 0.12 * t / 6, 0.28 - 0.10 * t / 6) for t in range(7)]),
             ellipsoid("wing_shoulder", sh + V((0, 0.12, 0.0)), (0.30, 0.32, 0.24))]
    crisp = [tube("wing_fore", [el.lerp(wr, t / 6) for t in range(7)], [(0.19 - 0.06 * t / 6, 0.16 - 0.05 * t / 6) for t in range(7)]),
             ellipsoid("wing_elbow", el, (0.15, 0.14, 0.13)), ellipsoid("wing_wrist", wr, (0.11, 0.10, 0.10))]
    hand = B("wing_hand_l", 1)
    crisp.append(tube("wing_hand", [wr, hand], [(0.10, 0.09), (0.09, 0.08)]))
    th0, th1 = B("wing_thumb_l"), B("wing_thumb_l", 1)
    crisp.append(tube("wing_thumb", [th0, th1], [(0.06, 0.06), (0.045, 0.045)]))
    crisp.append(cone("claw", th1, th1 + V((0.22, -0.02, -0.12)), 0.045, bend=(0, 0, 0.04)))
    tips = []
    for k, (tip, split) in enumerate(R.WING_FINGERS, 1):
        a, m, b = B("wing_f%d_a_l" % k), B("wing_f%d_a_l" % k, 1), B("wing_f%d_b_l" % k, 1)
        r0 = 0.085 - 0.01 * k
        pts = [a.lerp(m, t / 5) for t in range(5)] + [m.lerp(b, t / 6) for t in range(7)]
        crisp.append(tube("finger", pts, [(max(r0 * (1 - 0.85 * i / (len(pts) - 1)), 0.012),) * 2 for i in range(len(pts))], n=14))
        crisp.append(ellipsoid("knuckle", m, (r0 * 1.05,) * 3))
        tips.append(b)
    return fused, crisp, membrane_left(hand, tips)


def membrane_left(wrist, tips):
    """One surface: per gap between two edges a grid from the wrist out to a trailing edge that sags inwards. Edges in order: the arm
    (shoulder -> elbow -> wrist, the leading edge inside of finger 1) is not membrane; gaps are finger1|finger2 .. finger4|body."""
    body = V(R.WING_BODY); root = B("wing_upper_l")
    edges = [[wrist.lerp(t, s / 10) for s in range(11)] for t in tips]
    # the last gap runs from finger 4 to the flank: its inner edge goes wrist -> elbow -> shoulder -> body attachment
    el = B("wing_upper_l", 1)
    inner = [wrist.lerp(el, s / 5) for s in range(5)] + [el.lerp(root, s / 4) for s in range(4)] + [root.lerp(body, s / 2) for s in range(3)]
    edges.append(inner[:11] if len(inner) >= 11 else inner + [inner[-1]] * (11 - len(inner)))
    bm = bmesh.new(); rows = 10; cols = 10
    lay = [bm.verts.layers.float.new(n) for n in ("id_mem_u", "id_mem_v", "id_mem_g")]   # for the bake: veins, thickness
    for g in range(len(tips)):
        A, Bb = edges[g], edges[g + 1]
        grid = []
        for i in range(rows + 1):                 # along the edges, wrist (0) to tips (rows)
            u = i / rows
            pa, pb = A[int(round(u * 10))], Bb[int(round(u * 10))]
            row = []
            for j in range(cols + 1):             # across the gap
                v = j / cols
                p = pa.lerp(pb, v)
                # the trailing edge (u near 1) sags inwards towards the wrist, most in the middle of the gap
                sag = R.WING_SAG[g] * (pa - pb).length * math.sin(math.pi * v) * u ** 3
                p = p + (wrist - p).normalized() * sag
                p.z -= R.WING_BILLOW * math.sin(math.pi * v) * math.sin(math.pi * min(u * 1.1, 1.0)) * (pa - pb).length / 4.0
                vt = bm.verts.new(p); vt[lay[0]] = u; vt[lay[1]] = v; vt[lay[2]] = float(g)
                row.append(vt)
            grid.append(row)
        for i in range(rows):
            for j in range(cols):
                bm.faces.new((grid[i][j], grid[i][j + 1], grid[i + 1][j + 1], grid[i + 1][j]))
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.01)
    me = bpy.data.meshes.new("membrane"); bm.to_mesh(me); bm.free()
    o = new_obj("membrane_l", me)
    s = o.modifiers.new("thick", "SOLIDIFY"); s.thickness = 0.035; s.offset = 0.0
    sm = o.modifiers.new("smooth", "SUBSURF"); sm.levels = 1
    apply_mods(o)
    return o


def outward(o):
    """normals consistent and pointing out (a boolean cut can flip regions; Cycles renders them black)"""
    bm = bmesh.new(); bm.from_mesh(o.data); bmesh.ops.recalc_face_normals(bm, faces=bm.faces); bm.to_mesh(o.data); bm.free()


def drop_specks(o, min_faces=50):
    """remove loose pieces of fewer than min_faces faces (slivers the reduction leaves behind)"""
    bm = bmesh.new(); bm.from_mesh(o.data); seen, kill = set(), []
    for f0 in bm.faces:
        if f0 in seen: continue
        stack, comp = [f0], []; seen.add(f0)
        while stack:
            f = stack.pop(); comp.append(f)
            for e in f.edges:
                for g in e.link_faces:
                    if g not in seen: seen.add(g); stack.append(g)
        if len(comp) < min_faces: kill += comp
    if kill: bmesh.ops.delete(bm, geom=kill, context="FACES")
    bmesh.ops.delete(bm, geom=[v for v in bm.verts if not v.link_faces], context="VERTS")
    bm.to_mesh(o.data); bm.free()


def repair(o):
    """after the reduction: merge points closer than 2 mm, dissolve degenerate faces, drop the extra faces of an edge shared by more
    than two, close the small holes left (all of it millimetre scale, e.g. at a cut socket's rim)"""
    bm = bmesh.new(); bm.from_mesh(o.data)
    bmesh.ops.remove_doubles(bm, verts=bm.verts, dist=0.002)
    bmesh.ops.dissolve_degenerate(bm, edges=bm.edges, dist=0.0005)
    extra = set()
    for e in bm.edges:
        if len(e.link_faces) > 2: extra |= set(sorted(e.link_faces, key=lambda f: f.calc_area())[:len(e.link_faces) - 2])
    if extra: bmesh.ops.delete(bm, geom=list(extra), context="FACES")
    bmesh.ops.holes_fill(bm, edges=[e for e in bm.edges if len(e.link_faces) == 1], sides=12)
    bm.to_mesh(o.data); bm.free()


def apply_mods(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    for m in list(o.modifiers): bpy.ops.object.modifier_apply(modifier=m.name)


def head_at(x):
    """(centre z, half width, depth below, height above) of the skull loft at x (linear between the stations)"""
    H = R.HEAD
    for a, b in zip(H, H[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0]); return tuple(a[k] + (b[k] - a[k]) * t for k in (1, 2, 4, 3))
    return H[-1][1], H[-1][2], H[-1][4], H[-1][3]


def jaw_at(x):
    """(centre z, half width, height above, depth below) of the lower jaw at x"""
    J = R.JAW; k = max([i for i in range(len(J)) if J[i][0] <= x] or [0]); a_, b_ = J[k], J[min(k + 1, len(J) - 1)]
    t = 0 if a_ is b_ else max(0.0, min(1.0, (x - a_[0]) / (b_[0] - a_[0])))
    return tuple(a_[i] + (b_[i] - a_[i]) * t for i in (1, 2, 3, 4))


def skull_top(x, yf):
    """a point on the skull's upper surface at x, at the fraction yf of the half width out to the left (superellipse)"""
    zc, w, below, above = head_at(x)
    e = 3.0
    zf = max(0.0, 1.0 - abs(yf) ** e) ** (1.0 / e)
    return Vector((x, -w * yf, zc + above * zf))


def head_parts():
    K = R.HEAD_SCALE
    fused = [centre_loft("skull", R.HEAD, sub=6)]
    crisp = []
    left_f, left_c = [], []
    detail = []        # fused in a second pass after the body's smoothing (which would iron small forms flat)
    # brow: angled down towards the snout (a scowl, not a friendly face)
    detail.append(ellipsoid("brow_l", R.BROW[0], R.BROW[1], (0.0, 0.30, -0.12)))
    detail.append(ellipsoid("lid_l", R.LID[0], R.LID[1], (0.0, -0.12, -0.08)))
    left_f.append(ellipsoid("cheekbone_l", R.hs((4.88, -0.49, 5.50)), tuple(v * K for v in (0.46, 0.10, 0.10)), (0, 0.1, -0.12)))
    detail.append(ellipsoid("cheek_plate_l", R.hs((4.62, -0.53, 5.38)), tuple(v * K for v in (0.34, 0.06, 0.14)), (0.3, 0.0, 0.0)))
    left_f.append(ellipsoid("nostril_l", R.hs((6.72, -0.15, 5.46)), tuple(v * K for v in (0.12, 0.07, 0.06))))
    # bony ridge from the nostril over the snout into the brow
    detail.append(tube("snout_ridge_l", bezier(R.hs((6.70, -0.14, 5.50)), R.hs((5.95, -0.26, 5.78)), R.hs((5.30, -0.44, 6.04)), 12),
                       [((0.05 + 0.035 * i / 12) * K,) * 2 for i in range(13)], n=14))
    # bony plates on forehead and snout: rows of flat knobs, staggered (the smooth brow was the complaint)
    # flat, long, overlapping scutes in staggered rows (like a crocodile's armour), smaller towards the nose; slightly irregular
    xs_ = [R.xs(6.55 - 0.16 * k) for k in range(14)]
    for r_, x in enumerate(xs_):
        for yf in ((0.15, 0.45, 0.75) if r_ % 2 == 0 else (0.0, 0.30, 0.60, 0.88)):
            if yf == 0.0 and x > R.xs(5.6): continue                      # the middle row only on the forehead (crest there)
            sz = (0.045 + 0.035 * (r_ / len(xs_))) * K * (1.0 + 0.15 * math.sin(r_ * 7.1 + yf * 13.0))
            p = skull_top(x, yf)
            m = ellipsoid("plate_l", p, (sz * 1.6, sz * 0.85, sz * 0.48), (0.0, 0.08, 0.35 * yf))
            detail.append(m)
    # cheek knobs and jaw ridge: a row of bumps along the side of the lower jaw
    knobs = []                                                    # fused with the lower jaw (its own part: it opens)
    for x in [R.xs(v) for v in (6.05, 5.75, 5.45, 5.15, 4.85)]:
        zj, wj, upj, dnj = jaw_at(x)
        knobs.append(ellipsoid("jaw_knob_l", (x, -wj * 0.90, zj - dnj * 0.15), tuple(v * K for v in (0.10, 0.05, 0.06))))
    for k, (a, b, c, r) in enumerate(R.HORNS):
        a = tuple(V(a) - (V(b) - V(a)).normalized() * 0.12 * K)
        pts = bezier(a, b, c, 14)
        left_c.append(tube("horn_l", pts, [((r * (1 - i / 14) ** 0.9 + 0.006),) * 2 for i in range(15)], n=16))
    # every spike starts 10 cm (scaled) under the skin and grows out of it: no rounded base showing beside the head
    sunk = lambda a, b: tuple(V(a) - (V(b) - V(a)).normalized() * 0.10 * K)
    for a, b, r in R.CHEEK_SPIKES: left_c.append(cone("cheek_spike_l", sunk(a, b), b, r))
    for a, b, r in R.FRILL: left_c.append(cone("frill_l", sunk(a, b), b, r, bend=(0.0, -0.03, 0.03)))
    for a, b, r in R.FRILL2: left_c.append(cone("frill2_l", sunk(a, b), b, r, bend=(0.0, -0.02, 0.02)))
    bc, br_ = R.BROW
    for x in R.BROW_SPIKES:                                  # on the brow ridge, back and up
        base = (x, bc[1] + 0.03 * K, bc[2] + br_[2] * 0.6)
        left_c.append(cone("brow_spike_l", base, (x - 0.30 * K, bc[1] - 0.08 * K, bc[2] + 0.24 * K), 0.034 * K))
    for x in R.LIP_SPIKES + [R.xs(v) for v in (5.15, 5.30)]:  # along the upper lip behind and below the eye
        zc, w, below, above = head_at(x)
        base = (x, -w * 0.92, zc - below * 0.35)
        left_c.append(cone("lip_spike_l", base, (x - 0.28 * K, -w * 1.18, zc - below * 0.55), 0.035 * K))
    for x in R.JAW_SPIKES:                                   # along the lower jaw's edge, back and down
        z, w, up_, dn = jaw_at(x)
        base = (x, -w * 0.85, z - dn * 0.55); left_c.append(cone("jaw_spike_l", base, (x - 0.30 * K, -w * 1.05, z - dn - 0.12 * K), 0.04 * K))
    for x in [R.xs(v) for v in (5.95, 5.62, 5.30, 4.98, 4.70)]:   # a beard of spikes under the jaw, pointing down and back
        z, w, up_, dn = jaw_at(x)
        base = (x, -w * 0.45, z - dn * 0.85)
        left_c.append(cone("beard_spike_l", base, (x - 0.22 * K, -w * 0.55, z - dn - 0.30 * K), 0.04 * K, bend=(0.04, 0, 0)))
    for i in range(12):                                      # upper teeth at the skull's lip line, over the lower jaw, irregular
        x = R.HEAD_TIP[0] - 0.18 * K - i * 0.15 * K
        zc, w, below, above = head_at(x)
        y, z = -(w * 0.82), zc - below * 0.78
        ln = (0.19, 0.13, 0.16, 0.12)[i % 4] * (1.35 if i in (1, 2) else 1.0) * K        # fangs near the front
        left_c.append(cone("tooth_l", (x, y, z + 0.06 * K), (x - 0.02, y - 0.015, z - ln), (0.04 if i in (1, 2) else 0.032) * K))
    for i in range(9):                                       # lower teeth, pointing up outside the upper lip
        x = R.JAW[-1][0] - 0.12 * K - i * 0.17 * K
        zj, wj, up_, dn = jaw_at(x)
        y, z = -(wj * 0.86), zj + up_ * 0.6
        left_c.append(cone("ltooth_l", (x, y, z - 0.05 * K), (x + 0.01, y - 0.02, z + (0.12, 0.09)[i % 2] * K), 0.028 * K))
    eye = ellipsoid("eye_l", R.EYE[0], (R.EYE[1],) * 3)
    # sagittal crest: a bony keel from the forehead back between the horns
    crest = tube("crest", bezier(R.hs((5.65, 0.0, 5.84)), R.hs((4.95, 0.0, 6.20)), R.hs((4.30, 0.0, 6.12)), 10),
                 [((0.04 + 0.05 * i / 10) * K, (0.03 + 0.03 * i / 10) * K) for i in range(11)], n=12)
    fused += left_f + mirrored(left_f); crisp += left_c + mirrored(left_c)
    detail += mirrored(detail) + [crest]
    eyes = [eye] + mirrored([eye])
    jaw = join([centre_loft("jaw", R.JAW, sub=6)] + knobs + mirrored(knobs), "jaw")
    return fused, crisp, jaw, eyes, detail


def body_frame(x):
    """the body loft at x: centre, tangent, up (perpendicular to the tangent, in the centre plane), half width, above, below"""
    S = R.BODY
    i = max(k for k in range(len(S)) if S[k][0] <= x) if x >= S[0][0] else 0; j = min(i + 1, len(S) - 1)
    t = 0 if j == i else (x - S[i][0]) / (S[j][0] - S[i][0])
    v = [S[i][k] + (S[j][k] - S[i][k]) * t for k in range(6)]
    a, b = S[max(i - 1, 0)], S[min(j + 1, len(S) - 1)]
    tan = Vector((b[0] - a[0], 0, b[1] - a[1])).normalized(); up = tan.cross(Vector((0, 1, 0))).normalized()
    return Vector((v[0], 0, v[1])), tan, up, v[2], v[3], v[4]


def spikes():
    """the dorsal crest, the side rows, the tail blades and the spurs"""
    out = []
    for k, x in enumerate(R.DORSAL_X):
        if k in R.DORSAL_MISSING: continue
        c, tan, up, w, above, below = body_frame(x)
        base = c + up * (above - 0.05)
        h = max(0.10, min(R.DORSAL_H, above * 0.95))
        if x > 1.9: h = min(R.DORSAL_H * 1.25, above * 1.45)     # the neck crest: the biggest spikes behind the head
        worn = 0.62 if k % 5 == 2 else 1.0                       # some spikes worn short (age)
        d = (up * 0.75 - tan * 0.66).normalized()                # swept back
        out.append(cone("dorsal", base + tan * 0.04, base + d * h * worn, max(0.035, h * 0.30), bend=tuple(-tan * 0.04 + up * 0.02)))
    for x0, x1, step, ang, frac in R.SIDE_ROWS:
        n = int(abs(x1 - x0) / step) + 1
        for k in range(n):
            x = x0 + (x1 - x0) * k / max(n - 1, 1)
            c, tan, up, w, above, below = body_frame(x)
            a = math.radians(ang); side = Vector((0, -1, 0))
            nrm = (up * math.cos(a) + side * math.sin(a)).normalized()
            # on the superellipse surface roughly: scale by the half width / height in that direction
            base = c + up * (above * math.cos(a) * 0.92) + side * (w * math.sin(a) * 0.92)
            h = max(0.07, (above + below) * frac * 0.5)
            d = (nrm * 0.70 - tan * 0.71).normalized()
            for sy in (1, -1):
                b2 = base.copy(); b2.y *= sy; d2 = d.copy(); d2.y *= sy
                out.append(cone("side_spike", b2, b2 + d2 * h, max(0.025, h * 0.26)))
    c, tan, up, w, above, below = body_frame(R.TAIL_TIP[0] + 0.25)
    for (bk, sd, u), ln in R.TAIL_BLADES:                         # tail tip: a cluster of blades
        d = (tan * -bk + Vector((0, sd, 0)) + up * u).normalized()
        out.append(cone("tail_blade", c - tan * 0.15, c - tan * 0.15 + d * ln, 0.06, bend=tuple(up * 0.04)))
    spurs = []
    for bn, end, dvec, ln, r in R.SPURS:
        p0 = B(bn, end); d = V(dvec).normalized()
        spurs.append(cone("spur_l", p0 - d * 0.06, p0 + d * ln, r, bend=(0, 0, 0.04)))
    out += spurs + mirrored(spurs)
    return out


LIMB_UPPER = ("upperarm_", "forearm_", "thigh_", "calf_")


def _torso_limb_factor(p, n, joint, e_max):
    """distance factor of an upper limb bone for a vertex on the torso's surface: 1 within LIMB_REACH of the limb's root joint,
    up to 4 further away. Without it the deep belly behind the elbow and before the hip followed upper arm and thigh (they lie
    nearer than the spine high above) and crumpled as soon as the legs moved (flight pose, user 2026-12-27)."""
    c, tan, up, w, above, below = body_frame(p.x)
    dz = (p - c).dot(up); e = math.hypot(p.y / max(w, 1e-3), dz / max(above if dz > 0 else below, 1e-3))
    sm = lambda a, b, x: (lambda u: u * u * (3 - 2 * u))(max(0.0, min(1.0, (x - a) / (b - a))))
    on = 1.0 - sm(e_max, e_max + 0.3, e)                      # 1 on the torso (spikes stand off it: larger e_max), 0 on the leg
    return 1.0 + 3.0 * sm(LIMB_REACH, LIMB_REACH + 0.6, (p - joint).length) * on


LIMB_REACH = 0.75


WEIGHT_SMOOTH_E = 1.8      # torso vertices (in half widths of the body loft) whose weights get averaged with their neighbours
WEIGHT_SMOOTH_ROUNDS = 12


def weights(obj, arm, allowed, torso=None, rigid=None):
    """each vertex to its two nearest bone segments of `allowed`, weight by inverse distance^4; torso=True keeps the upper limb
    bones off the torso away from their root joints (_torso_limb_factor; torso = how far off the surface, in half widths, still
    counts as torso: skin 1.0, spikes and plates 1.5) and smooths the torso's weights; rigid = size (m) below which a separate
    piece moves as one"""
    segs = [(n, V(h), V(t)) for n, p, h, t in R.BONES if n in allowed]
    root = {}
    for n, a, b in segs:
        if n.startswith(LIMB_UPPER):
            side = n[-1]; root[n] = next(V(h) for m, _, h, _ in R.BONES if m == ("upperarm_" if n.startswith(("upperarm", "forearm")) else "thigh_") + side)
    for n, _, _ in segs:
        if n not in obj.vertex_groups: obj.vertex_groups.new(name=n)
    groups = {n: obj.vertex_groups[n] for n, _, _ in segs}
    W, near, smooth_me = [], [], []
    for v in obj.data.vertices:
        p = obj.matrix_world @ v.co; ds = []
        for n, a, b in segs:
            ab = b - a; t = max(0.0, min(1.0, (p - a).dot(ab) / ab.length_squared)); d = (p - (a + ab * t)).length
            if torso and n in root: d *= _torso_limb_factor(p, n, root[n], torso)
            ds.append((d, n))
        ds.sort(); best = ds[:2]
        w = [1.0 / max(d, 0.02) ** 4 for d, _ in best]; s = sum(w)
        W.append({n: wi / s for (d, n), wi in zip(best, w)}); near.append(best[0][0])
        if torso and root:
            c, tan, up, bw, above, below = body_frame(p.x); dz = (p - c).dot(up)
            smooth_me.append(math.hypot(p.y / max(bw, 1e-3), dz / max(above if dz > 0 else below, 1e-3)) < WEIGHT_SMOOTH_E)
    nb = [[] for _ in W]
    for e in obj.data.edges:
        i, j = e.vertices; nb[i].append(j); nb[j].append(i)
    if smooth_me and any(smooth_me):
        # the torso between the legs: knee and elbow lie close to the belly, so neighbouring vertices got different bones and the
        # skin tore into slivers once the legs moved (flight pose); a few rounds of averaging with the neighbours give a gradient
        for _ in range(WEIGHT_SMOOTH_ROUNDS):
            nw = list(W)
            for i, flag in enumerate(smooth_me):
                if not flag or not nb[i]: continue
                acc = dict((k, 0.5 * x) for k, x in W[i].items())
                for j in nb[i]:
                    for k, x in W[j].items(): acc[k] = acc.get(k, 0.0) + 0.5 * x / len(nb[i])
                nw[i] = acc
            W = nw
    if rigid:
        # small separate pieces (claws, spurs, spikes, teeth) move as one: every vertex takes the weights of the piece's most
        # embedded vertex (nearest to its bone); a spur at the elbow split between upper arm and forearm otherwise
        seen = [False] * len(W)
        for s0 in range(len(W)):
            if seen[s0]: continue
            isl, stack = [], [s0]; seen[s0] = True
            while stack:
                i = stack.pop(); isl.append(i)
                for j in nb[i]:
                    if not seen[j]: seen[j] = True; stack.append(j)
            pts = [obj.data.vertices[i].co for i in isl]
            size = (Vector(tuple(max(q[k] for q in pts) for k in range(3))) - Vector(tuple(min(q[k] for q in pts) for k in range(3)))).length
            if size < rigid:
                base = W[min(isl, key=lambda i: near[i])]
                for i in isl: W[i] = base
    for i, wd in enumerate(W):
        top = sorted(wd.items(), key=lambda t: -t[1])[:4]; s = sum(x for _, x in top) or 1.0
        for n, x in top: groups[n].add([i], x / s, "REPLACE")
    m = obj.modifiers.new("arm", "ARMATURE"); m.object = arm; obj.parent = arm


# the folded wing (left; body-space directions, mirrored for the right): the upper arm back along the top of the flank to the
# elbow over the hip, the forearm forward to the wrist standing over the shoulder, the hand down and out, the fingers back along
# the flank and closing in towards the tail base, stacked from the leading finger (top) down so that the membrane between two
# fingers is a narrow pleat (the membrane follows its edges: membrane_weights).
# idr-test-9/-10 (2026-12-29, "zu geradlinig", "immer noch sehr gerade"): seen from above a leaf, not two straight rails: the upper
# arm runs back and out (the elbow 0.5 m further out, rising a little), the forearm comes back in to the wrist beside the saddle
# (riding.py climbed over it until the wing was raised for her, 2026-12-29), the fingers leave the wrist a little outwards and close in towards the tail base, sinking a little
FOLD = [("wing_upper", (-0.99, -0.14, 0.12)), ("wing_fore", (0.995, 0.09, 0.03)), ("wing_hand", (-0.50, -0.30, -0.81))]
FOLD += [("wing_f%d_a" % k, (-0.998, -0.04 - 0.01 * (k - 1), -0.02 - 0.02 * (k - 1))) for k in range(1, 5)]
FOLD += [("wing_f%d_b" % k, (-0.995, 0.30, -0.03 - 0.025 * (k - 1))) for k in range(1, 5)]


def fold_pose(arm):
    """the folded wing of the ground (FOLD)"""
    aim_bones(arm, FOLD); solve_helpers(arm)


def aim_bones(arm, dirs, sides=("l", "r")):
    """points each named bone (base name; side bones mirrored in y, centre bones with sides=None) along a body-space direction"""
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode="POSE")
    for side, sy in ((("l", 1), ("r", -1)) if sides else ((None, 1),)):
        for base, dv in dirs:
            pb = arm.pose.bones[base if side is None else "%s_%s" % (base, side)]
            d = Vector(dv); d.y *= sy
            bpy.context.view_layer.update()
            q = (pb.tail - pb.head).normalized().rotation_difference(d.normalized())
            mw = pb.matrix.copy(); loc = mw.to_translation()
            pb.matrix = Matrix.Translation(loc) @ q.to_matrix().to_4x4() @ Matrix.Translation(-loc) @ mw
            bpy.context.view_layer.update()
    bpy.ops.object.mode_set(mode="OBJECT")


def reset_pose(arm):
    for pb in arm.pose.bones: pb.matrix_basis = Matrix()
    bpy.context.view_layer.update()


def _helper_frames():
    """per helper (left): bind point samples of finger 4 and the inner edge at its u (and u +- 0.04) with their edge bones"""
    edges = _membrane_edges(); f4, ie = edges[3], edges[4]
    def near(e, p): return min(e, key=lambda c: (c[0] - p).length)
    out = []
    for (u, v), (n, *_) in zip(R.MEM_HELPERS, [b for b in R.BONES if b[0].startswith("mem_") and b[0].endswith("_l")]):
        smp = []
        for uu in (max(u - 0.04, 0.0), u, min(u + 0.04, 1.0)):
            a = V(R._lerp(R._bone_pt("wing_hand_l", 1), R.WING_FINGERS[3][0], uu))
            b = V(R.inner_gap_point(uu, 1.0))
            smp.append(((a, near(f4, a)[1]), (b, near(ie, b)[1])))
        out.append((n, v, smp))
    return out


_HF = None


def _frame(t, a):
    t = t.normalized(); n = t.cross(a).normalized(); x = t.cross(n)
    return Matrix((x, t, n)).transposed()


def solve_helpers(arm):
    """places the membrane's helper bones (rig.MEM_HELPERS) between the posed finger 4 and the posed inner edge: each edge point moves
    with its own bones (rest -> pose), the helper sits at v between them, turned as the gap's frame (along u, across) turned"""
    global _HF
    if _HF is None: _HF = _helper_frames()
    bpy.context.view_layer.update()
    pb = arm.pose.bones; rest = {b.name: b.matrix_local for b in arm.data.bones}
    def moved(p, w, side):
        acc = Vector()
        for n, x in w.items():
            nn = n if side == "l" else (n[:-2] + "_r" if n.endswith("_l") else n)
            acc += x * (pb[nn].matrix @ rest[nn].inverted() @ p)
        return acc
    for side, sy in (("l", 1), ("r", -1)):
        mir = lambda p: Vector((p.x, p.y * sy, p.z))
        for n, v, smp in _HF:
            pts_b, pts_p = [], []
            for (a, wa), (b, wb) in smp:
                pts_b.append((mir(a), mir(b))); pts_p.append((moved(mir(a), wa, side), moved(mir(b), wb, side)))
            pos = pts_p[1][0].lerp(pts_p[1][1], v)
            Fb = _frame(pts_b[2][0].lerp(pts_b[2][1], v) - pts_b[0][0].lerp(pts_b[0][1], v), pts_b[1][1] - pts_b[1][0])
            Fp = _frame(pts_p[2][0].lerp(pts_p[2][1], v) - pts_p[0][0].lerp(pts_p[0][1], v), pts_p[1][1] - pts_p[1][0])
            nm = n[:-2] + "_" + side
            R3 = (Fp @ Fb.inverted()) @ rest[nm].to_3x3()
            pb[nm].matrix = Matrix.Translation(pos) @ R3.to_4x4()
    bpy.context.view_layer.update()


def fly_pose(arm):
    """a rough flight pose for the look (user 2026-12-27: legs drawn in when flying; stage 2 animates it): wings spread as bound,
    front legs folded under the chest (elbow back, claws forward), hind legs trailing back along the tail, the tail stretched out
    behind the hips"""
    aim_bones(arm, [("upperarm", (-0.45, -0.05, -0.89)), ("forearm", (0.70, -0.10, 0.10)), ("hand", (0.30, 0.0, -0.95)),
                    ("fingers", (-0.20, 0.0, -0.98)),
                    ("thigh", (-0.05, -0.10, -0.99)), ("calf", (-0.97, 0.0, 0.15)), ("foot", (-0.92, 0.0, -0.38)),
                    ("toes", (-0.55, 0.0, -0.83))])
    tail = sorted((n for n in arm.pose.bones.keys() if n.startswith("tail")), key=lambda n: -arm.data.bones[n].head_local.x)
    aim_bones(arm, [(n, (-1.0, 0.0, -0.10 + 0.03 * k)) for k, n in enumerate(tail)], sides=None)
    solve_helpers(arm)


JAW_HARD_PARTS = ("ltooth", "jaw_spike", "beard_spike")     # hard parts on the lower jaw (they open with it)
WING_BONE_PARTS = ("wing_fore", "wing_elbow", "wing_wrist", "wing_hand", "wing_thumb", "finger", "knuckle")
UV_MARGIN = 0.0015         # fraction of the texture between islands (6 px at 4096; the scaled margin left 80 % of the horn map empty)


def _select_only(o):
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o


def unwrap(o, density=None):
    """Smart UV projection, one texel density over the whole part; `density(face) -> factor` scales chosen faces' islands
    (e.g. the face twice as dense as the body: the user wants detail there), then all islands are packed together."""
    _select_only(o)
    if not o.data.uv_layers: o.data.uv_layers.new(name="UVMap")
    groups = [None]
    if density:
        f = [density(p) for p in o.data.polygons]; groups = sorted(set(f))
    for g in groups:
        bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="DESELECT"); bpy.ops.object.mode_set(mode="OBJECT")
        for p, fac in zip(o.data.polygons, f if density else [None] * len(o.data.polygons)):
            p.select = fac == g
        bpy.ops.object.mode_set(mode="EDIT")
        bpy.ops.uv.smart_project(angle_limit=math.radians(66), island_margin=0.0, area_weight=0.0, correct_aspect=True,
                                 scale_to_bounds=False)
        bpy.ops.object.mode_set(mode="OBJECT")
    # one density: scale every group's UVs so that uv area / 3d area matches, times its factor squared
    bm = bmesh.new(); bm.from_mesh(o.data); uv = bm.loops.layers.uv.active
    fac = {}
    for face in bm.faces:
        key = density(o.data.polygons[face.index]) if density else None
        a3 = face.calc_area()
        l = face.loops; au = 0.0
        for i in range(1, len(l) - 1):
            a, b, c = l[0][uv].uv, l[i][uv].uv, l[i + 1][uv].uv
            au += abs((b - a).cross(c - a)) / 2
        s = fac.setdefault(key, [0.0, 0.0]); s[0] += a3; s[1] += au
    for face in bm.faces:
        key = density(o.data.polygons[face.index]) if density else None
        a3, au = fac[key]; k = math.sqrt(a3 / max(au, 1e-12)) * (key or 1.0)
        for l in face.loops: l[uv].uv = l[uv].uv * k
    bm.to_mesh(o.data); bm.free()
    bpy.ops.object.mode_set(mode="EDIT"); bpy.ops.mesh.select_all(action="SELECT"); bpy.ops.uv.select_all(action="SELECT")
    bpy.ops.uv.pack_islands(udim_source="CLOSEST_UDIM", rotate=True, margin_method="FRACTION", margin=UV_MARGIN, shape_method="CONCAVE", scale=True)
    bpy.ops.object.mode_set(mode="OBJECT")


def eye_uv(o):
    """each eye ball: azimuthal projection around its gaze (iris in the middle of the image, the slit pupil vertical)"""
    me = o.data
    if not me.uv_layers: me.uv_layers.new(name="UVMap")
    uv = me.uv_layers.active
    for side in (1, -1):
        c = V(R.EYE[0]); c.y *= side
        g = V(R.EYE_GAZE); g.y *= side; g.normalize()
        upv = (V((0, 0, 1)) - g * g.z).normalized(); rt = g.cross(upv)
        for p in me.polygons:
            if (me.vertices[p.vertices[0]].co.y < 0) != (side == 1): continue
            for li, vi in zip(p.loop_indices, p.vertices):
                d = (me.vertices[vi].co - c).normalized()
                th = math.acos(max(-1.0, min(1.0, d.dot(g)))); ph = math.atan2(d.dot(upv), d.dot(rt) * side)
                r = 0.5 * th / math.pi
                uv.data[li].uv = (0.5 + r * math.cos(ph), 0.5 + r * math.sin(ph))


def _membrane_edges():
    """the membrane's five edges in the bind pose (left side): fingers 1..4 from the wrist to their tips and the inner edge
    wrist -> elbow -> shoulder -> flank, each as [(point, {bone: weight})] at fine steps; the bones as the edge moves"""
    wr = B("wing_hand_l", 1); el, sh = B("wing_upper_l", 1), B("wing_upper_l"); body = V(R.WING_BODY)
    out = []
    for k, (tip, split) in enumerate(R.WING_FINGERS, 1):
        a, b = "wing_f%d_a_l" % k, "wing_f%d_b_l" % k
        pts = []
        for i in range(41):
            s = i / 40.0; wb = (lambda u: u * u * (3 - 2 * u))(max(0.0, min(1.0, (s - split + 0.08) / 0.16)))
            wh = max(0.0, 1.0 - s / 0.12)                        # at the wrist all fingers meet: the hand there
            pts.append((wr.lerp(B(b, 1), s), {a: (1 - wb) * (1 - wh), b: wb * (1 - wh), "wing_hand_l": wh}))
        out.append(pts)
    spine = [(n, B(n), B(n, 1)) for n in ("spine_03", "spine_02", "spine_01", "pelvis")]
    def trunk(p):          # the flank's bone at p: the spine bone whose x range holds p (pelvis behind)
        for n, h, t in spine:
            if min(h.x, t.x) <= p.x <= max(h.x, t.x): return n
        return "spine_03" if p.x > spine[0][1].x else "pelvis"
    pts = []
    for i in range(21): pts.append((wr.lerp(el, i / 20.0), {"wing_fore_l": 1.0}))
    for i in range(1, 21): pts.append((el.lerp(sh, i / 20.0), {"wing_upper_l": 1.0}))
    for i in range(1, 31):
        p = sh.lerp(body, i / 30.0); u = min(1.0, i / 6.0)      # the first stretch from the shoulder still with the arm
        pts.append((p, {"wing_upper_l": 1 - u, trunk(p): u} if u < 1 else {trunk(p): 1.0}))
    out.append(pts)
    return out


def membrane_weights(obj, arm):
    """the membrane follows its own two edges: a vertex between two edges (the nearest two of _membrane_edges, a cell of the grid)
    gets the bones of both, linear across the gap (weight of an edge = the other edge's distance / both). Folded, the fingers lie
    together and every gap closes to a narrow pleat; the nearest-bone weights before made the gaps hang down like a cape."""
    edges = _membrane_edges(); wr = B("wing_hand_l", 1)
    helpers = [(n, B(n)) for n, *_ in R.BONES if n.startswith("mem_") and n.endswith("_l")]
    # angle of each edge around the wrist (xy), decreasing from the leading finger round to the inner edge (its far end, the flank)
    _unwrap = lambda a: a - 2 * math.pi if a > -math.pi / 2 else a
    ang = [_unwrap(math.atan2(e[-1][0].y - wr.y, e[-1][0].x - wr.x)) for e in edges]
    assert all(a > b for a, b in zip(ang, ang[1:])), ang
    for n, *_ in R.BONES:
        if n not in obj.vertex_groups: obj.vertex_groups.new(name=n)
    groups = {g.name: g for g in obj.vertex_groups}
    for v in obj.data.vertices:
        p = obj.matrix_world @ v.co; side = "l" if p.y <= 0 else "r"; q = Vector((p.x, -abs(p.y), p.z))
        # the cell: the sector around the wrist between two neighbouring edges (the membrane fans out from the wrist; the inner
        # gap reaches round to the arm and the flank, far from both its edges at its trailing end, so nearest edges would be wrong)
        phi = _unwrap(math.atan2(q.y - wr.y, q.x - wr.x))
        k = next((j for j in range(len(ang) - 1) if phi >= ang[j + 1]), len(ang) - 2)
        best = []
        for e in (edges[k], edges[k + 1]):
            d, i = min(((q - c).length, i) for i, (c, _) in enumerate(e))
            best.append((d, e[i][1]))
        (da, wa), (db, wb) = best
        acc = {}
        if k == len(edges) - 2:
            # the inner gap: its two edges and the helper bones inside it, by inverse distance (cubed)
            cands = [(da, wa), (db, wb)] + [((q - h).length, {n: 1.0}) for n, h in helpers]
            ws = [1.0 / max(d, 0.05) ** 3 for d, _ in cands]; sw = sum(ws)
            for (d, wd), f in zip(cands, ws):
                for n, x in wd.items(): acc[n] = acc.get(n, 0.0) + x * f / sw
        else:
            fa = db / max(da + db, 1e-6)
            for wd, f in ((wa, fa), (wb, 1.0 - fa)):
                for n, x in wd.items():
                    if x > 0: acc[n] = acc.get(n, 0.0) + x * f
        top = sorted(acc.items(), key=lambda t: -t[1])[:4]; s = sum(x for _, x in top) or 1.0
        for n, x in top: groups[n if side == "l" else n[:-2] + "_r" if n.endswith("_l") else n].add([v.index], x / s, "REPLACE")
    if not any(m.type == "ARMATURE" for m in obj.modifiers):
        m = obj.modifiers.new("arm", "ARMATURE"); m.object = arm; obj.parent = arm


def export_look(name, objs):
    """posed static copy in look space (facing -Y, beside Jodi) as FBX"""
    bpy.ops.object.select_all(action="DESELECT")
    tmp = []
    dg = bpy.context.evaluated_depsgraph_get()
    rot = Matrix.Translation((LOOK_OFFSET[0], LOOK_OFFSET[1], 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z")
    for o in objs:
        me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); me.transform(rot)
        c = new_obj(o.name + "_look", me); tmp.append(c); c.select_set(True)
    bpy.ops.export_scene.fbx(filepath=os.path.join(OUT, name + ".fbx"), use_selection=True, object_types={"MESH"}, apply_unit_scale=True,
                             bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False)
    for c in tmp: bpy.data.objects.remove(c)


def main():
    import id_saddle
    clear()
    for n, c in (("Scale", (0.10, 0.08, 0.08)), ("Horn", (0.55, 0.50, 0.42)), ("Membrane", (0.30, 0.12, 0.10)), ("Eye", (0.95, 0.60, 0.10)),
                 ("Leather", (0.25, 0.14, 0.08)), ("Bronze", (0.55, 0.40, 0.20))):
        MATS[n] = mat(n, c)
    arm = build_armature()
    fused = [centre_loft("torso", R.BODY, sub=4)]
    crisp = []
    left_f, left_c = [], []
    for front in (True, False):
        f, c = leg_left(front); left_f += f; left_c += c
    wf, wc, mem = wing_left(); left_f += wf; left_c += wc
    left_f.append(ellipsoid("scapula_l", B("scapula_l") + V((-0.1, 0.06, -0.05)), (0.60, 0.15, 0.38), (0.25, 0.3, 0)))
    # shoulders and neck: trapezius on top of the withers, neck bands along the sides, pectorals between the front legs (behind
    # x 1.7: the neck base stays smooth underneath, user's counter-example 06)
    left_f.append(ellipsoid("trapezius_l", R.lowered((1.95, -0.40, 3.42)), (0.62, 0.18, 0.16), (0.0, -0.45, 0.0)))
    left_f.append(ellipsoid("hipbone_l", R.lowered((-1.25, -0.55, 3.28)), (0.38, 0.17, 0.13), (0.0, 0.15, 0.2)))
    # ribs showing on the flanks of the ribcage: a lean animal
    for k, x in enumerate((1.45, 1.02, 0.60, 0.18, -0.24)):
        c, tan, up, w, above, below = body_frame(x)
        rb = ellipsoid("rib_l", (0, 0, 0), (0.075, 0.05, 0.62 - 0.04 * k))
        rb.data.transform(Vector((-0.30, -0.25, -1.0)).normalized().to_track_quat("Z", "Y").to_matrix().to_4x4())
        rb.data.transform(Matrix.Translation(c + Vector((0, -w * 0.90, -below * 0.30))))
        left_f.append(rb)
    for k, x in enumerate((2.55, 3.05, 3.55)):
        c, tan, up, w, above, below = body_frame(x)
        m = ellipsoid("neckband_l", (0, 0, 0), (0.15 - 0.02 * k, 0.11 - 0.015 * k, 0.75 - 0.08 * k))
        m.data.transform(tan.to_track_quat("Z", "Y").to_matrix().to_4x4())
        m.data.transform(Matrix.Translation(c + up * (above * 0.25) + Vector((0, -w * 0.80, 0))))
        left_f.append(m)
    left_f.append(ellipsoid("pectoral_l", R.lowered((1.10, -0.48, 1.92)), (0.48, 0.20, 0.22), (0.0, 0.3, 0.0)))
    fused += left_f + mirrored(left_f); crisp += left_c + mirrored(left_c)
    hf, hc, jaw, eyes, detail = head_parts(); fused += hf; crisp += hc
    crisp += spikes()
    membranes = [mem] + mirrored([mem])

    body = join(fused, "body")
    r = body.modifiers.new("remesh", "REMESH"); r.mode = "VOXEL"; r.voxel_size = VOXEL; r.adaptivity = 0.0
    sm = body.modifiers.new("smooth", "CORRECTIVE_SMOOTH"); sm.iterations = 22; sm.factor = 0.5; sm.use_only_smooth = True
    apply_mods(body)
    # second pass: the face's small forms (plates, brow, lids, ridges, crest) onto the smoothed body, smoothed lightly
    body = join([body] + detail, "body")
    r2 = body.modifiers.new("remesh2", "REMESH"); r2.mode = "VOXEL"; r2.voxel_size = VOXEL * 0.8; r2.adaptivity = 0.0
    s2 = body.modifiers.new("smooth3", "CORRECTIVE_SMOOTH"); s2.iterations = 3; s2.factor = 0.5; s2.use_only_smooth = True
    apply_mods(body)
    # eye sockets: cut into the fused skull, then the cut edge softened
    cuts = []
    for side in (1, -1):
        n = V(R.hs((6.80, -0.15, 5.50))); n.y *= side; cuts.append((n, tuple(v * R.HEAD_SCALE for v in (0.07, 0.045, 0.035))))
    for c, rad in cuts:
        cut = ellipsoid("socket", c, rad)
        bo = body.modifiers.new("socket", "BOOLEAN"); bo.operation = "DIFFERENCE"; bo.object = cut; bo.solver = "EXACT"
        apply_mods(body); bpy.data.objects.remove(cut)
    sm2 = body.modifiers.new("smooth2", "CORRECTIVE_SMOOTH"); sm2.iterations = 4; sm2.factor = 0.5; sm2.use_only_smooth = True
    apply_mods(body); outward(body)
    d = body.modifiers.new("dec", "DECIMATE"); d.ratio = min(1.0, BODY_TRIS / max(1, len(body.data.polygons) * 2)); apply_mods(body)
    jr = jaw.modifiers.new("remesh", "REMESH"); jr.mode = "VOXEL"; jr.voxel_size = VOXEL * 0.7; apply_mods(jaw)
    jd = jaw.modifiers.new("dec", "DECIMATE"); jd.ratio = min(1.0, 4000 / max(1, len(jaw.data.polygons) * 2)); apply_mods(jaw)
    wb = [o for o in crisp if o.name.startswith(WING_BONE_PARTS)]; rest = [o for o in crisp if o not in wb]
    wingbone = join(wb, "wingbone")
    # idr-test-10 1.2 (2026-12-29): the lower jaw's hard parts weighted to the jaw alone, all others never to the jaw (below)
    jh = [o for o in rest if o.name.startswith(JAW_HARD_PARTS)]; rest = [o for o in rest if o not in jh]
    hard = join(rest, "hard"); hard_jaw = join(jh, "hard_jaw")
    wings = join(membranes, "membrane")
    eyes_o = join(eyes, "eyes")
    for o, m in ((body, "Scale"), (jaw, "Scale"), (wingbone, "Scale"), (hard, "Horn"), (hard_jaw, "Horn"), (wings, "Membrane"), (eyes_o, "Eye")):
        o.data.materials.clear(); o.data.materials.append(MATS[m])
        for p in o.data.polygons: p.use_smooth = True
    drop_specks(body); drop_specks(jaw); repair(body); repair(jaw)
    for o in (body, jaw, wingbone, hard, hard_jaw, wings, eyes_o): outward(o)
    # idr-test-10 1.2 (2026-12-29): never the jaw on the body. The skull runs on past the jaw bone's head bone, so the snout's tip and
    # upper lip lay nearer the jaw bone and went down with it: breathing fire the whole front of the face tipped down, the mouth
    # stayed shut (the lower jaw is its own part, weighted to the jaw alone)
    body_bones = {n for n, *_ in R.BONES if not n.startswith("wing_f") and n != "jaw"}
    wing_bones = {n for n, *_ in R.BONES if n.startswith("wing_")}
    weights(body, arm, body_bones, torso=1.0); weights(jaw, arm, {"jaw"}); weights(eyes_o, arm, {"head"})
    weights(hard, arm, {n for n, *_ in R.BONES if n != "jaw"}, torso=1.5, rigid=0.9); weights(hard_jaw, arm, {"jaw"}, rigid=0.9)
    hard = join([hard, hard_jaw], "hard")
    membrane_weights(wings, arm); weights(wingbone, arm, wing_bones)
    saddle = id_saddle.build(body)
    weights(saddle, arm, {"spine_01", "spine_02", "spine_03", "neck_01"})
    # one skin: body, lower jaw and the bones of the wing share the scale texture
    skin = join([body, jaw, wingbone], "skin")
    head_w = {skin.vertex_groups[n].index for n in ("head", "jaw")}
    def face_density(p):
        v = skin.data.vertices[p.vertices[0]]
        return 2.0 if sum(g.weight for g in v.groups if g.group in head_w) > 0.5 else 1.0
    unwrap(skin, face_density)
    for o in (hard, wings, saddle): unwrap(o)
    eye_uv(eyes_o)
    parts = [skin, hard, wings, eyes_o, saddle]
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in parts)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(OUT, "dragon.blend"))
    if PREVIEW:
        export_look("dragon_spread", parts)
        fly_pose(arm); export_look("dragon_flight", parts); reset_pose(arm)
        fold_pose(arm); export_look("dragon_folded", parts)
    print("MODEL OK %d" % tris)


if __name__ == "__main__":
    main()
