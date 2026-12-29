"""BP_ID_Dragon (stage 1c: the model; stage 0 was a placeholder of boxes): the dragon as a Character with CharacterMovement (no controller, no possess). The root is the
inherited capsule; Body hangs CAPSULE_HH below its middle, so every place of dragon.py (ground origin) sits under Body. Only the
capsule meets the world (CharacterMovement sweeps it); the inherited Mesh (SK_ID_Dragon, bind pose until stage 2) blocks figures and
sight lines only, through the bodies of its physics asset, so Jodi cannot walk through neck and tail. The saddle (SK_ID_Saddle) follows
Mesh's pose (master pose); skin and saddle come from the caller (LookSkin, LookSaddle) and Apply Look sets them when they change. Far: hidden, no collision, movement off. Placed by the caller's command: shown, falls the last centimetres and walks
(stands). The game's use key on its invisible box at the left shoulder seats Jodi (Board), the use key again lets her down (Leave
Seat). While she rides: her movement off, her move input ignored, her collision off, attached to Seat so that her mesh stands on it,
the dragon is the view target and its camera arm follows her look input (Helm does what the game does itself while she is the
view target). The caller talks to the dragon through variables only: Cmd (CMD_PLACE with CmdLoc / CmdYaw, CMD_FAR), CamScale; it
reads Parked and Mounted. Stage 0 has no walking, no flight and no rider pose: she stands on the back."""
from bpdsl import G, blueprint, component, fn, param, var, subobject_defaults, K_GS, K_SYS, E_ACTOR, P_JODI, P_PC, P_CPB
from id_expr import X, num, VEC, E, E_CHAR, E_CMC, E_MOVE, E_PAWN, E_PC, E_PRIM, E_SCENECOMP, E_SPRINGARM, E_CTRL, E_SKMC, E_ANIMI
from ignisdraconis import names, dragon as S, settings as ST, anims as A, riding as RD
import id_bp_post, id_bp_flight, id_bp_combat, id_bp_guard, id_bp_escort
import vehicles as vh
from ignisdraconis import flight as F

CMD_NONE, CMD_PLACE, CMD_FAR = 0, 1, 2
PH_NONE, PH_MOUNT, PH_RIDE, PH_DISMOUNT = 0, 1, 2, 3       # Phase while she is aboard (stage 2)
ABP_PIN = "AsABP ID Dragon"
SEAT_BONE = "spine_03"                                     # she rides on this bone (riding.py's space)
_IGN = ("WorldStatic", "WorldDynamic", "Visibility", "Camera", "PhysicsBody", "Vehicle", "Destructible")
USE_BODY = ('(CollisionEnabled=QueryOnly,ObjectType=ECC_PhysicsBody,CollisionProfileName="Custom",CollisionResponses=(ResponseArray=('
            + ",".join('(Channel="%s",Response=ECR_Ignore)' % c for c in ("Pawn",) + _IGN) + ')))')
# the dragon's mesh: blocks figures (Pawn) and shots and looks (Visibility), lets the world, the camera and physics pass
HULL_BODY = ('(CollisionEnabled=QueryOnly,ObjectType=ECC_WorldDynamic,CollisionProfileName="Custom",CollisionResponses=(ResponseArray=('
             '(Channel="Pawn",Response=ECR_Block),(Channel="Visibility",Response=ECR_Block),'
             + ",".join('(Channel="%s",Response=ECR_Ignore)' % c for c in _IGN if c != "Visibility") + ')))')
CAPSULE_BODY = '(CollisionProfileName="Pawn")'
NOCOL = '(CollisionEnabled=NoCollision,CollisionProfileName="NoCollision")'
CLASS_DEFAULTS = {"bCanBeDamaged": False, "AutoPossessAI": "Disabled", "AutoPossessPlayer": "Disabled", "bUseControllerRotationYaw": False}


def _loc(v): return "(X=%r,Y=%r,Z=%r)" % S.cm(v)
def _pc(x): return x.call(K_GS, "GetPlayerController", PlayerIndex="0")
def _cmc(x, who): return x.var("CharacterMovement", cls=E_CHAR, obj=who)


def _seat_tf(x, who):
    """Her capsule's transform relative to Seat so that her mesh stands on it: the inverse of the mesh's relative transform."""
    rl = x.var("RelativeLocation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    rr = x.var("RelativeRotation", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    return x.m("InvertTransform", T=x.m("MakeTransform", Location=rl, Rotation=rr, Scale="1.0,1.0,1.0"))


def _yaw(x): return x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=x.me()))


def _anim(x, who): return x.call(E_SKMC, "GetAnimInstance", self=x.var("Mesh", cls=E_CHAR, obj=who))


def _play(x, who, montage, stop_all=True):
    return x.do(E_ANIMI, "Montage_Play", self=_anim(x, who), MontageToPlay=names.obj(montage), InPlayRate="1.0",
                ReturnValueType="MontageLength", InTimeToStartMontageAt="0.0", bStopAllMontages="true" if stop_all else "false")


def _stop(x, who, montage, blend=0.25):
    return x.do(E_ANIMI, "Montage_Stop", self=_anim(x, who), InBlendOutTime=num(blend), Montage=names.obj(montage))


def _jump(x, who, montage, sec):
    return x.do(E_ANIMI, "Montage_JumpToSection", self=_anim(x, who), SectionName=sec, Montage=names.obj(montage))


