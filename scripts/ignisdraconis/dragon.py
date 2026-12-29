"""The dragon's measure table in metres: x ahead (head), y right, z up, origin on the ground under the torso's middle (the frame of
scripts/ignisdraconis/rig.py, so the model from stage 1 fits it). The one source for the capsule of the Character, the seat, the
dismount point, the use box and the camera. Plain Python (Blender, editor scripts and generators read it)."""
from ignisdraconis import rig as R

CAPSULE_R = 0.75                      # m: the Character's capsule (the CharacterMovement sweeps only this); within the torso's width
CAPSULE_HH = 1.3                      # m: half height; ground to 2.6 m, just over the back (2.54 m at the seat)
SEAT_X = 1.45                         # the lowest point of the saddle's seat (tools/blender/id_saddle.py: SEAT_X, rise, PAD_T)
SEAT_LIFT = 0.105                     # m over the body loft's top line there: the pad (0.035) and the seat's lowest rise (0.07)
EXIT = (2.2, -2.3, 0.0)               # where she stands when she gets off: left side, on the ground, ahead of the wing's arm
MOUNT = (2.2, -1.5, 0.0)              # where she starts climbing up (stage 2: put there when she uses the box): before the knelt left
                                      # shoulder, ahead of the raised wing's arm (since 2026-12-29: the folded wing lay over the old spot)
USE_BOX = ((1.9, -1.2, 1.7), (1.6, 0.9, 2.4))   # centre, size of the invisible box the game's use key finds (left shoulder)
# idr-test-4 round 1 (2026-12-29): the parts that block figures (and shots, looks), in Body's frame, instead of the mesh's generated
# physics asset (its wing bodies stood beside him as an invisible wall). (centre, half size) of the torso box from the ground over
# the back; (from, to, radius) of the neck's and the tail base's capsules. Fixed to Body: they do not follow the pose.
HULL_BOX = ((0.05, 0.0, 1.65), (1.95, 0.95, 1.65))
HULL_NECK = ((1.9, 0.0, 3.1), (4.3, 0.0, 5.0), 0.55)
HULL_TAIL = ((-1.9, 0.0, 2.6), (-4.0, 0.0, 1.9), 0.5)
ARM_PIVOT = (0.5, 0.0, 3.6)           # the camera arm's pivot, over the withers
ARM_PARK = 16.0                       # m arm length while she rides on the ground
ARM_FLY = 24.0                        # m in the air (stage 3; eased by the Air blend)


def body_top(x):
    """z of the body loft's top line at x (linear between rig.BODY's stations)"""
    S = R.BODY
    for a, b in zip(S, S[1:]):
        if a[0] <= x <= b[0]:
            t = (x - a[0]) / (b[0] - a[0]); return (a[1] + a[3]) + ((b[1] + b[3]) - (a[1] + a[3])) * t
    raise ValueError("x %.2f outside the body" % x)


def half_width(x):
    S = R.BODY
    for a, b in zip(S, S[1:]):
        if a[0] <= x <= b[0]: return a[2] + (b[2] - a[2]) * (x - a[0]) / (b[0] - a[0])
    raise ValueError("x %.2f outside the body" % x)


# idr-test-2 2.4 (2026-12-28): the dragon takes the rider's body scale (AltUI Height scales her Mesh component), like DeadBMX's bike;
# the factor read from her mesh is clamped to this (AltUI's Height slider spans 0.9 .. 1.2)
FIT_MIN, FIT_MAX = 0.8, 1.25
SEAT = (SEAT_X, 0.0, round(body_top(SEAT_X) + SEAT_LIFT, 3))   # where her mesh origin (feet) goes: on the seat (stage 1: standing)


def size():
    """(length head tip to tail tip, span, withers height) of the model, from the rig"""
    withers = max(z + up for x, z, w, up, down, e in R.BODY if -2.0 < x < 2.0)
    return R.HEAD_TIP[0] - R.TAIL_TIP[0], R.span(), withers


def cm(v): return tuple(float(x) * 100.0 for x in v)
