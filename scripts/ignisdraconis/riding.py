"""Jodi on the dragon (stage 2): her riding sequences as key poses in the pose language of tools/blender/id_jodi_rig.py (VelvetPaws'
petting rig). Her space: cm, x her left, f forward, z up, origin = the seat (dragon.SEAT) on the dragon's spine: BP_ID_Dragon attaches
her to the bone spine_03 where the seat is, so she rides along with every move of the back. Plain Python: tools/blender/id_jodi.py
resolves the anchors and keys the poses on her kit skeleton, the generators read names and lengths.

  RideIdle  on the raised seat, knees down on the pad either side (the back is far too broad to straddle), shins and feet back on the
            pad, leaning forward, both hands on the grips at the pommel; breathes and sways a little (a loop)
  Mount     the dragon kneels and raises its left wing (anims.KNEEL, AM_ID_Kneel from Down; she waits on the ground before the knelt
            shoulder), she puts her hands on the shoulder's edge, pushes up, a foot on top, kneels on the shoulder and turns into the seat
  Dismount  the dragon kneels, she turns out to the left onto the shoulder, sits on its edge and slides down, standing at dragon.EXIT
            facing the dragon's way (then the blueprint sets her free there)

Anchors: a hand, foot, the pelvis or the gaze can be given as ("G", dragon point) - on the ground, fixed in the world while the dragon
kneels; ("K", dragon point) - a point of the knelt dragon's legs (tools/blender/id_jodi.py turns it with the knelt pose); ("S", her
point) - on the back, fixed to the seat. id_jodi.py turns each into her space at the frame's time (the seat sinks as the dragon kneels)."""
from ignisdraconis import dragon as D, anims as A

SKELETON = "/Game/Project/Character/Jodi/Body/Female_Skeleton"
SLOT = "DefaultSlot"
FPS = 30
KNEEL_T = A.KNEEL["down"]                                  # the dragon is down this long after the start of Mount and Dismount
SEQS = {"A_ID_Jodi_Mount": 3.8, "A_ID_Jodi_Ride": 4.0, "A_ID_Jodi_Dismount": 3.4}
MONTAGES = {"AM_ID_Jodi_Mount": "A_ID_Jodi_Mount", "AM_ID_Jodi_Ride": "A_ID_Jodi_Ride", "AM_ID_Jodi_Dismount": "A_ID_Jodi_Dismount"}
LOOPS = ("AM_ID_Jodi_Ride",)
# Dismount ends on the ground, but she is still on the seat until Leave Seat sets her free: a blend-out would show her base pose up
# there for its length (owner's video 2026-12-29: "glitched back up"). So no blend-out; the blueprint frees her LEAVE_EARLY s before
# the end, while the montage still holds its last pose, and stops it without blending.
BLEND_OUT = {"AM_ID_Jodi_Dismount": 0.0}
LEAVE_EARLY = 0.1
KNEELING = ("A_ID_Jodi_Mount", "A_ID_Jodi_Dismount")      # the dragon kneels during these (anims.KNEEL from t 0)
PEL_Z0 = 88.5           # kit rest: pelvis height over her feet
ANKLE_Z = 7.2           # ankle height of a standing foot


def to_her(p):
    """a point of the dragon standing (m, x ahead, y right, z up) in her space (cm)"""
    return (-p[1] * 100.0, (p[0] - D.SEAT[0]) * 100.0, (p[2] - D.SEAT[2]) * 100.0)


G = lambda x, y, z=0.0: ("G", (x, y, z))
K = lambda x, y, z: ("K", (x, y, z))
S = lambda x, f, z: ("S", (x, f, z))
SD = lambda p: ("S", to_her(p))                           # a point on the standing dragon's back or folded wing, fixed to the seat

