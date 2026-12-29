"""Stage 4: fighting while ridden. Plain Python: the numbers BP_ID_Dragon's combat functions use (assets/gen/id_bp_combat.py), the
melee choice as a rule (`choose`, tested in tests/test_combat.py) and the ember (fire's fuel).

Melee (right mouse): the nearest enemy within reach decides by its angle to the dragon's heading (deg, + right):
  |angle| <= FRONT            and distance <= BITE_R   -> Bite
  FRONT < |angle| <= SIDE     and distance <= CLAW_R   -> ClawL (angle < 0) / ClawR
  |angle| > SIDE              and distance <= TAIL_R   -> TailWhipL (angle < 0) / TailWhipR: the tail sweeps to that side
  none: Bite into the air. In the air only fire (melee needs the ground).
Each attack hits once at HIT[name] s into its montage: every enemy within HIT_R[name] m of the hit point (HIT_AT: a bone) takes
DAMAGE[name] x its Health Max and is pushed away (PUSH m/s, upwards PUSH_UP).
Fire (left mouse, held): from the jaw along the camera's look, reach FIRE_RANGE m, the cone's half angle FIRE_HALF deg; burns as
Ragnarok's fire (assets/gen/id_fire.py). Ember 1 full .. 0 empty: drains in EMBER_EMPTY s of fire, refills in EMBER_FILL s after
EMBER_WAIT s without fire; below EMBER_MIN no new breath starts."""

MELEE = ("Bite", "ClawL", "ClawR", "TailWhipL", "TailWhipR")        # idr-test-4 3.3: one tail whip per side (was one, always right)
FRONT, SIDE = 40.0, 130.0
BITE_R, CLAW_R, TAIL_R = 7.0, 6.0, 14.0
LENGTH = {"Bite": 1.0, "ClawL": 1.1, "ClawR": 1.1, "TailWhipL": 1.3, "TailWhipR": 1.3}
HIT = {"Bite": 0.45, "ClawL": 0.5, "ClawR": 0.5, "TailWhipL": 0.62, "TailWhipR": 0.62}
HIT_AT = {"Bite": "head", "ClawL": "hand_l", "ClawR": "hand_r", "TailWhipL": "tail_08", "TailWhipR": "tail_08"}
HIT_R = {"Bite": 3.0, "ClawL": 3.0, "ClawR": 3.0, "TailWhipL": 5.0, "TailWhipR": 5.0}
DAMAGE = {"Bite": 1.0, "ClawL": 0.7, "ClawR": 0.7, "TailWhipL": 0.5, "TailWhipR": 0.5}    # share of the victim's Health Max (at least DAMAGE_MIN)
DAMAGE_MIN = 1.0
RAGDOLL = {"Bite": False, "ClawL": True, "ClawR": True, "TailWhipL": True, "TailWhipR": True}
PUSH, PUSH_UP = 9.0, 4.0
COOLDOWN = 0.2         # s after a melee montage before the next

FIRE_RANGE, FIRE_HALF = 18.0, 14.0
FIRE_YAW, FIRE_PITCH = 60.0, (-70.0, 30.0)   # deg: the ridden breath around his heading (neck and head turn so far)
FIRE_RANGE_AIR = 45.0      # m: the breath while flying (idr-test-4 round 1: it must reach the ground from high up)
FIRE_SOCKET = "jaw"        # the jaw hinge: with "head" the two points of the head the mouth is found from (MOUTH)
EMBER_EMPTY, EMBER_FILL, EMBER_WAIT, EMBER_MIN = 6.0, 8.0, 1.0, 0.15
JAW_OPEN = 40.0        # deg the post-process opens the jaw while breathing fire (32 hardly showed, idr-test-8 3.1)


