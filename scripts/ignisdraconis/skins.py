"""The four skins of the spec as data, and how a skin turns the baked masks into colour (compose_*).

All skins share one model, one skeleton and the same masks (tools/blender/id_bake.py writes them); a skin is only colours and
material values. compose_* is the reference of the material in the game (stage 1c builds the same formulas in the UE material,
the skins become material instances), and it makes the preview textures for the look sheets. Colours are sRGB 0..1.

Colours mix in sRGB and the result is turned linear (the material does the same, so game and preview agree).
Masks (each channel 0..1; files keep the alpha off 0, see encode_alpha):
  skin_a  R cavity (grooves between the scales, crevices), G tone per scale, B edge (keels, plate edges, worn high points), A scars
  skin_b  R belly plates, G rim zone (edges, joints, plates: red on the default skin), B cracks (cooled lava), A glow zone (throat, chest)
  horn_a  R root -> tip, G growth rings, B wear, A ambient occlusion (1 = open)
  membrane_a  R veins, G thinness (shines through), B healed tears, A mottling
  eye     R iris fibres, G pupil, B limbal ring
  saddle_a  R wear, G ambient occlusion (1 = open), B grain, A part (0 pad, 1/3 seat, 2/3 strap, 1 bronze)"""
try:
    import numpy as np            # the compose_* functions; the editor's Python (scripts/import_dragon.py) has no numpy and needs only the data
except ImportError:
    np = None

SKINS = [
    {"id": "ember", "name": "Ember on black",
     "scale": (0.040, 0.034, 0.036), "tone": (0.075, 0.050, 0.048), "edge": (0.16, 0.12, 0.11), "edge_metal": 0.0,
     "groove": (0.012, 0.008, 0.008), "rim": (0.42, 0.05, 0.03), "groove_rim": 0.45, "rim_amount": 1.0, "belly": (0.26, 0.045, 0.03),
     "scar": (0.20, 0.13, 0.12), "crack": (0.02, 0.01, 0.01), "crack_amount": 0.0, "crack_glow": (0.0, 0.0, 0.0),
     "glow": (1.0, 0.36, 0.06), "rough_scale": 0.64, "rough_belly": 0.50,
     "horn_base": (0.16, 0.12, 0.09), "horn_tip": (0.72, 0.64, 0.50),
     "membrane": (0.19, 0.055, 0.04), "vein": (0.09, 0.02, 0.015), "membrane_light": (0.62, 0.15, 0.05),
     "eye": (0.98, 0.58, 0.07)},
    {"id": "bronze", "name": "Old gold and bronze",
     "scale": (0.30, 0.19, 0.085), "tone": (0.40, 0.27, 0.11), "edge": (0.86, 0.66, 0.26), "edge_metal": 0.65,
     "groove": (0.06, 0.035, 0.015), "rim": (0.42, 0.25, 0.08), "groove_rim": 0.0, "rim_amount": 0.45, "belly": (0.56, 0.42, 0.21),
     "scar": (0.55, 0.45, 0.30), "crack": (0.05, 0.03, 0.01), "crack_amount": 0.0, "crack_glow": (0.0, 0.0, 0.0),
     "glow": (1.0, 0.52, 0.14), "rough_scale": 0.45, "rough_belly": 0.42,
     "horn_base": (0.42, 0.36, 0.27), "horn_tip": (0.92, 0.87, 0.74),
     "membrane": (0.56, 0.36, 0.12), "vein": (0.32, 0.18, 0.06), "membrane_light": (1.0, 0.70, 0.28),
     "eye": (0.98, 0.58, 0.07)},
    {"id": "ash", "name": "Ash grey with embers",
     "scale": (0.30, 0.29, 0.28), "tone": (0.19, 0.185, 0.18), "edge": (0.46, 0.45, 0.43), "edge_metal": 0.0,
     "groove": (0.05, 0.045, 0.045), "rim": (0.20, 0.17, 0.16), "groove_rim": 0.0, "rim_amount": 0.5, "belly": (0.24, 0.23, 0.22),
     "scar": (0.48, 0.46, 0.44), "crack": (0.03, 0.02, 0.02), "crack_amount": 1.0, "crack_glow": (1.0, 0.33, 0.04),
     "glow": (1.0, 0.36, 0.06), "rough_scale": 0.80, "rough_belly": 0.70,
     "horn_base": (0.035, 0.035, 0.035), "horn_tip": (0.30, 0.29, 0.28),
     "membrane": (0.25, 0.19, 0.15), "vein": (0.12, 0.09, 0.07), "membrane_light": (0.65, 0.36, 0.20),
     "eye": (0.98, 0.58, 0.07)},
    {"id": "midnight", "name": "Midnight blue and silver",
     "scale": (0.028, 0.045, 0.11), "tone": (0.018, 0.028, 0.07), "edge": (0.74, 0.76, 0.82), "edge_metal": 0.85,
     "groove": (0.006, 0.008, 0.025), "rim": (0.08, 0.12, 0.26), "groove_rim": 0.25, "rim_amount": 0.7, "belly": (0.10, 0.13, 0.26),
     "scar": (0.42, 0.45, 0.52), "crack": (0.01, 0.01, 0.02), "crack_amount": 0.0, "crack_glow": (0.0, 0.0, 0.0),
     "glow": (1.0, 0.40, 0.10), "rough_scale": 0.40, "rough_belly": 0.38,
     "horn_base": (0.24, 0.25, 0.28), "horn_tip": (0.72, 0.74, 0.78),
     "membrane": (0.16, 0.055, 0.22), "vein": (0.07, 0.02, 0.11), "membrane_light": (0.48, 0.20, 0.72),
     "eye": (0.58, 0.86, 1.0)},
]
DEFAULT = "ember"
SADDLE = {"pad": (0.13, 0.075, 0.045), "leather": (0.24, 0.13, 0.065), "worn": (0.44, 0.29, 0.16),
          "strap": (0.19, 0.105, 0.055), "bronze": (0.62, 0.42, 0.20), "patina": (0.20, 0.36, 0.28)}
