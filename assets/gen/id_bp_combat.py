"""Stage 4: fighting while ridden (scripts/ignisdraconis/combat.py: the rule and its numbers; fire.py: the breath's). In BP_ID_Dragon:
  Combat Tick  every tick while she rides (Phase RIDE): the left mouse breathes fire (not while taking off or landing), the ember
               drains and refills, the right mouse starts a melee attack on the ground (Melee Start), the attack's hit at its time
               (Melee Hit), the ember bar (W_ID_Ember) in the viewport
  Breath       every fire.FIRE_GAP s of breathing: aim (jaw, the camera's look), blocked by a friend in the cone, else the figures in
               the cone burn (Got Hurt, Ignite of BP_ID_Fire) and a fire patch where the cone meets the ground; the flames (the
               game's flame jet, fire.JET_COUNT along the breath, on the component Breath) on
  Flames Off   jets, sound and light out
  Melee Start  the attack by the nearest enemy's place (combat.choose), its montage
  Melee Hit    every enemy within HIT_R of the attack's bone: Got Hurt (share of Health Max), pushed away
Enemies are the game's zombies (Zombie_Base); friends are every other figure but the rider (Jodi, followers)."""
from bpdsl import G, blueprint, fn, param, var, w, K_SYS, K_GS, K_WBL, E_ACTOR, E_USERWIDGET, E_WIDGET, E_BORDER, P_CB
from id_expr import X, num, VEC, E, E_CHAR, E_PC, E_CTRL, E_SKMC, E_ANIMI, E_SCENECOMP, E_MOVE
from ignisdraconis import names, combat as C, fire as V, flight as F
import id_fire as FI

PH_RIDE = 2
CB_PIN, ZB_PIN, FIRE_PIN = "AsCharacter Base", "AsZombie Base", "AsBP ID Fire"
ZOMBIE = FI.N.ZOMBIE_BASE
E_AUDIO, E_POINT = E + "AudioComponent", E + "PointLightComponent"
U_CANVAS = "/Script/UMG.CanvasPanel"
COLOR = "struct:/Script/CoreUObject.LinearColor"
EMBER_HUD = names.ROOT + "/W_ID_Ember"
EMBER_CLASS = names.cls(EMBER_HUD)
ANCHOR, BAR = (0.5, 0.86), (300.0, 10.0)
LIT, DIM = "(R=1.0,G=0.42,B=0.08,A=0.95)", "(R=0.45,G=0.12,B=0.05,A=0.8)"
JET = lambda i: "Jet%d" % i


# ---- the ember bar (copied from DeadBMX's balance bar, W_BMX_Balance)
def _box(name, size, color, pivot_left=False):
    layout = ("(Anchors=(Minimum=(X=%r,Y=%r),Maximum=(X=%r,Y=%r)),Offsets=(Left=0.0,Top=0.0,Right=%r,Bottom=%r),Alignment=(X=0.5,Y=0.5))"
              % (ANCHOR[0], ANCHOR[1], ANCHOR[0], ANCHOR[1], size[0], size[1]))
    props = {"BrushColor": color, "Visibility": "HitTestInvisible"}
    if pivot_left: props["RenderTransformPivot"] = "(X=0.0,Y=0.5)"
    return w(E_BORDER, name, props=props, slot={"LayoutData": layout, "bAutoSize": False})


def ember_hud():
    """W_ID_Ember: a dark bar, the glowing fill scaled to the ember from its left end. Set Ember(E, Tint)."""
    g = G()
    g.get("gf", "Fill"); g.get("gn", "Fill")
    g.call("v2", "/Script/Engine.KismetMathLibrary", "MakeVector2D", inp={"X": "@entry.E", "Y": "1.0"})
    g.call("sc", E_WIDGET, "SetRenderScale", inp={"self": "@gf.Fill", "Scale": "@v2.ReturnValue"})
    g.call("tc", E_BORDER, "SetBrushColor", inp={"self": "@gn.Fill", "InBrushColor": "@entry.Tint"})
    g.chain("entry", "sc", "tc")
    tree = w(U_CANVAS, "Root", props={"Visibility": "HitTestInvisible"},
             children=[_box("Back", (BAR[0] + 4.0, BAR[1] + 4.0), "(R=0.0,G=0.0,B=0.0,A=0.55)"), _box("Fill", BAR, LIT, pivot_left=True)])
    return blueprint(EMBER_HUD, E_USERWIDGET, widget_tree=tree,
                     functions=[fn("Set Ember", [param("E", "float"), param("Tint", COLOR)], graph=g)])


