"""The dragon's pose code (stage 2), shared by tools/blender/id_anims.py (its sequences) and tools/blender/id_jodi.py (Jodi climbs the
kneeling dragon): DragonRig solves a pose dict into armature-space matrices of every bone of the model's armature (no Blender
constraints): the body (bob, pitch, roll) about CENTRE, spine, neck and tail as rotations about each bone's head on top of the rest
chain, the legs by a two-bone IK to a foot target (the knee or elbow stays in its rest plane), wrist, hock and toes held level, the
wings folded (id_model.FOLD) and the membrane's helper bones placed between the folded edges (the rule of id_model.solve_helpers).
The pose functions build those dicts from scripts/ignisdraconis/anims.py. Needs id_model importable (its argv: an out dir).
Stage 3 (flight): "fold" is a factor (0 spread as bound .. 1 folded; "foldk" per wing bone base name), "wing" strokes and sweeps the
spread wing ({base: (stroke deg, + down; sweep deg, + forward)}, mirrored to the right), "tuck" draws the legs in (0 .. 1, TUCK),
"aim" points chain bones along armature directions ({bone: (direction, weight)})."""
import math
from mathutils import Matrix, Quaternion, Vector
import id_model as M
from ignisdraconis import anims as A

IK_MISS = 0.02            # m: a foot may miss its target by this much (the leg at full stretch)
STRAIGHT = 0.985          # a leg never straightens beyond this fraction of its length (no locked knee, no flip)
CENTRE = Vector((0.0, 0.0, 2.0))   # the body turns about this point (over the capsule's middle)
S3 = Matrix.Diagonal((1.0, -1.0, 1.0))
LEG_CHAINS = {"hand": ("upperarm", "forearm", "hand", "fingers"), "foot": ("thigh", "calf", "foot", "toes")}
# legs drawn in for flight (id_model.fly_pose, user 2026-12-27): upper and lower bone directions (left side; y mirrored to the right)
# idr-test-3 round 2 (2026-12-29: "a stiff plastic figure lifted into the air"): streamlined - the hind legs stretched back under the
# tail (thigh back and down, shin trailing back, the toes pointing back), the forelegs folded close under the chest (upper arm back
# along the belly, forearm folded forward and up against it)
TUCK = {"hand": ((-0.80, -0.12, -0.58), (0.85, -0.22, 0.42)), "foot": ((-0.72, -0.08, -0.69), (-0.99, 0.0, 0.12))}
TUCK_FLEX = {"hand": 70.0, "foot": 80.0}      # deg the wrist / hock pitches at full tuck: paws curled in, toes trailing


def rot(axis, deg): return Quaternion(Vector(axis).normalized(), math.radians(deg)).to_matrix()


def about(M4, head, R3):
    """M4 turned by the world rotation R3 about the point head"""
    return Matrix.Translation(head) @ R3.to_4x4() @ Matrix.Translation(-head) @ M4


def frame(a, h):
    a = a.normalized(); h = (h - a * h.dot(a)).normalized()
    return Matrix((a, h, a.cross(h))).transposed()


