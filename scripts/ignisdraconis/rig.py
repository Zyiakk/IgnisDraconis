"""The dragon's skeleton and body proportions in the dragon frame of dragon.py (metres, x ahead to the head, y right, z up, origin
on the ground under the torso's middle). The one source for the model (tools/blender/id_model.py builds bones, lofts and wings from
it) and its tests. Bind pose: standing on four legs, neck raised in an S, tail lowered behind, wings spread (the folded wing is a
pose, stage 2). Six limbs: four legs plus wings on the shoulder blades behind the saddle. Plain Python.

Left-side bones end in _l and lie at y < 0 (the left side faces Jodi when called); _r is the mirror (y negated)."""

HEAD_TIP = (6.88, 0.0, 5.26)          # front of the upper jaw
TAIL_TIP = (-6.90, 0.0, 0.55)

# centre line: (name, parent, head, tail); a chain's next head is the previous tail
_SPINE = [(-1.55, 2.75), (-0.85, 2.90), (-0.05, 3.00), (0.75, 3.05), (1.45, 3.05)]   # pelvis, spine_01..03 (chest), (x, z) of the joints
_NECK = [(1.45, 3.05), (2.30, 3.35), (3.10, 4.05), (3.80, 4.66), (4.25, 4.95), (4.50, 5.05)]   # stretched forward, head low: stalking
_HEAD = [(4.30, 5.60), (5.25, 5.50)]                                         # skull; the snout runs on to HEAD_TIP
_JAW = [(4.75, 5.30), (6.50, 5.10)]                                          # hinge under the back of the skull .. chin
_TAIL = [(-1.55, 2.75), (-2.45, 2.45), (-3.25, 2.05), (-4.01, 1.62), (-4.68, 1.25), (-5.26, 0.98), (-5.75, 0.78), (-6.20, 0.66),
         (-6.54, 0.60), TAIL_TIP[::2]]


def _chain(prefix, pts, parent, y=0.0, first=1):
    out = []
    for i in range(len(pts) - 1):
        n = "%s_%02d" % (prefix, first + i)
        out.append((n, parent, (pts[i][0], y, pts[i][1]), (pts[i + 1][0], y, pts[i + 1][1])))
        parent = n
    return out


# one side (left, y < 0): legs (shoulder blade, upper arm, forearm, hand, toe) and the wing (humerus, forearm, hand, four fingers)
# (name, parent, head, tail)
LEFT = [
    ("scapula_l", "spine_03", (1.55, -0.55, 3.10), (1.35, -0.95, 2.45)),
    ("upperarm_l", "scapula_l", (1.35, -0.95, 2.45), (0.95, -1.20, 1.40)),
    ("forearm_l", "upperarm_l", (0.95, -1.20, 1.40), (1.30, -1.18, 0.38)),
    ("hand_l", "forearm_l", (1.30, -1.18, 0.38), (1.62, -1.20, 0.10)),
    ("fingers_l", "hand_l", (1.62, -1.20, 0.10), (1.95, -1.22, 0.04)),
    ("thigh_l", "pelvis", (-1.45, -0.85, 2.55), (-0.80, -1.25, 1.55)),
    ("calf_l", "thigh_l", (-0.80, -1.25, 1.55), (-1.70, -1.15, 0.70)),
    ("foot_l", "calf_l", (-1.70, -1.15, 0.70), (-1.25, -1.15, 0.10)),
    ("toes_l", "foot_l", (-1.25, -1.15, 0.10), (-0.85, -1.16, 0.04)),
    # the wing roots on the shoulder blade behind the saddle (dragon.SEAT x 1.3)
    ("wing_root_l", "spine_03", (0.80, -0.55, 3.30), (0.55, -0.95, 3.55)),
    ("wing_upper_l", "wing_root_l", (0.55, -0.95, 3.55), (0.10, -3.30, 4.05)),
    ("wing_fore_l", "wing_upper_l", (0.10, -3.30, 4.05), (0.65, -6.10, 3.85)),
    ("wing_hand_l", "wing_fore_l", (0.65, -6.10, 3.85), (0.80, -6.55, 3.80)),
    ("wing_thumb_l", "wing_hand_l", (0.80, -6.55, 3.80), (1.25, -6.75, 3.70)),
]
# four wing fingers from the wrist (wing_hand tail): (tip, joints) - finger 1 is the leading edge to the wing tip
WING_FINGERS = [
    ((-0.70, -11.00, 3.55), 0.55),
    ((-3.10, -9.70, 3.40), 0.50),
    ((-4.25, -7.20, 3.35), 0.50),
    ((-3.55, -4.45, 3.30), 0.50),
]
# where the membrane's trailing edge ends on the body (flank in front of the hip), left side
WING_BODY = (-2.10, -0.95, 2.95)
# inward sag of each trailing edge between two finger tips (fraction of the edge length), and the membrane's billow downwards (m)
WING_SAG = (0.16, 0.18, 0.20, 0.10)
WING_BILLOW = 0.22