PUPIL = (0.0, 0.0, 0.0)
EMISSIVE_SCALE = 6.0          # emission strength of the glow (preview: Blender's emission strength; game: the material's factor)
EYE_GLOW = 0.6                # the eyes light themselves a little (emission = eye colour times this)
# material parameter -> skin key, per master (scripts/import_dragon.py sets every instance from this, tests check the cover)
PARAMS = {
    "Skin": {"Scale": "scale", "Tone": "tone", "Edge": "edge", "Groove": "groove", "Rim": "rim", "Belly": "belly", "Scar": "scar",
             "Crack": "crack", "CrackGlow": "crack_glow", "Glow": "glow", "EdgeMetal": "edge_metal", "GrooveRim": "groove_rim",
             "RimAmount": "rim_amount", "CrackAmount": "crack_amount", "RoughScale": "rough_scale", "RoughBelly": "rough_belly"},
    "Horn": {"HornBase": "horn_base", "HornTip": "horn_tip"},
    "Membrane": {"Membrane": "membrane", "Vein": "vein", "Light": "membrane_light", "Scar": "scar"},
    "Eye": {"Eye": "eye"},
}
SCLERA_DARK = 0.55            # limbal ring darkens the iris by up to this much


# The alpha channel of a mask file never reaches 0: the engine's PNG import may recolour pixels whose alpha is exactly 0 (to hide
# fringes), which would wreck the colour channels of a mask. Files store ALPHA_FLOOR + a * (1 - ALPHA_FLOOR); the material decodes.
ALPHA_FLOOR = 1.0 / 255.0


def encode_alpha(m):
    m = np.array(m, np.float32, copy=True); m[..., 3] = ALPHA_FLOOR + np.clip(m[..., 3], 0, 1) * (1 - ALPHA_FLOOR); return m


def decode_alpha(m):
    m = np.array(m, np.float32, copy=True); m[..., 3] = np.clip((m[..., 3] - ALPHA_FLOOR) / (1 - ALPHA_FLOOR), 0, 1); return m


def skin(skin_id):
    for s in SKINS:
        if s["id"] == skin_id: return s
    raise KeyError("no skin %r (have %s)" % (skin_id, [s["id"] for s in SKINS]))


def _c(v): return np.asarray(v, np.float32)


def _mix(a, b, t):
    t = np.asarray(t, np.float32)[..., None] if np.ndim(t) else np.float32(t)
    return a * (1 - t) + b * t