def f_fit_rider():
    """idr-test-2 2.4 (2026-12-28): the dragon at the rider's body scale, like DeadBMX's bike. AltUI scales her Mesh component by h
    (her actor keeps scale 1); Mesh (ground origin under the capsule) and Body (ground origin: saddle, seat, use box, camera arm) scale
    by h about the ground, Seat by 1/h so that she, attached to it, keeps her own scale. Her mesh origin then lands on the scaled seat
    and her body is scaled by h about it: the whole h = 1 fit (riding.py, id_jodi.py) scaled by h. The capsule is not scaled; Fit
    keeps h for the speeds (stride) and the post-process offsets (bone space)."""
    g = G(); x = X(g, "fr"); who = "@entry.Who"
    sc = x.var("RelativeScale3D", cls=E_SCENECOMP, obj=x.var("Mesh", cls=E_CHAR, obj=who))
    h = x.sel(x.call(K_SYS, "IsValid", Object=who), x.m("FClamp", Value=x.brk(sc)[2], Min=num(S.FIT_MIN), Max=num(S.FIT_MAX)), 1.0)
    inv = x.div(1.0, x.var("Fit"))
    hv = lambda: x.var("Fit")
    g.chain("entry", x.setv("Fit", h),
            x.do(E_SCENECOMP, "SetRelativeScale3D", self=x.var("Mesh", cls=E_CHAR, obj=x.me()), NewScale3D=x.vec(hv(), hv(), hv())),
            x.do(E_SCENECOMP, "SetRelativeScale3D", self=x.var("Body"), NewScale3D=x.vec(hv(), hv(), hv())),
            x.do(E_SCENECOMP, "SetRelativeScale3D", self=x.var("Seat"), NewScale3D=x.vec(inv, inv, inv)))
    return fn("Fit Rider", [param("Who", "object:" + E_CHAR)], graph=g)


def f_board():
    """She mounts. Player: the one who used the box."""
    g = G(); x = X(g, "bd"); who = "@entry.Player"
    # idr-test-10 (2026-12-29): her weapon into its holster at once (as DeadSk8's Holster): the game's "Wanna Equip" off (else her
    # controller draws it again), then Jodi's own Holster Weapon(true); her input is off while she rides, so it stays there
    cpb = x.nid("cpb"); g.cast(cpb, P_CPB, who, pure=False)
    cj = x.nid("cj"); g.cast(cj, P_JODI, who, pure=False)
    stow = [cpb, x.setv("Wanna Equip", "false", cls=P_CPB, obj="@%s.AsCharacter Player Base" % cpb), cj,
            x.do(P_JODI, "Holster Weapon", self="@%s.AsJodi" % cj, immediately="true")]
    steps = stow + [
        x.setv("Driver", who),
        x.do_self("Fit Rider", Who=who),                                  # idr-test-2 2.4: the dragon at her body scale
        x.do(E_MOVE, "StopMovementImmediately", self=_cmc(x, who)), x.do(E_CMC, "DisableMovement", self=_cmc(x, who)),
        x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="true"),                    # a counter: paired in Leave Seat
        x.do(E_ACTOR, "DisableInput", self=who, PlayerController=_pc(x)),       # stage 4: her own fire / melee off (the mouse is his)
        x.setv("SavedYaw", x.var("bUseControllerRotationYaw", cls=E_PAWN, obj=who)),
        x.setv("bUseControllerRotationYaw", "false", cls=E_PAWN, obj=who),
        x.do(E_ACTOR, "SetActorEnableCollision", self=who, bNewActorEnableCollision="false"),
        x.do(E_ACTOR, "K2_AttachToComponent", self=who, Parent=x.var("Seat"), SocketName="None", LocationRule="KeepWorld",
             RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies="false"),
        x.do(E_ACTOR, "K2_SetActorRelativeTransform", self=who, NewRelativeTransform=_seat_tf(x, who), bSweep="false", bTeleport="true"),
        # stage 2: from the seat onto the bone under it (the dragon stands as bound now): she moves with the back from here on
        x.do(E_ACTOR, "K2_AttachToComponent", self=who, Parent=x.var("Mesh", cls=E_CHAR, obj=x.me()), SocketName=SEAT_BONE,
             LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld", bWeldSimulatedBodies="false"),
        # the dragon kneels, she climbs up (riding.py times her Mount to the kneel); Ride Tick ends the phase
        _play(x, x.me(), names.seq(A.KNEEL_MONTAGE)), _play(x, who, names.jodi_seq("AM_ID_Jodi_Mount")),
        x.setv("Phase", PH_MOUNT), x.setv("PhaseT", num(RD.SEQS["A_ID_Jodi_Mount"])),
        # the view: from behind the dragon, her look turned to its heading
        x.do(E_CTRL, "SetControlRotation", self=_pc(x), NewRotation=x.m("MakeRotator", Roll="0.0", Pitch="-12.0", Yaw=_yaw(x))),
        x.do(E_PC, "SetViewTargetWithBlend", self=_pc(x), NewViewTarget=x.me(), BlendTime="0.7", BlendFunc="VTBlend_EaseInOut", BlendExp="2.0",
             bLockOutgoing="false"),
        x.setv("Mounted", "true"), x.setv("Grace", num(ST.GRACE)), x.setv("ExitHeld", "true"),
    ]
    g.chain("entry", *steps)
    g.chain(cpb + ":CastFailed", cj); g.chain(cj + ":CastFailed", steps[len(stow)])        # not a player / not Jodi: on with the rest
    return fn("Board", [param("Player", "object:" + E_CHAR)], graph=g)