def variables():
    return ([var("Ember", "float", default="1.0"), var("EmberIdle", "float", default="0.0"), var("Breathing", "bool"),
             var("BreathAcc", "float", default="0.0"), var("BeamFrom", VEC), var("BeamDir", VEC), var("BeamEnd", VEC), var("BeamRange", "float", default=repr(V.RANGE)),
             var("BeamFire", "object:" + names.FIRE), var("FireActor", "object:" + names.FIRE), var("Blocked", "bool"),
             var("FireLook", "float", default="0.0"), var("BreathSnd", "object:" + E_AUDIO), var("BreathLight", "object:" + E_POINT),
             var("Melee", "int", default="-1"), var("MeleeT", "float", default="0.0"), var("MeleeHit", "bool"), var("RmbHeld", "bool"),
             var("Best", "float", default="0.0"), var("Choice", "int", default="0"),
             var("EmberHud", "object:" + EMBER_HUD), var("HudShown", "bool")]
            + [var(JET(i), "object:" + FI.NI_COMP) for i in range(V.JET_COUNT)])


def _pc(x): return x.call(K_GS, "GetPlayerController", PlayerIndex="0")
def _mesh(x): return x.var("Mesh", cls=E_CHAR, obj=x.me())
def _yaw(x): return x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=x.me()))
def _down(x, k): return x.and_(x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key=k), x.sees(x.me()))   # only while his camera is the view


def _cb_loop(g, x, tag):
    """(GetAllActorsOfClass Character_Base, its ForEach, the cast, the figure) - chain: all, fe; fe -> cast"""
    all_ = x.nid(tag + "a"); g.call(all_, K_GS, "GetAllActorsOfClass", inp={"ActorClass": names.cls(P_CB)})
    fe = x.nid(tag + "f"); g.foreach(fe, "@%s.OutActors" % all_)
    cc = x.nid(tag + "c"); g.cast(cc, P_CB, "@%s.Array Element" % fe, pure=False, miss="ignore")
    return all_, fe, cc, "@%s.%s" % (cc, CB_PIN)


def _rider(g, x):
    """the rider (Driver, a Character) as Character_Base (the fire's Jodi, the murderer of Got Hurt)"""
    rc = x.nid("rc"); g.cast(rc, P_CB, x.var("Driver"), pure=True); return "@%s.%s" % (rc, CB_PIN)


def _is_zombie(g, x, c):
    zc = x.nid("zc"); g.cast(zc, ZOMBIE, c, pure=True); return "@%s.bSuccess" % zc


def f_fire_manager():
    """the level's BP_ID_Fire: kept once found; found by class, or spawned (as Ragnarok's Fire Manager)"""
    g = G(); x = X(g, "fm")
    have = x.br(FI.valid(x, x.var("FireActor")))
    ga = x.nid("ga"); g.call(ga, K_GS, "GetActorOfClass", inp={"ActorClass": names.cls(names.FIRE)})
    gc = x.nid("gc"); g.cast(gc, names.FIRE, "@%s.ReturnValue" % ga, pure=True)
    found = x.br(FI.valid(x, "@%s.%s" % (gc, FIRE_PIN)))
    sf = x.setv("FireActor", "@%s.%s" % (gc, FIRE_PIN))
    sp = x.nid("sp"); g.n(sp, "spawn", inp={"SpawnTransform": x.m("MakeTransform", Location="(X=0,Y=0,Z=0)", Scale="(X=1,Y=1,Z=1)"),
                                            "Class": names.cls(names.FIRE)})
    spc = x.nid("spc"); g.cast(spc, names.FIRE, "@%s.ReturnValue" % sp, pure=True)
    ss = x.setv("FireActor", "@%s.%s" % (spc, FIRE_PIN))
    r = x.ret(fire=x.var("FireActor"))
    g.chain("entry", have); g.chain(have + ":then", r); g.chain(have + ":else", ga, found)
    g.chain(found + ":then", sf, r); g.chain(found + ":else", sp, ss, r)
    return fn("Fire Manager", outputs=[param("fire", "object:" + names.FIRE)], graph=g)