class DragonRig:
    def __init__(self, arm):
        self.arm = arm
        self.rest = {b.name: b.matrix_local.copy() for b in arm.data.bones}
        self.parent = {b.name: (b.parent.name if b.parent else None) for b in arm.data.bones}
        self.order = []

        def walk(b):
            self.order.append(b.name)
            for c in b.children: walk(c)
        for b in arm.data.bones:
            if b.parent is None: walk(b)
        self.local = {n: (self.rest[n] if p is None else self.rest[p].inverted() @ self.rest[n]) for n, p in self.parent.items()}
        self.head = {n: self.rest[n].to_translation() for n in self.rest}
        self.tailp = {b.name: b.tail_local.copy() for b in arm.data.bones}
        # the legs at rest: lengths, the bend plane's hinge, the end bone's rest position (the foot target at rest)
        self.legs = {}
        for side in "lr":
            for kind, (up, lo, end, toe) in LEG_CHAINS.items():
                u, l, e = up + "_" + side, lo + "_" + side, end + "_" + side
                S0, J0, T0 = self.head[u], self.head[l], self.head[e]
                dn = (T0 - S0).normalized(); bend = (J0 - S0) - dn * (J0 - S0).dot(dn)
                self.legs[kind + "_" + side] = dict(up=u, lo=l, end=e, toe=toe + "_" + side, l1=(J0 - S0).length, l2=(T0 - J0).length,
                                                    bend=bend.normalized(), hinge=bend.normalized().cross(dn), T0=T0.copy())
        self.miss = 0.0

    # -------------------------------------------------------------------------------------------------------------- solve
    def solve(self, P):
        """P: pose dict (see pose_*). Returns {bone: armature-space 4x4}."""
        M4 = {}; body = rot((0, 0, 1), P.get("yaw", 0.0)) @ rot((0, 1, 0), -P.get("pitch", 0.0)) @ rot((1, 0, 0), P.get("roll", 0.0))
        lift = Vector((P.get("dx", 0.0), P.get("dy", 0.0), P.get("dz", 0.0)))
        spine_delta = {}
        for n in self.order:
            if n in M4: continue                   # set by the leg IK above it
            p = self.parent[n]
            fk = self.rest[n] if p is None else M4[p] @ self.local[n]
            h = fk.to_translation()
            if n == "pelvis":
                fk = Matrix.Translation(lift) @ about(fk, CENTRE, body)
            elif n.startswith(("spine_", "neck_", "tail_")) or n == "head":
                yaw, pitch = P.get("bend", {}).get(n, (0.0, 0.0))
                if yaw or pitch: fk = about(fk, h, rot((0, 0, 1), yaw) @ rot((0, 1, 0), -pitch))
            elif n == "jaw":
                if P.get("jaw"): fk = about(fk, h, rot((0, 1, 0), P["jaw"]))
            elif n.startswith("scapula_"):
                sw = P.get("scap", {}).get(n[-1], 0.0)
                if sw: fk = about(fk, h, rot((0, 1, 0), sw))
            if n in P.get("aim", {}):              # after the bend: points the bone (tail, flight) along an armature direction
                d, w = P["aim"][n]
                cur = (fk.to_3x3() @ Vector((0, 1, 0))).normalized()
                q = Quaternion().slerp(cur.rotation_difference(Vector(d).normalized()), w)
                fk = about(fk, h, q.to_matrix())
            M4[n] = fk
            if n.startswith(("upperarm_", "thigh_")):
                self._leg(M4, n, P)
            if n == "spine_03":
                spine_delta = (M4["spine_03"].to_3x3() @ self.rest["spine_03"].to_3x3().inverted())
            if n.startswith("wing_") and not n.startswith("wing_root"):
                base = n[:-2]; d = dict(M.FOLD).get(base); left = n.endswith("_l")
                fw = P.get("foldk", {}).get(base, P.get("fold", 1.0))
                if d is not None and fw > 0:
                    dv = Vector(d); dv.y *= (1 if left else -1)
                    want = spine_delta @ dv
                    cur = (fk.to_3x3() @ Vector((0, 1, 0))).normalized()
                    q = Quaternion().slerp(cur.rotation_difference(want.normalized()), min(fw, 1.0))
                    M4[n] = fk = about(fk, h, q.to_matrix())
                st, sw = P.get("wing", {}).get(base, (0.0, 0.0))
                side = P.get("wing_" + n[-1], {}).get(base, (0.0, 0.0, 0.0))    # one side only (the left raised while knelt)
                st, sw, lf = st + side[0], sw + side[1], side[2] if len(side) > 2 else 0.0   # lf: about the body's y (+ lifts what lies behind)
                if st or sw or lf:
                    sg = 1.0 if left else -1.0
                    R3 = rot(spine_delta @ Vector((1, 0, 0)), sg * st) @ rot(spine_delta @ Vector((0, 0, 1)), sg * sw)
                    if lf: R3 = rot(spine_delta @ Vector((0, 1, 0)), lf) @ R3
                    M4[n] = about(fk, h, R3)
        self._helpers(M4)
        return M4

    def _leg(self, M4, up_name, P):
        """the leg from up_name down: IK to P['feet'][end] (else the rest target moved with the body), end and toe level"""
        side = up_name[-1]; kind = "hand" if up_name.startswith("upperarm") else "foot"; L = self.legs[kind + "_" + side]
        S = M4[up_name].to_translation()
        T = P.get("feet", {}).get(L["end"], L["T0"])
        body3 = (M4["pelvis"].to_3x3() @ self.rest["pelvis"].to_3x3().inverted())
        if P.get("free"):                    # in the air: the rest target moves with the body (nothing to stand on)
            T = T.lerp(M4["pelvis"] @ self.rest["pelvis"].inverted() @ L["T0"], P["free"])
        tk = P.get("tuck", 0.0)
        if tk:
            sy = 1.0 if side == "l" else -1.0
            d1, d2 = (Vector((v[0], v[1] * sy, v[2])).normalized() for v in TUCK[kind])
            T = T.lerp(S + body3 @ d1 * L["l1"] + body3 @ d2 * L["l2"] * 0.97, tk)
        bend = body3 @ L["bend"]
        d = T - S; reach = (L["l1"] + L["l2"]) * STRAIGHT
        dist = max(min(d.length, reach), abs(L["l1"] - L["l2"]) + 0.01); dn = d.normalized()
        b = (bend - dn * bend.dot(dn)).normalized()
        a = (L["l1"] ** 2 - L["l2"] ** 2 + dist ** 2) / (2 * dist); hg = math.sqrt(max(L["l1"] ** 2 - a * a, 0.0))
        J = S + dn * a + b * hg; H = S + dn * dist; hinge = b.cross(dn)
        self.miss = max(self.miss, (T - H).length)
        S0, J0, T0r = self.head[L["up"]], self.head[L["lo"]], self.head[L["end"]]
        dn0 = (T0r - S0).normalized(); hinge0 = L["bend"].cross(dn0)
        qu = frame(J - S, hinge) @ frame(J0 - S0, hinge0).inverted()
        ql = frame(H - J, hinge) @ frame(T0r - J0, hinge0).inverted()
        M4[L["up"]] = Matrix.Translation(S) @ (qu @ self.rest[L["up"]].to_3x3()).to_4x4()
        M4[L["lo"]] = Matrix.Translation(J) @ (ql @ self.rest[L["lo"]].to_3x3()).to_4x4()
        # wrist / hock: the rest direction turned by the body's yaw, pitched by P['flex'] (toes hang in the swing)
        yaw3 = rot((0, 0, 1), P.get("yaw", 0.0) + P.get("foot_yaw", {}).get(L["end"], 0.0))
        fx = P.get("flex", {}).get(L["end"], 0.0)
        side_axis = yaw3 @ Vector((0, 1, 0))
        Re = rot(side_axis, fx) @ yaw3
        M4[L["end"]] = Matrix.Translation(H) @ (Re @ self.rest[L["end"]].to_3x3()).to_4x4()
        tip = H + Re @ (self.tailp[L["end"]] - self.head[L["end"]])
        Rt = rot(side_axis, -0.6 * fx) @ yaw3
        M4[L["toe"]] = Matrix.Translation(tip) @ (Rt @ self.rest[L["toe"]].to_3x3()).to_4x4()

    def _helpers(self, M4):
        """id_model.solve_helpers on the matrices"""
        if M._HF is None: M._HF = M._helper_frames()
        def moved(p, w, side):
            acc = Vector()
            for n, x in w.items():
                nn = n if side == "l" else (n[:-2] + "_r" if n.endswith("_l") else n)
                acc += x * (M4[nn] @ self.rest[nn].inverted() @ p)
            return acc
        for side, sy in (("l", 1), ("r", -1)):
            mir = lambda p: Vector((p.x, p.y * sy, p.z))
            for n, v, smp in M._HF:
                pb_, pp_ = [], []
                for (a, wa), (b, wb) in smp:
                    pb_.append((mir(a), mir(b))); pp_.append((moved(mir(a), wa, side), moved(mir(b), wb, side)))
                pos = pp_[1][0].lerp(pp_[1][1], v)
                Fb = M._frame(pb_[2][0].lerp(pb_[2][1], v) - pb_[0][0].lerp(pb_[0][1], v), pb_[1][1] - pb_[1][0])
                Fp = M._frame(pp_[2][0].lerp(pp_[2][1], v) - pp_[0][0].lerp(pp_[0][1], v), pp_[1][1] - pp_[1][0])
                nm = n[:-2] + "_" + side
                M4[nm] = Matrix.Translation(pos) @ ((Fp @ Fb.inverted()) @ self.rest[nm].to_3x3()).to_4x4()