def f_leave_seat():
    """She gets down at the left side (dragon.EXIT, in Body's frame: on the ground), wherever the dragon stands."""
    g = G(); x = X(g, "ls"); who = lambda: x.var("Driver")
    bv = x.br(x.call(K_SYS, "IsValid", Object=who()))
    hh = x.call(E + "CapsuleComponent", "GetScaledCapsuleHalfHeight", self=x.var("CapsuleComponent", cls=E_CHAR, obj=who()))
    ex, ey, ez = S.cm(S.EXIT)
    ground = x.m("TransformLocation", T=x.call(E_SCENECOMP, "K2_GetComponentToWorld", self=x.var("Body")), Location=x.vec(ex, ey, ez))
    world = x.up(ground, x.add(hh, 3.0))                                # Body is scaled by Fit, her capsule is not
    steps = [
        x.do(E_ACTOR, "K2_DetachFromActor", self=who(), LocationRule="KeepWorld", RotationRule="KeepWorld", ScaleRule="KeepWorld"),
        x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=who(), NewLocation=world, NewRotation=x.rot(_yaw(x)), bSweep="false", bTeleport="true"),
        x.do(E_ACTOR, "SetActorEnableCollision", self=who(), bNewActorEnableCollision="true"),
        x.setv("bUseControllerRotationYaw", x.var("SavedYaw"), cls=E_PAWN, obj=who()),
        x.do(E_CMC, "SetMovementMode", self=_cmc(x, who()), NewMovementMode="MOVE_Falling", NewCustomMode="0"),
        x.do(E_CTRL, "SetIgnoreMoveInput", self=_pc(x), bNewMoveInput="false"),
        x.do(E_ACTOR, "EnableInput", self=who(), PlayerController=_pc(x)),
        x.do(E_PC, "SetViewTargetWithBlend", self=_pc(x), NewViewTarget=who(), BlendTime="0.5", BlendFunc="VTBlend_EaseInOut", BlendExp="2.0",
             bLockOutgoing="false"),
    ]
    # without blending: after the move her montage pose would stand off by seat - ground for the blend's length
    mont = [_stop(x, who(), names.jodi_seq(m), 0.0) for m in RD.MONTAGES] + [_jump(x, x.me(), names.seq(A.KNEEL_MONTAGE), "Up")]
    off = mont + [x.setv("Mounted", "false"), x.setv("Phase", PH_NONE), x.setv("Grace", num(ST.GRACE))]
    g.chain("entry", bv); g.chain(bv + ":then", *steps, *off)
    g.chain(bv + ":else", x.setv("Mounted", "false"))
    return fn("Leave Seat", graph=g)


def f_helm():
    """While she rides: the camera (the game's look input into her control rotation, the arm turned to it, its length from
    CamScale). She sits on the bone spine_03 since Board (stage 2)."""
    g = G(); x = X(g, "hm"); who = lambda: x.var("Driver")
    # look input as Jodi.Local Update View Input applies it (the game skips it while she is not the view target)
    # cast outputs by the engine's pin name "As" + the class's display name (underscores shown as spaces)
    g.cast("hm_cpc", P_PC, _pc(x)); g.cast("hm_cj", P_JODI, who())
    lx, ly, _ = x.brk(x.var("Input Look Values", cls=P_PC, obj="@hm_cpc.AsTKA Controller"))
    k = lambda: x.var("View Sensitivity", cls=P_JODI, obj="@hm_cj.AsJodi")
    ay = x.do(E_PAWN, "AddControllerYawInput", self=who(), Val=x.mul(lx, k()))
    ap = x.do(E_PAWN, "AddControllerPitchInput", self=who(), Val=x.mul(ly, k()))
    cr = x.call(E_CTRL, "GetControlRotation", self=_pc(x))
    i = x.nid("br"); g.call(i, "/Script/Engine.KismetMathLibrary", "BreakRotator", inp={"InRot": cr})
    pit = x.m("ClampAngle", AngleDegrees=x.m("NormalizeAxis", Angle="@%s.Pitch" % i), MinAngleDegrees=num(ST.LOOK_PITCH[0]),
              MaxAngleDegrees=num(ST.LOOK_PITCH[1]))
    rot = lambda: x.m("MakeRotator", Roll="0.0", Pitch=pit, Yaw="@%s.Yaw" % i)
    bv = x.br(x.call(K_SYS, "IsValid", Object=who()))
    steps = [
        ay, ap,
        x.do(E_CTRL, "SetControlRotation", self=_pc(x), NewRotation=rot()),
        x.do(E_SCENECOMP, "K2_SetWorldRotation", self=x.var("Arm"), NewRotation=rot(), bSweep="false", bTeleport="false"),
        # stage 3: longer in the air; 2026-12-29: CamScale from the mouse wheel (the caller's Cam Zoom), glided to
        x.setv("TargetArmLength", x.m("FInterpTo", Current=x.var("TargetArmLength", cls=E_SPRINGARM, obj=x.var("Arm")),
                                      Target=x.mul(x.m("Lerp", A=num(S.ARM_PARK * 100.0), B=num(S.ARM_FLY * 100.0), Alpha=x.var("AirA")),
                                                   x.var("CamScale")), DeltaTime=x.call(K_GS, "GetWorldDeltaSeconds"), InterpSpeed=num(ST.CAM_GLIDE)),
               cls=E_SPRINGARM, obj=x.var("Arm")),
    ]
    # a free camera hands the view back to her when it ends (AltUI's Stop Free Cam: SetViewTarget Player, a cut), not to him:
    # while she rides, the view comes back to his camera at once (a cut as well); the keys work only while it is his (_down)
    bvb = x.br(x.and_(x.eqi(x.var("Phase"), PH_RIDE), x.sees(who())))
    back = x.do(E_PC, "SetViewTargetWithBlend", self=_pc(x), NewViewTarget=x.me(), BlendTime="0.0", BlendFunc="VTBlend_Linear", BlendExp="0.0",
                bLockOutgoing="false")
    g.chain("entry", bv); g.chain(bv + ":then", *steps, bvb); g.chain(bvb + ":then", back)
    return fn("Helm", graph=g)


def _down(x, k): return x.and_(x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key=k), x.sees(x.me()))   # only while his camera is the view
def _key(x, k): return x.b2i(_down(x, k))


