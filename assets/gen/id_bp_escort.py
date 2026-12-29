"""Stage 6: a follower's own dragon (AltUI's AltUI_Vehicles / BPI_AltUIVehicle, AltUI's mod
interface "Your vehicle for followers"; the escort pattern of an earlier vehicle mod, rebuilt for the dragon). An escort is a
BP_ID_Dragon that AltUI spawned for a follower (Escort): never Mounted, its pilot (Pilot, a follower with Jodi's skeleton) sits on
spine_03 in Jodi's ride pose, nothing here touches the player's controller, view, input or HUD; no damage (DamageOn false), the
guard as Jodi's dragon when it stands; the use box off (Jodi cannot board it).
  Seat Escort(Who)   the pilot onto the seat (as Board without controller, camera and kneeling), Ride loop; then it follows
  Unseat Escort      the pilot down at the exit point (left side, on the ground), her movement and collision back
  Escort Step(DT)    every tick of an escort: the place in the wedge (FollowGoal: target + Offset turned by the target's yaw), the
                     target's speed (smoothed), FollowSpeed; a target on the ground: it lands at its place (Fly In's approach) and
                     lifts again when the place moves away or the target flies; arriving / landing for Disembark: seats / unseats
                     once it stands
Interface: Summon(Pilot) -> Accepted (it flies in beside the pilot, seats him when landed; state 0 meanwhile), Follow, Disembark
(lands where it is, sets the pilot down: state 3), Board (parked: near -> seated at once, else it flies to him), Dismiss (pilot down
first, then it leaves and destroys itself: Go Far), State -> EscState. EndPlay sets a seated pilot down."""
from bpdsl import G, fn, param, var, K_SYS, K_GS, E_ACTOR, P_CB
from id_expr import X, num, VEC, E, E_CHAR, E_CMC, E_MOVE, E_PAWN, E_PRIM, E_SCENECOMP, E_SKMC, E_ANIMI
from ignisdraconis import names, dragon as S, flight as F, riding as RD
import vehicles as vh

ES_NONE, ES_ARRIVE, ES_LAND, ES_FOLLOW = 0, 1, 2, 3
SEAT_BONE = "spine_03"
CM = 100.0
RIDE = names.jodi_seq("AM_ID_Jodi_Ride")


def variables():
    return [var("Escort", "bool"), var("Pilot", "object:" + E_CHAR), var("PilotIn", "bool"), var("EscState", "int", default=str(vh.ST_ARRIVING)),
            var("EscStage", "int", default=str(ES_NONE)), var("FollowTarget", "object:" + E_ACTOR), var("FollowOffset", VEC),
            var("FollowGoal", VEC), var("FollowSpeed", "float", default="0.0"), var("FollowYaw", "float", default="0.0"),
            var("FollowLast", VEC), var("FollowTV", "float", default="0.0"), var("TargetDown", "bool")]


def _cmc(x, who): return x.var("CharacterMovement", cls=E_CHAR, obj=who)
def _valid(x, o): return x.call(K_SYS, "IsValid", Object=o)
def _yaw(x, a): return x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=a))


