"""Stage 3: the dragon's flight in BP_ID_Dragon (the rule and its numbers: scripts/ignisdraconis/flight.py). Functions:
  Start TakeOff   Fly TAKEOFF: AM_ID_TakeOff plays, the capsule lifts at anims.TAKEOFF['leap'] (MOVE_Flying)
  Start Land      Fly LAND: AM_ID_Land plays, the capsule sinks to touch the ground at anims.LAND['touch'], then falls (walks)
  Flight Tick     every tick while shown: the states, the air controls (ridden: keys and camera; Auto: approach or departure),
                  the Air blend and AirPose into ABP_ID_Dragon, the body's pitch and bank (Mesh and Body turned about the capsule's middle)
  Go Far          hidden, still, back to the ground state (the caller's far command, the end of a departure)
The CharacterMovement flies without braking (dragon_subobjects): its velocity is set every tick."""
from bpdsl import G, fn, param, var, K_GS, K_SYS, E_ACTOR
from id_expr import X, num, VEC, E, E_CHAR, E_CMC, E_MOVE, E_PC, E_SCENECOMP, E_CTRL, E_SKMC, E_ANIMI
from ignisdraconis import names, dragon as S, anims as A, flight as F

PH_RIDE = 2
ABP_PIN = "AsABP ID Dragon"
CM = 100.0


def _pc(x): return x.call(K_GS, "GetPlayerController", PlayerIndex="0")
def _cmc(x): return x.var("CharacterMovement", cls=E_CHAR, obj=x.me())
def _yaw(x): return x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=x.me()))
def _down(x, k): return x.and_(x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key=k), x.sees(x.me()))   # only while his camera is the view
def _key(x, k): return x.i2f(x.b2i(_down(x, k)))
def _clamp(x, v, lo, hi): return x.m("FClamp", Value=v, Min=num(lo), Max=num(hi))


def _play(x, montage):
    anim = x.call(E_SKMC, "GetAnimInstance", self=x.var("Mesh", cls=E_CHAR, obj=x.me()))
    return x.do(E_ANIMI, "Montage_Play", self=anim, MontageToPlay=names.obj(names.seq(montage)), InPlayRate="1.0",
                ReturnValueType="MontageLength", InTimeToStartMontageAt="0.0", bStopAllMontages="true")


def _mode(x, m): return x.do(E_CMC, "SetMovementMode", self=_cmc(x), NewMovementMode=m, NewCustomMode="0")


def _velocity(x, v): return x.setv("Velocity", v, cls=E_MOVE, obj=_cmc(x))


def variables():
    return [var("Fly", "int", default=str(F.GROUND)), var("FlyT", "float", default="0.0"), var("Moved", "bool"),
            var("FSpeed", "float", default="0.0"), var("FPitch", "float", default="0.0"), var("Bank", "float", default="0.0"),
            var("FPitchT", "float", default="0.0"), var("BankT", "float", default="0.0"),
            var("AirA", "float", default="0.0"), var("AirPoseV", "float", default="0.0"), var("AirPoseT", "float", default="0.0"),
            var("Auto", "int", default=str(F.AUTO_NONE)), var("AutoLoc", VEC)]


def f_start_takeoff():
    g = G(); x = X(g, "st")
    g.chain("entry", x.do(E_MOVE, "StopMovementImmediately", self=_cmc(x)), x.setv("WantTurn", 0), x.setv("Fly", F.TAKEOFF),
            x.setv("FlyT", 0.0), x.setv("Moved", "false"), x.setv("FSpeed", 0.0), _play(x, A.TAKEOFF_MONTAGE))
    return fn("Start TakeOff", graph=g)


def f_start_land():
    g = G(); x = X(g, "sl")
    g.chain("entry", x.setv("Fly", F.LAND), x.setv("FlyT", 0.0), x.setv("Moved", "false"), x.setv("FPitchT", 0.0), x.setv("BankT", 0.0),
            _play(x, A.LAND_MONTAGE))
    return fn("Start Land", graph=g)