def f_ride_input():
    """Phase RIDE: W A S D relative to the camera's yaw give the wanted heading, Shift runs. He walks forwards only: his yaw turns
    towards the heading at anims.YAW_RATE; further off than TURN_IN_PLACE while slow he turns on the spot (WantTurn -1 / +1 for the
    turn montages, at anims.TURN_RATE) and does not walk. Two forward probes (chest, head) stop the walk at a wall."""
    g = G(); x = X(g, "ri"); dt = "@entry.DT"; cmc = lambda: x.var("CharacterMovement", cls=E_CHAR, obj=x.me())
    fw = x.i2f(x.subi(_key(x, "W"), _key(x, "S"))); rt = x.i2f(x.subi(_key(x, "D"), _key(x, "A")))
    has = x.gt(x.add(x.abs_(fw), x.abs_(rt)), 0.0)
    run = _down(x, "LeftShift")
    cam = x.yaw_of(x.call(E_CTRL, "GetControlRotation", self=_pc(x)))
    want = x.add(cam, x.m("DegAtan2", Y=rt, X=fw))
    diff = x.m("NormalizeAxis", Angle=x.sub(want, _yaw(x)))
    speed = x.m("VSize", A=x.call(E_ACTOR, "GetVelocity", self=x.me()))
    inplace = x.and_(has, x.gt(x.abs_(diff), A.TURN_IN_PLACE), x.lt(speed, A.GAITS["Walk"]["speed"] * 50.0))
    rate = x.sel(inplace, A.TURN_RATE, x.sel(run, A.YAW_RATE[1], A.YAW_RATE[0]))
    lim = x.mul(rate, dt)
    step = x.sel(has, x.m("FClamp", Value=diff, Min=x.mul(lim, -1.0), Max=lim), 0.0)
    turn = x.do(E_ACTOR, "K2_SetActorRotation", self=x.me(), NewRotation=x.rot(x.add(_yaw(x), step)), bTeleportPhysics="false")
    # forward probes in the dragon's frame (Body: ground origin), ignoring the dragon (self) and her
    body = lambda: x.call(E_SCENECOMP, "K2_GetComponentToWorld", self=x.var("Body"))
    hits = []
    tr = []
    for x0, z in A.PROBE:
        a = x.m("TransformLocation", T=body(), Location=x.vec(x0 * 100.0, 0.0, z * 100.0))
        b = x.m("TransformLocation", T=body(), Location=x.vec(A.PROBE_TO * 100.0, 0.0, z * 100.0))
        t, hit, _ = x.trace(a, b, ignore=[x.var("Driver")]); tr.append(t); hits.append(hit)
    blocked = x.or_(*hits)
    walk = x.and_(has, x.not_(inplace), x.not_(blocked))
    scale = x.sel(walk, x.m("FClamp", Value=x.m("DegCos", A=diff), Min="0.0", Max="1.0"), 0.0)
    steps = [turn] + tr + [
        x.setv("MaxWalkSpeed", x.mul(x.sel(run, A.GAITS["Run"]["speed"] * 100.0, A.GAITS["Walk"]["speed"] * 100.0), x.var("Fit")),
               cls=E_CMC, obj=cmc()),                                      # Fit: the stride is scaled
        x.do(E_PAWN, "AddMovementInput", self=x.me(), WorldDirection=x.m("GetForwardVector", InRot=x.rot(_yaw(x))), ScaleValue=scale,
             bForce="true"),
        x.setv("WantTurn", x.seli(inplace, x.seli(x.gt(diff, 0.0), 1, -1), 0)),
    ]
    g.chain("entry", *steps)
    return fn("Ride Input", [param("DT", "float")], graph=g)


def f_anim_tick():
    """Every tick: the speed into ABP_ID_Dragon's blend space; the turn montage that WantTurn asks for (stopped, started)."""
    g = G(); x = X(g, "at")
    g.cast("at_c", names.ABP, _anim(x, x.me()), pure=True)
    sp = x.setv(names.VAR_SPEED, x.div(x.m("VSize", A=x.call(E_ACTOR, "GetVelocity", self=x.me())), x.var("Fit")), cls=names.ABP,
                obj="@at_c." + ABP_PIN)                                    # the blend space's speeds are for Fit 1
    bch = x.br(x.nei(x.var("WantTurn"), x.var("TurnDir")))
    bl = x.br(x.eqi(x.var("TurnDir"), -1)); br_ = x.br(x.eqi(x.var("TurnDir"), 1))
    nl = x.br(x.eqi(x.var("WantTurn"), -1)); nr = x.br(x.eqi(x.var("WantTurn"), 1))
    sto = x.setv("TurnDir", x.var("WantTurn"))
    g.chain("entry", sp, bch)
    g.chain(bch + ":then", bl)
    g.chain(bl + ":then", _stop(x, x.me(), names.seq("AM_ID_TurnL")), br_); g.chain(bl + ":else", br_)
    g.chain(br_ + ":then", _stop(x, x.me(), names.seq("AM_ID_TurnR")), nl); g.chain(br_ + ":else", nl)
    g.chain(nl + ":then", _play(x, x.me(), names.seq("AM_ID_TurnL"), stop_all=False), sto)
    g.chain(nl + ":else", nr)
    g.chain(nr + ":then", _play(x, x.me(), names.seq("AM_ID_TurnR"), stop_all=False), sto)
    g.chain(nr + ":else", sto)
    return fn("Anim Tick", graph=g)