def _fingers():
    out = []
    w = LEFT[[n for n, _, _, _ in LEFT].index("wing_hand_l")][3]
    for k, (tip, split) in enumerate(WING_FINGERS, 1):
        mid = tuple(w[i] + (tip[i] - w[i]) * split for i in range(3))
        out.append(("wing_f%d_a_l" % k, "wing_hand_l", w, mid))
        out.append(("wing_f%d_b_l" % k, "wing_f%d_a_l" % k, mid, tip))
    return out


def mirror(p): return (p[0], -p[1], p[2])


def _right(bones):
    r = lambda n: n[:-2] + "_r" if n and n.endswith("_l") else n
    return [(r(n), r(p), mirror(h), mirror(t)) for n, p, h, t in bones]


CENTRE = ([("root", None, (0.0, 0.0, 0.0), (0.4, 0.0, 0.0))]
          + [("pelvis", "root", (_SPINE[0][0], 0.0, _SPINE[0][1]), (_SPINE[1][0], 0.0, _SPINE[1][1]))]
          + _chain("spine", _SPINE[1:], "pelvis")
          + _chain("neck", _NECK, "spine_03")
          + [("head", "neck_05", (_HEAD[0][0], 0.0, _HEAD[0][1]), (_HEAD[1][0], 0.0, _HEAD[1][1])),
             ("jaw", "head", (_JAW[0][0], 0.0, _JAW[0][1]), (_JAW[1][0], 0.0, _JAW[1][1]))]
          + _chain("tail", _TAIL, "pelvis"))
BONES = CENTRE + LEFT + _fingers() + _right(LEFT + _fingers())

