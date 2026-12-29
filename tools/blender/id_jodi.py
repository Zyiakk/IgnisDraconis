"""Blender (headless), stage 2: Jodi's riding sequences (scripts/ignisdraconis/riding.py) on her kit skeleton (AltUI animlib.load_jodi
of $EXTRACTED/kit/female.fbx), solved with tools/blender/id_jodi_rig.py and exported for the kit's animimport onto Female_Skeleton:
<build>/jodi/A_ID_Jodi_*.fbx. Own keys only: nothing of a game animation goes in.
Her space moves with the dragon's spine (she is attached to spine_03 at the seat): the dragon's pose at every frame (the knelt
sequences of tools/blender/id_dragon_rig.py while Mount and Dismount play; standing while she rides) turns the anchors of riding.py
into her space - a foot on the ground stays put while the seat sinks. Keys marked fit get their pelvis moved until hands and feet
reach (the same offset then holds between the keys); a pelvis on the ground is turned against the seat's tilt (she stands upright).
With --review: posed copies of her body at chosen frames together with the posed dragon (in her space; mirrored, because her kit
import is mirrored against the dragon's numbers) as <build>/jodi/look/<seq>_<frame>.fbx, and the share of her vertices inside the
dragon (JODICLIP lines).
Gates (raise): hands and feet reach their targets within MISS cm. Prints JODI OK <sequences> <frames>.
Usage: blender -b --factory-startup --python-exit-code 1 --python tools/blender/id_jodi.py -- <build> [--review]"""
import math, os, sys
import bpy
from mathutils import Matrix, Vector

HERE = os.path.dirname(os.path.abspath(__file__)); W = os.path.dirname(os.path.dirname(HERE))
sys.path[:0] = [os.path.join(W, "scripts"), HERE]
from ignisdraconis.paths import altui_dev, extracted
from ignisdraconis import riding as RD, dragon as D, anims as A
sys.path.insert(0, os.path.join(altui_dev(), "assets", "anim", "blender"))
import animlib
from id_jodi_rig import JodiRig, ypr

argv = sys.argv[sys.argv.index("--") + 1:]
OUT = argv[0]; REVIEW = "--review" in argv
sys.argv = sys.argv[:sys.argv.index("--") + 1] + [os.path.join(OUT, "model")]      # id_model (FOLD, helpers) reads its out dir from argv
import id_dragon_rig as DR
JD = os.path.join(OUT, "jodi"); os.makedirs(JD, exist_ok=True)
MISS = 1.5            # cm: at the keys (holds, steps)
MISS_MOVE = 10.0      # cm: between the keys (a hand or foot on its way may fall short of the eased path for a moment)
REVIEW_FRAMES = {"A_ID_Jodi_Ride": (0, 30, 90), "A_ID_Jodi_Mount": (30, 51, 72, 90, 102), "A_ID_Jodi_Dismount": (48, 66, 82, 102)}
_fr = [a[9:].split(":") for a in argv if a.startswith("--frames=")]   # --frames=<seq>:<f>,<f>,...: review only these
if _fr: REVIEW_FRAMES = {n: tuple(int(f) for f in fs.split(",")) for n, fs in _fr}
DRAGON_PARTS = ("skin", "hard", "membrane", "eyes", "saddle")
HER = Matrix(((0, -1, 0, 0), (-1, 0, 0, 0), (0, 0, 1, 0), (0, 0, 0, 1)))     # dragon numbers (seat-local, m) -> her Blender space (m): a mirror