def f_phase_tick():
    """Mount: when her climb is over, the dragon stands up and she rides (the Ride loop). Dismount: when she stands on the ground,
    Leave Seat sets her free (and the dragon stands up)."""
    g = G(); x = X(g, "pt"); dt = "@entry.DT"
    dec = x.setv("PhaseT", x.sub(x.var("PhaseT"), dt))
    bm = x.br(x.eqi(x.var("Phase"), PH_MOUNT)); bd = x.br(x.eqi(x.var("Phase"), PH_DISMOUNT))
    em = x.br(x.le(x.var("PhaseT"), 0.0)); ed = x.br(x.le(x.var("PhaseT"), RD.LEAVE_EARLY))   # riding.BLEND_OUT
    g.chain("entry", dec, bm)
    g.chain(bm + ":then", em)
    g.chain(em + ":then", _jump(x, x.me(), names.seq(A.KNEEL_MONTAGE), "Up"), _play(x, x.var("Driver"), names.jodi_seq("AM_ID_Jodi_Ride")),
            x.setv("Phase", PH_RIDE))
    g.chain(bm + ":else", bd); g.chain(bd + ":then", ed); g.chain(ed + ":then", x.do_self("Leave Seat"))
    return fn("Phase Tick", [param("DT", "float")], graph=g)


def f_start_dismount():
    """the use key while riding and (nearly) standing: the dragon kneels, she climbs down; Phase Tick lets her go at the end"""
    g = G(); x = X(g, "sd")
    g.chain("entry", x.setv("WantTurn", 0), _play(x, x.me(), names.seq(A.KNEEL_MONTAGE)),
            _play(x, x.var("Driver"), names.jodi_seq("AM_ID_Jodi_Dismount")),
            x.setv("Phase", PH_DISMOUNT), x.setv("PhaseT", num(RD.SEQS["A_ID_Jodi_Dismount"])))
    return fn("Start Dismount", graph=g)


def f_do_command():
    """The caller's command (never while she rides: the caller checks Mounted, and so does this). CmdLoc is the ground point; the
    actor's location is the capsule's middle, CAPSULE_HH above it. Stage 3: called while hidden he flies in (from flight.APPROACH_D
    behind the place along CmdYaw, APPROACH_H up; straight from above if that line is blocked) and lands there (Auto approach);
    called while shown he stands there at once as before. Sent away while standing he takes off and flies off (Auto departure,
    Flight Tick hides him after flight.DEPART_T); in the air he turns away; already hidden: Go Far."""
    g = G(); x = X(g, "dc")
    bm = x.br(x.var("Mounted")); bp = x.br(x.eqi(x.var("Cmd"), CMD_PLACE)); bf = x.br(x.eqi(x.var("Cmd"), CMD_FAR))
    cmc = lambda: x.var("CharacterMovement", cls=E_CHAR, obj=x.me())
    show = lambda: [x.do(E_ACTOR, "SetActorHiddenInGame", self=x.me(), bNewHidden="false"),
                    x.do(E_ACTOR, "SetActorEnableCollision", self=x.me(), bNewActorEnableCollision="true"), x.setv("Parked", "true")]
    fit = lambda: x.do_self("Fit Rider", Who=x.call(K_GS, "GetPlayerCharacter", PlayerIndex="0"))
    done = x.setv("Cmd", CMD_NONE)
    # shown: there at once, on the ground
    place = x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=x.me(), NewLocation=x.up(x.var("CmdLoc"), S.CAPSULE_HH * 100.0),
                 NewRotation=x.rot(x.var("CmdYaw")), bSweep="false", bTeleport="true")
    walk = [x.do(E_MOVE, "StopMovementImmediately", self=cmc()),
            x.do(E_CMC, "SetMovementMode", self=cmc(), NewMovementMode="MOVE_Falling", NewCustomMode="0"),
            x.setv("Fly", F.GROUND), x.setv("Auto", F.AUTO_NONE)]
    fly_in = [fit(), x.do_self("Fly In"), done]                               # hidden: the approach
    bshown = x.br(x.var("Parked"))
    # far: standing -> take off and leave; flying -> leave; hidden -> Go Far
    bstand = x.br(x.and_(x.var("Parked"), x.eqi(x.var("Fly"), F.GROUND)))
    bfly = x.br(x.and_(x.var("Parked"), x.eqi(x.var("Fly"), F.AIR)))
    g.chain("entry", bm); g.chain(bm + ":then", done)
    g.chain(bm + ":else", bp)
    bwd = x.br(x.gt(x.var("WoundLeft"), 0.0))                                    # stage 5: wounded, he does not come
    g.chain(bp + ":then", bwd); g.chain(bwd + ":then", done); g.chain(bwd + ":else", bshown)
    g.chain(bshown + ":then", place, fit(), *show(), *walk, done)
    g.chain(bshown + ":else", *fly_in)
    g.chain(bp + ":else", bf)
    g.chain(bf + ":then", bstand)
    g.chain(bstand + ":then", x.do_self("Start TakeOff"), x.setv("Auto", F.AUTO_DEPART), done)
    g.chain(bstand + ":else", bfly)
    g.chain(bfly + ":then", x.setv("Auto", F.AUTO_DEPART), x.setv("FlyT", 0.0), done)
    g.chain(bfly + ":else", x.do_self("Go Far"), done)
    return fn("Do Command", graph=g)


def roar(x, pitch=1.0, vol=1.0):
    """stage 7: the own roar at his head"""
    return x.do(K_GS, "SpawnSoundAttached", Sound=names.obj(names.sw("roar")), AttachToComponent=x.var("Mesh", cls=E_CHAR, obj=x.me()),
                AttachPointName="head", Location="(X=0,Y=0,Z=0)", Rotation=x.rot(0.0), LocationType="KeepRelativeOffset",
                bStopWhenAttachedToDestroyed="true", VolumeMultiplier=num(vol), PitchMultiplier=num(pitch), StartTime="0.0", bAutoDestroy="true")