def f_in_cone():
    """Ragnarok's In Cone: 0 < along <= Range and the distance from the axis <= BEAM_R0 + along x tan(HALF_ANGLE)"""
    import math
    g = G(); x = X(g, "ic")
    d = x.vsub("@entry.Target", "@entry.Muzzle")
    along = x.dot(d, "@entry.Dir")
    off = x.sqrt(x.fmax(x.sub(x.dot(d, d), x.mul(along, along)), 0.0))
    reach = x.add(V.BEAM_R0, x.mul(along, math.tan(math.radians(V.HALF_ANGLE))))
    g.chain("entry", x.ret(yes=x.and_(x.gt(along, 0.0), x.le(along, "@entry.Range"), x.le(off, reach))))
    return fn("In Cone", [param("Muzzle", VEC), param("Dir", VEC), param("Target", VEC), param("Range", "float")], [param("yes", "bool")],
              graph=g, pure=True)


def f_breath():
    g = G(); x = X(g, "bt")
    jodi = _rider(g, x)
    fire = x.self_fn("Fire Manager", out="fire")
    jaw = _mouth(x)
    # ridden: the camera's look, kept within FIRE_YAW of his heading and FIRE_PITCH (the camera can look anywhere, 2026-12-29)
    cr = x.call(E_CTRL, "GetControlRotation", self=_pc(x))
    bri = x.nid("cr"); g.call(bri, "/Script/Engine.KismetMathLibrary", "BreakRotator", inp={"InRot": cr})
    dy = x.m("FClamp", Value=x.m("NormalizeAxis", Angle=x.sub("@%s.Yaw" % bri, _yaw(x))), Min=num(-C.FIRE_YAW), Max=num(C.FIRE_YAW))
    dp = x.m("FClamp", Value=x.m("NormalizeAxis", Angle="@%s.Pitch" % bri), Min=num(C.FIRE_PITCH[0]), Max=num(C.FIRE_PITCH[1]))
    ride_look = x.m("GetForwardVector", InRot=x.m("MakeRotator", Roll="0.0", Pitch=dp, Yaw=x.add(_yaw(x), dy)))
    look = x.vsel(x.var("Mounted"), ride_look, x.var("GuardAim"))
    # the reach: flying RANGE_AIR, else RANGE (fire.py); Flames On lights as many jets
    aim = [x.setv("BeamRange", x.sel(x.eqi(x.var("Fly"), F.GROUND), V.RANGE, V.RANGE_AIR)), x.setv("BeamFrom", jaw), x.setv("BeamDir", look), fire.split(".")[0][1:], x.setv("BeamFire", fire), x.setv("Blocked", "false"),
           # stage 5: who the fire hurts, from the page (BP_ID_Fire's Can Burn reads these)
           x.setv("BurnFollowers", x.var("BurnFollowersS"), cls=names.FIRE, obj=x.var("BeamFire")),
           x.setv("BurnJodi", x.var("BurnJodiS"), cls=names.FIRE, obj=x.var("BeamFire"))]
    # the flames' component at the jaw, along the look
    place = x.do(E_SCENECOMP, "K2_SetWorldLocationAndRotation", self=x.var("Breath"), NewLocation=x.var("BeamFrom"),
                 NewRotation=x.m("MakeRotFromX", X=x.var("BeamDir")), bSweep="false", bTeleport="true")
    inside = lambda c: x.self_fn("In Cone", out="yes", Muzzle=x.var("BeamFrom"), Dir=x.var("BeamDir"), Target=x.loc(c), Range=x.var("BeamRange"))
    # 1: a friend (not the rider, not a zombie, alive) in the cone blocks the breath
    a1, f1, c1, ch1 = _cb_loop(g, x, "b1")
    friend = x.and_(x.not_(x.m("EqualEqual_ObjectObject", A=ch1, B=jodi)), x.not_(_is_zombie(g, x, ch1)),
                    x.gt(x.var("Health", P_CB, ch1), 0.0), inside(ch1))
    bf = x.br(friend)
    # 2: the burning (Can Burn of BP_ID_Fire decides; murderer: the rider)
    a2, f2, c2, ch2 = _cb_loop(g, x, "b2")
    can = x.call(names.FIRE, FI.CAN_BURN, out="yes", self=x.var("BeamFire"), Target=ch2, Jodi=jodi)
    b1 = x.br(x.and_(inside(ch2), can))
    t, hit, res = x.trace(x.var("BeamFrom"), x.loc(ch2), ignore=[jodi])
    hb = x.hit(res)
    b2 = x.br(x.or_(x.not_(hit), x.m("EqualEqual_ObjectObject", A="@%s.HitActor" % hb, B=ch2)))
    dmg = x.mul(V.BEAM_DPS * V.FIRE_GAP, x.div(x.var("DamagePct", names.FIRE, x.var("BeamFire")), 100.0))
    hurt = x.nid("gh"); g.call(hurt, P_CB, "Got Hurt", inp={"self": ch2, "damage": dmg, "murderer": jodi, "force ragdoll": "false", "headshot": "false"})
    ig = x.nid("ig"); g.call(ig, names.FIRE, FI.IGNITE, inp={"self": x.var("BeamFire"), "Target": ch2, "Jodi": jodi})
    # 3: the ground: where the axis meets the world (facing up, no figure), else GROUND_DROP under the cone's end
    se = x.setv("BeamEnd", x.vadd(x.var("BeamFrom"), x.vmul(x.var("BeamDir"), x.var("BeamRange"))))
    t1, hit1, res1 = x.trace(x.var("BeamFrom"), x.var("BeamEnd"), ignore=[jodi])
    h1 = x.hit(res1)
    def ok(h):
        cc = x.nid("gcc"); g.cast(cc, P_CB, "@%s.HitActor" % h, pure=True)
        return x.and_(x.not_("@%s.bSuccess" % cc), x.gt(x.brk("@%s.ImpactNormal" % h)[2], 0.5))
    bh1 = x.br(hit1); ok1 = x.br(ok(h1))
    pp1 = x.nid("pp1"); g.call(pp1, names.FIRE, FI.PLACE, inp={"self": x.var("BeamFire"), "Spot": "@%s.ImpactPoint" % h1, "Jodi": jodi})
    t2, hit2, res2 = x.trace(x.var("BeamEnd"), x.vsub(x.var("BeamEnd"), x.vec(0, 0, V.GROUND_DROP)), ignore=[jodi])
    h2 = x.hit(res2)
    bh2 = x.br(x.and_(hit2, ok(h2)))
    pp2 = x.nid("pp2"); g.call(pp2, names.FIRE, FI.PLACE, inp={"self": x.var("BeamFire"), "Spot": "@%s.ImpactPoint" % h2, "Jodi": jodi})
    flames = x.do_self("Flames On")
    bbl = x.br(x.var("Blocked"))
    g.chain("entry", *aim, place, a1, f1); g.chain(f1, c1, bf); g.chain(bf + ":then", x.setv("Blocked", "true"))
    g.chain(f1 + ":Completed", bbl)
    g.chain(bbl + ":then", x.do_self("Flames Off"))
    g.chain(bbl + ":else", a2, f2); g.chain(f2, c2, b1); g.chain(b1 + ":then", t, b2); g.chain(b2 + ":then", hurt, ig)
    g.chain(f2 + ":Completed", se, t1, bh1); g.chain(bh1 + ":then", ok1); g.chain(ok1 + ":then", pp1, flames); g.chain(ok1 + ":else", flames)
    g.chain(bh1 + ":else", t2, bh2); g.chain(bh2 + ":then", pp2, flames); g.chain(bh2 + ":else", flames)
    return fn("Breathe Fire", graph=g)