class Dragon:
    """the dragon's armature (and with meshes=True its parts) appended from dragon.blend, its pose at a time of her sequence"""
    def __init__(self, meshes=False):
        names = ["root"] + (list(DRAGON_PARTS) if meshes else [])
        with bpy.data.libraries.load(os.path.join(OUT, "model", "dragon.blend"), link=False) as (src, dst):
            dst.objects = [n for n in src.objects if n in names]
        for o in dst.objects: bpy.context.scene.collection.objects.link(o)
        self.arm = next(o for o in dst.objects if o.type == "ARMATURE")
        self.parts = [o for o in dst.objects if o.type == "MESH"]
        self.rig = DR.DragonRig(self.arm); self.cache = {}
        self.seat0 = self.rig.rest["spine_03"].inverted() @ Matrix.Translation(Vector(D.SEAT))

    def pose(self, name, t):
        """armature matrices of the dragon at time t of her sequence name"""
        if name in RD.KNEELING: seq, tt = ("A_ID_KneelDown", t) if t < RD.KNEEL_T else ("A_ID_KneelHold", 0.0)
        else: seq, tt = None, 0.0
        key = (seq, round(tt, 4))
        if key not in self.cache:
            self.cache[key] = DR.complete(self.rig, self.rig.solve(DR.sequence(self.rig, seq, tt))) if seq else {n: m.copy() for n, m in self.rig.rest.items()}
        return self.cache[key]

    def seat(self, name, t):
        """the seat's frame (dragon mesh space, m) at time t"""
        return self.pose(name, t)["spine_03"] @ self.seat0

    def her(self, name, t):
        """anchor -> her space (cm) at time t"""
        def f(a):
            kind, p = a
            if kind == "S": return tuple(p)
            tt = t if kind == "G" else RD.KNEEL_T + 0.5           # K: a point of the knelt pose
            q = self.seat(name, tt).inverted() @ Vector(p)
            return (-q.y * 100.0, q.x * 100.0, q.z * 100.0)
        return f

    def upright(self, name, t):
        """her body turn (in her space) that keeps her upright against the seat's tilt at t: R_her^-1"""
        Rs = (self.seat(name, t).to_3x3() @ Matrix.Translation(Vector(D.SEAT)).to_3x3().inverted())
        C = Matrix(((0, -1, 0), (-1, 0, 0), (0, 0, 1)))          # dragon numbers -> her Blender axes (X her left = -y, Y = -f = -x)
        return (C @ Rs @ C.inverted()).inverted()


def use_action(arm, act, n):
    arm.animation_data.action = act
    if getattr(act, "slots", None) and len(act.slots): arm.animation_data.action_slot = act.slots[0]
    sc = bpy.context.scene; sc.frame_start, sc.frame_end = 0, n; sc.render.fps, sc.render.fps_base = RD.FPS, 1.0


def fit(rig, P):
    """a resolved key: its pelvis (x, f, z) moved (a pattern search, deterministic) until hands and feet reach their targets,
    staying near where the key put it; returns the offset"""
    P0 = dict(P); off = [0.0, 0.0, 0.0]; ks = ("pel_x", "pel_f", "pel_z")
    def cost(o):
        Q = dict(P0)
        for k, d in zip(ks, o): Q[k] += d
        rig.solve(Q); return sum(v * v for v in rig.miss.values()) + 0.002 * sum(d * d for d in o)
    best = cost(off)
    for step in (16.0, 8.0, 4.0, 2.0, 1.0, 0.5, 0.25):
        moved = True
        while moved:
            moved = False
            for i in range(3):
                for d in (step, -step):
                    o = list(off); o[i] += d; c = cost(o)
                    if c < best - 1e-9: off, best, moved = o, c, True
    return off


def upright_fix(dragon, name, t, P, key):
    """a key whose pelvis stands on the ground: its body turn corrected against the seat's tilt (her yaw, pitch, roll kept in the
    world)"""
    if not (isinstance(key.get("pel"), tuple) and key["pel"][0] == "G"): return P
    R = dragon.upright(name, t) @ ypr(P["pel_yaw"], P["pel_pitch"], P["pel_roll"]).to_matrix()
    e = R.to_euler("YXZ")                                        # R = Rz(yaw) Rx(pitch) Ry(roll), as jodi_rig.ypr
    P = dict(P); P["pel_yaw"], P["pel_pitch"], P["pel_roll"] = math.degrees(e.z), math.degrees(e.x), math.degrees(e.y)
    return P


class Sequence:
    """her sequence name: keys resolved per time, fitted offsets per key"""
    def __init__(self, rig, dragon, name):
        self.rig, self.dragon, self.name = rig, dragon, name; self.keys = RD.KEYS[name](); self.off = []
        for t, P in self.keys:
            R = self._resolved(P, t, None)
            self.off.append(fit(rig, R) if P.get("fit") else [0.0, 0.0, 0.0])

    def _resolved(self, P, t, off):
        R = upright_fix(self.dragon, self.name, t, RD.resolve(P, self.dragon.her(self.name, t)), P)
        if off:
            for k, d in zip(("pel_x", "pel_f", "pel_z"), off): R[k] += d
        return R

    def pose(self, t):
        ks = self.keys
        for i in range(len(ks) - 1):
            (t0, a), (t1, b) = ks[i], ks[i + 1]
            if t0 <= t <= t1:
                return RD.blend(self._resolved(a, t, self.off[i]), self._resolved(b, t, self.off[i + 1]), (t - t0) / (t1 - t0))
        return self._resolved(ks[-1][1], t, self.off[-1])


