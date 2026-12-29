"""The dragon's page in AltUI's Mods tab (AltUI's MOD_UI.md): one table for AltUI_Entries / AltUI_Fields (gen_ignisdraconis.py) and for
the graphs of BPI_AltUIMod in BP_ID_Caller (assets/gen/id_bp_caller.py). The key of every value field is its variable in
settings.SETTINGS. Plain Python (the editor test reads it)."""
from ignisdraconis import settings as ST, skins as SK

ENTRY = "IgnisDraconis"; CAPTION = "Ignis Draconis"
# Row names carry this prefix: equal row names in two mods' tables would share one label (see VelvetPaws ui.ROW)
ROW = "ID_"
INFO = "Status"; BUTTON_CALL = "Call"; BUTTON_AWAY = "SendAway"
# (key, type, label, order, extra columns)
FIELDS = [
    (INFO, "Info", "Now", 1, {}),
    ("CallKey", "Key", "Call key (hold: send away)", 2, {}),
    (BUTTON_CALL, "Button", "Call", 3, {}),
    (BUTTON_AWAY, "Button", "Send away", 4, {}),
    ("Skin", "Choice", "Skin", 6, {"Options": [s["name"] for s in SK.SKINS]}),
    ("Saddle", "Toggle", "Saddle", 7, {}),
    # stage 5: fighting
    ("GuardOn", "Toggle", "Guard when parked", 8, {}),
    ("DamageOn", "Toggle", "Can be wounded", 9, {}),
    ("WoundSec", "Slider", "Wounded: back after (s)", 10, {"Min": ST.WOUND_RANGE[0], "Max": ST.WOUND_RANGE[1], "Step": 5.0}),
    ("BurnFollowers", "Toggle", "Fire hurts followers", 11, {}),
    ("BurnJodi", "Toggle", "Fire hurts Jodi", 12, {}),
    # 2026-12-29: off (default) = flying by the keys, the camera free; on = he flies where the camera looks
    ("FlyCam", "Toggle", "Fly where the camera looks", 13, {}),
]
TOGGLES = ["Saddle", "GuardOn", "DamageOn", "BurnFollowers", "BurnJodi", "FlyCam"]      # stored 0 / 1 (rounded)
GREYED = {"WoundSec": "DamageOn"}                                             # field -> toggle: greyed while it is off
# value fields: key -> (kind, scale on the page, lowest, highest stored value)
VALUES = {"Skin": ("float", 1.0, 0.0, float(len(SK.SKINS) - 1)),
          "Saddle": ("float", 1.0, 0.0, 1.0), "GuardOn": ("float", 1.0, 0.0, 1.0), "DamageOn": ("float", 1.0, 0.0, 1.0),
          "WoundSec": ("float", 1.0) + ST.WOUND_RANGE, "BurnFollowers": ("float", 1.0, 0.0, 1.0), "BurnJodi": ("float", 1.0, 0.0, 1.0),
          "FlyCam": ("float", 1.0, 0.0, 1.0)}
KEYS = ["CallKey"]
# status line (Info field)
AWAY = "Away"; ABOARD = "Riding, life %d %%"; PARKED = "Waiting, %d m away, life %d %%"; WOUNDED = "Wounded, back in %d s"
HINT_NO_SPOT = "No place to land"; HINT_ABOARD = "Already riding"; HINT_LAND_FIRST = "Dismount first"


def default(key):
    t, d = next((t, d) for n, t, d in ST.SETTINGS if n == key)
    return float(d) if t == "float" else d


def to_ui(key, v):
    _, scale, _, _ = VALUES[key]
    return float(v) * scale


def from_ui(key, f):
    _, scale, lo, hi = VALUES[key]
    return max(lo, min(hi, f / scale))


def status(hint, parked, mounted, dist_cm, life=100.0, wound_left=0.0):
    """Python reference of BP_ID_Caller's Status Text: a hint while it lasts, else wounded, or where the dragon is (with his life)."""
    if hint: return hint
    if wound_left > 0: return WOUNDED % int(wound_left + 0.999)
    if not parked: return AWAY
    if mounted: return ABOARD % int(life)
    return PARKED % (int(dist_cm / 100.0), int(life))


def entry_rows(cls): return {ENTRY: {"Caption": CAPTION, "Actor": cls, "Order": 0}}


# stage 6: the dragon for followers (AltUI_Vehicles; AltUI's Followers tab offers it by Caption)
VEHICLE_ROW, VEHICLE_SPACING = ROW + "Dragon", 30.0      # m: a dragon's place in the wedge (33.8 m span)


def vehicle_rows(cls): return {VEHICLE_ROW: {"Vehicle": cls, "Caption": CAPTION, "Order": 0, "Spacing": VEHICLE_SPACING}}


def field_rows():
    return {ROW + k: dict({"Entry": ENTRY, "Key": k, "Type": t, "Label": label, "Order": order}, **extra) for k, t, label, order, extra in FIELDS}
