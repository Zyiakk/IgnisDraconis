"""Stage 4: the dragon's fire. Copied from Ragnarok (scripts/ragnarok/values.py, rules.py; 2026-12-28), no dependency: the burn
rule, the fire patches, the burn marks and gas tanks work as there; the numbers are the dragon's (a wider, longer, hotter breath).
Paths of the game's effects are loaded at run time (nothing of the game in the pak).

The breath (assets/gen/id_bp_combat.py): every FIRE_GAP s while the left mouse button is held, figures in the cone (from the jaw
along the camera's look, combat.FIRE_RANGE, combat.FIRE_HALF) that the jaw sees take BEAM_DPS x FIRE_GAP x DamagePct and catch
fire (Ignite); where the cone's axis meets the ground (or GROUND_DROP under its end) a fire patch is placed."""
from ignisdraconis import combat as C

FIRE_GAP = 0.1
FLAME_HOLD = 0.25      # s without a breath step until the flames go out
FLAME_ROT = (0.0, 0.0, 0.0)
RANGE = C.FIRE_RANGE * 100.0
HALF_ANGLE = C.FIRE_HALF
BEAM_R0 = 60.0         # cm: the cone's radius at the jaw
BEAM_DPS = 4.0         # health per second in the breath (Ragnarok 1.5)
BURN_DPS = 0.6         # health per second while burning (Ragnarok 0.4)
BURN_TIME = 8.0
BURN_TICK = 0.25
CORPSE_BURN = 4.0
SPREAD_RADIUS = 150.0
SPREAD_CHANCE = 0.30
SPREAD_EVERY = 1.0
BURN_BONE = "pelvis"
BODY_FX_SCALE = 0.45
PATCHES = True
PATCH_TIME = 10.0
PATCH_RADIUS = 80.0    # cm (Ragnarok 50: a dragon's fire lies wider)
PATCH_MERGE = 120.0
PATCH_MAX = 60
PATCH_TICK = 0.25
PATCH_SMOKE_SCALE = 0.8
SCORCH_KEEP = 30.0
SCORCH_SIZE = 95.0
LIGHT = True
LIGHT_COLOR = (1.0, 0.45, 0.12)
LIGHT_JAW = (6000.0, 16000.0, 1400.0)
LIGHT_BODY = (1500.0, 4000.0, 400.0)
LIGHT_PATCH = (1200.0, 3500.0, 500.0)
FLICKER = 0.08
GAS_TIME = 3.0
GAS_GAP = 0.4
GROUND_DROP = 600.0    # cm under the cone's end
# the flames along the breath: the game's flame jet, JET_STEP apart from the jaw, each scaled JET_SCALE; jet i burns while
# i x JET_STEP < the breath's reach - JET_TAIL (its own flame carries on beyond its start), so JET_COUNT covers the reach in the air.
# Each jet with SetAllowScalability(false) as Ragnarok's Jet: else the game's effect budget culls most of them (idr-test-4 1.1).
JET_STEP, JET_SCALE, JET_TAIL = 260.0, 2.2, 300.0
# the game's jet shows its flame only some way ahead of its origin (scaled by JET_SCALE about a metre): the first jet sits JET_BACK
# behind the mouth, so that the fire leaves the open mouth (idr-test-9 2.1: it started a metre before the snout)
JET_BACK = 90.0
# the reach (cm): on the ground combat.FIRE_RANGE; flying (idr-test-4 1.5: "from high up, full length") RANGE_AIR
RANGE_AIR = C.FIRE_RANGE_AIR * 100.0
JET_COUNT = int((RANGE_AIR - JET_TAIL) // JET_STEP) + 1


def jets_on(reach):
    """how many jets burn for a breath of reach cm"""
    return sum(1 for i in range(JET_COUNT) if i * JET_STEP < reach - JET_TAIL)

# the settings Ragnarok has on its page; here fixed until stage 5 brings the dragon's page (who the fire hurts)
DEFAULTS = {"BurnJodi": False, "BurnFollowers": False, "Range": RANGE, "DamagePct": 100.0, "BurnTime": BURN_TIME,
            "SpreadPct": SPREAD_CHANCE * 100, "PatchesOn": PATCHES, "PatchTime": PATCH_TIME, "LightOn": LIGHT, "GasTime": GAS_TIME}