def complete(rig, M4):
    """every bone gets a matrix: those solve() left out follow their parent at rest"""
    for n in rig.order:
        if n not in M4:
            p = rig.parent[n]; M4[n] = rig.rest[n] if p is None else M4[p] @ rig.local[n]
    return M4


# ------------------------------------------------------------------------------------------------------------------ poses
def _wave(t, cycle, k, phase=0.0): return math.sin(2 * math.pi * (k * t / cycle + phase))


def _chain(prefix, rig):
    return sorted((n for n in rig.order if n.startswith(prefix)), key=lambda n: int(n.split("_")[1]))


def pose_gait(rig, g, t, turn=0):
    """Walk / Run (turn 0) or TurnL / TurnR (turn -1 / +1, g = anims.TURN) at time t"""
    cycle, duty = g["cycle"], g["duty"]
    P = {"feet": {}, "flex": {}, "bend": {}, "scap": {}, "foot_yaw": {}}
    travel = A.stance_travel(g) if not turn else 0.0
    arc = math.radians(A.TURN_RATE * cycle * duty) if turn else 0.0
    for leg in A.LEGS:
        L = rig.legs[("hand_" if leg.startswith("hand") else "foot_") + leg[-1]]
        phi = A.foot_phase(leg, t, cycle)
        if turn:
            u, dz = A.foot_offset(phi, duty, 1.0, g["lift"])          # u from +0.5 to -0.5 on the ground
            ang = -turn * arc * u                                       # the foot turns back against the body's turn
            T0 = L["T0"]; c, s = math.cos(ang), math.sin(ang)
            T = Vector((T0.x * c - T0.y * s, T0.x * s + T0.y * c, T0.z + dz))
            P["foot_yaw"][leg] = math.degrees(ang)
        else:
            dx, dz = A.foot_offset(phi, duty, travel, g["lift"])
            T = L["T0"] + Vector((dx, 0.0, dz))
        P["feet"][leg] = T
        # the toes hang while the foot swings (wrist / hock flexed), and press at the end of the stance
        sw = 0.0 if phi < duty else math.sin(math.pi * (phi - duty) / (1 - duty))
        push = max(0.0, (phi / duty - 0.75) / 0.25) if phi < duty else 0.0
        P["flex"][leg] = 38.0 * sw + 10.0 * push
        if leg.startswith("hand"):          # the shoulder blade swings with the front leg (longer reach)
            dx = (T - L["T0"]).x
            P["scap"][leg[-1]] = -math.degrees(dx / 0.63) * 0.45
    four = 2 * math.pi * 2 * t / cycle                                 # two dips per cycle
    P["dz"] = -g["bob"] * (0.5 + 0.5 * math.cos(four)) - (0.10 if g.get("speed", 0) > 3 else 0.0)
    P["roll"] = 1.2 * _wave(t, cycle, 1, 0.1); P["pitch"] = 0.8 * math.cos(four)
    sway = g["sway"]
    for i, n in enumerate(_chain("spine_", rig)): P["bend"][n] = (sway * 0.5 * _wave(t, cycle, 1, 0.25 + 0.08 * i), 0.0)
    lift_tail = -4.0 if g.get("speed", 0) > 3 else -1.5        # carried a little higher in motion (its tip near the ground at rest)
    for i, n in enumerate(_chain("tail_", rig)):
        P["bend"][n] = (sway * (0.6 + 0.12 * i) * _wave(t, cycle, 1, -0.10 * i), lift_tail if i < 4 else 0.0)
    neck = g.get("neck", 0.0)
    for i, n in enumerate(_chain("neck_", rig)):          # the neck steadies the head against the sway
        P["bend"][n] = (-sway * 0.35 * _wave(t, cycle, 1, 0.25), neck / 5.0 + 0.6 * math.cos(four + 0.6))
    P["bend"]["head"] = (0.0, -neck * 0.5)
    if turn:
        for n in _chain("neck_", rig): P["bend"][n] = (P["bend"][n][0] + turn * 4.0, P["bend"][n][1])
        P["bend"]["head"] = (turn * 6.0, 0.0)
    return P