# the left palm on the left grip, her space; the right mirrored. id_saddle.grips: a tube from its base (f 46, x 13, z 15) rising
# 27 cm and leaning 6 cm ahead to the cap (f 52, x 18, z 42); the palm lies on its upper part just under the cap (tube about
# f 50, x 17, z 37) from behind, outside and above. History: (44, 17, 32) hung 8 cm behind the old tube (idr-test-2 2.4);
# (17.5, 51, 34) on the old tube's middle still left her hands short of it in the game (idr-test-8 1.1, 2026-12-29)
GRIP = (18.5, 48.0, 40.0)
# the knelt dragon's left shoulder ahead of the raised wing's arm (measured on the knelt mesh with anims.KNEEL wing_l, 2026-12-29):
# its top edge about 1.4-1.5 m high at x 2.1-2.4, y -0.9; the top further in about 1.65 m (y -0.6); the wing's arm rises at x 1.5-1.9,
# y -0.8 .. -1.3; the flank under the edge about y -0.75 (knee height) .. -0.9. The old way over the folded wing (its forearm as a
# rail, the knelt foreleg as a step) went through the wing once it was folded leaf-shaped (owner's video, idr-test-12).
# Her hands: facing the flank (+y) her left is ahead (+x), her right behind; facing out (-y) the other way round.
EDGE = lambda x, z=None: (x, -0.88, 1.44 if z is None else z)      # on the shoulder's top edge
TOPS = lambda x, y=-0.6: (x, y, 1.68)                              # on the shoulder's top, further in
# the base of every pose: standing (VelvetPaws' STAND); keys override it and add anchors (pel, hl, hr, fl, fr, gaze)
STAND = dict(pel_x=0.0, pel_f=0.0, pel_z=PEL_Z0, pel_yaw=0.0, pel_pitch=0.0, pel_roll=0.0, ch_yaw=0.0, ch_pitch=0.0, ch_roll=0.0,
             gaze_x=0.0, gaze_f=300.0, gaze_z=150.0, hr_x=-23.0, hr_f=3.0, hr_z=86.0, rr_roll=0.0, rr_flex=0.0,
             hl_x=23.0, hl_f=3.0, hl_z=86.0, rl_roll=0.0, rl_flex=0.0, pr_vx=-0.3, pr_vf=-1.0, pr_vz=0.0, pl_vx=0.3, pl_vf=-1.0, pl_vz=0.0,
             fl_x=12.0, fl_f=0.0, fl_lift=0.0, fl_heel=0.0, fl_yaw=8.0, fr_x=-12.0, fr_f=0.0, fr_lift=0.0, fr_heel=0.0, fr_yaw=-8.0,
             kl_vx=0.1, kl_vf=1.0, kl_vz=0.0, kr_vx=-0.1, kr_vf=1.0, kr_vz=0.0, knee_l=0.0, knee_r=0.0, curl_r=1.0, curl_l=1.0, scratch=0.0,
             flat_r=0.0, flat_l=0.0, hl_palm=0.0, dl_x=0.0, dl_f=0.0, dl_z=-1.0, fl_ankle=None, fr_ankle=None, fl_pitch=None, fr_pitch=None)


def _p(**kw):
    d = dict(STAND); d.update(kw); return d


def _key(base, **kw):
    d = dict(base); d.update(kw); return d


# seated: pelvis 12 cm over the seat (sitting bones), tipped forward, the chest leaning further; palms on the grips, elbows out;
# knees out and forward onto the pad, shins back along it, the feet pointed (their tops on the pad, toes back along the shin).
# Foot pitch: jodi_rig turns the foot about her x from standing (+ tips the toes down, through straight down at 90 to back);
# measured on her mesh, 105 puts the toes 13 deg under the shin line (shin about level, back): the foot stretched, its top on the pad.
# History: -70 folded the toes up against the shin, the shoes stood upright (owner's screenshot 2026-12-29)
SIT = _p(pel_f=-3.0, pel_z=12.0, pel_pitch=8.0, ch_pitch=14.0, gaze_f=900.0, gaze_z=120.0,
         hr_x=-GRIP[0], hr_f=GRIP[1], hr_z=GRIP[2], hl_x=GRIP[0], hl_f=GRIP[1], hl_z=GRIP[2], hl_palm=1.0,
         pr_vx=-0.8, pr_vf=-0.3, pr_vz=-0.5, pl_vx=0.8, pl_vf=-0.3, pl_vz=-0.5, curl_r=1.7, curl_l=1.7,
         fl_ankle=(34.0, -20.0, -3.0), fr_ankle=(-34.0, -20.0, -3.0), fl_pitch=105.0, fr_pitch=105.0, fl_yaw=0.0, fr_yaw=0.0,
         kl_vx=0.7, kl_vf=0.7, kl_vz=-0.2, kr_vx=-0.7, kr_vf=0.7, kr_vz=-0.2)


