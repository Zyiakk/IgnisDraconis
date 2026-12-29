"""Bakes the dragon's masks and normal maps into its UVs (stage 1b) and composes the preview textures of the four skins.
Reads build/ignisdraconis/model/dragon.blend (tools/blender/id_model.py), writes <out>/tex/*.png (the masks: the interface of the
game material, see scripts/ignisdraconis/skins.py), <out>/tex/preview/<skin>/*.png (composed colour, roughness, metal, emission
for the look sheets) and <out>/tex/stats.json (where the regions landed, for tests/test_skins.py). Prints BAKE OK <n>.

The patterns are 3D, so they run on across UV seams: Cycles bakes the geometry of every texel (object-space position, normal,
attributes of the model: flow of the scales and body zones from the bone weights, id_along on horns and spikes, id_mem on the
membrane, sd_part on the saddle, ambient occlusion); the patterns are evaluated per texel in numpy from those buffers (the way of
VelvetPaws' cat_bake.py, whose noise, fill and normal helpers are copied here).

Scales: anisotropic Voronoi cells (longer along the flow: back to the tail on body, neck and tail, down the legs, out along the
wing bones), sized by the body (9 cm on the chest, 2.8 cm on the face, small at the tail tip, large keeled scutes along the back),
each a shingle that rises to its rear edge with a keel. Belly plates: transverse bands under chest, neck and tail, overlapping
towards the tail. Age: claw scars, worn high points. Normal maps are tangent space, OpenGL (green up), as Blender bakes them.
Usage: blender -b --factory-startup --python-exit-code 1 --python tools/blender/id_bake.py -- <build/ignisdraconis> [--half]"""
import json, math, os, sys, time
import bpy, bmesh
import numpy as np
from mathutils import Vector

W = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import rig as R, skins as SK

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; HALF = "--half" in argv
SIZES = {"skin": 4096, "membrane": 4096, "hard": 2048, "saddle": 2048}
if HALF: SIZES = {k: v // 2 for k, v in SIZES.items()}
EYE_SIZE = 512
AO_DIV = 2                  # ambient occlusion is smooth: baked at half the size, scaled up
MARGIN = 8                  # px bake margin; beyond it the pull-push fill
CHUNK = 400000              # texels per numpy pass

FRONT_BONES = {"root", "pelvis", "head", "jaw"} | {n for n, *_ in R.BONES if n.startswith(("spine", "neck"))}
LEG_BONES = {n for n, *_ in R.BONES if n.startswith(("scapula", "upperarm", "forearm", "hand_", "fingers", "thigh", "calf", "foot", "toes"))}
WING_BONES = {n for n, *_ in R.BONES if n.startswith("wing_")}
TAIL_BONES = {n for n, *_ in R.BONES if n.startswith("tail")}
HEAD_BONES = {"head", "jaw"}


# ---------------------------------------------------------------------------------------------------------------------
# per-vertex attributes from the bone weights


def vertex_fields(obj):
    """id_flow: unit direction the scales point to (bone direction, body bones reversed so all run to the tail), id_zone:
    (head, leg, wing) weight shares, id_zone2: (tail, 0, 0)."""
    me = obj.data; n = len(me.vertices)
    names = {g.index: g.name for g in obj.vertex_groups}
    bones = {b[0]: (Vector(b[2]), Vector(b[3])) for b in R.BONES}
    flow = np.zeros((n, 4), np.float32); zone = np.zeros((n, 4), np.float32); zone2 = np.zeros((n, 4), np.float32)
    for v in me.vertices:
        f = Vector(); h = l = w = t = 0.0
        for g in v.groups:
            bn = names[g.group]; a, b = bones[bn]; d = (b - a).normalized()
            f += (-d if bn in FRONT_BONES else d) * g.weight
            if bn in HEAD_BONES: h += g.weight
            if bn in LEG_BONES: l += g.weight
            if bn in WING_BONES: w += g.weight
            if bn in TAIL_BONES: t += g.weight
        f = f.normalized() if f.length > 1e-6 else Vector((-1, 0, 0))
        flow[v.index] = (*f, 1); zone[v.index] = (h, l, w, 1); zone2[v.index] = (t, 0, 0, 1)
    for name, data in (("id_flow", flow), ("id_zone", zone), ("id_zone2", zone2)):
        a = me.color_attributes.new(name, "FLOAT_COLOR", "POINT"); a.data.foreach_set("color", data.ravel())


# ---------------------------------------------------------------------------------------------------------------------
# baking


def _nodes(mat):
    mat.use_nodes = True; nt = mat.node_tree; nt.nodes.clear(); return nt


def _emit_material(name, source):
    """emission of: 'position' (object space + 16 m, so it stays positive), 'normal' (* 0.5 + 0.5), a colour attribute, or a
    tuple of up to three float attributes (combined into r, g, b)"""
    mat = bpy.data.materials.new(name); nt = _nodes(mat)
    if source == "position":
        tc = nt.nodes.new("ShaderNodeTexCoord"); vm = nt.nodes.new("ShaderNodeVectorMath"); vm.operation = "ADD"
        vm.inputs[1].default_value = (16, 16, 16); nt.links.new(tc.outputs["Object"], vm.inputs[0]); out = vm.outputs[0]
    elif source == "normal":
        g = nt.nodes.new("ShaderNodeNewGeometry"); vm = nt.nodes.new("ShaderNodeVectorMath"); vm.operation = "MULTIPLY_ADD"
        vm.inputs[1].default_value = (0.5, 0.5, 0.5); vm.inputs[2].default_value = (0.5, 0.5, 0.5)
        nt.links.new(g.outputs["Normal"], vm.inputs[0]); out = vm.outputs[0]
    elif isinstance(source, tuple):
        cx = nt.nodes.new("ShaderNodeCombineXYZ")
        for k, an in enumerate(source):
            at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = an
            nt.links.new(at.outputs["Fac"], cx.inputs[k])
        out = cx.outputs[0]
    else:
        at = nt.nodes.new("ShaderNodeAttribute"); at.attribute_type = "GEOMETRY"; at.attribute_name = source; out = at.outputs["Color"]
    em = nt.nodes.new("ShaderNodeEmission"); nt.links.new(out, em.inputs["Color"])
    o = nt.nodes.new("ShaderNodeOutputMaterial"); nt.links.new(em.outputs[0], o.inputs["Surface"])
    return mat


def _image(name, size, float_buffer=True):
    img = bpy.data.images.new(name, size, size, alpha=True, float_buffer=float_buffer)
    img.colorspace_settings.name = "Non-Color"
    img.pixels.foreach_set(np.zeros(size * size * 4, np.float32))
    return img


def _bake(obj, mat, size, kind="EMIT"):
    img = _image("_bake", size)
    obj.data.materials.clear(); obj.data.materials.append(mat)
    tex = mat.node_tree.nodes.new("ShaderNodeTexImage"); tex.image = img; mat.node_tree.nodes.active = tex
    bk = bpy.context.scene.render.bake
    bk.use_clear = False; bk.margin = MARGIN; bk.margin_type = "ADJACENT_FACES"; bk.target = "IMAGE_TEXTURES"
    bpy.ops.object.bake(type=kind, margin=MARGIN, use_clear=False)
    a = np.empty(size * size * 4, np.float32); img.pixels.foreach_get(a); bpy.data.images.remove(img)
    return a.reshape(size, size, 4)            # row 0 = bottom (v = 0), as Blender stores it


def bake_object(src):
    """an unparented copy of a part, without modifiers (rest pose), active and selected"""
    me = src.data.copy(); o = bpy.data.objects.new(src.name + "_bake", me); bpy.context.scene.collection.objects.link(o)
    bpy.ops.object.select_all(action="DESELECT"); o.select_set(True); bpy.context.view_layer.objects.active = o
    return o


def buffers(obj, size, extra):
    """per texel: position (m), normal, valid, ao and the `extra` sources (name -> emit source)"""
    sc = bpy.context.scene
    sc.cycles.samples = 1
    out = {"position": _bake(obj, _emit_material("_p", "position"), size)}
    valid = out["position"][..., 3] > 0.5
    out["position"] = out["position"][..., :3] - 16.0
    bb = np.array([c[:] for c in obj.bound_box]); lo, hi = bb.min(0) - 0.02, bb.max(0) + 0.02
    valid &= ((out["position"] >= lo) & (out["position"] <= hi)).all(-1)
    n = _bake(obj, _emit_material("_n", "normal"), size)[..., :3] * 2 - 1
    out["normal"] = n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6)
    for k, s in extra.items(): out[k] = _bake(obj, _emit_material("_" + k, s), size)[..., :3]
    sc.cycles.samples = 24
    obj.data.materials.clear(); obj.data.materials.append(_emit_material("_ao", "normal"))
    ao = _bake(obj, obj.data.materials[0], size // AO_DIV, "AO")[..., 0]
    out["ao"] = np.repeat(np.repeat(ao, AO_DIV, 0), AO_DIV, 1)
    out["valid"] = valid
    return out


# ---------------------------------------------------------------------------------------------------------------------
# noise (copied from VelvetPaws cat_bake.py, extended by an anisotropic Voronoi)


_RNG = np.random.default_rng(20261227)
_PERM = np.concatenate([_RNG.permutation(256)] * 2)
_GRAD = np.array([(1, 1, 0), (-1, 1, 0), (1, -1, 0), (-1, -1, 0), (1, 0, 1), (-1, 0, 1), (1, 0, -1), (-1, 0, -1),
                  (0, 1, 1), (0, -1, 1), (0, 1, -1), (0, -1, -1)] * 2, np.float32)[:16]


def _hash(i, j, k):
    return _PERM[_PERM[_PERM[i & 255] + (j & 255)] + (k & 255)]


def noise(p, seed=0):
    """gradient noise, about -1..1, unit feature size (p in feature units)"""
    p = p + np.float32(seed * 17.31)
    i = np.floor(p).astype(np.int64); f = (p - i).astype(np.float32); u = f * f * f * (f * (f * 6 - 15) + 10)
    res = 0
    for dx in (0, 1):
        for dy in (0, 1):
            for dz in (0, 1):
                g = _GRAD[_hash(i[:, 0] + dx, i[:, 1] + dy, i[:, 2] + dz) & 15]
                dot = (g * (f - np.array((dx, dy, dz), np.float32))).sum(1)
                wx = u[:, 0] if dx else 1 - u[:, 0]; wy = u[:, 1] if dy else 1 - u[:, 1]; wz = u[:, 2] if dz else 1 - u[:, 2]
                res = res + dot * wx * wy * wz
    return res * 1.4


def fbm(p, octaves=3, seed=0):
    tot, amp, norm = 0, 1.0, 0
    for o in range(octaves):
        tot = tot + amp * noise(p * (2.0 ** o), seed + o); norm += amp; amp *= 0.5
    return tot / norm


def voronoi(q, f=None, along=1.0, seed=0):
    """Jittered-grid Voronoi in cell units. With a flow f (unit, per point) and along > 1 the cells are `along` times longer
    in the flow direction. Returns F1, F2 (distances), the offset from the nearest centre (cell units) and that cell's hash 0..1."""
    i = np.floor(q).astype(np.int64); n = len(q)
    b1 = np.full(n, 1e9, np.float32); b2 = np.full(n, 1e9, np.float32)
    off = np.zeros((n, 3), np.float32); cid = np.zeros(n, np.float32)
    k2 = 1.0 / (along * along) - 1.0
    for dx in (-1, 0, 1):
        for dy in (-1, 0, 1):
            for dz in (-1, 0, 1):
                c = i + np.array((dx, dy, dz))
                h1 = _hash(c[:, 0] + seed, c[:, 1], c[:, 2]); h2 = _hash(c[:, 0] + 101, c[:, 1] + seed, c[:, 2] + 57)
                h3 = _hash(c[:, 0] + 7, c[:, 1] + 211, c[:, 2] + seed)
                jit = np.stack([h1, h2, h3], 1).astype(np.float32) / 255.0
                d = q - (c + 0.1 + 0.8 * jit)
                dd = (d * d).sum(1)
                if f is not None: dd = dd + k2 * (d * f).sum(1) ** 2
                dist = np.sqrt(np.maximum(dd, 0))
                closer = dist < b1
                b2 = np.where(closer, b1, np.minimum(b2, dist)); b1 = np.where(closer, dist, b1)
                off = np.where(closer[:, None], d, off)
                cid = np.where(closer, _hash(c[:, 0] + 33, c[:, 1] + 77 + seed, c[:, 2] + 5).astype(np.float32) / 255.0, cid)
    return b1, b2, off, cid


def smooth(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1); return t * t * (3 - 2 * t)


def unit(a):
    return a / np.maximum(np.linalg.norm(a, axis=-1, keepdims=True), 1e-6)


# ---------------------------------------------------------------------------------------------------------------------
# body frame (numpy): the section of the body loft at a texel's x


_BX = np.array([s[0] for s in R.BODY]); _BZ = np.array([s[1] for s in R.BODY])
_BW = np.array([s[2] for s in R.BODY]); _BU = np.array([s[3] for s in R.BODY]); _BD = np.array([s[4] for s in R.BODY])
_FX = np.linspace(_BX[0], _BX[-1], 2000)
_FZ = np.interp(_FX, _BX, _BZ); _ARC = np.concatenate([[0], np.cumsum(np.hypot(np.diff(_FX), np.diff(_FZ)))])
# belly plates: length along the centre line from the section's width (18 cm on the chest, 9 cm at the tail)
_PLEN = 0.07 + 0.12 * np.clip(np.interp(_FX, _BX, _BW) / 0.9, 0, 1)
_PHASE = np.concatenate([[0], np.cumsum(np.diff(_ARC) / _PLEN[1:])])


def section(p):
    """per point: angle around the body axis (degrees: 90 top, 0 side, -90 belly), lateral and vertical position (-1..1), the
    section's half width and the plate phase along the centre line"""
    x = np.clip(p[:, 0], _BX[0], _BX[-1])
    zc, w = np.interp(x, _BX, _BZ), np.interp(x, _BX, _BW)
    up, dn = np.interp(x, _BX, _BU), np.interp(x, _BX, _BD)
    ny = np.abs(p[:, 1]) / w; dz = p[:, 2] - zc
    nz = np.where(dz > 0, dz / up, dz / dn)
    return np.degrees(np.arctan2(nz, ny)), ny, nz, w, np.interp(x, _FX, _PHASE)


# ---------------------------------------------------------------------------------------------------------------------
# skin


def _joint_points():
    pts = []
    for b in ("upperarm", "forearm", "hand", "fingers", "thigh", "calf", "foot", "toes", "wing_upper", "wing_fore"):
        for s in "lr":
            h, t = R.bone("%s_%s" % (b, s))[2:4]; pts.append(h)
            if b in ("forearm", "calf", "wing_fore"): pts.append(t)
    return np.array(pts, np.float32)


JOINTS = _joint_points()
# claw scars: (centre near the surface, direction, length, lines, spacing) in metres; old wounds of a fighter
SCARS = [((0.30, -0.98, 1.75), (0.55, 0.0, 0.84), 1.05, 3, 0.10),
         ((3.30, 0.55, 2.80), (0.30, 0.0, -0.95), 0.60, 3, 0.08),
         ((-1.45, -0.95, 1.45), (0.92, 0.0, 0.40), 0.75, 2, 0.11),
         ((-4.00, 0.48, 1.20), (0.90, 0.0, 0.45), 0.55, 2, 0.08),
         (tuple(R.hs((5.95, -0.40, 5.52))), (0.95, 0.0, -0.30), 0.48, 1, 0.0),
         ((1.20, 0.92, 1.40), (0.20, 0.0, 0.98), 0.50, 2, 0.09)]


def scar_lines(P, N):
    """the scars snapped onto the surface (nearest texel), as segments: (start, end, normal at the centre, width)"""
    out = []
    for c, d, ln, k, sp in SCARS:
        c = np.array(c, np.float32); j = np.argmin(((P - c) ** 2).sum(1)); c, n = P[j], N[j]
        d = np.array(d, np.float32); d = d - n * (d @ n); d /= np.linalg.norm(d); side = np.cross(n, d)
        for m in range(k):
            o = c + side * (m - (k - 1) / 2) * sp + d * 0.06 * math.sin(m * 2.1)
            ln_m = ln * (1.0 - 0.15 * abs(m - (k - 1) / 2))
            out.append((o - d * ln_m / 2, o + d * ln_m / 2, n, 0.022 if k > 1 else 0.016))
    return out


def scars(p, segs):
    """0..1 scar tissue: distance to the segments in the plane of the scar (ignoring depth up to 25 cm), tapered at the ends"""
    s = np.zeros(len(p), np.float32)
    for a, b, n, wdt in segs:
        ab = b - a; t = np.clip(((p - a) @ ab) / (ab @ ab), 0, 1)
        q = p - (a + t[:, None] * ab); depth = np.abs(q @ n); lat = np.linalg.norm(q - np.outer(q @ n, n), axis=1)
        w = wdt * (0.35 + 0.65 * np.sqrt(np.maximum(np.sin(np.pi * t), 0)))      # sin(pi) is a tiny negative: no power of it
        s = np.maximum(s, smooth(w, w * 0.35, lat) * (depth < 0.25))
    return s


def skin_patterns(g, segs):
    """masks and height (m) for one chunk of skin texels (dict of arrays)"""
    p, n, f = g["p"], g["n"], unit(g["flow"])
    head, leg, wing, tail = g["zone"][:, 0], g["zone"][:, 1], g["zone"][:, 2], g["tail"]
    trunk = np.clip(1 - head - leg - wing, 0, 1)
    ang, ny, nz, w, phase = section(p)
    belly = trunk * smooth(-52, -64, ang) * (p[:, 0] < R.BODY[-1][0] + 0.1)
    dorsal = trunk * smooth(62, 76, ang)
    # scale size field (m)
    size_body = 0.040 + 0.080 * np.clip(w / 0.9, 0, 1) ** 0.7
    size = size_body * trunk + 0.050 * leg + 0.034 * wing + 0.030 * head
    size = size / np.maximum(trunk + leg + wing + head, 1e-3)
    size = size * (1 + 0.55 * dorsal)
    lower_leg = leg * smooth(1.2, 0.5, p[:, 2])
    size = size * (1 - 0.3 * lower_leg)
    warp = np.stack([fbm(p / 0.9, 2, s) for s in (11, 12, 13)], 1) * 0.25
    q = p / size[:, None] + warp
    F1, F2, off, cid = voronoi(q, f, along=1.35, seed=3)
    e = F2 - F1
    t = (off * f).sum(1) / 1.35                       # position along the flow inside the cell, rear edge > 0
    perp = off - f * (off * f).sum(1, keepdims=True); perp = perp - n * (perp * n).sum(1, keepdims=True)
    lat = np.linalg.norm(perp, axis=1)
    keel_amt = 0.55 * dorsal + 0.28 * trunk * (1 - dorsal) * (1 - belly) + 0.12 * leg + 0.2 * tail
    keel = np.exp(-(lat / 0.11) ** 2) * smooth(-0.45, 0.35, t) * keel_amt
    dome = smooth(0.0, 0.24, e)
    shingle = 0.45 + 0.55 * np.clip(t / 0.55 + 0.5, 0, 1)
    micro = 0.05 * fbm(p / 0.006, 2, 21)
    h_scale = dome * shingle + keel * dome + micro
    groove_s = 1 - smooth(0.0, 0.10, e)
    # belly plates: transverse bands along the centre line, each overlapping the one behind it
    fr = phase - np.floor(phase)
    h_plate = (1 - 0.6 * fr ** 1.4) * smooth(0.0, 0.05, fr) * smooth(1.0, 0.97, fr) + 0.04 * fbm(p / 0.02, 2, 23)
    plate_edge = smooth(-58, -62, ang) * (1 - smooth(-63, -67, ang))          # the border row where plates meet scales
    groove_p = np.maximum(1 - smooth(0.0, 0.035, fr), plate_edge * 0.8)
    H = (size * 0.14 * h_scale) * (1 - belly) + (0.014 * h_plate) * belly
    cav_geo = groove_s * (1 - belly) + groove_p * belly
    tone = np.clip(0.65 * cid + 0.35 * (0.5 + 0.5 * fbm(p / 0.6, 2, 31)), 0, 1) * (1 - 0.6 * belly)
    edge = np.clip(keel * 1.6 * dome + 0.35 * smooth(0.55, 0.9, n[:, 2]) * dorsal * dome, 0, 1)
    edge = np.maximum(edge, belly * smooth(0.65, 0.1, fr) * 0.35)
    sc = scars(p, segs)
    H = H * (1 - 0.8 * sc) + 0.004 * sc * (1 + 0.5 * fbm(p / 0.01, 2, 41))
    cav_geo = cav_geo * (1 - 0.9 * sc)
    # rim zone: joints, the plates and their border, the lower flank, the toes
    dj = np.min(np.linalg.norm(p[:, None, :] - JOINTS[None], axis=2), axis=1)
    rim = np.clip(np.maximum.reduce([np.exp(-(dj / 0.32) ** 2), belly * 0.9, trunk * smooth(-15, -55, ang) * 0.55,
                                     lower_leg * smooth(0.5, 0.15, p[:, 2])]), 0, 1)
    # cracks (ash skin): a coarse warped Voronoi network, broken here and there
    c1, c2, _, ccid = voronoi(p / 0.24 + warp * 2.0, seed=17)
    crack = smooth(0.07, 0.0, c2 - c1) * smooth(-0.25, 0.1, fbm(p / 0.5, 2, 51)) * (1 - 0.7 * head)
    # glow zone: underside of chest, neck and throat
    under = smooth(-30, -50, ang)
    gzone = np.clip(trunk * under * smooth(0.2, 0.8, p[:, 0]) + head * smooth(-0.3, -0.7, n[:, 2]) * 0.8, 0, 1)
    gzone = gzone * (1 - smooth(0.45, 0.85, leg))          # the chest beside the shoulders carries some leg weight: keep it
    return {"a": (cav_geo, tone, edge, sc), "b": (belly, rim, crack, gzone), "H": H,
            "stats": {"belly": belly, "gzone": gzone, "scar": sc}}


# ---------------------------------------------------------------------------------------------------------------------
# horn, membrane, saddle


def horn_patterns(g):
    p, along = g["p"], np.clip(g["along"], 0, 1)
    ph = along * 34 + 1.5 * fbm(p / 0.08, 2, 61)
    rings = (0.5 + 0.5 * np.sin(2 * np.pi * ph)) ** 3 * smooth(0.75, 0.15, along)
    stri = 0.5 + 0.5 * fbm(p / 0.012, 2, 62)
    chips = smooth(0.2, 0.5, fbm(p / 0.03, 2, 63)) * smooth(0.6, 0.95, along)
    wear = np.clip(smooth(0.75, 1.0, along) * 0.7 + chips * 0.5, 0, 1)
    H = 0.0012 * rings + 0.0005 * stri - 0.0008 * chips
    return {"a": (along, rings, wear, g["ao"]), "H": H}


TEARS = [(1, 0.42, 0.80, 0.99, 1), (2, 0.62, 0.74, 0.95, -1), (3, 0.30, 0.86, 1.00, 1), (0, 0.55, 0.88, 1.0, -1),
         (3, 0.70, 0.70, 0.88, -1)]


def membrane_patterns(g):
    p, mu, mv, mg = g["p"], g["mem"][:, 0], g["mem"][:, 1], np.round(g["mem"][:, 2])
    side = np.sign(p[:, 1])
    gapw = 0.25 + 3.2 * mu                                     # rough width of a field across at u (m)
    wv = mv + 0.05 * fbm(p / 0.5, 2, 71)
    vein = np.zeros(len(p), np.float32)
    for v0, u0, wd in ((0.33, 0.0, 0.020), (0.66, 0.0, 0.020), (0.17, 0.42, 0.012), (0.5, 0.38, 0.013), (0.83, 0.45, 0.012),
                       (0.08, 0.7, 0.008), (0.25, 0.68, 0.008), (0.42, 0.72, 0.008), (0.58, 0.7, 0.008), (0.75, 0.66, 0.008),
                       (0.92, 0.72, 0.008)):
        d = np.abs(wv - v0) * gapw
        wdt = np.maximum(wd * smooth(u0, u0 + 0.08, mu) * (1.15 - 0.5 * mu), 1e-5)     # 0 would make the smoothstep 0/0
        vein = np.maximum(vein, smooth(wdt, wdt * 0.3, d))
    thin = smooth(0.0, 0.22, np.minimum(mv, 1 - mv)) * smooth(0.0, 0.35, mu)
    tear = np.zeros(len(p), np.float32)
    for gi, v0, u0, u1, sd in TEARS:
        on = (mg == gi) & (side == sd)
        d = np.abs(mv - v0 - 0.02 * np.sin(mu * 40)) * gapw
        tear = np.maximum(tear, on * smooth(0.02, 0.006, d) * smooth(u0, u0 + 0.02, mu) * smooth(u1, u1 - 0.02, mu))
    mottle = np.clip(0.5 + 0.6 * fbm(p / 0.45, 3, 72), 0, 1)
    wrinkle = fbm(np.stack([mu * 22, mv * 3, mg * 7.3], 1).astype(np.float32), 2, 73)
    H = 0.003 * vein + 0.0006 * wrinkle + 0.0015 * tear
    return {"a": (vein, thin, tear, mottle), "H": H}


def saddle_patterns(g):
    p, n, part, ao = g["p"], g["n"], g["part"], g["ao"]
    metal = part > 2.5
    c1, c2, _, cid = voronoi(p / 0.004, seed=81)
    grain = smooth(0.0, 0.25, c2 - c1)
    wrinkle = fbm(p / 0.03, 3, 82)
    wear = np.clip(smooth(0.55, 0.95, n[:, 2]) * (part > 0.5) * (part < 1.5) * (0.6 + 0.4 * wrinkle)
                   + smooth(0.85, 1.0, ao) * 0.25 + smooth(0.3, 0.6, fbm(p / 0.08, 2, 83)) * 0.3, 0, 1)
    wear = np.where(metal, smooth(0.6, 1.0, ao) * smooth(0.0, 0.5, fbm(p / 0.02, 2, 84)), wear)
    H = np.where(metal, 0.0002 * fbm(p / 0.003, 2, 85), 0.0004 * grain + 0.0010 * wrinkle)
    return {"a": (wear, ao, np.where(metal, 0.5, grain), np.clip(part / 3.0, 0, 1)), "H": H}


# ---------------------------------------------------------------------------------------------------------------------
# images


def _fill(img, valid):
    """pull-push: empty texels take the average of the nearest baked ones (no seams at low mips)"""
    levels = [(img * valid[..., None], valid.astype(np.float32))]
    while levels[-1][1].shape[0] > 1:
        c, w = levels[-1]; H = c.shape[0] // 2
        c2 = c.reshape(H, 2, H, 2, -1).sum((1, 3)); w2 = w.reshape(H, 2, H, 2).sum((1, 3)); levels.append((c2, w2))
    up = levels[-1][0] / np.maximum(levels[-1][1], 1e-6)[..., None]
    for c, w in reversed(levels[:-1]):
        up = np.repeat(np.repeat(up, 2, 0), 2, 1)
        own = c / np.maximum(w, 1e-6)[..., None]; up = np.where((w > 0)[..., None], own, up)
    return np.where(valid[..., None], img, up)


def _save(arr, path, colour=False):
    """arr (h, w, 3|4) float 0..1, row 0 = bottom (Blender order); colour = sRGB values (preview), else data"""
    h, w = arr.shape[:2]
    if arr.shape[2] == 3: arr = np.concatenate([arr, np.ones((h, w, 1), np.float32)], -1)
    img = bpy.data.images.new(os.path.basename(path), w, h, alpha=True)
    img.colorspace_settings.name = "sRGB" if colour else "Non-Color"
    img.pixels.foreach_set(np.ascontiguousarray(np.clip(arr, 0, 1), np.float32).ravel())
    img.filepath_raw = path; img.file_format = "PNG"; img.save(); bpy.data.images.remove(img)


def height_normal(buf, H):
    """tangent-space normal map (OpenGL) from a height field (m per texel): slopes along u and v over the surface distance of a
    texel (from the baked positions); neighbours across a UV island border count as missing (copied from cat_bake.fur_normal)"""
    valid = buf["valid"]; P = buf["position"]
    def slope(axis):
        fwd = np.roll(H, -1, axis) - H; bwd = H - np.roll(H, 1, axis)
        pf = np.linalg.norm(np.roll(P, -1, axis) - P, axis=-1); pb = np.linalg.norm(P - np.roll(P, 1, axis), axis=-1)
        step = np.median(pf[valid & np.roll(valid, -1, axis)])
        okf = valid & np.roll(valid, -1, axis) & (pf < 4 * step) & (pf > 1e-7)
        okb = valid & np.roll(valid, 1, axis) & (pb < 4 * step) & (pb > 1e-7)
        sf = np.where(okf, fwd / np.maximum(pf, 1e-7), 0); sb = np.where(okb, bwd / np.maximum(pb, 1e-7), 0)
        return (sf + sb) / np.maximum(okf.astype(np.float32) + okb, 1), step
    su, step_u = slope(1); sv, step_v = slope(0)
    N = np.stack([-su, -sv, np.ones_like(su)], -1); N /= np.linalg.norm(N, axis=-1, keepdims=True)
    img = np.where(valid[..., None], N * 0.5 + 0.5, np.array((0.5, 0.5, 1.0), np.float32))
    out = _fill(img.astype(np.float32), valid); n = out * 2 - 1
    return (n / np.maximum(np.linalg.norm(n, axis=-1, keepdims=True), 1e-6) * 0.5 + 0.5), step_u


def run_part(name, src, extra, pattern, setup=None):
    """bake the buffers of a part, evaluate its pattern in chunks, return (mask images, normal map, per-texel extras)"""
    t0 = time.time(); size = SIZES[name]
    if setup: setup(src)                  # on the part itself: the copy has the weights but not the group names
    obj = bake_object(src)
    buf = buffers(obj, size, extra)
    valid = buf["valid"]; idx = np.nonzero(valid); nv = len(idx[0])
    ctx = {"p": buf["position"][idx].astype(np.float32), "n": buf["normal"][idx].astype(np.float32), "ao": buf["ao"][idx]}
    for k in extra: ctx[k] = buf[k][idx].astype(np.float32)
    keys = None; chans = {}; Hs = np.zeros(nv, np.float32); stats = {}
    for s in range(0, nv, CHUNK):
        g = {k: v[s:s + CHUNK] for k, v in ctx.items()}
        if name == "skin": g["tail"] = g["zone2"][:, 0]
        r = pattern(g)
        for k in ("a", "b"):
            if k in r:
                arr = chans.setdefault(k, np.zeros((nv, 4), np.float32)); arr[s:s + CHUNK] = np.stack(r[k], 1)
        Hs[s:s + CHUNK] = r["H"]
        for k, v in r.get("stats", {}).items(): stats.setdefault(k, np.zeros(nv, np.float32))[s:s + CHUNK] = v
    bad = {k: int(np.isnan(v).sum()) for k, v in list(chans.items()) + [("H", Hs)] if np.isnan(v).any()}
    if bad: raise RuntimeError("%s: NaN in the pattern %s (a PNG would save them as 0)" % (name, bad))
    masks = {}
    for k, arr in chans.items():
        img = np.zeros((size, size, 4), np.float32); img[idx] = arr; masks[k] = np.clip(_fill(img, valid), 0, 1)
    Hm = np.zeros((size, size), np.float32); Hm[idx] = Hs
    nmap, step = height_normal(buf, Hm)
    print("BAKE %s %d px, %.1f %% texels, texel %.2f mm, %.0f s" % (name, size, 100 * nv / size / size, step * 1000, time.time() - t0))
    bpy.data.objects.remove(obj)
    return masks, nmap, {"p": ctx["p"], "n": ctx["n"], "stats": stats}


def paint_eye():
    """eye.png: azimuthal layout around the gaze (id_model.eye_uv): R iris fibres, G slit pupil, B limbal ring"""
    s = EYE_SIZE; v, u = np.mgrid[0:s, 0:s].astype(np.float32) / (s - 1)
    x, y = u - 0.5, v - 0.5; r = np.hypot(x, y); a = np.arctan2(y, x)
    pts = np.stack([np.cos(a) * 3.0, np.sin(a) * 3.0, r * 40.0], -1).reshape(-1, 3).astype(np.float32)
    fib = np.clip(0.5 + 0.7 * fbm(pts * np.float32(4.0), 3, 91), 0, 1).reshape(s, s)
    fib = fib * (0.7 + 0.3 * smooth(0.0, 0.05, r)) + 0.25 * smooth(0.05, 0.0, np.abs(r - 0.035))
    pupil = smooth(1.0, 0.85, (x / 0.012) ** 2 + (y / 0.095) ** 2)
    limb = smooth(0.105, 0.15, r)
    return np.stack([fib, pupil, limb, np.ones_like(r)], -1).astype(np.float32)


# ---------------------------------------------------------------------------------------------------------------------


def previews(M):
    """composed colour, roughness/metal, emission per skin (tex/preview/<skin>/) and the saddle's (tex/preview/), from the masks"""
    prev = os.path.join(OUT, "tex", "preview")
    for s in SK.SKINS:
        d = os.path.join(prev, s["id"]); os.makedirs(d, exist_ok=True)
        col, rough, metal, emit = SK.compose_skin(s, M["skin_a"], M["skin_b"], 0.0)
        _, _, _, fire = SK.compose_skin(s, M["skin_a"], M["skin_b"], 1.0)
        _save(col, os.path.join(d, "skin_col.png"), True)
        _save(np.stack([rough, metal, np.zeros_like(rough)], -1), os.path.join(d, "skin_rm.png"))
        _save(emit, os.path.join(d, "skin_emit.png"), True); _save(fire, os.path.join(d, "skin_fire.png"), True)
        hc, hr = SK.compose_horn(s, M["horn_a"]); _save(hc, os.path.join(d, "horn_col.png"), True)
        _save(np.stack([hr, np.zeros_like(hr), np.zeros_like(hr)], -1), os.path.join(d, "horn_rm.png"))
        mc, mr, ml = SK.compose_membrane(s, M["membrane_a"]); _save(mc, os.path.join(d, "membrane_col.png"), True)
        _save(np.stack([mr, np.zeros_like(mr), np.zeros_like(mr)], -1), os.path.join(d, "membrane_rm.png"))
        _save(ml, os.path.join(d, "membrane_light.png"), True)
        _save(SK.compose_eye(s, M["eye"]), os.path.join(d, "eye_col.png"), True)
    sc_, sr, smt = SK.compose_saddle(M["saddle_a"])
    _save(sc_, os.path.join(prev, "saddle_col.png"), True)
    _save(np.stack([sr, smt, np.zeros_like(sr)], -1), os.path.join(prev, "saddle_rm.png"))


def compose_only():
    """--compose: the previews again from the saved masks (after a change to scripts/ignisdraconis/skins.py), no bake"""
    M = {}
    for k in ("skin_a", "skin_b", "horn_a", "membrane_a", "eye", "saddle_a"):
        im = bpy.data.images.load(os.path.join(OUT, "tex", k + ".png")); im.colorspace_settings.name = "Non-Color"
        a = np.empty(im.size[0] * im.size[1] * 4, np.float32); im.pixels.foreach_get(a)
        M[k] = SK.decode_alpha(a.reshape(im.size[1], im.size[0], 4)); bpy.data.images.remove(im)
    previews(M)
    print("COMPOSE OK %d" % len(SK.SKINS))


def main():
    t0 = time.time()
    tex = os.path.join(OUT, "tex"); prev = os.path.join(tex, "preview"); os.makedirs(prev, exist_ok=True)
    bpy.ops.wm.open_mainfile(filepath=os.path.join(OUT, "model", "dragon.blend"))
    sc = bpy.context.scene; sc.render.engine = "CYCLES"; sc.cycles.device = "CPU"; sc.cycles.samples = 1
    O = bpy.data.objects
    written = []
    def save(arr, fname, colour=False):
        if not fname.endswith("_n.png"): arr = SK.encode_alpha(arr)          # masks: alpha kept off 0 (skins.encode_alpha)
        _save(arr, os.path.join(tex, fname), colour); written.append(fname)

    # skin
    tmp = bake_object(O["skin"]); segs = scar_lines(*_surface_samples(tmp)); bpy.data.objects.remove(tmp)
    m, nmap, skin_px = run_part("skin", O["skin"], {"flow": "id_flow", "zone": "id_zone", "zone2": "id_zone2"},
                                lambda g: skin_patterns(g, segs), setup=vertex_fields)
    save(m["a"], "skin_a.png"); save(m["b"], "skin_b.png"); save(nmap, "skin_n.png")
    skin_masks = m
    # horn, membrane, saddle
    mh, nh, _ = run_part("hard", O["hard"], {"along": ("id_along",)}, lambda g: dict(horn_patterns({**g, "along": g["along"][:, 0]})))
    save(mh["a"], "horn_a.png"); save(nh, "horn_n.png")
    mm, nm, _ = run_part("membrane", O["membrane"], {"mem": ("id_mem_u", "id_mem_v", "id_mem_g")}, membrane_patterns)
    save(mm["a"], "membrane_a.png"); save(nm, "membrane_n.png")
    ms, ns, _ = run_part("saddle", O["saddle"], {"part": ("sd_part",)}, lambda g: saddle_patterns({**g, "part": g["part"][:, 0]}))
    save(ms["a"], "saddle_a.png"); save(ns, "saddle_n.png")
    eye = paint_eye(); save(eye, "eye.png")

    previews({"skin_a": skin_masks["a"], "skin_b": skin_masks["b"], "horn_a": mh["a"], "membrane_a": mm["a"], "eye": eye,
              "saddle_a": ms["a"]})

    # where the regions landed (tests)
    st = skin_px["stats"]; P, N = skin_px["p"], skin_px["n"]
    def region(mask):
        sel = mask > 0.5
        return {"texels": int(sel.sum()), "mean": [round(float(v), 3) for v in P[sel].mean(0)] if sel.any() else None,
                "mean_nz": round(float(N[sel, 2].mean()), 3) if sel.any() else None}
    stats = {"belly": region(st["belly"]), "glow": region(st["gzone"]), "scar": region(st["scar"]),
             "scars": len(SCARS), "texels": int(len(P)), "files": written}
    with open(os.path.join(tex, "stats.json"), "w") as fh: json.dump(stats, fh, indent=1)
    print("BAKE OK %d %.0f s" % (len(written), time.time() - t0))


def _surface_samples(obj):
    """vertex positions and normals of a part (to snap the scars onto its surface)"""
    me = obj.data; n = len(me.vertices)
    P = np.zeros(n * 3, np.float32); me.vertices.foreach_get("co", P)
    me.calc_normals_split() if hasattr(me, "calc_normals_split") else None
    N = np.array([v.normal[:] for v in me.vertices], np.float32)
    return P.reshape(n, 3), N


if __name__ == "__main__":
    compose_only() if "--compose" in argv else main()