def f_flames_on():
    """the jets made once (the game's flame jet attached to Breath, JET_STEP apart along it, JET_SCALE), sound and light once; all on"""
    g = G(); x = X(g, "fo")
    steps = []
    for i in range(V.JET_COUNT):
        have = x.br(FI.valid(x, x.var(JET(i))))
        ld, lc, sys_ = FI.load(x, FI.N.FX_FLAME, FI.NI_SYSTEM, "AsNiagara System")
        sp = x.do(FI.NI_LIB, "SpawnSystemAttached", SystemTemplate=sys_, AttachToComponent=x.var("Breath"), AttachPointName="None",
                  Location=x.vec(V.JET_STEP * i - V.JET_BACK, 0.0, 0.0), Rotation=x.rot(0.0), LocationType="KeepRelativeOffset", bAutoDestroy="false",
                  bAutoActivate="true", PoolingMethod="None", bPreCullCheck="false")
        sv = x.setv(JET(i), "@%s.ReturnValue" % sp)
        sc = x.do(E_SCENECOMP, "SetRelativeScale3D", self=x.var(JET(i)), NewScale3D=x.vec(V.JET_SCALE, V.JET_SCALE, V.JET_SCALE))
        noscale = x.do(FI.NI_COMP, "SetAllowScalability", self=x.var(JET(i)), bAllow="false")
        # this jet within the breath's reach: on, else off
        inr = x.br(x.lt(i * V.JET_STEP, x.sub(x.var("BeamRange"), V.JET_TAIL)))
        act = x.do(E + "ActorComponent", "Activate", self=x.var(JET(i)), bReset="false")
        off = x.do(E + "ActorComponent", "Deactivate", self=x.var(JET(i)))
        steps.append((have, [ld, lc, sp, sv, sc, noscale], inr, act, off))
    # sound and light (once), then shown
    hs = x.br(FI.valid(x, x.var("BreathSnd")))
    ld, lc, snd = FI.load(x, names.obj(names.sw("fire")), FI.E_SOUNDBASE, "AsSound Base")      # stage 7: the own fire roar
    ss = x.do(K_GS, "SpawnSoundAttached", Sound=snd, AttachToComponent=x.var("Breath"), AttachPointName="None", Location="(X=0,Y=0,Z=0)",
              Rotation=x.rot(0.0), LocationType="KeepRelativeOffset", bStopWhenAttachedToDestroyed="true", VolumeMultiplier="1.4",
              PitchMultiplier="0.7", StartTime="0.0", bAutoDestroy="false")
    sso = x.setv("BreathSnd", "@%s.ReturnValue" % ss)
    playing = x.br(x.call(E_AUDIO, "IsPlaying", self=x.var("BreathSnd")))
    play = x.do(E_AUDIO, "Play", self=x.var("BreathSnd"), StartTime="0.0")
    hl = x.br(FI.valid(x, x.var("BreathLight")))
    lights = FI.add_light(x, x.me(), "BreathLight") + [
        x.do(E_SCENECOMP, "K2_AttachToComponent", self=x.var("BreathLight"), Parent=x.var("Breath"), SocketName="None",
             LocationRule="SnapToTarget", RotationRule="SnapToTarget", ScaleRule="KeepWorld", bWeldSimulatedBodies="false"),
        x.do(E_SCENECOMP, "K2_SetRelativeLocation", self=x.var("BreathLight"), NewLocation=x.vec(V.JET_STEP * 2, 0.0, 0.0), bSweep="false",
             bTeleport="true")] + FI.light_setup(x, x.var("BreathLight"), V.LIGHT_JAW)
    vis = x.do(E_SCENECOMP, "SetVisibility", self=x.var("BreathLight"), bNewVisibility="true", bPropagateToChildren="false")
    flick = FI.flicker_step(x, x.var("BreathLight"), V.LIGHT_JAW)
    # chain the jets one after the other
    g.chain("entry", steps[0][0])
    for i, (have, make, inr, act, off) in enumerate(steps):
        nxt = steps[i + 1][0] if i + 1 < len(steps) else hs
        g.chain(have + ":then", inr)
        g.chain(have + ":else", *make, inr); g.chain(make[1] + ":CastFailed", nxt)
        g.chain(inr + ":then", act, nxt); g.chain(inr + ":else", off, nxt)
    g.chain(hs + ":else", ld, lc, ss, sso, hl); g.chain(lc + ":CastFailed", hl)
    g.chain(hs + ":then", playing); g.chain(playing + ":else", play, hl); g.chain(playing + ":then", hl)
    g.chain(hl + ":else", *lights, vis, flick); g.chain(hl + ":then", vis, flick)
    return fn("Flames On", graph=g)