def f_fly_in():
    """Stage 3 (a function since stage 6, also for a follower's dragon): from hidden he flies in to CmdLoc (a ground point) facing
    CmdYaw: shown at flight.APPROACH_D behind it along CmdYaw, APPROACH_H up (straight above it if that line is blocked), flying
    (Auto approach: he brakes, hovers down and lands there)."""
    g = G(); x = X(g, "fi")
    cmc = lambda: x.var("CharacterMovement", cls=E_CHAR, obj=x.me())
    back = x.vmul(x.m("GetForwardVector", InRot=x.rot(x.var("CmdYaw"))), -F.APPROACH_D * 100.0)
    above = lambda: x.up(x.var("CmdLoc"), (F.APPROACH_H + S.CAPSULE_HH) * 100.0)
    start = x.vadd(above(), back)
    t, hit, _ = x.trace(x.up(x.var("CmdLoc"), 500.0), start)
    g.chain("entry", t, x.do(E_ACTOR, "K2_SetActorLocationAndRotation", self=x.me(), NewLocation=x.vsel(hit, above(), start),
                             NewRotation=x.rot(x.var("CmdYaw")), bSweep="false", bTeleport="true"),
            x.do(E_ACTOR, "SetActorHiddenInGame", self=x.me(), bNewHidden="false"),
            x.do(E_ACTOR, "SetActorEnableCollision", self=x.me(), bNewActorEnableCollision="true"), x.setv("Parked", "true"),
            x.do(E_CMC, "SetMovementMode", self=cmc(), NewMovementMode="MOVE_Flying", NewCustomMode="0"),
            x.setv("Fly", F.AIR), x.setv("FlyT", 0.0), x.setv("FSpeed", F.CRUISE * 100.0), x.setv("Auto", F.AUTO_APPROACH),
            x.setv("AutoLoc", x.var("CmdLoc")), x.setv("AirA", 1.0), x.setv("AirPoseV", 100.0), x.setv("AirPoseT", 100.0),
            roar(x))                                                                   # stage 7: he announces himself
    return fn("Fly In", graph=g)


def f_apply_look():
    """the four slots to the instances of skin LookSkin (names.SKIN_IDS order), the saddle shown or hidden; remembers what it set"""
    g = G(); x = X(g, "al"); mesh = lambda: x.var("Mesh", cls=E_CHAR, obj=x.me())
    steps = []
    branches = []
    for i, sid in enumerate(names.SKIN_IDS):
        b = x.br(x.eqi(x.var("LookSkin"), i))
        sets = [x.do(E_PRIM, "SetMaterialByName", self=mesh(), MaterialSlotName=slot, Material=names.obj(names.mi(part, sid)))
                for slot, part in names.DRAGON_SLOTS.items()]
        branches.append((b, sets))
    saddle = [x.do(E_SCENECOMP, "SetVisibility", self=x.var("Saddle"), bNewVisibility=x.var("LookSaddle"), bPropagateToChildren="false"),
              x.setv("AppliedSkin", x.var("LookSkin")), x.setv("AppliedSaddle", x.var("LookSaddle"))]
    g.chain("entry", branches[0][0])
    for i, (b, sets) in enumerate(branches):
        g.chain(b + ":then", *sets, saddle[0])
        g.chain(b + ":else", branches[i + 1][0] if i + 1 < len(branches) else saddle[0])
    g.chain(saddle[0], *saddle[1:])
    return fn("Apply Look", graph=g)


