"""Jodi's rig for the riding sequences (tools/blender/id_jodi.py), copied from VelvetPaws (tools/blender/jodi_rig.py, its petting
sequences), no dependency. Additions here: an ankle target given directly (fl_ankle / fr_ankle, her space cm) with the foot turned
by fl_pitch / fr_pitch (toes pointed), instead of the standing foot's roll over toes and heel. Own code: a pose is a delta
rotation in armature space on top of the rest (M = T(p) Q R0), arms and legs by an own two-bone IK with a pole (elbow and knee stay in their
plane), so nothing depends on the bone axes the FBX import guessed: no Blender IK, no bone rolls.

Coordinates (armature space, cm): she faces -Y, +X is her left, +Z up; positions are written (x, f, z) with f = forward = -Y. Angles in
degrees. The pose numbers are documented in jodi_pet_data.py. The right hand's target is the PALM (hr_*): the wrist follows from the fixed
palm offset PALM in hand_r's local space."""
import math
from mathutils import Matrix, Quaternion, Vector

TOE = 12.5            # cm from the ankle forward to where the foot rolls over the toes
HEEL = 5.0            # cm from the ankle back to the heel's contact
ANK_Z = 7.2           # ankle height of a planted foot (kit rest 7.4)
# The palm (measured): mean of the kit mesh's vertices with weight hand_r >= 0.5 on the palm side (normal towards hand_r's -Y), in hand_r's
# local space (cm). jodi_pet.py measures it again on every run and stops when it moved (palm_offset).
PALM = Vector((-5.965, -1.671, 0.128))
PALM_L = -PALM        # the left palm, measured the same way (normal towards hand_l's +Y): the mirror of the right one
PALM_ITER = 6         # the wrist is solved from the palm target in this many passes (the hand's turn depends on the wrist)
KNEE_DOWN = (0.0, 0.45, -1.0)   # knee_r / knee_l 1: that knee's pole turns from ahead to ahead-down (x, f, z), the knee points to the floor
FLEX_MAX = math.radians(70.0)   # flat: the wrist bends at most this far
CLAV = (0.86, 1.0, 18.0)   # a wrist target beyond 0.86 of the arm's length turns the clavicle towards it, up to 18 deg at full length
SCRATCH = 25.0        # degrees the index and middle finger bend more per unit of scratch
RELAX = {"index": (8, 18, 12), "middle": (10, 22, 14), "ring": (12, 24, 14), "pinky": (14, 26, 14), "thumb": (0, 6, 10)}
FINGERS = ("index", "middle", "ring", "pinky", "thumb")
MOVES = ("pelvis",)   # bones whose location moves (all others keep their rest offset, keyed as zero)


def R(axis, deg):
    return Quaternion(Vector(axis).normalized(), math.radians(deg))


def ypr(yaw=0.0, pitch=0.0, roll=0.0):
    """Turn about +Z (yaw), then lean forward about the turned X (pitch > 0 tips +Z towards -Y), then roll about the turned Y."""
    return R((0, 0, 1), yaw) @ R((1, 0, 0), pitch) @ R((0, 1, 0), roll)


def V(x, f, z):
    return Vector((x, -f, z))


def foot_ankle(x, f, lift, heel, yaw):
    """Ankle position of a foot whose flat ankle stands at (x, f), raised by lift, turned yaw; heel > 0 raises the heel about the toes,
    heel < 0 raises the toes about the heel."""
    h = math.radians(heel); Q = R((0, 0, 1), yaw)
    if heel >= 0:
        piv = V(x, f, 0) + Q @ V(0, TOE, 0); off = (-TOE, ANK_Z)
    else:
        piv = V(x, f, 0) + Q @ V(0, -HEEL, 0); off = (HEEL, ANK_Z)
    fp = off[0] * math.cos(h) + off[1] * math.sin(h); zp = -off[0] * math.sin(h) + off[1] * math.cos(h)
    return piv + Q @ V(0, fp, zp) + Vector((0, 0, lift))


