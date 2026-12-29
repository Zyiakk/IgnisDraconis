"""Stage 2: the animation assets for BPGen. The dragon's sequences (tools/blender/id_anims.py -> build/ignisdraconis/anim/) on its own
skeleton, the blend space over the speed (anims.BS_SAMPLES), ABP_ID_Dragon (BPGen animplayer: blend space -> DefaultSlot -> the
Breathe overlay made additive), the montages AM_ID_TurnL / AM_ID_TurnR (one looping section) and AM_ID_Kneel (Down -> Hold loop, Up);
Jodi's riding sequences (tools/blender/id_jodi.py -> build/ignisdraconis/jodi/) on Female_Skeleton and their montages in DefaultSlot
(Ride loops). Order in the manifest: sequences -> blend space -> animplayer -> montages."""
import hashlib, os
from bpdsl import animimport, blendspace1d, animplayer, montage, section, segment, notify
from ignisdraconis import names, anims as A, riding as RD
import id_bp_post

ANIM_REL = os.path.join("..", "build", "ignisdraconis", "anim")      # relative to assets/
JODI_REL = os.path.join("..", "build", "ignisdraconis", "jodi")


def _fbx(rel, name): return os.path.join(rel, name + ".fbx")


def _sha(assets_dir, rel):
    p = os.path.join(assets_dir, rel)
    if not os.path.exists(p): return None
    with open(p, "rb") as f: return hashlib.sha1(f.read()).hexdigest()


def assets(assets_dir):
    out = []
    snd = A.sound_notifies()                    # stage 7: the own sounds on the sequences
    play = lambda t, sound, vol, pitch: notify(t, cls="/Script/Engine.AnimNotify_PlaySound",
                                               values={"Sound": names.obj(names.sw(sound)), "VolumeMultiplier": vol, "PitchMultiplier": pitch})
    for n in A.SEQS:
        r = _fbx(ANIM_REL, n)
        out.append(animimport(names.seq(n), names.SKELETON, r, fbx_sha1=_sha(assets_dir, r), notifies=[play(*e) for e in snd.get(n, ())]))
    lo, hi, grid = A.BS_AXIS[1:]
    out.append(blendspace1d(names.BLENDSPACE, names.SKELETON, names.VAR_SPEED, lo, hi, grid,
                            [(names.seq(n), v) for n, v in A.BS_SAMPLES], smoothing=0.25))
    lo, hi, grid = A.AIR_AXIS[1:]                      # stage 3: the air loops; the animplayer blends them in by Air
    out.append(blendspace1d(names.AIR_BLENDSPACE, names.SKELETON, names.VAR_AIRPOSE, lo, hi, grid,
                            [(names.seq(n), v) for n, v in A.AIR_SAMPLES], smoothing=0.4))
    out.append(animplayer(names.ABP, names.SKELETON, names.BLENDSPACE, names.seq(A.OVERLAY), speed_var=names.VAR_SPEED,
                          alpha_var=names.VAR_OVERLAY, slot=A.SLOT, add_slot=True, make_overlay_additive=True,
                          air_blendspace=names.AIR_BLENDSPACE, air_speed_var=names.VAR_AIRPOSE, air_var=names.VAR_AIR))
    for m, s in A.MONTAGES.items():
        out.append(montage(names.seq(m), names.SKELETON, A.SLOT, [segment(names.seq(s), length=A.SEQS[s])],
                           sections=[section("Loop", 0.0, next="Loop")], blend_in=0.3, blend_out=0.3))
    out.append(id_bp_post.post_abp())          # the post-process ABP (scripts/link_post.py hangs it on the mesh after BPGen)
    segs, secs, t = [], [], 0.0
    for sec, s, nxt in A.KNEEL_SECTIONS:
        segs.append(segment(names.seq(s), length=A.SEQS[s])); secs.append(section(sec, t, next=nxt)); t += A.SEQS[s]
    out.append(montage(names.seq(A.KNEEL_MONTAGE), names.SKELETON, A.SLOT, segs, sections=secs, blend_in=0.25, blend_out=0.4))
    for m, sq in ((A.TAKEOFF_MONTAGE, "A_ID_TakeOff"), (A.LAND_MONTAGE, "A_ID_Land"), *A.MELEE_MONTAGES.items()):    # stage 3: once, blended into air / ground
        out.append(montage(names.seq(m), names.SKELETON, A.SLOT, [segment(names.seq(sq), length=A.SEQS[sq])],
                           sections=[section("Default", 0.0)], blend_in=0.2, blend_out=0.35))
    for n in RD.SEQS:
        r = _fbx(JODI_REL, n); out.append(animimport(names.jodi_seq(n), RD.SKELETON, r, fbx_sha1=_sha(assets_dir, r)))
    for m, s in RD.MONTAGES.items():
        loop = m in RD.LOOPS
        out.append(montage(names.jodi_seq(m), RD.SKELETON, RD.SLOT, [segment(names.jodi_seq(s), length=RD.SEQS[s])],
                           sections=[section("Loop" if loop else "Default", 0.0, next="Loop" if loop else None)],
                           blend_in=0.2, blend_out=RD.BLEND_OUT.get(m, 0.25)))
    return out
