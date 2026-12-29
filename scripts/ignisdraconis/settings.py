"""Settings of the caller (saved in SG_ID, shown on the AltUI page) and the constants of calling and mounting (stage 0)."""
KEY = "struct:/Script/InputCore.Key"
CALL_KEY_DEFAULT = "G"            # plain key name; free in the game, AltUI and the own mods (spec, checked 2026-12-27)
CAM_RANGE = (0.15, 2.5)           # factor on the camera arm (dragon.ARM_PARK / ARM_FLY): 2.4 .. 40 m on the ground
# idr-test-4 round 1 (2026-12-29): the mouse wheel zooms while Jodi rides her dragon (as DeadBMX's Cam Zoom), no slider on the page;
# only without a mouse cursor (AltUI's panel, the game's menus). Saved as CamDist in SG_ID.
WHEEL_AXIS = "MouseWheelAxis"     # GetInputAnalogKeyState: this frame's notches, up positive (the game reads it only as IA_Zoom)
CAM_ZOOM_STEP = 1.15              # factor per notch; wheel up = closer
CAM_GLIDE = 6.0                   # FInterpTo speed of the arm towards its length (Helm)
from ignisdraconis.combat import WOUND_RANGE, WOUND_WAIT   # s: the page's "Wounded: back after (s)" (idr-test-5 round 1: down to 10 s, 20 s default)
# (variable, type, class default): the save game SG_ID and BP_ID_Caller carry the same variables
SETTINGS = [("CallKey", KEY, CALL_KEY_DEFAULT), ("CamDist", "float", "1.0"),
            ("Skin", "float", "0.0"),         # index into skins.SKINS (AltUI choice), 0 = ember on black (spec default)
            ("Saddle", "float", "1.0"),       # 1 = saddle on (spec default), 0 = off
            # stage 5 (spec "Kampf"): toggles stored as 0 / 1 like Saddle; WoundSec in seconds (until 2026-12-29 WoundWait in minutes)
            ("DamageOn", "float", "1.0"), ("WoundSec", "float", repr(WOUND_WAIT)), ("GuardOn", "float", "1.0"),
            ("BurnFollowers", "float", "0.0"), ("BurnJodi", "float", "0.0"),
            # 2026-12-29: 1 = he flies where the camera looks (stage 3), 0 = steered by the keys only (A / D turn, Space / Ctrl climb)
            ("FlyCam", "float", "0.0")]
CALL_DIST = 1200.0                # cm ahead of Jodi along her view: where the dragon is put (stage 0: one point, no search)
CALL_YAW = -90.0                  # dragon yaw = view yaw + this: broadside, the left side (dismount point, use box) towards her
CALL_TRACE = 3000.0               # cm up and down from that point for the ground trace
CALL_LIFT = 2.0                   # cm above the hit
HOLD_S = 1.0                      # s holding the call key: send away
HINT_S = 4.0                      # s a hint stays in the status line
GRACE = 0.5                       # s after boarding or leaving before the use key counts again
SAVE_SOON = 0.25                  # s after the last slider change until it is saved
LOOK_PITCH = (-60.0, 20.0)        # camera pitch limits while aboard
EXIT_KEY = "E"                    # the game's use key