def _seat_tf(x, who):
    rl = x.var("RelativeLocation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    rr = x.var("RelativeRotation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    return x.m("InvertTransform", T=x.m("MakeTransform", Location=rl, Rotation=rr, Scale="1.0,1.0,1.0"))


def _anim(x, who): return x.call(E_SKMC, "GetAnimInstance", self=x.var("Mesh", cls=E_CHAR, obj=who))


def f_seat_escort():
    g = G(); x = X(g, "se"); who = "@entry.Who"
    g.chain("entry", x.setv("Pilot", who), x.do_self("Fit Rider", Who=who),
            x.do(E_MOVE, "StopMovementImmediately", self=_cmc(x, who)), x.do(E_CMC, "DisableMovement", self=_cmc(x, who)),
            x.do(E_ACTOR, "SetActorEnableCollision", self=who, bNewActorEnableCollision="false"),
            x.do(E_ACTOR, "K2_AttachToComponent", self=who, Parent=x.var("Seat"), SocketName="None", LocationRule="KeepWorld",
                 RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies="false"),
            x.do(E_ACTOR, "K2_SetActorRelativeTransform", self=who, NewRelativeTransform=_seat_tf(x, who), bSweep="false", bTeleport="true"),
            x.do(E_ACTOR, "K2_AttachToComponent", self=who, Parent=x.var("Mesh", cls=E_CHAR, obj=x.me()), SocketName=SEAT_BONE,
                 LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies="false"),
            x.do(E_ANIMI, "Montage_Play", self=_anim(x, who), MontageToPlay=names.obj(RIDE), InPlayRate="1.0", ReturnValueType="MontageLength",
                 InTimeToStartMontageAt="0.0", bStopAllMontages="true"),
            x.setv("PilotIn", "true"), x.setv("EscState", vh.ST_FOLLOWING), x.setv("EscStage", ES_FOLLOW))
    return fn("Seat Escort", [param("Who", "object:" + E_CHAR)], graph=g)


def f_unseat_escort():
    """the pilot down at dragon.EXIT (left side; on the ground when he stands, else the ground under that point), on her feet"""
    g = G(); x = X(g, "ue"); who = lambda: x.var("Pilot")
    bv = x.br(x.and_(x.var("PilotIn"), _valid(x, who())))
    ex, ey, ez = S.cm(S.EXIT)
    side = x.m("TransformLocation", T=x.call(E_SCENECOMP, "K2_GetComponentToWorld", self=x.var("Body")), Location=x.vec(ex, ey, ez))
    t, hit, res = x.trace(x.up(side, 300.0), x.up(side, -5000.0), ignore=[who()])
    spot = x.vsel(hit, "@%s.ImpactPoint" % x.hit(res), side)
    hh = x.call(E + "CapsuleComponent", "GetScaledCapsuleHalfHeight", self=x.var("CapsuleComponent", cls=E_CHAR, obj=who()))
    g.chain("entry", bv)
    g.chain(bv + ":then", t,
            x.do(E_ANIMI, "Montage_Stop", self=_anim(x, who()), InBlendOutTime="0.2", Montage=names.obj(RIDE)),
            x.do(E_ACTOR, "K2_DetachFromActor", self=who(), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld"),
            x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=who(), NewLocation=x.up(spot, x.add(hh, 3.0)),
                 NewRotation=x.rot(_yaw(x, x.me())), bSweep="false", bTeleport="true"),
            x.do(E_ACTOR, "SetActorEnableCollision", self=who(), bNewActorEnableCollision="true"),
            x.do(E_CMC, "SetMovementMode", self=_cmc(x, who()), NewMovementMode="MOVE_Falling", NewCustomMode="0"),
            x.setv("PilotIn", "false"))
    return fn("Unseat Escort", graph=g)


def f_escort_step():
    g = G(); x = X(g, "es"); dt = "@entry.DT"; v = x.var
    tgt = lambda: v("FollowTarget")
    tyaw = _yaw(x, tgt())
    off = x.m("GreaterGreater_VectorRotator", A=v("FollowOffset"), B=x.rot(tyaw))
    # the target stands when it is Jodi on foot (a Character attached to nothing) or Jodi's dragon on the ground
    dc = x.nid("dc"); g.cast(dc, names.DRAGON, tgt(), pure=True)
    dragon_down = x.and_("@%s.bSuccess" % dc, x.eqi(x.var("Fly", cls=names.DRAGON, obj="@%s.AsBP ID Dragon" % dc), F.GROUND))
    cc = x.nid("cc"); g.cast(cc, E_CHAR, tgt(), pure=True)
    on_foot = x.and_("@%s.bSuccess" % cc, x.not_(_valid(x, x.call(E_ACTOR, "GetAttachParentActor", self=tgt()))))
    down = x.or_(dragon_down, on_foot)
    tloc = x.loc(tgt())
    goal = x.vadd(x.vadd(tloc, off), x.vec(0.0, 0.0, x.sel(down, F.FOLLOW_UP * CM, 0.0)))   # over a standing target: FOLLOW_UP higher
    sp = x.div(x.dist(tloc, v("FollowLast")), x.fmax(dt, 0.001))
    lag = x.dist(x.loc(), v("FollowGoal"))
    measure = [x.setv("FollowTV", x.m("FInterpTo", Current=v("FollowTV"), Target=sp, DeltaTime=dt, InterpSpeed="3.0")),
               x.setv("FollowLast", tloc), x.setv("FollowYaw", tyaw), x.setv("FollowGoal", goal), x.setv("TargetDown", down),
               x.setv("FollowSpeed", x.m("FClamp", Value=x.add(v("FollowTV"), x.mul(F.FOLLOW_K, lag)), Min="0.0", Max=num(F.DIVE * CM)))]
    fly = lambda: v("Fly")
    gd = lambda: x.dist2d(x.loc(), v("FollowGoal"))
    # following: a standing target -> land at the place once near; a flying target or a far place -> up again
    bfol = x.br(x.and_(x.eqi(v("EscStage"), ES_FOLLOW), _valid(x, tgt())))
    bair = x.br(x.eqi(fly(), F.AIR))
    bland = x.br(x.and_(v("TargetDown"), x.lt(gd(), F.FOLLOW_LAND * CM), x.eqi(v("Auto"), F.AUTO_FOLLOW)))
    land = [x.setv("Auto", F.AUTO_APPROACH), x.setv("AutoLoc", x.up(v("FollowGoal"), -(F.FOLLOW_UP * CM + 90.0)))]
    keep = x.br(x.not_(v("TargetDown")))
    follow = x.setv("Auto", F.AUTO_FOLLOW)
    bgr = x.br(x.eqi(fly(), F.GROUND))
    blift = x.br(x.or_(x.not_(v("TargetDown")), x.gt(gd(), F.FOLLOW_LIFT * CM)))
    lift = [x.do_self("Start TakeOff"), x.setv("Auto", F.AUTO_FOLLOW)]
    # arriving (Summon, Board far away) or landing (Disembark): once it stands, seat or unseat
    barr = x.br(x.and_(x.eqi(v("EscStage"), ES_ARRIVE), x.eqi(fly(), F.GROUND)))
    bld = x.br(x.and_(x.eqi(v("EscStage"), ES_LAND), x.eqi(fly(), F.GROUND)))
    g.chain("entry", *measure, bfol)
    g.chain(bfol + ":then", bair)
    g.chain(bair + ":then", bland); g.chain(bland + ":then", *land); g.chain(bland + ":else", keep); g.chain(keep + ":then", follow)
    g.chain(bair + ":else", bgr); g.chain(bgr + ":then", blift); g.chain(blift + ":then", *lift)
    g.chain(bfol + ":else", barr)
    g.chain(barr + ":then", x.do_self("Seat Escort", Who=v("Pilot")))
    g.chain(barr + ":else", bld)
    g.chain(bld + ":then", x.do_self("Unseat Escort"), x.setv("EscState", vh.ST_PARKED), x.setv("EscStage", ES_NONE), x.setv("Auto", F.AUTO_NONE))
    return fn("Escort Step", [param("DT", "float")], graph=g)


def _fly_to_pilot(x, who):
    """CmdLoc beside the pilot (FOLLOW_SIDE to her right, on her ground), his heading; then Fly In (approach, it lands there)"""
    right = x.m("GetRightVector", InRot=x.rot(_yaw(x, who)))
    return [x.setv("CmdLoc", x.up(x.vadd(x.loc(who), x.vmul(right, F.FOLLOW_SIDE * CM)), -90.0)), x.setv("CmdYaw", _yaw(x, who)),
            x.do_self("Fly In"), x.setv("EscStage", ES_ARRIVE), x.setv("EscState", vh.ST_ARRIVING)]


def f_summon():
    g = G(); x = X(g, "vs"); who = "@entry.Pilot"
    bv = x.br(_valid(x, who))
    home = x.do(K_GS, "GetActorOfClass", ActorClass=names.CALLER_CLASS)
    hc = x.nid("hc"); g.cast(hc, names.CALLER, "@%s.ReturnValue" % home, pure=True)
    hv = lambda: "@%s.AsBP ID Caller" % hc
    setup = [x.setv("Escort", "true"), x.setv("Pilot", who), x.setv("DamageOn", "false"), x.setv("GuardOn", "true"),
             x.do(E_PRIM, "SetCollisionEnabled", self=x.var("Use"), NewType="NoCollision"), home,
             x.setv("LookSkin", x.m("FTrunc", A=x.m("FClamp", Value=x.var("Skin", cls=names.CALLER, obj=hv()), Min="0.0",
                                                       Max=num(len(names.SKIN_IDS) - 1)))),
             x.setv("LookSaddle", x.gt(x.var("Saddle", cls=names.CALLER, obj=hv()), 0.5)), x.do_self("Fit Rider", Who=who)]
    g.chain("entry", bv)
    g.chain(bv + ":then", *setup, *_fly_to_pilot(x, who), x.ret(Accepted="true"))
    g.chain(bv + ":else", x.ret(Accepted="false"))
    return fn(vh.FN_SUMMON, [param("Pilot", "object:" + E_CHAR)], [param("Accepted", "bool")], graph=g)


def f_state():
    g = G(); x = X(g, "vt")
    g.chain("entry", x.ret(State=x.var("EscState")))
    return fn(vh.FN_STATE, outputs=[param("State", "int")], graph=g)


def events(g):
    """the interface's events without an output (BP_ID_Dragon's event graph) and EndPlay's part"""
    x = X(g, "vh"); v = x.var
    fo = "vh_fo"; g.event(fo, vh.BPI, vh.FN_FOLLOW)
    g.chain(fo, x.setv("FollowTarget", "@%s.Target" % fo), x.setv("FollowOffset", "@%s.Offset" % fo),
            x.setv("FollowLast", x.loc("@%s.Target" % fo)))
    # Disembark: aboard -> land where it is (the ground under it), then the pilot down (Escort Step)
    di = "vh_di"; g.event(di, vh.BPI, vh.FN_DISEMBARK)
    bd = x.br(v("PilotIn")); bg = x.br(x.eqi(v("Fly"), F.GROUND))
    t, hit, res = x.trace(x.loc(), x.up(x.loc(), -10000.0), ignore=[v("Pilot")])
    g.chain(di, bd); g.chain(bd + ":then", x.setv("EscState", vh.ST_LANDING), x.setv("EscStage", ES_LAND), bg)
    g.chain(bg + ":then", x.setv("Auto", F.AUTO_NONE))
    g.chain(bg + ":else", t, x.setv("Auto", F.AUTO_APPROACH), x.setv("AutoLoc", x.vsel(hit, "@%s.ImpactPoint" % x.hit(res), x.up(x.loc(), -2000.0))))
    # Board: parked with a pilot -> near: seated at once, else it flies to her
    bo = "vh_bo"; g.event(bo, vh.BPI, vh.FN_BOARD)
    bb = x.br(x.and_(x.eqi(v("EscState"), vh.ST_PARKED), _valid(x, v("Pilot"))))
    bn = x.br(x.le(x.dist(x.loc(v("Pilot")), x.loc()), F.FOLLOW_SEAT_NEAR * CM))
    g.chain(bo, bb); g.chain(bb + ":then", bn)
    g.chain(bn + ":then", x.do_self("Seat Escort", Who=v("Pilot")))
    g.chain(bn + ":else", x.do(E_ACTOR, "SetActorHiddenInGame", self=x.me(), bNewHidden="true"), *_fly_to_pilot(x, v("Pilot")))
    # Dismiss: the pilot down first, then it leaves (taking off on the ground; Go Far destroys an escort)
    dm = "vh_dm"; g.event(dm, vh.BPI, vh.FN_DISMISS)
    bgd = x.br(x.eqi(v("Fly"), F.GROUND))
    g.chain(dm, x.do_self("Unseat Escort"), x.setv("EscState", vh.ST_GONE), x.setv("EscStage", ES_NONE), bgd)
    g.chain(bgd + ":then", x.do_self("Start TakeOff"), x.setv("Auto", F.AUTO_DEPART))
    g.chain(bgd + ":else", x.setv("Auto", F.AUTO_DEPART), x.setv("FlyT", 0.0))


def functions():
    return [f_seat_escort(), f_unseat_escort(), f_escort_step(), f_summon(), f_state()]