def f_flames_off():
    g = G(); x = X(g, "ff")
    pairs = [(x.br(FI.valid(x, x.var(JET(i)))), [x.do(E + "ActorComponent", "Deactivate", self=x.var(JET(i)))]) for i in range(V.JET_COUNT)]
    pairs.append((x.br(FI.valid(x, x.var("BreathSnd"))), [x.do(E_AUDIO, "FadeOut", self=x.var("BreathSnd"), FadeOutDuration="0.4",
                                                                FadeVolumeLevel="0.0")]))
    pairs.append((x.br(FI.valid(x, x.var("BreathLight"))), [x.do(E_SCENECOMP, "SetVisibility", self=x.var("BreathLight"),
                                                                    bNewVisibility="false", bPropagateToChildren="false")]))
    FI.chain_pairs(g, "entry", pairs, x.setv("Breathing", "false"))
    return fn("Flames Off", graph=g)


def f_melee_start():
    """the nearest zombie in reach by its angle to his heading (combat.choose; none: Bite), the attack's montage"""
    g = G(); x = X(g, "ms")
    me = x.loc()
    a, fe, cc, c = _cb_loop(g, x, "m")
    ang = x.m("NormalizeAxis", Angle=x.sub(x.yaw_to(me, x.loc(c)), _yaw(x)))
    d = x.div(x.dist2d(me, x.loc(c)), 100.0)
    ab = x.abs_(ang)
    cls = x.seli(x.le(ab, C.FRONT), x.seli(x.le(d, C.BITE_R), 0, -1),
                 x.seli(x.le(ab, C.SIDE), x.seli(x.le(d, C.CLAW_R), x.seli(x.lt(ang, 0.0), 1, 2), -1), x.seli(x.le(d, C.TAIL_R), x.seli(x.lt(ang, 0.0), 3, 4), -1)))
    take = x.br(x.and_(_is_zombie(g, x, c), x.gt(x.var("Health", P_CB, c), 0.0), x.gei(cls, 0), x.lt(d, x.var("Best"))))
    pick = [x.setv("Best", d), x.setv("Choice", cls)]
    anim = x.call(E_SKMC, "GetAnimInstance", self=_mesh(x))
    plays = []
    for i, m in enumerate(C.MELEE):
        b = x.br(x.eqi(x.var("Choice"), i))
        p = x.do(E_ANIMI, "Montage_Play", self=anim, MontageToPlay=names.obj(names.seq("AM_ID_" + m)), InPlayRate="1.0",
                 ReturnValueType="MontageLength", InTimeToStartMontageAt="0.0", bStopAllMontages="true")
        plays.append((b, p))
    start = [x.setv("Melee", x.var("Choice")), x.setv("MeleeT", 0.0), x.setv("MeleeHit", "false"),
             x.do(E_MOVE, "StopMovementImmediately", self=x.var("CharacterMovement", cls=E_CHAR, obj=x.me()))]
    g.chain("entry", x.setv("Best", 1.0e6), x.setv("Choice", 0), a, fe); g.chain(fe, cc, take); g.chain(take + ":then", *pick)
    g.chain(fe + ":Completed", plays[0][0])
    for i, (b, p) in enumerate(plays):
        nxt = plays[i + 1][0] if i + 1 < len(plays) else start[0]
        g.chain(b + ":then", p, start[0]); g.chain(b + ":else", nxt)
    g.chain(*start)
    return fn("Melee Start", graph=g)