def _mouth():
    """idr-test-8 3.1: the flames came out of the jaw hinge (behind the eye, inside the head) and looked like a point over the brow.
    The breath starts in the mouth now: between the lips, a little behind the snout's tip. The skeleton has no bone there, so the
    point is carried by the head's two sockets, head (H) and the jaw hinge (J, which opening the jaw does not move):
    mouth = H + |J - H| x (ALONG x d + UP x n), d = (J - H) normalised, n = d turned up in the head's middle plane
    (side = d x the mesh's up, n = side x d). Returns (ALONG, UP)."""
    from ignisdraconis import rig
    b = {n: (h, t) for n, p, h, t in rig.BONES}
    H, J, chin, tip = b["head"][0], b["jaw"][0], b["jaw"][1], rig.HEAD_TIP
    m = ((tip[0] + chin[0]) / 2.0 - 0.25, (tip[2] + chin[2]) / 2.0)
    dx, dz = J[0] - H[0], J[2] - H[2]; L = (dx * dx + dz * dz) ** 0.5
    d = (dx / L, dz / L); n = (-d[1], d[0])
    v = (m[0] - H[0], m[1] - H[2])
    return (v[0] * d[0] + v[1] * d[1]) / L, (v[0] * n[0] + v[1] * n[1]) / L


MOUTH_ALONG, MOUTH_UP = _mouth()
NECK_FIRE = 0.5        # share of the look turned by the neck while breathing fire (the rest by the head)


def angle_class(angle, dist):
    """the attack for one enemy at angle (deg, + right) and distance (m), None out of reach"""
    a = abs(angle)
    if a <= FRONT: return "Bite" if dist <= BITE_R else None
    if a <= SIDE: return ("ClawL" if angle < 0 else "ClawR") if dist <= CLAW_R else None
    return ("TailWhipL" if angle < 0 else "TailWhipR") if dist <= TAIL_R else None


def choose(enemies):
    """enemies: [(angle, dist)]; the nearest one within reach decides; none -> Bite"""
    best = None
    for ang, d in enemies:
        c = angle_class(ang, d)
        if c and (best is None or d < best[0]): best = (d, c)
    return best[1] if best else "Bite"


def ember_step(ember, firing, idle, dt):
    """(ember, idle) after dt: firing drains, after EMBER_WAIT idle it refills"""
    if firing: return max(0.0, ember - dt / EMBER_EMPTY), 0.0
    idle += dt
    if idle >= EMBER_WAIT: ember = min(1.0, ember + dt / EMBER_FILL)
    return ember, idle


def can_start_fire(ember): return ember >= EMBER_MIN


# ------------------------------------------------------------------------------------------------------------------ stage 5
# Life (assets/gen/id_bp_guard.py, Life Tick): every alive zombie within HURT_R m of his capsule's middle or HURT_HEAD_R m of his head
# hurts him by ZOMBIE_DPS per second (only with the page's Damage on); REGEN_WAIT s without hurt he heals REGEN per second. At 0
# he is wounded: she is thrown off (Leave Seat), he takes off and leaves (or, flying, just leaves) and cannot be called for the
# page's "Wounded: back after (s)" (seconds, default WOUND_WAIT); he comes back with full life.
LIFE = 100.0
ZOMBIE_DPS = 1.2            # life per second and zombie: about 80 s for one zombie, 10 s for eight
HURT_R, HURT_HEAD_R = 4.5, 3.0
REGEN, REGEN_WAIT = 2.0, 10.0
WOUND_WAIT = 20.0           # s (idr-test-5 round 1, 2026-12-29: was 2 min; settings.WOUND_RANGE 10 .. 300 s on the page)
WOUND_RANGE = (10.0, 300.0)
# Guard (parked, nobody aboard, on the ground, the page's Guard on): he never leaves his place. The nearest alive zombie within
# GUARD_RANGE m: in melee reach (choose) -> the attack; else he turns on the spot towards it (anims.TURN_RATE) and, once it is
# within GUARD_AIM deg of his heading and FIRE_RANGE, breathes fire at it (never with a friend in the cone: Breathe Fire blocks).
GUARD_RANGE = FIRE_RANGE + 2.0
GUARD_AIM = 18.0
GUARD_AIM_UP = 1.0          # m above the zombie's middle the breath aims at


def wounded_after(dps_by_zombies, life=LIFE):
    """seconds until he is wounded with n zombies around (n * ZOMBIE_DPS), None if never"""
    return None if dps_by_zombies <= 0 else life / (dps_by_zombies * ZOMBIE_DPS)


def guard_action(angle, dist):
    """what the guard does about the nearest zombie: an attack name, "fire", "turn" or None (out of range)"""
    if dist > GUARD_RANGE: return None
    c = angle_class(angle, dist)
    if c: return c
    if abs(angle) <= GUARD_AIM and dist <= FIRE_RANGE: return "fire"
    return "turn"