# --- body form: stations of the body loft along the centre line (x, z of the centre, half width, height above, depth below,
# superellipse exponent: 2 round, higher boxier). Neck, torso and tail are one surface; the dewlap rule (no bulge at the neck
# base, user's counter-example, a reference picture) is a test on these stations.
BODY = [
    # tail tip .. hips (long, lean, whip-like towards the end)
    (-6.90, 0.55, 0.04, 0.04, 0.04, 2.0), (-6.54, 0.60, 0.09, 0.08, 0.07, 2.0), (-6.20, 0.68, 0.15, 0.12, 0.11, 2.1),
    (-5.75, 0.80, 0.22, 0.18, 0.16, 2.1), (-5.26, 1.00, 0.30, 0.25, 0.22, 2.2), (-4.68, 1.28, 0.39, 0.33, 0.30, 2.2),
    (-4.01, 1.65, 0.50, 0.43, 0.39, 2.3), (-3.25, 2.07, 0.62, 0.54, 0.50, 2.3), (-2.45, 2.45, 0.76, 0.60, 0.64, 2.4),
    # hips, tucked waist, ribcage, deep narrow chest: a lean predator, not a barrel
    (-1.55, 2.75, 0.92, 0.62, 0.88, 2.5), (-0.55, 2.86, 0.96, 0.58, 0.92, 2.3), (0.45, 2.86, 1.10, 0.62, 1.30, 2.4),
    (1.25, 2.88, 1.14, 0.62, 1.50, 2.5), (1.85, 3.00, 0.98, 0.58, 1.22, 2.4),
    # neck: lean and stretched forward, tapering steadily into the (bigger) head, no bulge underneath
    (2.30, 3.35, 0.80, 0.54, 0.82, 2.3), (2.72, 3.70, 0.70, 0.50, 0.68, 2.3), (3.10, 4.05, 0.62, 0.46, 0.57, 2.2),
    (3.45, 4.38, 0.56, 0.43, 0.49, 2.2), (3.80, 4.66, 0.50, 0.40, 0.43, 2.2), (4.12, 4.88, 0.46, 0.38, 0.38, 2.2),
    (4.40, 5.02, 0.44, 0.37, 0.35, 2.2), (4.62, 5.10, 0.42, 0.36, 0.33, 2.2),   # runs on into the skull: no groove
]
# head (skull and upper jaw) along its own axis from the back of the skull to HEAD_TIP: (x, z, half width, above, below, exponent)
HEAD = [
    (4.25, 5.62, 0.50, 0.46, 0.42, 2.3), (4.60, 5.70, 0.58, 0.55, 0.40, 2.6), (4.95, 5.68, 0.56, 0.50, 0.34, 2.9),
    (5.35, 5.60, 0.49, 0.42, 0.30, 3.1), (5.80, 5.50, 0.43, 0.34, 0.26, 3.4), (6.25, 5.42, 0.38, 0.27, 0.22, 3.4),
    (6.60, 5.35, 0.32, 0.22, 0.19, 3.1), (6.80, 5.30, 0.25, 0.17, 0.16, 2.6), (6.88, 5.26, 0.09, 0.08, 0.08, 2.0),
]
# lower jaw from the hinge to the chin (closed): (x, z, half width, above, below, exponent)
JAW = [
    (4.40, 5.24, 0.30, 0.10, 0.18, 2.2), (4.62, 5.14, 0.44, 0.16, 0.32, 2.6), (5.10, 5.20, 0.42, 0.12, 0.24, 2.8),
    (5.60, 5.17, 0.36, 0.11, 0.19, 2.8), (6.10, 5.12, 0.29, 0.10, 0.16, 2.6), (6.45, 5.11, 0.22, 0.08, 0.12, 2.4),
    (6.65, 5.12, 0.12, 0.05, 0.07, 2.0),
]
# lower lid / cheek ridge under the eye (left): centre, radii
LID = ((5.12, -0.50, 5.74), (0.24, 0.06, 0.055))   # lower lid high: a narrow, cold slit
# the eye socket cut into the skull (left): centre, radii
SOCKET = ((5.10, -0.60, 5.80), (0.16, 0.12, 0.11))
# the frill: spikes fanning backwards around the face from the brow over the cheek to the jaw hinge (left): base, tip, base radius
FRILL = [
    ((4.70, -0.56, 6.05), (4.05, -0.82, 6.20), 0.06), ((4.62, -0.60, 5.90), (3.95, -0.92, 5.98), 0.065),
    ((4.58, -0.60, 5.74), (3.90, -0.98, 5.74), 0.065), ((4.58, -0.58, 5.58), (3.95, -0.98, 5.46), 0.06),
    ((4.62, -0.54, 5.42), (4.02, -0.90, 5.20), 0.055), ((4.68, -0.48, 5.28), (4.15, -0.78, 4.98), 0.05),
    ((5.20, -0.50, 6.10), (4.85, -0.66, 6.30), 0.035), ((5.45, -0.44, 6.02), (5.15, -0.58, 6.20), 0.03),
]
# second frill row: between two neighbours of the first, a little in front, 60 % as long
FRILL2 = [(tuple(a1[i] * 0.5 + a2[i] * 0.5 + (0.10, 0.02, 0.0)[i] for i in range(3)),
           tuple((a1[i] + a2[i]) * 0.5 + ((b1[i] + b2[i]) * 0.5 - (a1[i] + a2[i]) * 0.5) * 0.6 for i in range(3)), r1 * 0.7)
          for (a1, b1, r1), (a2, b2, r2) in zip(FRILL[:6], FRILL[1:6])]