def pose_idle(rig, t):
    c = A.IDLE["cycle"]; P = {"bend": {}}
    P["dz"] = -0.01 * (1 - math.cos(2 * math.pi * t / c)); P["roll"] = 0.6 * _wave(t, c, 1)
    for i, n in enumerate(_chain("neck_", rig)): P["bend"][n] = (4.0 * _wave(t, c, 1, 0.05 * i), 1.5 * _wave(t, c, 2, 0.1))
    P["bend"]["head"] = (6.0 * _wave(t, c, 1, 0.3), 3.0 * _wave(t, c, 1, 0.55))
    for i, n in enumerate(_chain("tail_", rig)): P["bend"][n] = (3.0 * (1 + 0.15 * i) * _wave(t, c, 1, -0.07 * i), 0.0)
    P["jaw"] = 1.5 * max(0.0, _wave(t, c, 1, 0.6))
    return P


def pose_breathe(rig, t):
    """one breath: the chest rises (spine and neck pitch up a little), out again; an additive overlay (anims.OVERLAY)"""
    c = A.BREATHE["cycle"]; b = 0.5 - 0.5 * math.cos(2 * math.pi * t / c)
    P = {"bend": {"spine_02": (0.0, 0.8 * b), "spine_03": (0.0, 0.8 * b), "neck_01": (0.0, -0.6 * b), "neck_02": (0.0, -0.4 * b)},
         "jaw": 0.8 * b, "fold": 0.0}        # against the reference pose: wings as bound (spread), legs at rest
    return P