def build(rig, dragon, name):
    n = RD.frames(name); act = bpy.data.actions.new(name); rig.arm.animation_data_create(); use_action(rig.arm, act, n)
    seq = Sequence(rig, dragon, name); worst = (0.0, 0, "")
    for (t, P), off in zip(seq.keys, seq.off):
        rig.solve(seq._resolved(P, t, off)); k = max(rig.miss, key=rig.miss.get)
        print("JODIKEY %s %.2f off %.1f %.1f %.1f %s" % (name, t, off[0], off[1], off[2],
                                                         " ".join("%s=%.1f" % (q, v) for q, v in sorted(rig.miss.items()) if v > 0.3)))
        if rig.miss[k] > MISS and "--keys" not in argv: raise RuntimeError("%s key %.2f: %s misses by %.2f cm" % (name, t, k, rig.miss[k]))
    for f in range(n + 1):
        rig.key(seq.pose(f / RD.FPS), f)
        k = max(rig.miss, key=rig.miss.get)
        if rig.miss[k] > worst[0]: worst = (rig.miss[k], f, k)
    use_action(rig.arm, act, n)
    return act, n, worst


def export(arm, path):
    par, mw = arm.parent, arm.matrix_world.copy(); bpy.context.scene.frame_set(0)
    try: animlib.export_fbx(arm, path)
    finally:
        arm.parent = par; arm.matrix_world = mw; bpy.context.view_layer.update()


def review(rig, body, dragon):
    from mathutils.bvhtree import BVHTree
    look = os.path.join(JD, "look"); os.makedirs(look, exist_ok=True)
    arm = dragon.arm
    for pb in arm.pose.bones: pb.rotation_mode = "QUATERNION"
    for name, frs in REVIEW_FRAMES.items():
        act = bpy.data.actions[name]; use_action(rig.arm, act, RD.frames(name))
        for f in frs:
            t = f / RD.FPS; M4 = dragon.pose(name, t)
            for n in dragon.rig.order:
                pb = arm.pose.bones[n]; b = arm.data.bones[n]; par = b.parent
                rl = b.matrix_local if par is None else par.matrix_local.inverted() @ b.matrix_local
                pb.matrix_basis = rl.inverted() @ ((M4[par.name].inverted() if par else Matrix.Identity(4)) @ M4[n])
            bpy.context.scene.frame_set(f)
            dg = bpy.context.evaluated_depsgraph_get(); to_her = HER @ dragon.seat(name, t).inverted()
            copies, bvhs = [], []
            for o in dragon.parts:
                me = bpy.data.meshes.new_from_object(o.evaluated_get(dg)); me.transform(o.matrix_world); me.transform(to_her); me.flip_normals()
                c = bpy.data.objects.new(o.name + "_look", me); bpy.context.scene.collection.objects.link(c); copies.append(c)
                if o.name in ("skin", "membrane", "saddle"):
                    bvhs.append(BVHTree.FromPolygons([v.co.copy() for v in me.vertices], [p.vertices[:] for p in me.polygons]))
            me = bpy.data.meshes.new_from_object(body.evaluated_get(dg)); me.transform(body.matrix_world)
            jc = bpy.data.objects.new("jodi_look", me); bpy.context.scene.collection.objects.link(jc)
            vs = list(me.vertices)[::7]; inside = 0
            for v in vs:
                for bvh in bvhs:
                    hit = bvh.find_nearest(v.co)
                    if hit[0] is not None and hit[1].dot(v.co - hit[0]) < -0.01 and hit[3] < 0.25: inside += 1; break
            print("JODICLIP %s %d %d/%d" % (name, f, inside, len(vs)))
            bpy.ops.object.select_all(action="DESELECT")
            for o in copies + [jc]: o.select_set(True)
            bpy.ops.export_scene.fbx(filepath=os.path.join(look, "%s_%03d.fbx" % (name, f)), use_selection=True, object_types={"MESH"},
                                     apply_unit_scale=True, bake_space_transform=True, mesh_smooth_type="FACE", add_leaf_bones=False)
            for o in copies + [jc]: bpy.data.objects.remove(o)


def main():
    arm, body = animlib.load_jodi(os.path.join(extracted(), "kit", "female.fbx")); rig = JodiRig(arm)
    dragon = Dragon(meshes=REVIEW)
    if "--keys" in argv:                    # tuning: the fitted keys and their misses
        for name in RD.KEYS: build(rig, dragon, name)
        return
    total = 0
    for name in RD.SEQS:
        act, n, worst = build(rig, dragon, name)
        print("JODIANIM %s frames %d worst miss %.2f cm at %d (%s)" % (name, n, worst[0], worst[1], worst[2]))
        if worst[0] > MISS_MOVE: raise RuntimeError("%s: %s misses its target by %.2f cm at frame %d" % (name, worst[2], worst[0], worst[1]))
        export(arm, os.path.join(JD, name + ".fbx")); total += n
    if REVIEW: review(rig, body, dragon)
    print("JODI OK %d %d" % (len(RD.SEQS), total))


main()
