"""The dragon's ground animations (stage 2): the sequences, their gaits and the numbers the blueprint shares with them. Plain Python
(tools/blender/id_anims.py builds the sequences from it, the generators and tests read it).

Frame of rig.py (metres, x ahead, y right, z up). No root motion: the capsule moves, the sequences step in place. A gait is a cycle of
CYCLE seconds; every leg steps once per cycle at its PHASE, on the ground for DUTY of it; while a foot stands it slides back by the
distance the body covers meanwhile (SPEED x CYCLE x DUTY), so the feet do not slide on the ground at the sequence's speed. Walk and
run share the leg phases (a lateral sequence: left hind, left fore, right hind, right fore), so the blend space can mix them.
Turning on the spot: the feet stand on arcs about the capsule's middle and turn back by the yaw the body turns meanwhile (TURN_RATE)."""
import math

FPS = 30
LEGS = ("hand_l", "hand_r", "foot_l", "foot_r")          # the IK end bones: front wrist, hind hock
PHASE = {"foot_l": 0.0, "hand_l": 0.25, "foot_r": 0.5, "hand_r": 0.75}

# name: cycle (s), duty, speed (m/s), foot lift (m), body bob (m), sway of spine and tail (deg), neck carriage (deg, + raises)
GAITS = {
    "Walk": dict(cycle=1.30, duty=0.68, speed=1.60, lift=0.22, bob=0.035, sway=5.0, neck=0.0),
    "Run": dict(cycle=0.80, duty=0.38, speed=5.50, lift=0.40, bob=0.09, sway=7.0, neck=-6.0),
}
TURN = dict(cycle=1.20, duty=0.70, lift=0.20, bob=0.02, sway=3.0)
TURN_RATE = 32.0                                         # deg/s the blueprint turns the dragon while TurnL / TurnR play
IDLE = dict(cycle=6.0)                                   # the idle loop: head, tail and weight drift slowly (no breathing: the overlay breathes)
BREATHE = dict(cycle=4.0)                                # one breath; additive over everything

# kneeling for Jodi to climb up or down (GoT's dragons lower their shoulder for the rider): the body sinks by DROP and rolls its left
# side (hers) down, the feet stay where they stand (the legs fold), the neck lowers and the head turns to her. Down, Hold (a loop),
# Up; the blueprint plays AM_ID_Kneel from Down and jumps to Up when she is up or down (riding.py times her sequences to it)
KNEEL = dict(down=1.0, hold=1.0, up=1.0, drop=0.75, roll=5.0, neck=-10.0, look=-18.0,
             wing_l=(10.0, 0.0, 70.0))   # the left wing raised out of her way (folded, about the body's y; idr-test-12, 2026-12-29)

# sequence asset name -> length (s); the gaits, the idle, Breathe and KneelHold loop
SEQS = {"A_ID_Idle": IDLE["cycle"], "A_ID_Walk": GAITS["Walk"]["cycle"], "A_ID_Run": GAITS["Run"]["cycle"],
        "A_ID_TurnL": TURN["cycle"], "A_ID_TurnR": TURN["cycle"], "A_ID_Breathe": BREATHE["cycle"],
        "A_ID_KneelDown": KNEEL["down"], "A_ID_KneelHold": KNEEL["hold"], "A_ID_KneelUp": KNEEL["up"]}
OVERLAY = "A_ID_Breathe"
ONCE = ("A_ID_KneelDown", "A_ID_KneelUp", "A_ID_TakeOff", "A_ID_Land")                # every other sequence loops (its last frame is its first)

# the blend space over the speed (cm/s): idle, walk, run on its grid
BS_AXIS = ("Speed", 0.0, 600.0, 60)
BS_SAMPLES = [("A_ID_Idle", 0.0), ("A_ID_Walk", GAITS["Walk"]["speed"] * 100.0), ("A_ID_Run", GAITS["Run"]["speed"] * 100.0)]
MONTAGES = {"AM_ID_TurnL": "A_ID_TurnL", "AM_ID_TurnR": "A_ID_TurnR"}   # one looping section "Loop"
KNEEL_MONTAGE = "AM_ID_Kneel"            # sections Down -> Hold (loops), Up
KNEEL_SECTIONS = (("Down", "A_ID_KneelDown", "Hold"), ("Hold", "A_ID_KneelHold", "Hold"), ("Up", "A_ID_KneelUp", None))