# small spikes on the brow ridge, pointing back and up (left): x positions
BROW_SPIKES = [5.35, 5.18, 5.01, 4.86]
# small spikes along the upper lip behind the eye to the jaw hinge (left): x positions
LIP_SPIKES = [4.95, 4.78, 4.62]
# small spikes along the lower jaw's edge (left): x positions; they point back and down
JAW_SPIKES = [4.75, 5.05, 5.35, 5.65, 5.95]
EYE = ((5.10, -0.50, 5.795), 0.085)   # flush with the skull: brow and lower lid cover it to a slit (no cut socket: it looked like a bowl)     # in its socket (SOCKET): only the front of the ball shows    # left eye centre, radius (amber, under a heavy brow)
EYE_GAZE = (0.45, -1.0, 0.05)      # left eye looks out to the side and a little forward (the iris faces this way)
BROW = ((5.12, -0.50, 5.85), (0.38, 0.09, 0.09))   # the socket's upper rim, overhanging the eye   # left brow ridge: centre, radii (an ellipsoid over the eye)
# horns (left): base, control, tip, base radius - a crown swept back from the skull, the outer two the longest
HORNS = [
    ((4.55, -0.34, 5.98), (3.80, -0.55, 6.55), (2.80, -0.68, 6.80), 0.18),
    ((4.45, -0.44, 5.86), (3.75, -0.72, 6.25), (2.85, -0.92, 6.38), 0.14),
    ((4.40, -0.50, 5.72), (3.75, -0.86, 5.98), (2.95, -1.10, 6.02), 0.12),
    ((4.55, -0.54, 5.58), (3.95, -0.92, 5.70), (3.30, -1.18, 5.62), 0.09),
    ((4.80, -0.52, 5.46), (4.30, -0.86, 5.44), (3.75, -1.10, 5.30), 0.07),
]
# small spikes on cheek and jaw (left): base, tip, base radius
CHEEK_SPIKES = [
    ((4.95, -0.50, 5.40), (4.60, -0.74, 5.28), 0.045), ((4.75, -0.48, 5.22), (4.35, -0.70, 5.05), 0.05),
    ((5.30, -0.40, 5.02), (4.98, -0.62, 4.90), 0.04), ((4.55, -0.44, 5.45), (4.10, -0.66, 5.42), 0.045),
]
# dorsal spikes along the top of the centre line: x positions; height and base radius follow from the body there.
# Gaps (missing spikes: age) at the listed indices; none on the saddle place (dragon.SEAT x 1.3 +- 0.6)
# the dorsal crest: a spike every DORSAL_STEP m from the back of the skull to the tail tip, tall on neck and back (up to DORSAL_H),
# none on the saddle place (dragon.SEAT x 1.3 +- 0.6); every DORSAL_GAP-th one missing and every 5th worn short (age)
DORSAL_FROM, DORSAL_TO, DORSAL_STEP, DORSAL_H, DORSAL_GAP = 4.55, -6.70, 0.24, 0.62, 11
DORSAL_X = [round(DORSAL_FROM - k * DORSAL_STEP, 3) for k in range(int((DORSAL_FROM - DORSAL_TO) / DORSAL_STEP) + 1)]
DORSAL_X = [x for x in DORSAL_X if abs(x - 1.3) >= 0.6]
DORSAL_MISSING = tuple(k for k in range(len(DORSAL_X)) if k % DORSAL_GAP == DORSAL_GAP - 3)
# side rows (left; mirrored): (x from, x to, step, angle from the top in degrees, height as a fraction of the section's height)
SIDE_ROWS = [(2.35, 4.50, 0.26, 62, 0.42), (-2.45, -6.40, 0.30, 70, 0.55)]
# the tail tip: a cluster of blades fanning out (direction in the tail's frame: back, side, up), length
TAIL_BLADES = [((-1.0, 0.0, 0.35), 0.55), ((-0.9, -0.45, 0.15), 0.42), ((-0.9, 0.45, 0.15), 0.42), ((-0.8, -0.55, -0.25), 0.30),
               ((-0.8, 0.55, -0.25), 0.30)]