def _body_tf(x, g, steps):
    """Mesh and Body: pitched and banked about the capsule's middle (their origin is CAPSULE_HH under it)"""
    r = lambda: x.m("MakeRotator", Roll=x.var("Bank"), Pitch=x.mul(x.var("FPitch"), 0.8), Yaw="0.0")   # the head leads the body
    loc = lambda: x.m("GreaterGreater_VectorRotator", A=x.vec(0.0, 0.0, -S.CAPSULE_HH * CM), B=r())
    for comp in (x.var("Mesh", cls=E_CHAR, obj=x.me()), x.var("Body")):
        steps.append(x.do(E_SCENECOMP, "K2_SetRelativeLocationAndRotation", self=comp, NewLocation=loc(), NewRotation=r(),
                          bSweep="false", bTeleport="true"))


def f_go_far():
    g = G(); x = X(g, "gf"); steps = [
        x.do(E_MOVE, "StopMovementImmediately", self=_cmc(x)), x.do(E_CMC, "DisableMovement", self=_cmc(x)),
        x.do(E_ACTOR, "SetActorHiddenInGame", self=x.me(), bNewHidden="true"),
        x.do(E_ACTOR, "SetActorEnableCollision", self=x.me(), bNewActorEnableCollision="false"),
        x.setv("Parked", "false"), x.setv("Fly", F.GROUND), x.setv("Auto", F.AUTO_NONE), x.setv("AirA", 0.0), x.setv("AirPoseV", 0.0),
        x.setv("FSpeed", 0.0), x.setv("FPitch", 0.0), x.setv("Bank", 0.0), x.setv("FPitchT", 0.0), x.setv("BankT", 0.0)]
    _body_tf(x, g, steps)
    be = x.br(x.var("Escort"))                     # stage 6: a follower's dragon is gone for good (AltUI makes a new one)
    g.chain("entry", *steps, be); g.chain(be + ":then", x.do(E_ACTOR, "K2_DestroyActor", self=x.me()))
    return fn("Go Far", graph=g)