# ------------------------------------------------------------------------------------------------------------------ flight (stage 3)
# The air sequences (wings spread as bound, legs drawn in): Hover (body up, deep strokes), Flap (cruise strokes), Glide (still, a
# slow sway), Dive (wings half folded); TakeOff (crouch, wings open, the leap at LEAP, into Hover) and Land (from Hover, legs down,
# touchdown at TOUCH, wings fold, ends standing as Idle starts). Strokes: deg at the shoulder (+ down), forearm and hand lag behind.
FLY = {
    "Hover": dict(cycle=0.8, pitch=30.0, stroke=(6.0, 48.0), fore=16.0, hand=20.0, sweep=14.0, bob=0.10, tuck=0.35),
    "Flap": dict(cycle=1.0, pitch=0.0, stroke=(4.0, 32.0), fore=12.0, hand=14.0, sweep=6.0, bob=0.12, tuck=1.0),
    "Glide": dict(cycle=2.0, pitch=0.0, stroke=(-6.0, 2.0), fore=0.0, hand=0.0, sweep=0.0, bob=0.04, tuck=1.0),
    "Dive": dict(cycle=1.0, pitch=-8.0, stroke=(-4.0, 1.5), fore=0.0, hand=0.0, sweep=0.0, bob=0.0, tuck=1.0,
                 back=(-28.0, -32.0, -22.0)),     # wings swept back (upper, fore, hand; deg) instead of folded
}
TAKEOFF = dict(length=2.0, crouch=0.45, leap=0.45, drop=0.35, open=(0.1, 0.7), into=0.8)   # s; drop m; Hover from `into` on
LAND = dict(length=1.6, touch=0.5, absorb=0.3, fold=(0.6, 1.4))
# the anim blueprint's air blend space over AirPose (set and eased by the blueprint, not a speed): its four loops on a grid
AIR_AXIS = ("AirPose", 0.0, 300.0, 30)
AIR_SAMPLES = [("A_ID_Hover", 0.0), ("A_ID_Flap", 100.0), ("A_ID_Glide", 200.0), ("A_ID_Dive", 300.0)]
AIR_BLENDSPACE = "BS_ID_Air"
TAKEOFF_MONTAGE, LAND_MONTAGE = "AM_ID_TakeOff", "AM_ID_Land"
SEQS.update({"A_ID_" + k: v["cycle"] for k, v in FLY.items()})
SEQS.update({"A_ID_TakeOff": TAKEOFF["length"], "A_ID_Land": LAND["length"]})
# stage 4: the melee attacks (scripts/ignisdraconis/combat.py: lengths and hit times), once each, montages AM_ID_<name>
from ignisdraconis import combat as _C
SEQS.update({"A_ID_" + m: _C.LENGTH[m] for m in _C.MELEE})
ONCE = ONCE + tuple("A_ID_" + m for m in _C.MELEE)
MELEE_MONTAGES = {"AM_ID_" + m: "A_ID_" + m for m in _C.MELEE}


def grounded(name, t):
    """whether the dragon stands on the ground at t of a sequence (the gate against toes under the ground applies)"""
    if name[5:] in FLY: return False
    if name == "A_ID_TakeOff": return t <= TAKEOFF["leap"]
    if name == "A_ID_Land": return t >= LAND["touch"]
    return True


def kneel_weight(name, t):
    """0 standing .. 1 knelt, at t of A_ID_KneelDown / Hold / Up (eased)"""
    if name == "A_ID_KneelHold": return 1.0
    u = max(0.0, min(1.0, t / KNEEL["down" if name == "A_ID_KneelDown" else "up"])); e = u * u * (3.0 - 2.0 * u)
    return e if name == "A_ID_KneelDown" else 1.0 - e
SLOT = "DefaultSlot"


def frames(name):
    """number of frames of a sequence (the last equals the first: a closed loop)"""
    return int(round(SEQS[name] * FPS))