class JodiRig:
    def __init__(self, arm):
        self.arm = arm; self.pbs = arm.pose.bones; self.r0 = {}; self.h = {}
        for b in arm.data.bones: self.r0[b.name] = b.matrix_local.to_3x3(); self.h[b.name] = b.head_local.copy()
        for pb in self.pbs: pb.rotation_mode = "QUATERNION"
        self.rest_local = {}
        for pb in self.pbs:
            b = pb.bone; self.rest_local[pb.name] = b.matrix_local if b.parent is None else b.parent.matrix_local.inverted() @ b.matrix_local
        self.parent = {pb.name: (pb.parent.name if pb.parent else None) for pb in self.pbs}
        self.len = {}; self.frame0 = {}
        for s in "lr":
            for up, lo, end, kind in (("upperarm_", "lowerarm_", "hand_", "arm"), ("thigh_", "calf_", "foot_", "leg")):
                u, l, e = up + s, lo + s, end + s
                a0, a1 = (self.h[l] - self.h[u]).normalized(), (self.h[e] - self.h[l]).normalized()
                self.len[kind + s] = ((self.h[l] - self.h[u]).length, (self.h[e] - self.h[l]).length)
                self.frame0[u] = self.frame(a0, -self.r0[u].col[2]); self.frame0[l] = self.frame(a1, -self.r0[l].col[2])
        self.palm = PALM.copy(); self.palm_l = PALM_L.copy(); self.miss = {}; self.twist = {}

    @staticmethod
    def frame(a, h):
        a = a.normalized(); h = (h - a * h.dot(a)).normalized()
        return Matrix((a, h, a.cross(h))).transposed()

    def child(self, res, name, parent, q):
        res[name] = (res[parent][0] + res[parent][1] @ (self.h[name] - self.h[parent]), q)

    def limb(self, res, up, lo, parent, target, pole, lens, straight=177.0):
        """Two-bone IK: the joint bends towards pole in the plane through root and target; returns (Q upper, Q lower, end point)."""
        self.child(res, up, parent, Quaternion()); S = res[up][0]; l1, l2 = lens
        reach = math.sqrt(l1 * l1 + l2 * l2 - 2 * l1 * l2 * math.cos(math.radians(straight)))
        d = target - S; dist = max(min(d.length, reach), abs(l1 - l2) + 1.0); dn = d.normalized()
        bend = (pole - dn * pole.dot(dn)).normalized()
        a = (l1 * l1 - l2 * l2 + dist * dist) / (2 * dist); hg = math.sqrt(max(l1 * l1 - a * a, 0.0))
        J = S + dn * a + bend * hg; H = S + dn * dist; hinge = bend.cross(dn).normalized()
        qu = (self.frame(J - S, hinge) @ self.frame0[up].inverted()).to_quaternion()
        ql = (self.frame(H - J, hinge) @ self.frame0[lo].inverted()).to_quaternion()
        res[up] = (S, qu); res[lo] = (J, ql)
        return qu, ql, H

    @staticmethod
    def twist_part(q_rel, axis):
        p = Vector(q_rel[1:]); proj = axis * p.dot(axis); ang = 2.0 * math.atan2(proj.dot(axis), q_rel.w)
        return math.degrees(math.atan2(math.sin(ang), math.cos(ang)))

    def matrix(self, res, name):
        p, q = res[name]; return Matrix.Translation(p) @ (q.to_matrix() @ self.r0[name]).to_4x4()

    def palm_point(self, res, s="r"):
        """The palm (PALM / PALM_L in hand_<s>'s local space) in the solved pose, armature space cm."""
        p, q = res["hand_" + s]; return p + q @ (self.r0["hand_" + s] @ (self.palm if s == "r" else self.palm_l))

    def _arm(self, res, P, s, chest, T):
        """One arm to the wrist target T: IK, hand roll and flex about the forearm, twist bones. Returns the reached wrist."""
        sg = 1.0 if s == "l" else -1.0; k = s
        pole = V(P["p%s_vx" % k], P["p%s_vf" % k], P["p%s_vz" % k])
        # the shoulder girdle helps a far reach: the clavicle turns about its head so the shoulder joint moves towards the target
        c = "clavicle_" + s; C = res[c][0]; S0 = C + chest @ (self.h["upperarm_" + s] - self.h[c]); d = T - S0; L = sum(self.len["arm" + s])
        u = (d.length / L - CLAV[0]) / (CLAV[1] - CLAV[0])
        if u > 0:
            ax = (S0 - C).cross(d)
            if ax.length > 1e-9: res[c] = (C, Quaternion(ax.normalized(), math.radians(CLAV[2] * min(1.0, u))) @ chest)
        else: res[c] = (C, chest)
        qu, ql, H = self.limb(res, "upperarm_" + s, "lowerarm_" + s, "clavicle_" + s, T, pole, self.len["arm" + s])
        al = (self.h["hand_" + s] - self.h["lowerarm_" + s]).normalized(); a_now = ql @ al
        roll, flex = math.radians(sg * P["r%s_roll" % k]), math.radians(P["r%s_flex" % k]); w = max(0.0, min(1.0, P["flat_" + s]))
        if w > 0:      # flat: the forearm turns the palm towards the floor (left: towards dl_*), the wrist bends it the rest of the way
            p0 = ql @ (sg * self.r0["hand_" + s].col[1])
            d = V(P["dl_x"], P["dl_f"], P["dl_z"]).normalized() if s == "l" else Vector((0, 0, -1))
            pp, dp = p0 - a_now * a_now.dot(p0), d - a_now * a_now.dot(d)
            if pp.length > 1e-6 and dp.length > 1e-6: roll += w * math.atan2(pp.cross(dp).dot(a_now), pp.dot(dp))
            p1 = Quaternion(a_now, roll) @ p0; ax = a_now.cross(p1).normalized()
            flex += w * max(-FLEX_MAX, min(FLEX_MAX, math.atan2(p1.cross(d).dot(ax), p1.dot(d))))
        qr = ql @ Quaternion(al, roll)
        palm = qr @ (sg * self.r0["hand_" + s].col[1]); axis = a_now.cross(palm).normalized()
        self.child(res, "hand_" + s, "lowerarm_" + s, Quaternion(axis, flex) @ qr)
        self.twist[s] = math.degrees(roll)
        self.child(res, "lowerarm_twist_01_" + s, "lowerarm_" + s, ql @ Quaternion(al, roll * 0.5))
        au = (self.h["lowerarm_" + s] - self.h["upperarm_" + s]).normalized()
        tw = self.twist_part(res["clavicle_" + s][1].inverted() @ qu, au)
        self.child(res, "upperarm_twist_01_" + s, "upperarm_" + s, qu @ Quaternion(au, math.radians(-0.5 * tw)))
        return H

    def solve(self, P):
        """Pose dict (jodi_pet_data) -> armature-space (position, delta rotation) of every driven bone; fills self.miss (cm per limb)."""
        res = {}; body = ypr(P["pel_yaw"], P["pel_pitch"], P["pel_roll"])
        res["pelvis"] = (self.h["pelvis"] + V(P["pel_x"], P["pel_f"], P["pel_z"] - self.h["pelvis"].z), body); q = body; prev = "pelvis"
        for name, share in (("spine_01", 0.3), ("spine_02", 0.35), ("spine_03", 0.35)):
            q = q @ ypr(P["ch_yaw"] * share, P["ch_pitch"] * share, P["ch_roll"] * share); self.child(res, name, prev, q); prev = name
        chest = q
        # the head looks at the gaze point (her space), whatever the trunk does (clamped to what a neck does)
        self.child(res, "neck_01", "spine_03", chest)
        hp = res["neck_01"][0] + chest @ (self.h["head"] - self.h["neck_01"])
        dl = chest.inverted() @ (V(P["gaze_x"], P["gaze_f"], P["gaze_z"]) - hp)
        yaw = max(-75.0, min(75.0, math.degrees(math.atan2(dl.x, -dl.y))))
        pitch = max(-35.0, min(55.0, math.degrees(math.atan2(-dl.z, math.hypot(dl.x, dl.y)))))
        qn = chest @ ypr(0.4 * yaw, 0.4 * pitch, 0.0); res["neck_01"] = (res["neck_01"][0], qn)
        self.child(res, "head", "neck_01", qn @ ypr(0.6 * yaw, 0.6 * pitch, 0.0))
        for s in "lr": self.child(res, "clavicle_" + s, "spine_03", chest)
        # left arm: wrist target, or with hl_palm 1 a palm target (resting on her thigh or knee); right arm: palm target. A palm target
        # gives the wrist from the hand's turn, which depends on the wrist: a few passes
        T = V(P["hl_x"], P["hl_f"], P["hl_z"]); wl = max(0.0, min(1.0, P["hl_palm"])); Wl = T - wl * (self.r0["hand_l"] @ self.palm_l)
        for _ in range(PALM_ITER if wl > 0 else 1):
            H = self._arm(res, P, "l", chest, Wl); got = H + wl * (self.palm_point(res, "l") - H); Wl = Wl + (T - got)
        self.miss["hand_l"] = (T - got).length
        T = V(P["hr_x"], P["hr_f"], P["hr_z"]); W = T - self.r0["hand_r"] @ self.palm
        for _ in range(PALM_ITER):
            self._arm(res, P, "r", chest, W); W = W + (T - self.palm_point(res))
        self.miss["hand_r"] = (T - self.palm_point(res)).length
        for s, k in (("l", "l"), ("r", "r")):
            self.child(res, "thigh_" + s, "pelvis", Quaternion())
            if P.get("f%s_ankle" % k) is not None: target = V(*P["f%s_ankle" % k])
            else: target = foot_ankle(P["f%s_x" % k], P["f%s_f" % k], P["f%s_lift" % k], P["f%s_heel" % k], P["f%s_yaw" % k])
            pole = V(P["k%s_vx" % k], P["k%s_vf" % k], P["k%s_vz" % k]).normalized()
            if P["knee_" + s]:
                pole = pole.lerp(V(*KNEE_DOWN).normalized(), max(0.0, min(1.0, P["knee_" + s]))).normalized()
            qt, qc, H = self.limb(res, "thigh_" + s, "calf_" + s, "pelvis", target, pole, self.len["leg" + s])
            self.miss["foot_" + s] = (target - H).length
            at = (self.h["calf_" + s] - self.h["thigh_" + s]).normalized()
            tw = self.twist_part(body.inverted() @ qt, at)
            self.child(res, "thigh_twist_01_" + s, "thigh_" + s, qt @ Quaternion(at, math.radians(-0.5 * tw)))
            fp = P.get("f%s_pitch" % k)
            self.child(res, "foot_" + s, "calf_" + s, R((0, 0, 1), P["f%s_yaw" % k]) @ R((1, 0, 0), P["f%s_heel" % k] if fp is None else fp))
        return res

    def fingers(self, P):
        """Local rotations of the finger bones: relaxed curl per hand, scratch bends the right index and middle finger further."""
        out = {}
        for fn in FINGERS:
            for j in range(3):
                for s in "lr":
                    c = RELAX[fn][j] * P["curl_" + s]
                    if s == "r" and fn in ("index", "middle"): c += SCRATCH * P["scratch"]
                    out["%s_%02d_%s" % (fn, j + 1, s)] = Quaternion((0, 0, 1), math.radians(c))
        return out

    def key(self, P, f):
        """Keys rotation and location of EVERY bone at frame f (a bone without keys would keep what an earlier action left)."""
        res = self.solve(P); M = {}; done = set()
        for name in self._driven(res):
            par = self.parent[name]; M[name] = self.matrix(res, name)
            basis = self.rest_local[name].inverted() @ (M[par].inverted() if par else Matrix.Identity(4)) @ M[name]
            pb = self.pbs[name]; pb.rotation_quaternion = basis.to_quaternion().normalized()
            pb.location = basis.to_translation() if name in MOVES else Vector(); done.add(name)
        fing = self.fingers(P)
        for pb in self.pbs:
            if pb.name in done: pass
            elif pb.name in fing: pb.rotation_quaternion = fing[pb.name]; pb.location = Vector()
            else: pb.rotation_quaternion = Quaternion(); pb.location = Vector()
            pb.keyframe_insert("rotation_quaternion", frame=f); pb.keyframe_insert("location", frame=f)
        return res

    def _driven(self, res):
        if not hasattr(self, "_ord"):
            ord_ = []

            def walk(b):
                if b.name in res: ord_.append(b.name)
                for c in b.children: walk(c)
            for b in self.arm.data.bones:
                if b.parent is None: walk(b)
            self._ord = ord_
        return self._ord

    def heads(self, res):
        """Joint points of a solved pose (bone heads plus the right palm), armature space cm."""
        out = {n: p.copy() for n, (p, _) in res.items()}; out["palm_r"] = self.palm_point(res); return out