def standing(x, y, yaw):
    """standing on the ground at the dragon point (x, y), turned yaw (deg in her space, + to her left; -90 faces the dragon's
    left flank from outside), arms hanging: every point an anchor on the ground"""
    import math
    c, s = math.cos(math.radians(yaw)), math.sin(math.radians(yaw))
    # her (dx left, df forward) turned with her (as jodi_rig's yaw about +Z, her f is -Y) -> the dragon's x ahead = her f, y = -her x
    def at(dx, df, z):
        hx, hf = dx * c + df * s, -dx * s + df * c
        return G(x + hf / 100.0, y - hx / 100.0, z / 100.0)
    turn = lambda dx, df: (dx * c + df * s, -dx * s + df * c)
    d = dict(pel_yaw=yaw, pel=at(0.0, 0.0, PEL_Z0), fl=at(12.0, 0.0, ANKLE_Z), fr=at(-12.0, 0.0, ANKLE_Z),
             hl=at(23.0, 3.0, 86.0), hr=at(-23.0, 3.0, 86.0), gaze=at(0.0, 300.0, 150.0), hl_palm=0.0,
             fl_pitch=0.0, fr_pitch=0.0, fl_yaw=yaw + 8.0, fr_yaw=yaw - 8.0, pel_pitch=0.0, ch_pitch=0.0)
    for k, (vx, vf) in (("pl", (0.3, -1.0)), ("pr", (-0.3, -1.0)), ("kl", (0.1, 1.0)), ("kr", (-0.1, 1.0))):
        d[k + "_vx"], d[k + "_vf"] = turn(vx, vf)
    return d


def _mount_keys():
    m = D.MOUNT
    k0 = _p(**standing(m[0], m[1], -90.0))                                     # before the knelt shoulder, facing it
    k1 = _key(k0, fit=True, ch_pitch=12.0,                                     # hands on the edge, knees bent for the jump
              hl=K(2.36, -0.94, 1.55), hr=K(2.08, -0.92, 1.62), hl_palm=1.0, flat_l=1.0, flat_r=1.0, dl_x=0.0, dl_f=0.0, dl_z=-1.0,
              pl_vx=0.7, pl_vf=0.2, pl_vz=-0.6, pr_vx=-0.7, pr_vf=0.2, pr_vz=-0.6,
              kl_vx=0.1, kl_vf=1.0, kl_vz=0.1, kr_vx=-0.1, kr_vf=1.0, kr_vz=0.1)
    k2 = _key(k1, fit=True, pel=K(2.20, -1.20, 1.45), ch_pitch=30.0,           # pushed up on straight arms, right foot onto the top
              hl=K(*TOPS(2.34, -0.70)), hr=K(*TOPS(2.02, -0.66)),
              fr=K(2.12, -0.86, 1.56), fr_pitch=20.0, kr_vx=-0.3, kr_vf=0.6, kr_vz=0.6,
              fl=K(2.28, -1.02, 0.95), fl_pitch=40.0, kl_vx=0.2, kl_vf=1.0, kl_vz=-0.2)
    k2b = _key(k2, fit=True, pel=K(2.14, -0.98, 1.84), ch_pitch=36.0,          # up on the right foot, the left swung out over the edge
              fl=K(2.30, -1.10, 1.74), fl_pitch=30.0, kl_vx=0.3, kl_vf=0.8, kl_vz=0.5)
    k3 = _key(k2, fit=True, pel=K(2.02, -0.60, 2.14), pel_yaw=-50.0, ch_pitch=40.0,    # up, crouched on the shoulder, turning in
              hl=K(2.14, -0.46, 1.72), hr=K(*TOPS(1.90, -0.50)),
              fr=K(1.92, -0.56, 1.80), fr_pitch=0.0, kr_vx=-0.4, kr_vf=0.6, kr_vz=0.6,
              fl=K(2.16, -0.50, 1.82), fl_pitch=0.0, kl_vx=0.4, kl_vf=0.6, kl_vz=0.6)
    k4 = _key(SIT, fit=True, pel=S(16.0, -6.0, 26.0), pel_yaw=-30.0, ch_pitch=30.0,                         # kneeling on the pad, turning
              hl=S(GRIP[0], GRIP[1], GRIP[2]),
              fr=S(-10.0, -24.0, 2.0), fr_pitch=100.0, kr_vx=-0.3, kr_vf=1.0, kr_vz=-0.4,
              fl=S(40.0, -26.0, -2.0), fl_pitch=100.0, kl_vx=0.4, kl_vf=0.9, kl_vz=-0.2)
    return [(0.0, k0), (KNEEL_T, k0), (1.6, k1), (2.2, k2), (2.5, k2b), (2.85, k3), (3.3, k4), (3.8, SIT)]