def f_flight_tick():
    g = G(); x = X(g, "fl"); dt = "@entry.DT"
    fly = lambda: x.var("Fly"); spd = lambda: x.var("FSpeed"); flyt = lambda: x.var("FlyT")
    me = lambda: x.loc()
    _, _, mz = x.brk(me())
    # the ground under the capsule (trace down TRACE_DOWN from its bottom); none: far
    bottom = x.up(me(), -S.CAPSULE_HH * CM)
    tg, ghit, ghr = x.trace(bottom, x.up(bottom, -F.TRACE_DOWN * CM), ignore=[x.var("Driver")])
    _, _, gz = x.brk("@%s.Location" % x.hit(ghr))
    gd = lambda: x.sel(ghit, x.sub(x.sub(mz, S.CAPSULE_HH * CM), gz), F.TRACE_DOWN * CM)
    # ---- inputs: ridden (keys, camera), approach, departure; nobody: brake and sink (he lands)
    ridden = lambda: x.and_(x.var("Mounted"), x.eqi(x.var("Phase"), PH_RIDE))
    a1 = lambda: x.eqi(x.var("Auto"), F.AUTO_APPROACH); a2 = lambda: x.eqi(x.var("Auto"), F.AUTO_DEPART)
    a3 = lambda: x.eqi(x.var("Auto"), F.AUTO_FOLLOW)            # stage 6: a follower's dragon in AltUI's wedge (FollowGoal, FollowSpeed)
    goal = lambda: x.var("FollowGoal")
    gd2 = lambda: x.dist2d(me(), goal())
    _, _, gz_ = x.brk(goal())
    f_pitch = x.m("DegAtan2", Y=x.sub(gz_, mz), X=x.fmax(gd2(), 500.0))
    f_yaw = x.sel(x.gt(gd2(), F.FOLLOW_HEAD * CM), x.yaw_to(me(), goal()), x.var("FollowYaw"))   # FollowYaw: the target's, set by Escort Step
    cr = lambda: x.call(E_CTRL, "GetControlRotation", self=_pc(x))
    cam_yaw = lambda: x.yaw_of(cr())
    i = x.nid("cr"); g.call(i, "/Script/Engine.KismetMathLibrary", "BreakRotator", inp={"InRot": cr()})
    cam_pitch = x.m("NormalizeAxis", Angle="@%s.Pitch" % i)
    tgt = lambda: x.var("AutoLoc")
    d2 = lambda: x.dist2d(me(), tgt())
    far = lambda: x.gt(d2(), F.AUTO_NEAR * CM)
    _, _, tz = x.brk(tgt())
    a_pitch = x.m("DegAtan2", Y=x.sub(x.add(tz, (S.CAPSULE_HH + F.AUTO_CLIMB) * CM), mz), X=d2())
    hover = lambda: x.lt(spd(), F.HOVER * CM)
    fw = x.sel(a3(), 1.0, x.sel(a1(), x.sel(far(), 1.0, -1.0), x.sel(a2(), 1.0, x.sel(ridden(), x.sub(_key(x, "W"), _key(x, "S")), -1.0))))
    up = x.sel(a3(), 0.0, x.sel(a1(), x.sel(far(), 0.0, x.sel(hover(), -1.0, 0.0)),
               x.sel(a2(), 1.0, x.sel(ridden(), x.sub(_key(x, "SpaceBar"), _key(x, "LeftControl")), -1.0))))
    dive = x.and_(ridden(), x.eqi(x.var("Auto"), F.AUTO_NONE), _down(x, "LeftShift"))
    side = x.mul(x.sub(_key(x, "D"), _key(x, "A")), F.SIDE_YAW)
    # ridden: FlyCam (page) = towards the camera's look (A / D add SIDE_YAW); off (default since 2026-12-29) = by the keys only: A / D
    # turn him (KEY_TURN past his heading: YAW_RATE), Space / Ctrl climb and sink with the nose KEY_PITCH up / down; the camera is free
    key_yaw = x.add(_yaw(x), x.mul(x.sub(_key(x, "D"), _key(x, "A")), F.KEY_TURN))
    r_yaw = x.sel(x.var("FlyCam"), x.add(cam_yaw(), side), key_yaw)
    r_pitch = x.sel(x.var("FlyCam"), cam_pitch, x.mul(up, F.KEY_PITCH))
    want_yaw = x.sel(a3(), f_yaw, x.sel(a1(), x.yaw_to(me(), tgt()), x.sel(a2(), _yaw(x), r_yaw)))
    want_pitch = x.sel(a3(), f_pitch, x.sel(a1(), a_pitch, x.sel(a2(), 15.0, r_pitch)))
    # ---- AIR: speed, pitch, yaw, bank, velocity; landing; the departure's end
    fwd = lambda: x.gt(fw, 0.5); back = lambda: x.lt(fw, -0.5)
    low = x.and_(x.lt(gd(), F.NEAR * CM), x.lt(up, 0.0))
    t_spd = x.sel(a3(), x.var("FollowSpeed"), x.sel(low, 0.0, x.sel(dive, F.DIVE * CM, x.sel(fwd(), F.CRUISE * CM, x.sel(back(), 0.0, x.sel(hover(), 0.0, F.GLIDE * CM))))))
    rate = x.sel(a3(), F.DIVE_ACC * CM, x.sel(low, F.BRAKE * CM, x.sel(dive, F.DIVE_ACC * CM, x.sel(fwd(), F.ACC * CM, x.sel(back(), F.BRAKE * CM, F.DRAG * CM)))))
    p = _clamp(x, want_pitch, F.PITCH_MIN, F.PITCH_MAX)
    t_pitch = x.sel(hover(), 0.0, x.sel(dive, x.fmin(p, F.DIVE_PITCH), p))
    diff = x.m("NormalizeAxis", Angle=x.sub(want_yaw, _yaw(x)))
    lim = x.mul(F.YAW_RATE, dt)
    turn = x.do(E_ACTOR, "K2_SetActorRotation", self=x.me(), NewRotation=x.rot(x.add(_yaw(x), _clamp(x, diff, x.mul(lim, -1.0), lim))),
                bTeleportPhysics="false")
    t_bank = x.mul(_clamp(x, x.mul(diff, F.BANK_K), -F.BANK_MAX, F.BANK_MAX), x.sel(hover(), 0.3, 1.0))
    gliding = x.and_(x.not_(hover()), x.not_(fwd()), x.not_(back()), x.not_(dive))
    vz = x.sub(x.mul(up, x.sel(x.gt(up, 0.0), F.CLIMB * CM, F.DESCEND * CM)), x.sel(gliding, F.GLIDE_SINK * CM, 0.0))
    dirv = x.m("GetForwardVector", InRot=x.m("MakeRotator", Roll="0.0", Pitch=x.var("FPitch"), Yaw=_yaw(x)))
    vel = x.vadd(x.vmul(dirv, spd()), x.vec(0.0, 0.0, vz))
    pose_t = x.sel(dive, 300.0, x.sel(hover(), 0.0, x.sel(x.and_(a3(), x.lt(x.var("FollowSpeed"), x.var("FSpeed"))), 200.0,
                                                          x.sel(fwd(), 100.0, 200.0))))           # a follower slowing down glides
    land = x.and_(x.lt(gd(), F.LAND_H * CM), x.lt(spd(), F.LAND_SPEED * CM), x.le(up, 0.0), x.not_(dive), x.not_(a2()), x.not_(a3()))
    air = [x.setv("FSpeed", x.m("FInterpTo_Constant", Current=spd(), Target=t_spd, DeltaTime=dt, InterpSpeed=rate)),
           x.setv("FPitchT", t_pitch), x.setv("BankT", t_bank), x.setv("AirPoseT", pose_t), turn, _velocity(x, vel)]
    bland = x.br(land); bgone = x.br(x.and_(a2(), x.gt(flyt(), F.DEPART_T)))
    # ---- TAKEOFF: the leap lifts the capsule; then up, easing; into AIR before the montage ends
    tk = A.TAKEOFF
    blift = x.br(x.and_(x.ge(flyt(), tk["leap"]), x.not_(x.var("Moved"))))
    bup = x.br(x.var("Moved"))
    lift = x.mul(F.LIFT * CM, _clamp(x, x.sub(1.0, x.div(x.sub(flyt(), tk["leap"]), tk["length"] - tk["leap"])), F.LIFT_MIN, 1.0))
    bair = x.br(x.ge(flyt(), tk["length"] - 0.35))
    # ---- LAND: sink to touch at LAND['touch'], then fall; GROUND at the montage's end
    ld = A.LAND
    sink = x.fmax(x.div(gd(), x.fmax(x.sub(ld["touch"], flyt()), 0.08)), 0.0)
    btouch = x.br(x.and_(x.ge(flyt(), ld["touch"]), x.not_(x.var("Moved"))))
    bfall = x.br(x.var("Moved"))
    bdone = x.br(x.ge(flyt(), ld["length"]))
    # ---- the branches by state
    bt = x.br(x.eqi(fly(), F.TAKEOFF)); ba = x.br(x.eqi(fly(), F.AIR)); bl = x.br(x.eqi(fly(), F.LAND))
    common = [x.setv("FlyT", x.add(flyt(), dt))]
    g.chain("entry", tg, *common, bt)
    # takeoff
    g.chain(bt + ":then", x.setv("AirPoseT", 0.0), blift)
    g.chain(blift + ":then", _mode(x, "MOVE_Flying"), x.setv("Moved", "true"), bup)
    g.chain(blift + ":else", bup)
    g.chain(bup + ":then", _velocity(x, x.vec(0.0, 0.0, lift)), bair)
    g.chain(bair + ":then", x.setv("Fly", F.AIR), x.setv("FlyT", 0.0), x.setv("FSpeed", 0.0))
    g.chain(bt + ":else", ba)
    # air
    g.chain(ba + ":then", *air, bgone)
    g.chain(bgone + ":then", x.do_self("Go Far"))
    g.chain(bgone + ":else", bland)
    g.chain(bland + ":then", x.do_self("Start Land"))
    g.chain(ba + ":else", bl)
    # land
    g.chain(bl + ":then", x.setv("FSpeed", x.m("FInterpTo_Constant", Current=spd(), Target="0.0", DeltaTime=dt, InterpSpeed=num(F.BRAKE * CM * 2))),
            x.setv("AirPoseT", 0.0), btouch)
    g.chain(btouch + ":then", _mode(x, "MOVE_Falling"), _velocity(x, x.vec(0.0, 0.0, -200.0)), x.setv("Moved", "true"), bdone)
    g.chain(btouch + ":else", bfall)
    g.chain(bfall + ":then", bdone)
    g.chain(bfall + ":else", _velocity(x, x.vadd(x.vmul(x.m("GetForwardVector", InRot=x.rot(_yaw(x))), spd()),
                                                 x.vec(0.0, 0.0, x.mul(x.fmin(sink, 1500.0), -1.0)))), bdone)
    g.chain(bdone + ":then", x.setv("Fly", F.GROUND), x.setv("Auto", F.AUTO_NONE))
    g.chain(bl + ":else", x.setv("FPitchT", 0.0), x.setv("BankT", 0.0))
    return fn("Flight Tick", [param("DT", "float")], graph=g)