def f_melee_hit():
    """every zombie within the attack's HIT_R of its bone: Got Hurt (DAMAGE x Health Max, at least DAMAGE_MIN), pushed away"""
    g = G(); x = X(g, "mh")
    m = lambda d: [x.sel(x.eqi(x.var("Melee"), i), d[n], 0.0) for i, n in enumerate(C.MELEE)]
    pick = lambda d: _sum(x, m(d))
    bone_at = lambda: x.vsel(x.eqi(x.var("Melee"), 0), _sock(x, C.HIT_AT["Bite"]),
                             x.vsel(x.eqi(x.var("Melee"), 1), _sock(x, C.HIT_AT["ClawL"]),
                                    x.vsel(x.eqi(x.var("Melee"), 2), _sock(x, C.HIT_AT["ClawR"]), _sock(x, C.HIT_AT["TailWhipR"]))))
    a, fe, cc, c = _cb_loop(g, x, "h")
    near = x.le(x.dist(bone_at(), x.loc(c)), x.mul(pick(C.HIT_R), 100.0))
    b = x.br(x.and_(_is_zombie(g, x, c), x.gt(x.var("Health", P_CB, c), 0.0), near))
    dmg = x.fmax(x.mul(x.var("Health Max", P_CB, c), pick(C.DAMAGE)), C.DAMAGE_MIN)
    rag = x.or_(*[x.and_(x.eqi(x.var("Melee"), i), "true" if C.RAGDOLL[n] else "false") for i, n in enumerate(C.MELEE)])
    hurt = x.nid("gh"); g.call(hurt, P_CB, "Got Hurt", inp={"self": c, "damage": dmg, "murderer": _rider(g, x), "force ragdoll": rag,
                                                         "headshot": "false"})
    away = x.normal(x.vsub(x.loc(c), x.loc()))
    push = x.vadd(x.vmul(x.m("Vector_Normal2D", A=away, Tolerance="0.0001"), C.PUSH * 100.0), x.vec(0.0, 0.0, C.PUSH_UP * 100.0))
    launch = x.do(E_CHAR, "LaunchCharacter", self=c, LaunchVelocity=push, bXYOverride="true", bZOverride="true")
    g.chain("entry", a, fe); g.chain(fe, cc, b); g.chain(b + ":then", hurt, launch)
    return fn("Strike", graph=g)