# spurs (left): bone, end (0 head, 1 tail), direction, length, base radius
SPURS = [("forearm_l", 0, (-0.85, -0.25, 0.30), 0.38, 0.08), ("calf_l", 1, (-0.90, -0.20, 0.25), 0.34, 0.07),
         ("wing_upper_l", 1, (-0.80, -0.20, 0.45), 0.42, 0.07), ("wing_fore_l", 1, (0.30, -0.30, 0.80), 0.30, 0.05)]
CLAWS = 3                              # toes with claws per foot


# the head sits higher and a little back on the raised neck: every head constant above is moved by this (m, applied below once)
# the whole body is stretched by X_STRETCH along x (user 2026-12-27: longer); the head keeps its size and moves with the neck's end
X_STRETCH = 1.20
HEAD_SHIFT = (0.20 + (X_STRETCH - 1.0) * 4.45, 0.0, -0.57 - 0.84)   # -0.84: BODY_DROP (the body sank with the shorter legs)


# ... and scaled by HEAD_SCALE about HEAD_ORIGIN (the back of the skull as written): a big head on a lean neck
HEAD_ORIGIN = (4.25, 0.0, 5.62)
HEAD_SCALE = 1.18


def hs(p):
    """a point of the head (written before the shift) scaled about HEAD_ORIGIN and moved by HEAD_SHIFT"""
    return tuple(HEAD_ORIGIN[i] + (p[i] - HEAD_ORIGIN[i]) * HEAD_SCALE + HEAD_SHIFT[i] for i in range(3))


def xs(x): return hs((x, 0.0, HEAD_ORIGIN[2]))[0]


def _shift_head():
    global HEAD_TIP, HEAD, JAW, EYE, BROW, LID, SOCKET, HORNS, CHEEK_SPIKES, BONES
    k = HEAD_SCALE; sc = lambda r: tuple(v * k for v in r)
    station = lambda st: [(xs(x), hs((x, 0.0, z))[2]) + tuple(v * k for v in r[:3]) + (r[3],) for x, z, *r in st]
    HEAD_TIP = hs(HEAD_TIP)
    HEAD = station(HEAD); JAW = station(JAW)
    JAW_SPIKES[:] = [xs(x) for x in JAW_SPIKES]
    EYE = (hs(EYE[0]), EYE[1] * k); BROW = (hs(BROW[0]), sc(BROW[1])); LID = (hs(LID[0]), sc(LID[1])); SOCKET = (hs(SOCKET[0]), sc(SOCKET[1]))
    HORNS = [(hs(a), hs(b), hs(c), r * k) for a, b, c, r in HORNS]
    CHEEK_SPIKES = [(hs(a), hs(b), r * k) for a, b, r in CHEEK_SPIKES]
    FRILL[:] = [(hs(a), hs(b), r * k) for a, b, r in FRILL]
    FRILL2[:] = [(hs(a), hs(b), r * k) for a, b, r in FRILL2]
    BROW_SPIKES[:] = [xs(x) for x in BROW_SPIKES]; LIP_SPIKES[:] = [xs(x) for x in LIP_SPIKES]
    BONES = [(n, p, hs(h), hs(t)) if n in ("head", "jaw") else (n, p, h, t) for n, p, h, t in BONES]


_shift_head()

# User 2026-12-27 (after round 4): legs a third shorter, the whole body about 20 % less thick and high. Applied once to everything
# written above: the leg joints above LEG_PIVOT come a third closer to the ground (feet and toes keep their size), the body sinks by
# BODY_DROP and its sections (torso, neck, tail) shrink to BODY_SLIM in width and height; legs and shoulders come inwards with it.
# The head (HEAD_SHIFT above) and the wing span keep their size.
LEG_PIVOT, LEG_KEEP, BODY_DROP, BODY_SLIM = 0.40, 0.60, 0.84, 0.80
# the shoulder and hip joints (top of upper arm and thigh) move further in than the rest of the leg: after the slimming their tops
# stuck out of the flank (user 2026-12-27); there the leg must grow out of the body
JOINT_IN = 0.50
_LEG = {"scapula", "upperarm", "forearm", "hand", "fingers", "thigh", "calf", "foot", "toes"}


