"""Stage 3: the dragon's flight. Plain Python: the numbers BP_ID_Dragon's Flight Tick uses (assets/gen/id_bp_dragon.py) and `step`, the
same rule in Python for the unit tests (tests/test_flight.py). Metres, seconds, degrees; the blueprint works in cm.

States (Fly): GROUND, TAKEOFF (AM_ID_TakeOff plays; at anims.TAKEOFF['leap'] the capsule lifts, MOVE_Flying), AIR, LAND (AM_ID_Land
plays; the capsule sinks so that it touches the ground at anims.LAND['touch'], then falls the last centimetres and walks).
In the air the CharacterMovement's velocity is set every tick (MOVE_Flying, no braking): forward speed `speed` along the travel
direction (the actor's yaw, the eased pitch) plus climb or descent. Inputs (ridden; the approach and the departure make their own):
  fw    W 1, S -1: W flaps up to CRUISE, S brakes to a hover; neither: he glides (slows to GLIDE, sinks GLIDE_SINK) or keeps hovering
  up    Space 1 climbs (CLIMB), Ctrl -1 sinks (DESCEND)
  dive  Shift: wings swept back, speeds up to DIVE, nose at least DIVE_PITCH down
  yaw   the camera's yaw (A / D add +-SIDE_YAW), turned to at YAW_RATE; he banks into the turn (BANK_K per degree left, BANK_MAX)
  pitch the camera's pitch (PITCH_MIN .. PITCH_MAX), not while hovering
  (both only with the page's "Fly where the camera looks"; off, the default: A / D turn by KEY_TURN, Space / Ctrl pitch KEY_PITCH)
Landing: lower than LAND_H over the ground, slower than LAND_SPEED, not climbing and not diving; Ctrl near the ground (NEAR) brakes."""

GROUND, TAKEOFF, AIR, LAND = 0, 1, 2, 3
AUTO_NONE, AUTO_APPROACH, AUTO_DEPART, AUTO_FOLLOW = 0, 1, 2, 3

CRUISE = 18.0          # m/s flapping (W)
GLIDE = 9.0            # m/s a glide slows to
GLIDE_SINK = 1.5       # m/s a glide sinks
DIVE = 42.0            # m/s diving (Shift)
HOVER = 3.0            # m/s: slower is hovering (the Hover loop, no pitch, he keeps hovering without input)
ACC, BRAKE, DRAG, DIVE_ACC = 7.0, 10.0, 1.2, 14.0     # m/s2: W, S, gliding, Shift
CLIMB, DESCEND = 7.0, 8.0                             # m/s Space, Ctrl
YAW_RATE = 60.0        # deg/s
SIDE_YAW = 50.0        # deg A / D add to the camera's yaw
BANK_K, BANK_MAX = 0.7, 35.0
PITCH_MIN, PITCH_MAX, DIVE_PITCH = -45.0, 30.0, -25.0
# 2026-12-29 (page "Fly where the camera looks" off, the default): the keys steer, the camera is free. A / D want KEY_TURN deg past his
# heading (he turns at YAW_RATE and banks as in a camera turn), Space / Ctrl climb / sink with the nose KEY_PITCH deg up / down.
KEY_TURN = 50.0
KEY_PITCH = 18.0
PITCH_EASE, BANK_EASE = 2.0, 3.0
LIFT = 9.0             # m/s up at the leap, easing to LIFT_MIN until the take-off ends
LIFT_MIN = 0.25        # fraction
LAND_H = 3.5           # m capsule bottom over the ground
LAND_SPEED = 6.0       # m/s
NEAR = 8.0             # m: Ctrl this near the ground brakes for the landing
TRACE_DOWN = 30.0      # m the ground trace reaches
AIR_EASE = 5.0         # the Air blend (0 ground .. 1 air) per s
POSE_EASE = 3.0        # AirPose per s (anims.AIR_SAMPLES: hover 0, flap 100, glide 200, dive 300)
# called from far (stage 3): he comes in from APPROACH_D behind the place, APPROACH_H up, flaps until AUTO_NEAR, then brakes,
# hovers down and lands; sent away he takes off, climbs ahead and is gone after DEPART_T in the air
APPROACH_D, APPROACH_H, AUTO_NEAR, AUTO_CLIMB = 45.0, 25.0, 14.0, 4.0
DEPART_T = 6.0
# stage 6, a follower's dragon (assets/gen/id_bp_escort.py): it holds its place in AltUI's wedge (FollowGoal) at the speed of its
# target plus FOLLOW_K per metre it lags (at most DIVE), heads for the place while further than FOLLOW_HEAD m, else turns as the
# target does. A target on the ground (Jodi on foot, or her dragon standing): it lands at its place once within FOLLOW_LAND m of it
# and takes off again once the place is FOLLOW_LIFT m away or the target flies. Above Jodi on foot it would fly FOLLOW_UP m higher.
FOLLOW_K = 0.6
FOLLOW_HEAD = 8.0
FOLLOW_LAND, FOLLOW_LIFT = 40.0, 30.0
FOLLOW_SEAT_NEAR = 40.0        # m: Board seats a parked pilot this near at once (else the dragon flies to him)
FOLLOW_SIDE = 9.0              # m beside the pilot where a summoned dragon lands
FOLLOW_UP = 15.0               # m above a standing target's place while flying to it