def pose_kneel(rig, w):
    """knelt by w (0 standing .. 1 down, anims.KNEEL): body down and rolled to the left, feet planted, neck low, head to the left"""
    k = A.KNEEL; P = {"bend": {}}
    P["dz"] = -k["drop"] * w; P["roll"] = k["roll"] * w; P["pitch"] = -2.0 * w
    for n in _chain("neck_", rig): P["bend"][n] = (k["look"] * w / 6.0, k["neck"] * w / 5.0)
    P["bend"]["head"] = (k["look"] * w / 6.0, 4.0 * w)
    # the tail rises from its base as the hips sink (its tip would go into the ground; + pitch lowers a backward bone)
    for i, n in enumerate(_chain("tail_", rig)): P["bend"][n] = (0.0, -7.0 * w if i < 4 else 0.0)
    # her side's wing lifted, still folded (stroke out, sweep, lift about the body's y): the folded wing lay over her way up; raised,
    # its arm stands beside the shoulder and the shoulder's front edge is free (riding.py climbs there)
    P["wing_l"] = {"wing_upper": tuple(v * w for v in k["wing_l"])}
    return P


# ------------------------------------------------------------------------------------------------------------------ flight
def _ease(u): u = max(0.0, min(1.0, u)); return u * u * (3.0 - 2.0 * u)