def _low(p):
    return (p[0], p[1] * BODY_SLIM, p[2] - BODY_DROP)


def lowered(p):
    """a point of the body (torso, muscles) as written before the changes: sunk by BODY_DROP, y towards the middle, x stretched"""
    q = _low(p); return (q[0] * X_STRETCH, q[1], q[2])


def _leg_point(p, joint=False):
    z = p[2] if p[2] <= LEG_PIVOT else LEG_PIVOT + (p[2] - LEG_PIVOT) * LEG_KEEP
    return (p[0], p[1] * (JOINT_IN if joint else BODY_SLIM), z)


def _lower_and_slim():
    global BODY, BONES, WING_BODY, WING_FINGERS
    BODY = [(x, z - BODY_DROP, w * BODY_SLIM, up * BODY_SLIM, dn * BODY_SLIM, e) for x, z, w, up, dn, e in BODY]
    out = []
    for n, par, h, t in BONES:
        base = n[:-2] if n.endswith(("_l", "_r")) else n
        if n in ("root", "head", "jaw"): out.append((n, par, h, t))
        elif base == "scapula": out.append((n, par, _low(h), _leg_point(t, joint=True)))
        elif base in ("upperarm", "thigh"): out.append((n, par, _leg_point(h, joint=True), _leg_point(t)))
        elif base in _LEG: out.append((n, par, _leg_point(h), _leg_point(t)))
        elif base == "wing_root": out.append((n, par, _low(h), (t[0], t[1], t[2] - BODY_DROP)))
        else: out.append((n, par, (h[0], h[1], h[2] - BODY_DROP), (t[0], t[1], t[2] - BODY_DROP)))
    BONES = out
    WING_BODY = _low(WING_BODY)
    WING_FINGERS = [((t[0], t[1], t[2] - BODY_DROP), sp) for t, sp in WING_FINGERS]


_lower_and_slim()

# User 2026-12-27 (after round 6): the wings root at the front of the upper flank, over the front leg just behind the neck base
# (not on top of the back: the saddle keeps the top); the tail rests in a flat curve with its tip just above the ground (it went
# into the ground once the body sank); and the whole body is longer (X_STRETCH; head, feet and wing span keep their size).
WING_ROOT = ((1.75, -0.45, 2.05), (1.55, -0.80, 2.30))   # left wing root, head and tail (before the stretch); its tail is the shoulder
TAIL_REST = 0.16                                          # height of the tail tip's centre above the ground


def _tail_z(x, x_tip, x_base, z_base):
    u = max(0.0, min(1.0, (x - x_tip) / (x_base - x_tip)))
    return TAIL_REST + (z_base - TAIL_REST) * u ** 1.4