def compose_skin(s, a, b, glow=0.0):
    """skin_a, skin_b (h, w, 4) -> colour (h, w, 3), roughness, metallic, emission (h, w, 3) at the glow level (0 rest, 1 fire)"""
    cav, tone, edge, scar = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    belly, rim, crack, gzone = b[..., 0], b[..., 1], b[..., 2], b[..., 3]
    col = _mix(_c(s["scale"]), _c(s["tone"]), tone)
    col = _mix(col, _c(s["belly"]), belly)
    col = _mix(col, _c(s["rim"]), rim * s["rim_amount"] * 0.55)
    col = _mix(col, _c(s["edge"]), edge * 0.85)
    groove = _mix(_c(s["groove"]), _c(s["rim"]), np.clip(rim + s["groove_rim"], 0, 1) * s["rim_amount"])
    col = _mix(col, groove, cav * 0.85)
    col = _mix(col, _c(s["scar"]), scar * 0.8)
    col = _mix(col, _c(s["crack"]), crack * s["crack_amount"])
    rough = s["rough_scale"] + (s["rough_belly"] - s["rough_scale"]) * belly - 0.12 * edge + 0.15 * scar + 0.1 * cav
    metal = s["edge_metal"] * edge * (1 - cav)
    emit = _c(s["glow"]) * (glow * gzone * (0.25 + 0.75 * cav))[..., None] \
        + _c(s["crack_glow"]) * (crack * s["crack_amount"] * (0.35 + 0.65 * glow))[..., None]
    return np.clip(col, 0, 1), np.clip(rough, 0.05, 1), np.clip(metal, 0, 1), emit


def compose_horn(s, a):
    along, rings, wear, ao = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    col = _mix(_c(s["horn_base"]), _c(s["horn_tip"]), np.clip(along, 0, 1) ** 0.8)
    col = col * (1 - 0.35 * rings)[..., None]
    col = _mix(col, np.clip(_c(s["horn_tip"]) * 1.1, 0, 1), wear * 0.5)
    col = col * (0.45 + 0.55 * ao)[..., None]
    rough = 0.55 - 0.25 * along + 0.15 * rings
    return np.clip(col, 0, 1), np.clip(rough, 0.05, 1)


def compose_membrane(s, a):
    """colour, roughness and the colour that shines through (scaled by thinness)"""
    vein, thin, tear, mottle = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    col = _mix(_c(s["membrane"]), _c(s["vein"]), vein)
    col = col * (0.8 + 0.4 * mottle)[..., None]
    col = _mix(col, _c(s["scar"]), tear * 0.6)
    light = _c(s["membrane_light"]) * (thin * (1 - 0.7 * vein) * (1 - 0.5 * tear))[..., None]
    return np.clip(col, 0, 1), np.clip(0.6 - 0.1 * vein + 0.1 * tear, 0.05, 1), np.clip(light, 0, 1)


def compose_eye(s, e):
    fib, pupil, limb = e[..., 0], e[..., 1], e[..., 2]
    col = _c(s["eye"]) * (0.55 + 0.6 * fib)[..., None] * (1 - SCLERA_DARK * limb)[..., None]
    col = _mix(col, _c(PUPIL), pupil)
    return np.clip(col, 0, 1)


def compose_saddle(a):
    """the saddle is the same on every skin: colour, roughness, metallic"""
    wear, ao, grain, part = a[..., 0], a[..., 1], a[..., 2], a[..., 3]
    S = {k: _c(v) for k, v in SADDLE.items()}
    pad, seat, strap, metal = [np.clip(1 - np.abs(part * 3 - k), 0, 1) for k in range(4)]
    base = S["pad"] * pad[..., None] + S["leather"] * seat[..., None] + S["strap"] * strap[..., None]
    leather = _mix(base, S["worn"], wear * 0.8) * (0.85 + 0.3 * grain)[..., None]
    bronze = _mix(S["bronze"], S["patina"], (1 - ao) * 0.9 + 0.1 * grain)
    bronze = _mix(bronze, S["bronze"] * 1.3, wear * 0.6)
    col = _mix(leather, bronze, metal) * (0.5 + 0.5 * ao)[..., None]
    rough = (0.62 - 0.25 * wear) * (1 - metal) + (0.38 - 0.2 * wear + 0.3 * (1 - ao)) * metal
    return np.clip(col, 0, 1), np.clip(rough, 0.05, 1), np.clip(metal * (1 - 0.7 * (1 - ao)), 0, 1)