def mix(Pa, Pb, w):
    """the pose between Pa (w 0) and Pb (w 1): numbers, vectors and tuples lerped, dicts per key (a missing key: its default)"""
    if w <= 0.0: return Pa
    if w >= 1.0: return Pb
    DEF = {"fold": 1.0}
    out = {}
    for k in set(Pa) | set(Pb):
        a, b = Pa.get(k), Pb.get(k)
        if isinstance(a, dict) or isinstance(b, dict):
            a = a or {}; b = b or {}; d = {}
            for kk in set(a) | set(b):
                x, y = a.get(kk), b.get(kk)
                if k == "feet":
                    x = x if x is not None else y; y = y if y is not None else x
                    d[kk] = x.lerp(y, w)
                elif k == "aim":
                    x = x or (y[0], 0.0); y = y or (x[0], 0.0); d[kk] = (x[0], x[1] + (y[1] - x[1]) * w)
                elif k == "foldk":
                    x = Pa.get("fold", 1.0) if x is None else x; y = Pb.get("fold", 1.0) if y is None else y; d[kk] = x + (y - x) * w
                else:
                    x = x if x is not None else (0.0,) * len(y) if isinstance(y, tuple) else 0.0
                    y = y if y is not None else (0.0,) * len(x) if isinstance(x, tuple) else 0.0
                    d[kk] = tuple(p + (q - p) * w for p, q in zip(x, y)) if isinstance(x, tuple) else x + (y - x) * w
            out[k] = d
        else:
            a = DEF.get(k, 0.0) if a is None else a; b = DEF.get(k, 0.0) if b is None else b
            out[k] = a + (b - a) * w
    return out


def _air(rig, P, tail_aim=0.85):
    """legs drawn in by P['tuck'] (set by the caller), toes trailing, the tail stretched out behind, the neck reaching forward"""
    P.setdefault("bend", {}); P.setdefault("aim", {}); P.setdefault("flex", {}); P["free"] = 1.0
    tk = P.get("tuck", 0.0)
    for leg in A.LEGS: P["flex"][leg] = TUCK_FLEX["foot" if leg.startswith("foot") else "hand"] * tk
    for k, n in enumerate(_chain("tail_", rig)): P["aim"][n] = ((-1.0, 0.0, -0.10 + 0.03 * k), tail_aim)
    pitch = P.get("pitch", 0.0)
    necks = _chain("neck_", rig)
    for n in necks: P["bend"][n] = (P["bend"].get(n, (0.0, 0.0))[0], P["bend"].get(n, (0.0, 0.0))[1] - 5.0 - pitch * 0.8 / len(necks))
    P["bend"]["head"] = (0.0, 8.0 - pitch * 0.2)
    return P


def pose_fly(rig, kind, t, tuck=None, pitch=None, tail_aim=None):
    """Hover, Flap, Glide or Dive (anims.FLY) at time t; every value periodic in the cycle"""
    g = A.FLY[kind]; c = g["cycle"]; ph = 2 * math.pi * t / c
    st0, st1 = g["stroke"]
    P = {"fold": g.get("fold", 0.0), "tuck": g["tuck"] if tuck is None else tuck,
         "pitch": g["pitch"] if pitch is None else pitch, "bend": {}}
    P["wing"] = {"wing_upper": (st0 + st1 * math.sin(ph), g["sweep"] * math.sin(ph)),
                 "wing_fore": (g["fore"] * math.sin(ph - 0.7), 0.0),
                 "wing_hand": (g["hand"] * math.sin(ph - 1.2), -10.0 * max(0.0, -math.sin(ph - 1.2)) if g["hand"] else 0.0)}
    for base, b in zip(("wing_upper", "wing_fore", "wing_hand"), g.get("back", ())):
        P["wing"][base] = (P["wing"][base][0], P["wing"][base][1] + b)
    P["dz"] = -g["bob"] * math.cos(ph)
    P["roll"] = 2.0 * math.sin(2 * math.pi * t / c) if kind == "Glide" else 0.0
    for i, n in enumerate(_chain("tail_", rig)): P["bend"][n] = (3.0 * math.sin(ph - 0.4 * i) * (0.5 if kind == "Dive" else 1.0), 0.0)
    for n in _chain("neck_", rig): P["bend"][n] = (0.0, 0.8 * math.cos(ph))       # the head steadied against the bob
    return _air(rig, P, tail_aim=(0.4 if kind == "Hover" else 0.85) if tail_aim is None else tail_aim)