def _reshape():
    global BODY, BONES, WING_FINGERS, WING_BODY, TAIL_TIP, DORSAL_X, SIDE_ROWS
    S = X_STRETCH
    x_tip = BODY[0][0]; base = next(st for st in BODY if st[0] >= -2.45); x_base, z_base = base[0], base[1]
    tz = lambda x, z: _tail_z(x, x_tip, x_base, z_base) if x < x_base else z
    BODY = [(x * S, tz(x, z), w, up, dn, e) for x, z, w, up, dn, e in BODY]
    sh_old = next(h for n, p, h, t in BONES if n == "wing_upper_l")
    d = tuple(WING_ROOT[1][i] - sh_old[i] for i in range(3))
    top = {"l": {}, "r": {}}
    for n, p, h, t in BONES:
        if n.startswith(("upperarm_", "thigh_")): top[n[-1]][("front" if n.startswith("upperarm") else "hind")] = h[0]
    out = []
    for n, p, h, t in BONES:
        side = n[-1] if n.endswith(("_l", "_r")) else None
        base_n = n[:-2] if side else n
        sy = -1.0 if side == "r" else 1.0
        if n in ("root", "head", "jaw"): out.append((n, p, h, t)); continue
        if base_n.startswith("wing_"):
            if base_n == "wing_root":
                h, t = WING_ROOT[0], WING_ROOT[1]
                h = (h[0], h[1] * sy, h[2]); t = (t[0], t[1] * sy, t[2])
            else:
                h = (h[0] + d[0], h[1] + d[1] * sy, h[2] + d[2]); t = (t[0] + d[0], t[1] + d[1] * sy, t[2] + d[2])
            dx = (S - 1.0) * WING_ROOT[1][0]
            out.append((n, p, (h[0] + dx, h[1], h[2]), (t[0] + dx, t[1], t[2]))); continue
        if base_n in ("upperarm", "forearm", "hand", "fingers", "thigh", "calf", "foot", "toes"):
            dx = (S - 1.0) * top[side]["front" if base_n in ("upperarm", "forearm", "hand", "fingers") else "hind"]
            out.append((n, p, (h[0] + dx, h[1], h[2]), (t[0] + dx, t[1], t[2]))); continue
        if base_n == "scapula":
            dx = (S - 1.0) * top[side]["front"]
            out.append((n, p, (h[0] * S, h[1], h[2]), (t[0] + dx, t[1], t[2]))); continue
        # centre line: spine, neck, tail
        out.append((n, p, (h[0] * S, h[1], tz(h[0], h[2])), (t[0] * S, t[1], tz(t[0], t[2]))))
    BONES = out
    WING_FINGERS = [((t[0] + d[0] + (S - 1.0) * WING_ROOT[1][0], t[1] + d[1], t[2] + d[2]), sp) for t, sp in WING_FINGERS]
    WING_BODY = (WING_BODY[0] * S, WING_BODY[1], WING_BODY[2])
    TAIL_TIP = (BODY[0][0], 0.0, BODY[0][1])
    DORSAL_X = [x * S for x in DORSAL_X]
    SIDE_ROWS = [(a * S, b * S, st * S, ang, fr) for a, b, st, ang, fr in SIDE_ROWS]


_reshape()

# User 2026-12-27 (after stage 1b): the wings about 30 % wider and longer; after 1c: "clearly wider, cover more area" - span
# WING_SCALE, the rear fingers swept back (WING_CHORD: their tips' distance behind the wrist), flatter trailing edges (WING_SAG)
# and the membrane down the flank to WING_BODY_BACK (onto the tail base, not further). Every wing bone after the root, the finger
# tips and the membrane's attachment are scaled about the shoulder (wing_upper's head); the attachment only along the body.
WING_SCALE = 1.6
WING_CHORD = (1.0, 1.25, 1.4, 1.45)
WING_BODY_BACK = -3.6
WING_SAG = (0.10, 0.11, 0.12, 0.07)


def _grow_wings():
    global BONES, WING_FINGERS, WING_BODY
    out = []
    for n, p, h, t in BONES:
        if n.startswith("wing_") and not n.startswith("wing_root"):
            sh = next(b[2] for b in BONES if b[0] == "wing_upper_" + n[-1])
            g = lambda q: tuple(sh[i] + (q[i] - sh[i]) * WING_SCALE for i in range(3))
            out.append((n, p, g(h), g(t)))
        else:
            out.append((n, p, h, t))
    sh = next(b[2] for b in BONES if b[0] == "wing_upper_l")
    BONES = out
    WING_FINGERS = [(tuple(sh[i] + (t[i] - sh[i]) * WING_SCALE for i in range(3)), sp) for t, sp in WING_FINGERS]
    wr = next(b[3] for b in BONES if b[0] == "wing_hand_l")
    WING_FINGERS = [((wr[0] + (t[0] - wr[0]) * c if t[0] < wr[0] else t[0], t[1], t[2]), sp) for (t, sp), c in zip(WING_FINGERS, WING_CHORD)]
    WING_BODY = (max(WING_BODY_BACK, sh[0] + (WING_BODY[0] - sh[0]) * WING_SCALE), WING_BODY[1], WING_BODY[2])


_grow_wings()

# User 2026-12-27 (after 1c): the tail clearly longer, running out thin. Everything behind the tail base (TAIL_BASE, the station
# behind the hips) is stretched TAIL_SCALE times backwards from there - stations, tail bones, dorsal spikes, the side row - and its
# sections thin towards the tip (TAIL_THIN at the tip end of the stretch, full size at the base; the tip station keeps its size).
TAIL_SCALE = 1.75
TAIL_THIN = 0.55