def _sock(x, bone): return x.call(E_SCENECOMP, "GetSocketLocation", self=_mesh(x), InSocketName=bone)


def _mouth(x):
    """where the breath starts: in the mouth, from the head's sockets head and jaw hinge (combat.MOUTH_ALONG / MOUTH_UP)"""
    h, j = _sock(x, "head"), _sock(x, C.FIRE_SOCKET)
    hj = x.vsub(j, h)
    d = x.normal(hj)
    side = x.normal(x.m("Cross_VectorVector", A=d, B=x.call(E_SCENECOMP, "GetUpVector", self=_mesh(x))))
    n = x.m("Cross_VectorVector", A=side, B=d)
    ln = x.m("VSize", A=hj)
    return x.vadd(h, x.vadd(x.vmul(d, x.mul(ln, C.MOUTH_ALONG)), x.vmul(n, x.mul(ln, C.MOUTH_UP))))


def _sum(x, vals):
    out = vals[0]
    for v in vals[1:]: out = x.add(out, v)
    return out


def f_combat_tick():
    g = G(); x = X(g, "ct"); dt = "@entry.DT"
    ridden = x.and_(x.var("Mounted"), x.eqi(x.var("Phase"), PH_RIDE))
    can_fly_fire = x.or_(x.eqi(x.var("Fly"), F.GROUND), x.eqi(x.var("Fly"), F.AIR))
    lmb = _down(x, "LeftMouseButton")
    guard = x.and_(x.not_(x.var("Mounted")), x.var("GuardFire"))          # stage 5: the guard breathes at its target
    want = x.and_(x.or_(x.and_(ridden, lmb), guard), can_fly_fire, x.lti(x.var("Melee"), 0),
                  x.or_(x.var("Breathing"), x.ge(x.var("Ember"), C.EMBER_MIN)), x.gt(x.var("Ember"), 0.0))
    bw = x.br(want)
    # breathing: ember drains, a breath step every FIRE_GAP
    on = [x.setv("Breathing", "true"), x.setv("EmberIdle", 0.0),
          x.setv("Ember", x.fmax(x.sub(x.var("Ember"), x.div(dt, C.EMBER_EMPTY)), 0.0)),
          x.setv("BreathAcc", x.add(x.var("BreathAcc"), dt))]
    bstep = x.br(x.ge(x.var("BreathAcc"), V.FIRE_GAP))
    step = [x.setv("BreathAcc", 0.0), x.do_self("Breathe Fire")]
    # not breathing: off once, the ember refills after EMBER_WAIT
    boff = x.br(x.var("Breathing"))
    idle = [x.setv("BreathAcc", V.FIRE_GAP), x.setv("EmberIdle", x.add(x.var("EmberIdle"), dt))]
    bfill = x.br(x.ge(x.var("EmberIdle"), C.EMBER_WAIT))
    fill = x.setv("Ember", x.fmin(x.add(x.var("Ember"), x.div(dt, C.EMBER_FILL)), 1.0))
    # the post-process's fire look (jaw open, neck to the look), eased
    look = x.setv("FireLook", x.m("FInterpTo", Current=x.var("FireLook"), Target=x.sel(x.and_(x.var("Breathing"), x.not_(x.var("Blocked"))), 1.0, 0.0),
                                  DeltaTime=dt, InterpSpeed="8.0"))
    # melee: a fresh right click on the ground, nothing running
    rmb = _down(x, "RightMouseButton")
    click = x.or_(x.and_(ridden, rmb, x.not_(x.var("RmbHeld"))), x.and_(x.not_(x.var("Mounted")), x.var("GuardMelee")))
    bm = x.br(x.and_(click, x.lti(x.var("Melee"), 0), x.eqi(x.var("Fly"), F.GROUND), x.not_(x.var("Breathing"))))
    held = x.setv("RmbHeld", rmb)
    brun = x.br(x.gei(x.var("Melee"), 0))
    tick = x.setv("MeleeT", x.add(x.var("MeleeT"), dt))
    hit_t = _sum(x, [x.sel(x.eqi(x.var("Melee"), i), C.HIT[n], 0.0) for i, n in enumerate(C.MELEE)])
    len_t = _sum(x, [x.sel(x.eqi(x.var("Melee"), i), C.LENGTH[n] + C.COOLDOWN, 0.0) for i, n in enumerate(C.MELEE)])
    bhit = x.br(x.and_(x.ge(x.var("MeleeT"), hit_t), x.not_(x.var("MeleeHit"))))
    bend = x.br(x.ge(x.var("MeleeT"), len_t))
    hud = x.do_self("Show Ember")
    g.chain("entry", bw)
    g.chain(bw + ":then", *on, bstep); g.chain(bstep + ":then", *step, look); g.chain(bstep + ":else", look)
    g.chain(bw + ":else", boff); g.chain(boff + ":then", x.do_self("Flames Off"), idle[0]); g.chain(boff + ":else", idle[0])
    g.chain(idle[0], idle[1], bfill); g.chain(bfill + ":then", fill, look); g.chain(bfill + ":else", look)
    g.chain(look, bm); g.chain(bm + ":then", x.do_self("Melee Start"), x.setv("GuardMelee", "false"), held); g.chain(bm + ":else", held)
    g.chain(held, brun); g.chain(brun + ":then", tick, bhit); g.chain(brun + ":else", hud)
    g.chain(bhit + ":then", x.do_self("Strike"), x.setv("MeleeHit", "true"), bend); g.chain(bhit + ":else", bend)
    g.chain(bend + ":then", x.setv("Melee", -1), hud); g.chain(bend + ":else", hud)
    return fn("Combat Tick", [param("DT", "float")], graph=g)