def pose_takeoff(rig, t):
    """crouch, the wings open, the leap at TAKEOFF['leap'] (the blueprint lifts the capsule then), into Hover"""
    k = A.TAKEOFF
    ground = pose_idle(rig, 0.0); ground["dz"] = -k["drop"] * _ease(t / k["crouch"]) * (1.0 - _ease((t - k["leap"]) / 0.15))
    ground["fold"] = 1.0 - _ease((t - k["open"][0]) / (k["open"][1] - k["open"][0]))
    cr = _ease(t / k["crouch"])
    ground["pitch"] = 6.0 * cr                                            # the chest lifts for the first stroke
    for i, n in enumerate(_chain("tail_", rig)):                          # the tail rises as the hips sink (as kneeling)
        ground["bend"][n] = (ground["bend"].get(n, (0.0, 0.0))[0], -9.0 * cr if i < 4 else 0.0)
    hover = pose_fly(rig, "Hover", t - (k["length"] - 2 * A.FLY["Hover"]["cycle"]))      # in step: phase 0 at the end
    return mix(ground, hover, _ease((t - k["leap"]) / (k["into"] - k["leap"])))


def pose_land(rig, t):
    """from Hover (legs reaching down), touchdown at LAND['touch'], the knees give, the wings fold: ends as Idle starts"""
    k = A.LAND
    a = _ease(t / k["touch"])                 # towards touchdown: legs down, the body levels, the tail held out above the ground
    hover = pose_fly(rig, "Hover", t, tuck=A.FLY["Hover"]["tuck"] * (1.0 - a), pitch=A.FLY["Hover"]["pitch"] * (1.0 - 0.8 * a),
                     tail_aim=0.4 + 0.55 * a)
    hover["free"] = 1.0 - a                   # the feet reach their ground marks at touchdown and stay there
    ground = pose_idle(rig, 0.0)
    a = max(0.0, t - k["touch"]); give = math.sin(math.pi * min(1.0, a / 0.7)); ground["dz"] = -k["absorb"] * give
    for i, nm in enumerate(_chain("tail_", rig)):                          # the tail rises as the knees give
        ground["bend"][nm] = (ground["bend"].get(nm, (0.0, 0.0))[0], -9.0 * give if i < 4 else 0.0)
    ground["fold"] = _ease((t - k["fold"][0]) / (k["fold"][1] - k["fold"][0]))
    return mix(hover, ground, _ease((t - k["touch"]) / 0.45))


# ------------------------------------------------------------------------------------------------------------------ melee (stage 4)
def _phases(t, wind, strike, rec, length):
    """(a wind-up 0..1, s strike 0..1, r recovery 0..1) at t: wind-up until `wind`, strike until `strike`, recovery from `rec` to the end"""
    return _ease(t / wind), _ease((t - wind) / (strike - wind)), _ease((t - rec) / (length - rec))