def event_graph():
    g = G(); x = X(g, "eg")
    use = lambda: x.var("Use")
    cmc = lambda: x.var("CharacterMovement", cls=E_CHAR, obj=x.me())
    # BeginPlay: the kit has no ViewLine channel, so the game's profile goes on the box at run time; far until the caller places it
    g.event("bp", E_ACTOR, "ReceiveBeginPlay")
    g.chain("bp", x.do(E_PRIM, "SetCollisionProfileName", self=use(), InCollisionProfileName="OverlapItem", bUpdateOverlaps="true"),
            x.do(E + "SkinnedMeshComponent", "SetMasterPoseComponent", self=x.var("Saddle"),
                 NewMasterBoneComponent=x.var("Mesh", cls=E_CHAR, obj=x.me()), bForceUpdate="true"),
            x.do_self("Apply Look"),
            x.do(E_CMC, "DisableMovement", self=cmc()),
            x.do(E_ACTOR, "SetActorHiddenInGame", self=x.me(), bNewHidden="true"),
            x.do(E_ACTOR, "SetActorEnableCollision", self=x.me(), bNewActorEnableCollision="false"))
    # Tick
    g.event("tk", E_ACTOR, "ReceiveTick"); dt = "@tk.DeltaSeconds"
    q = x.seq(6)
    g.chain("tk", x.setv("Grace", x.fmax(x.sub(x.var("Grace"), dt), 0.0)), x.setv("WoundLeft", x.fmax(x.sub(x.var("WoundLeft"), dt), 0.0)),
            x.do_self("Do Command"), q)
    # (4) aboard: the phases; riding: the controls (else no turn wanted)
    bph = x.br(x.var("Mounted")); bri = x.br(x.eqi(x.var("Phase"), PH_RIDE))
    g.chain(q + ":then_4", bph); g.chain(bph + ":then", x.do_self("Phase Tick", DT=dt), bri)
    bgr = x.br(x.and_(x.eqi(x.var("Fly"), F.GROUND), x.lti(x.var("Melee"), 0))); bsp = x.br(_down(x, "SpaceBar"))
    g.chain(bri + ":then", bgr); g.chain(bri + ":else", x.setv("WantTurn", 0))
    g.chain(bgr + ":then", x.do_self("Ride Input", DT=dt), bsp); g.chain(bsp + ":then", x.do_self("Start TakeOff"))   # stage 3: Space
    g.chain(bgr + ":else", x.setv("WantTurn", 0))
    # stage 5: nobody aboard, parked on the ground: the guard (it turns him and sets WantTurn), else no turn wanted
    bgu = x.br(x.and_(x.var("Parked"), x.var("GuardOn"), x.eqi(x.var("Fly"), F.GROUND), x.le(x.var("WoundLeft"), 0.0), x.lti(x.var("Melee"), 0)))
    g.chain(bph + ":else", bgu); g.chain(bgu + ":then", x.do_self("Guard Tick", DT=dt))
    g.chain(bgu + ":else", x.setv("WantTurn", 0), x.setv("GuardFire", "false"), x.setv("GuardMelee", "false"))
    # (5) the anim blueprint and the turn montages; while shown: feet, look, walls (ABP_ID_Post)
    bsh = x.br(x.var("Parked"))
    g.chain(q + ":then_5", x.do_self("Anim Tick"), bsh)
    bes = x.br(x.var("Escort"))                                                      # stage 6: a follower's dragon
    ftick = x.do_self("Flight Tick", DT=dt)
    g.chain(bsh + ":then", bes); g.chain(bes + ":then", x.do_self("Escort Step", DT=dt), ftick); g.chain(bes + ":else", ftick)
    g.chain(ftick, x.do_self("Flight Look", DT=dt), x.do_self("Body Tick", DT=dt),
            x.do_self("Combat Tick", DT=dt), x.do_self("Life Tick", DT=dt))                       # stage 4: fight; stage 5: life
    # (3) skin or saddle changed on the page: apply
    blk = x.br(x.or_(x.m("NotEqual_IntInt", A=x.var("LookSkin"), B=x.var("AppliedSkin")),
                     x.m("NotEqual_BoolBool", A=x.var("LookSaddle"), B=x.var("AppliedSaddle"))))
    g.chain(q + ":then_3", blk); g.chain(blk + ":then", x.do_self("Apply Look"))
    # (0) a use of the box: she mounts, once, when placed, nobody riding and the grace after getting down is over
    breq = x.br(x.var("Requested", cls=names.USE, obj=use()))
    clear = x.setv("Requested", "false", cls=names.USE, obj=use())
    who = lambda: x.var("Who", cls=names.USE, obj=use())
    ok = x.and_(x.not_(x.var("Mounted")), x.var("Parked"), x.le(x.var("Grace"), 0.0), x.call(K_SYS, "IsValid", Object=who()))
    bok = x.br(ok)
    g.chain(q + ":then_0", breq); g.chain(breq + ":then", clear, bok); g.chain(bok + ":then", x.do_self("Board", Player=who()))
    # (1) riding: camera and seat
    bmo = x.br(x.var("Mounted"))
    g.chain(q + ":then_1", bmo); g.chain(bmo + ":then", x.do_self("Helm"))
    # (2) riding: the use key again (pressed anew, after the grace) lets her down
    bm2 = x.br(x.var("Mounted"))
    down = _down(x, ST.EXIT_KEY)
    slow = x.lt(x.m("VSize", A=x.call(E_ACTOR, "GetVelocity", self=x.me())), 40.0)
    fresh = x.and_(down, x.not_(x.var("ExitHeld")), x.le(x.var("Grace"), 0.0), x.eqi(x.var("Phase"), PH_RIDE), slow,
                   x.eqi(x.var("Fly"), F.GROUND))                                 # stage 3: only on the ground
    bex = x.br(fresh)
    held = x.setv("ExitHeld", _down(x, ST.EXIT_KEY))
    g.chain(q + ":then_2", bm2); g.chain(bm2 + ":then", bex); g.chain(bex + ":then", x.do_self("Start Dismount"), held); g.chain(bex + ":else", held)
    # EndPlay (level change): she must not stay attached and without input
    g.event("ep", E_ACTOR, "ReceiveEndPlay"); be = x.br(x.var("Mounted"))
    g.chain("ep", x.do_self("Unseat Escort"), be); g.chain(be + ":then", x.do_self("Leave Seat"))   # stage 6: a follower's too
    id_bp_escort.events(g)                                                                           # stage 6: BPI_AltUIVehicle
    return g


def dragon_subobjects():
    """Class defaults of the components Character creates; after the blueprint entry in the build list."""
    return [
        subobject_defaults(names.DRAGON, "CapsuleComponent", CapsuleRadius=S.CAPSULE_R * 100.0, CapsuleHalfHeight=S.CAPSULE_HH * 100.0,
                           BodyInstance=CAPSULE_BODY, bCanEverAffectNavigation=False),
        subobject_defaults(names.DRAGON, "CharacterMovement", bRunPhysicsWithNoController=True, bOrientRotationToMovement=False,
                           GravityScale=1.0, MaxStepHeight=60.0, WalkableFloorAngle=40.0, MaxWalkSpeed=A.GAITS["Walk"]["speed"] * 100.0,
                           MaxAcceleration=A.ACCEL, BrakingDecelerationWalking=A.BRAKE, GroundFriction=4.0,
                           # stage 3: Flight Tick sets the velocity in MOVE_Flying; nothing brakes it there
                           BrakingDecelerationFlying=0.0, bUseSeparateBrakingFriction=True, BrakingFriction=0.0, MaxFlySpeed=6000.0),
        # the model: under the capsule's middle by its half height (ground origin like Body), x ahead as the model (no -90 yaw)
        subobject_defaults(names.DRAGON, "Mesh", SkeletalMesh=names.obj(names.SK_DRAGON), AnimationMode="AnimationBlueprint",
                           AnimClass=names.ABP_CLASS,
                           RelativeLocation="(X=0.0,Y=0.0,Z=%r)" % (-S.CAPSULE_HH * 100.0), RelativeRotation="(Pitch=0.0,Yaw=0.0,Roll=0.0)",
                           BodyInstance=NOCOL, bCanEverAffectNavigation=False),          # 2026-12-29: the Hull parts block instead
    ]