def f_ember_hud():
    """W_ID_Ember in the viewport while she rides (made once): the fill at the ember, dim below EMBER_MIN; else off"""
    g = G(); x = X(g, "eh"); v = x.var
    show = x.br(x.and_(v("Mounted"), x.eqi(v("Phase"), PH_RIDE)))
    bv = x.br(FI.valid(x, v("EmberHud")))
    g.call("eh_cr", K_WBL, "Create", inp={"WidgetType": EMBER_CLASS, "OwningPlayer": _pc(x)})
    g.cast("eh_cw", EMBER_HUD, "@eh_cr.ReturnValue", pure=False, miss="ignore")
    bsh = x.br(x.and_(x.not_(v("HudShown")), FI.valid(x, v("EmberHud"))))
    tint = x.m("SelectColor", A=LIT, B=DIM, bPickA=x.ge(v("Ember"), C.EMBER_MIN))
    st = x.do(EMBER_CLASS, "Set Ember", self=v("EmberHud"), E=v("Ember"), Tint=tint)
    bset = x.br(FI.valid(x, v("EmberHud")))
    boff = x.br(x.and_(v("HudShown"), FI.valid(x, v("EmberHud"))))
    g.chain("entry", show)
    g.chain(show + ":then", bv)
    g.chain(bv + ":else", "eh_cr", "eh_cw", x.setv("EmberHud", "@eh_cw.AsW ID Ember"), bsh); g.chain(bv + ":then", bsh)
    g.chain(bsh + ":then", x.do(E_USERWIDGET, "AddToViewport", self=v("EmberHud"), ZOrder="900"), x.setv("HudShown", "true"), bset)
    g.chain(bsh + ":else", bset); g.chain(bset + ":then", st)
    g.chain(show + ":else", boff); g.chain(boff + ":then", x.do(E_WIDGET, "RemoveFromParent", self=v("EmberHud")), x.setv("HudShown", "false"))
    return fn("Show Ember", graph=g)


def functions():
    return [f_fire_manager(), f_in_cone(), f_breath(), f_flames_on(), f_flames_off(), f_melee_start(), f_melee_hit(), f_combat_tick(),
            f_ember_hud()]