def f_flight_look():
    """every tick while shown, after Flight Tick: eased Air, AirPose, pitch, bank into the ABP and onto Mesh and Body"""
    g = G(); x = X(g, "fk"); dt = "@entry.DT"
    inair = x.or_(x.eqi(x.var("Fly"), F.TAKEOFF), x.eqi(x.var("Fly"), F.AIR))
    ease = lambda v, t, k: x.setv(v, x.m("FInterpTo", Current=x.var(v), Target=t, DeltaTime=dt, InterpSpeed=num(k)))
    steps = [ease("AirA", x.sel(inair, 1.0, 0.0), F.AIR_EASE), ease("AirPoseV", x.var("AirPoseT"), F.POSE_EASE),
             ease("FPitch", x.var("FPitchT"), F.PITCH_EASE), ease("Bank", x.var("BankT"), F.BANK_EASE)]
    anim = x.call(E_SKMC, "GetAnimInstance", self=x.var("Mesh", cls=E_CHAR, obj=x.me()))
    g.cast("fk_c", names.ABP, anim, pure=True)
    steps += [x.setv(names.VAR_AIR, x.var("AirA"), cls=names.ABP, obj="@fk_c." + ABP_PIN),
              x.setv(names.VAR_AIRPOSE, x.var("AirPoseV"), cls=names.ABP, obj="@fk_c." + ABP_PIN)]
    # stage 7: the wind louder and higher with the speed, only in the air
    frac = x.m("FClamp", Value=x.div(x.var("FSpeed"), F.DIVE * CM), Min="0.0", Max="1.0")
    steps += [x.do(E + "AudioComponent", "SetVolumeMultiplier", self=x.var("WindSnd"), NewVolumeMultiplier=x.mul(x.var("AirA"), x.add(0.15, frac))),
              x.do(E + "AudioComponent", "SetPitchMultiplier", self=x.var("WindSnd"), NewPitchMultiplier=x.add(0.8, x.mul(frac, 0.5)))]
    _body_tf(x, g, steps)
    g.chain("entry", *steps)
    return fn("Flight Look", [param("DT", "float")], graph=g)