def stance_travel(g):
    """metres a standing foot slides back during its stance"""
    return g["speed"] * g["cycle"] * g["duty"]


def foot_phase(leg, t, cycle):
    """0..1 position of a leg in its cycle at time t"""
    return (t / cycle + PHASE[leg]) % 1.0


def foot_offset(phi, duty, travel, lift):
    """(dx along the stride, dz up) of a foot at cycle position phi: on the ground it slides from +travel/2 to -travel/2, in the air
    it swings back forward on an eased path and lifts"""
    if phi < duty:
        return travel * (0.5 - phi / duty), 0.0
    s = (phi - duty) / (1.0 - duty)
    e = s * s * (3.0 - 2.0 * s)
    return travel * (-0.5 + e), lift * math.sin(math.pi * s)


# riding on the ground (BP_ID_Dragon, Ride Input): W A S D relative to the camera, Shift runs. He only walks forwards and turns his
# heading towards the wanted direction at YAW_RATE (walk, run); further off than TURN_IN_PLACE (deg) while slower than half the walk
# he turns on the spot (TurnL / TurnR, at TURN_RATE). The CharacterMovement's speeds are the gaits' (cm/s).
YAW_RATE = (70.0, 45.0)
TURN_IN_PLACE = 50.0
ACCEL = 260.0                       # cm/s2: a heavy animal
BRAKE = 420.0
PROBE = ((2.0, 1.6), (2.4, 3.6))    # (x from, z) of the two forward probes (chest, head) in the dragon frame; each reaches PROBE_TO
PROBE_TO = 8.6                      # m ahead of the capsule's middle: past the snout


# ------------------------------------------------------------------------------------------------------------------ sounds (stage 7)
def sound_notifies():
    """{sequence: [(time s, sound name, volume, pitch)]}: the own sounds (tools/sound/id_sounds.py) as AnimNotify_PlaySound on the
    sequences, so that they keep time with the motion: a footfall when each foot lands (its stance starts), a wing beat at each
    downstroke (phase 0 of the stroke), the jaws at the bite's hit, a whoosh for claw and tail just before theirs, a snort in the idle"""
    from ignisdraconis import combat as C
    out = {}
    def feet(name, g, vol, pitch):
        out[name] = [(((-PHASE[leg]) % 1.0) * g["cycle"], "step", vol * (1.0 if leg.startswith("foot") else 0.8), pitch) for leg in LEGS]
    feet("A_ID_Walk", GAITS["Walk"], 0.55, 1.0); feet("A_ID_Run", GAITS["Run"], 0.9, 1.08)
    feet("A_ID_TurnL", TURN, 0.4, 1.0); feet("A_ID_TurnR", TURN, 0.4, 1.0)
    out["A_ID_Idle"] = [(3.2, "snort", 0.45, 1.0)]
    out["A_ID_Flap"] = [(0.0, "flap", 0.9, 1.0)]
    out["A_ID_Hover"] = [(0.0, "flap", 1.0, 1.15)]
    hc = FLY["Hover"]["cycle"]; k = TAKEOFF; into = k["length"] - 2 * hc
    out["A_ID_TakeOff"] = [(0.1, "roar", 0.8, 1.05), (k["leap"], "step", 1.0, 0.9), (into, "flap", 1.0, 1.1), (into + hc, "flap", 1.0, 1.15)]
    out["A_ID_Land"] = [(0.0, "flap", 1.0, 1.15), (LAND["touch"], "step", 1.0, 0.85), (LAND["touch"] + 0.06, "step", 0.8, 0.95)]
    out["A_ID_Bite"] = [(C.HIT["Bite"] - 0.02, "snap", 1.0, 1.0)]
    out["A_ID_ClawL"] = [(C.HIT["ClawL"] - 0.12, "swish", 0.9, 0.9)]
    out["A_ID_ClawR"] = [(C.HIT["ClawR"] - 0.12, "swish", 0.9, 0.9)]
    for m in ("TailWhipL", "TailWhipR"): out["A_ID_" + m] = [(C.HIT[m] - 0.15, "swish", 1.0, 0.7)]
    return out