def pose_melee(rig, name, t):
    """Bite, ClawL, ClawR, TailWhipL / R (combat.py: lengths, hit times) on the standing pose (feet planted)"""
    from ignisdraconis import combat as C
    L = C.LENGTH[name]; hit = C.HIT[name]
    P = pose_idle(rig, 0.0); P["bend"] = dict(P["bend"]); P["feet"] = {}; P["flex"] = {}
    necks = _chain("neck_", rig); tails = _chain("tail_", rig)
    add = lambda n, dy, dp: P["bend"].__setitem__(n, (P["bend"].get(n, (0.0, 0.0))[0] + dy, P["bend"].get(n, (0.0, 0.0))[1] + dp))
    if name == "Bite":
        a, sk, r = _phases(t, hit - 0.15, hit, hit + 0.15, L)
        k = a * (1 - sk); f = sk * (1 - r)
        for n in necks: add(n, 0.0, 6.0 * k - 8.0 * f)
        add("head", 0.0, 8.0 * k - 6.0 * f)
        P["jaw"] = 30.0 * a * (1.0 - _ease((t - hit + 0.04) / 0.06))
        P["dx"] = -0.15 * k + 0.35 * f; P["pitch"] = 3.0 * k - 2.0 * f
        for i, n in enumerate(tails[:4]): add(n, 0.0, -5.0 * k)        # the tail rises as the chest does (its tip near the ground)
    elif name in ("ClawL", "ClawR"):
        sg = -1.0 if name == "ClawL" else 1.0; leg = "hand_l" if sg < 0 else "hand_r"
        a, sk, r = _phases(t, hit - 0.15, hit + 0.05, hit + 0.15, L)
        k = a * (1 - sk); f = sk * (1 - r)
        T0 = rig.legs["hand_" + leg[-1]]["T0"]
        P["pitch"] = 7.5 * a * (1 - r)                                    # he rears up in front: the shoulder rises, the paw reaches higher
        for n in tails[:4]: add(n, 0.0, -6.0 * a * (1 - r))
        P["feet"][leg] = T0 + Vector((-0.1, sg * 0.25, 1.5)) * k + Vector((0.45, sg * 0.85, 0.6)) * f
        P["flex"][leg] = 30.0 * k - 20.0 * f
        P["roll"] = 4.0 * sg * (a * (1 - r)); P["dz"] = -0.08 * a * (1 - r)
        for n in necks: add(n, sg * 5.0 * a * (1 - r), 0.0)
        add("head", sg * 6.0 * a * (1 - r), 0.0)
        P["jaw"] = 12.0 * f
    elif name in ("TailWhipL", "TailWhipR"):
        # R sweeps the tail to his right (the one whip until 2026-12-29), L the mirror (idr-test-4 3.3: to the zombie's side)
        sg = 1.0 if name == "TailWhipR" else -1.0
        a, sk, r = _phases(t, hit - 0.25, hit + 0.08, hit + 0.2, L)
        for i, n in enumerate(tails):
            d = 0.015 * i
            ai, si, ri = _phases(max(0.0, t - d), hit - 0.25, hit + 0.08, hit + 0.2, L)
            add(n, sg * (5.0 * ai * (1 - si) - 8.0 * si * (1 - ri)), -4.0 * ai * (1 - ri) if i < 5 else 0.0)
        P["yaw"] = sg * (-5.0 * sk * (1 - r) + 3.0 * a * (1 - sk))
        for n in necks: add(n, sg * -4.0 * a * (1 - r), 0.0)
        P["roll"] = sg * -2.0 * sk * (1 - r)
    return P


def sequence(rig, name, t):
    if name.startswith("A_ID_Kneel"): return pose_kneel(rig, A.kneel_weight(name, t))
    if name == "A_ID_Idle": return pose_idle(rig, t)
    if name == "A_ID_Walk": return pose_gait(rig, A.GAITS["Walk"], t)
    if name == "A_ID_Run": return pose_gait(rig, A.GAITS["Run"], t)
    if name == "A_ID_TurnL": return pose_gait(rig, A.TURN, t, turn=-1)
    if name == "A_ID_TurnR": return pose_gait(rig, A.TURN, t, turn=+1)
    if name == "A_ID_Breathe": return pose_breathe(rig, t)
    if name == "A_ID_TakeOff": return pose_takeoff(rig, t)
    if name == "A_ID_Land": return pose_land(rig, t)
    if name[5:] in A.FLY: return pose_fly(rig, name[5:], t)
    if name[5:] in ("Bite", "ClawL", "ClawR", "TailWhipL", "TailWhipR"): return pose_melee(rig, name[5:], t)
    raise KeyError(name)