def dragon_variables():
    return [var("Driver", "object:" + E_CHAR), var("Mounted", "bool"), var("Parked", "bool"), var("SavedYaw", "bool"),
                 var("Grace", "float", default="0.0"), var("ExitHeld", "bool"), var("Cmd", "int", default=str(CMD_NONE)),
                 var("CmdLoc", VEC), var("CmdYaw", "float", default="0.0"), var("CamScale", "float", default="1.0"),
                 var("LookSkin", "int", default="0"), var("LookSaddle", "bool", default="true"),
                 var("AppliedSkin", "int", default="-1"), var("AppliedSaddle", "bool", default="true"),
                 var("Phase", "int", default=str(PH_NONE)), var("PhaseT", "float", default="0.0"), var("WantTurn", "int", default="0"),
                 var("TurnDir", "int", default="0"), var("Fit", "float", default="1.0"), var("FlyCam", "bool")] + id_bp_flight.variables() + id_bp_combat.variables() + id_bp_guard.variables() + id_bp_escort.variables() + id_bp_post.variables()


def dragon_declared():
    """stage 6: the class with its variables before its graphs (an escort casts its target to BP_ID_Dragon)"""
    return blueprint(names.DRAGON, E_CHAR, variables=dragon_variables())


def _hull_capsule(name, spec):
    """a capsule from a to b (Body's frame, m) of radius r: its axis (local z) tipped forward by the pitch"""
    import math
    a, b, r = spec
    dx, dz = b[0] - a[0], b[2] - a[2]; length = math.hypot(dx, dz)
    pitch = -math.degrees(math.atan2(dx, dz))
    pitch = pitch - 180.0 if pitch > 90.0 else pitch + 180.0 if pitch < -90.0 else pitch    # the same line, within +-90 (a capsule is symmetric)
    mid = ((a[0] + b[0]) / 2, 0.0, (a[2] + b[2]) / 2)
    return component(name, E + "CapsuleComponent", "Body", Mobility="Movable", RelativeLocation=_loc(mid),
                     RelativeRotation="(Pitch=%r,Yaw=0.0,Roll=0.0)" % round(pitch, 3), CapsuleRadius=repr(r * 100.0),
                     CapsuleHalfHeight=repr(round((length / 2 + r) * 100.0, 2)), BodyInstance=HULL_BODY, bHiddenInGame=True,
                     bCanEverAffectNavigation=False)


def dragon_bp():
    comps = [
        # no parent: under the inherited capsule, the Character's root
        component("Body", E + "SceneComponent", Mobility="Movable", RelativeLocation="(X=0.0,Y=0.0,Z=%r)" % (-S.CAPSULE_HH * 100.0)),
        # the saddle on the same skeleton; follows Mesh's pose (SetMasterPoseComponent at BeginPlay), never collides
        component("Saddle", E + "SkeletalMeshComponent", "Body", SkeletalMesh=names.obj(names.SK_SADDLE), Mobility="Movable", BodyInstance=NOCOL,
                  bCanEverAffectNavigation=False),
        # 2026-12-29: what blocks figures (HULL_BODY): a box over the torso and legs, capsules along neck and tail base (dragon.HULL_*)
        component("Hull", E + "BoxComponent", "Body", Mobility="Movable", RelativeLocation=_loc(S.HULL_BOX[0]),
                  BoxExtent="(X=%r,Y=%r,Z=%r)" % S.cm(S.HULL_BOX[1]), BodyInstance=HULL_BODY, bHiddenInGame=True, bCanEverAffectNavigation=False),
        _hull_capsule("HullNeck", S.HULL_NECK), _hull_capsule("HullTail", S.HULL_TAIL),
        component("Use", names.USE, "Body", StaticMesh=names.obj(names.MESH_USE), Mobility="Movable", bHiddenInGame=True, CastShadow=False,
                  bCanEverAffectNavigation=False, BodyInstance=USE_BODY),
        # her mesh faces +Y like the game's figures: Yaw -90 turns it so that she looks along the dragon's +X
        component("Seat", E + "SceneComponent", "Body", Mobility="Movable", RelativeLocation=_loc(S.SEAT),
                  RelativeRotation="(Pitch=0.0,Yaw=-90.0,Roll=0.0)"),
        component("Arm", E + "SpringArmComponent", "Body", Mobility="Movable", RelativeLocation=_loc(S.ARM_PIVOT),
                  TargetArmLength=repr(S.ARM_PARK * 100.0), bDoCollisionTest=True, ProbeSize="14.0", bEnableCameraLag=True, CameraLagSpeed="8.0"),
        component("Cam", E + "CameraComponent", "Arm", Mobility="Movable", FieldOfView="85.0"),
        # stage 4: the breath's flames hang on this (placed at the jaw along the look by Breath)
        component("Breath", E + "SceneComponent", Mobility="Movable"),
        # stage 7: the rush of air in flight (looping; Flight Look sets its volume and pitch by the speed)
        component("WindSnd", E + "AudioComponent", Sound=names.obj(names.sw("wind")), bAutoActivate=True, VolumeMultiplier="0.0"),
    ]
    variables = dragon_variables()
    return blueprint(names.DRAGON, E_CHAR, event_graph=event_graph(), defaults=dict(CLASS_DEFAULTS), components=comps, interfaces=[vh.BPI],
                     functions=[id_bp_flight.f_start_takeoff(), id_bp_flight.f_start_land(), id_bp_flight.f_go_far(), id_bp_flight.f_flight_tick(),
                                id_bp_flight.f_flight_look(), f_fit_rider(), f_fly_in(), f_board(), f_leave_seat(), f_helm(), f_do_command(), f_apply_look(), f_ride_input(), f_anim_tick(),
                                f_phase_tick(), f_start_dismount(), id_bp_post.f_body_tick()] + id_bp_combat.functions() + id_bp_guard.functions()
                                + id_bp_escort.functions(), variables=variables)