def follow_speed(target_speed, lag):
    """m/s the follower flies: the target's speed plus FOLLOW_K per metre of lag, 0 .. DIVE"""
    return max(0.0, min(DIVE, target_speed + FOLLOW_K * lag))


def air_pose(speed, fw, dive):
    """the AirPose target (anims.AIR_SAMPLES)"""
    if dive: return 300.0
    if speed < HOVER: return 0.0
    return 100.0 if fw > 0.5 else 200.0


def target_speed(speed, fw, dive, low_descent=False):
    """(target forward speed, rate) of one tick"""
    if low_descent: return 0.0, BRAKE
    if dive: return DIVE, DIVE_ACC
    if fw > 0.5: return CRUISE, ACC
    if fw < -0.5: return 0.0, BRAKE
    return (0.0 if speed < HOVER else GLIDE), DRAG


def towards(cur, tgt, step):
    return min(cur + step, tgt) if tgt > cur else max(cur - step, tgt)


def vertical(speed, fw, up, dive):
    """m/s up (climb, descent, the glide's sink)"""
    v = up * (CLIMB if up > 0 else DESCEND)
    gliding = speed >= HOVER and -0.5 < fw < 0.5 and not dive
    return v - (GLIDE_SINK if gliding else 0.0)


def travel_pitch(speed, want, dive):
    if speed < HOVER: return 0.0
    p = max(PITCH_MIN, min(PITCH_MAX, want))
    return min(p, DIVE_PITCH) if dive else p


def wants_landing(ground, speed, up, dive):
    return ground < LAND_H and speed < LAND_SPEED and up <= 0 and not dive


def step(s, dt, fw=0.0, up=0.0, dive=False, want_pitch=0.0, ground=100.0):
    """one AIR tick of the state dict s (speed, pitch, z) -> s; s['land'] when he would land"""
    low = ground < NEAR and up < 0
    tgt, rate = target_speed(s["speed"], fw, dive, low)
    s["speed"] = towards(s["speed"], tgt, rate * dt)
    tp = travel_pitch(s["speed"], want_pitch, dive)
    s["pitch"] += (tp - s["pitch"]) * min(1.0, PITCH_EASE * dt)
    import math
    s["z"] += (math.sin(math.radians(s["pitch"])) * s["speed"] + vertical(s["speed"], fw, up, dive)) * dt
    s["land"] = wants_landing(ground, s["speed"], up, dive)
    return s