def _grow_tail():
    global BODY, BONES, TAIL_TIP, DORSAL_X, SIDE_ROWS
    xb = -2.45 * X_STRETCH; xt = BODY[0][0]
    f = lambda x: xb + (x - xb) * TAIL_SCALE if x < xb else x
    def thin(x):
        u = max(0.0, min(1.0, (x - xt) / (xb - xt)))           # 0 tip .. 1 base
        return TAIL_THIN + (1.0 - TAIL_THIN) * u ** 0.6
    out = []
    for k, (x, z, w, up, dn, e) in enumerate(BODY):
        g = thin(x) if 0 < k and x < xb else 1.0
        out.append((f(x), z, w * g, up * g, dn * g, e))
    BODY = out
    BONES = [(n, p, (f(h[0]), h[1], h[2]), (f(t[0]), t[1], t[2])) if n.startswith("tail") else (n, p, h, t) for n, p, h, t in BONES]
    TAIL_TIP = (BODY[0][0], 0.0, BODY[0][1])
    DORSAL_X = [f(x) for x in DORSAL_X]
    SIDE_ROWS = [(f(a), f(b), st, ang, fr) for a, b, st, ang, fr in SIDE_ROWS]


_grow_tail()


def _lerp(a, b, t): return tuple(a[i] + (b[i] - a[i]) * t for i in range(3))


def _bone_pt(name, end):
    b = next(x for x in BONES if x[0] == name); return b[2] if end == 0 else b[3]


def inner_edge():
    """the inner edge of the membrane's last gap (left), as tools/blender/id_model.membrane_left builds it: wrist -> elbow -> shoulder
    -> half way to the flank attachment, 11 points"""
    wr, el, sh = _bone_pt("wing_hand_l", 1), _bone_pt("wing_upper_l", 1), _bone_pt("wing_upper_l", 0)
    pts = [_lerp(wr, el, s / 5) for s in range(5)] + [_lerp(el, sh, s / 4) for s in range(4)] + [_lerp(sh, WING_BODY, s / 2) for s in range(3)]
    return pts[:11]


def inner_gap_point(u, v):
    """a point of the inner gap (left): u from the wrist (0) to the trailing edge (1), v from finger 4 (0) to the inner edge (1)"""
    wr = _bone_pt("wing_hand_l", 1); f4 = _lerp(wr, WING_FINGERS[3][0], u)
    ie = inner_edge(); k = min(int(u * 10), 9); a = _lerp(ie[k], ie[k + 1], u * 10 - k)
    return _lerp(f4, a, v)


# helper bones inside the membrane's inner gap (between finger 4, the arm and the flank): that gap is wide and its edges turn far
# against each other when the wing folds (the upper arm swings onto the flank), so a vertex far from both edges, bound to them alone,
# swung across the back (stage 2). Every animation places these helpers between the posed edges (tools/blender/id_model.py
# solve_helpers); the membrane there follows them. (u, v) as inner_gap_point
MEM_HELPERS = [(u, v) for u in (0.2, 0.35, 0.5, 0.65, 0.8, 0.95) for v in (0.2, 0.4, 0.6, 0.8)]
MEM_PARENT = "spine_02"


def _mem_bones():
    out = []
    for k, (u, v) in enumerate(MEM_HELPERS, 1):
        h = inner_gap_point(u, v); t2 = inner_gap_point(min(u + 0.1, 1.0), v)
        d = tuple(t2[i] - h[i] for i in range(3)); L = sum(c * c for c in d) ** 0.5
        out.append(("mem_%d_l" % k, MEM_PARENT, h, tuple(h[i] + d[i] / L * 0.3 for i in range(3))))
    return out


BONES = BONES + _mem_bones() + _right(_mem_bones())


def bone(name):
    return next(b for b in BONES if b[0] == name)


def span():
    """Wing span tip to tip (m)."""
    return 2.0 * -WING_FINGERS[0][0][1]