def _dismount_keys():
    k1 = _key(SIT, fit=True, pel=K(1.98, -0.58, 2.14), pel_yaw=70.0, ch_pitch=30.0,     # crouched up, turned out, onto the shoulder
              hr=K(*TOPS(2.24, -0.72)), hl=K(*TOPS(2.00, -0.60)), hl_palm=1.0, flat_l=1.0, flat_r=1.0,
              fr=K(2.10, -0.48, 1.80), fr_pitch=0.0, kr_vx=0.6, kr_vf=0.3, kr_vz=0.6,
              fl=K(1.86, -0.46, 1.80), fl_pitch=0.0, kl_vx=0.6, kl_vf=-0.3, kl_vz=0.6)
    k1b = _key(k1, fit=True, pel=K(2.22, -0.74, 2.08), pel_yaw=88.0, ch_pitch=12.0,  # crouched on the shoulder, feet to the edge
              hr=K(*TOPS(2.40, -0.62)), hl=K(*TOPS(2.12, -0.56)),
              fl=K(2.08, -0.84, 1.60), fl_pitch=10.0, fr=K(2.34, -0.86, 1.56), fr_pitch=10.0,
              kl_vx=0.0, kl_vf=1.0, kl_vz=0.5, kr_vx=0.0, kr_vf=1.0, kr_vz=0.5)
    k2 = _key(k1, fit=True, pel=K(2.24, -0.98, 1.56), pel_yaw=90.0, ch_pitch=-6.0,     # sitting on the edge, legs down outside
              hr=K(2.40, -0.86, 1.50), hl=K(2.08, -0.84, 1.56),
              pl_vx=-0.5, pl_vf=-0.3, pl_vz=-0.8, pr_vx=0.5, pr_vf=-0.3, pr_vz=-0.8,
              fl=G(2.10, -1.42, 0.50), fl_pitch=20.0, fr=G(2.40, -1.42, 0.50), fr_pitch=20.0,
              kl_vx=0.0, kl_vf=1.0, kl_vz=0.2, kr_vx=0.0, kr_vf=1.0, kr_vz=0.2)
    land = _p(**standing(D.EXIT[0], D.EXIT[1] + 0.55, 90.0))
    k3 = _key(land, fit=True, pel=G(D.EXIT[0], D.EXIT[1] + 0.55, 0.62), ch_pitch=24.0,                     # slid down, knees bent
              kl_vx=0.3, kl_vf=1.0, kl_vz=0.2, kr_vx=0.0, kr_vf=1.0, kr_vz=0.2)
    k4 = _p(**standing(D.EXIT[0], D.EXIT[1], 0.0))                                                       # standing, the dragon's way
    return [(0.0, SIT), (KNEEL_T, SIT), (1.5, k1), (1.9, k1b), (2.3, k2), (2.8, k3), (3.4, k4)]


def _ride_keys():
    a = _key(SIT, pel_z=12.6, ch_pitch=13.0, pel_roll=1.0)
    b = _key(SIT, pel_z=11.6, ch_pitch=15.0, pel_roll=-1.0)
    return [(0.0, SIT), (1.0, a), (2.0, SIT), (3.0, b), (4.0, SIT)]


KEYS = {"A_ID_Jodi_Mount": _mount_keys, "A_ID_Jodi_Dismount": _dismount_keys, "A_ID_Jodi_Ride": _ride_keys}
ANCHORS = {"pel": ("pel_x", "pel_f", "pel_z"), "hl": ("hl_x", "hl_f", "hl_z"), "hr": ("hr_x", "hr_f", "hr_z"),
           "gaze": ("gaze_x", "gaze_f", "gaze_z"), "fl": "fl_ankle", "fr": "fr_ankle"}


def resolve(P, her):
    """the key P with its anchors turned into her space by her(anchor) -> (x, f, z) cm (the caller knows the time)"""
    out = {k: v for k, v in P.items() if k not in ANCHORS and k != "fit"}
    for k, tgt in ANCHORS.items():
        if k not in P: continue
        p = her(P[k])
        if isinstance(tgt, tuple):
            for n, v in zip(tgt, p): out[n] = v
        else: out[tgt] = tuple(p)
    return out


def blend(a, b, u):
    """two resolved poses, eased (smoothstep u), tuples componentwise; None only where both have it"""
    u = u * u * (3.0 - 2.0 * u); out = {}
    for k in a:
        x, y = a[k], b.get(k, a[k])
        if x is None or y is None: out[k] = y if u >= 0.5 else x
        elif isinstance(x, tuple): out[k] = tuple(p + (q - p) * u for p, q in zip(x, y))
        else: out[k] = x + (y - x) * u
    return out


def frames(name): return int(round(SEQS[name] * FPS))
