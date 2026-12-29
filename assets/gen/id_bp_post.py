"""Stage 2: ABP_ID_Post, the post-process anim blueprint of SK_ID_Dragon (scripts/link_post.py sets it on the mesh after BPGen), and
the dragon's function that drives it every tick (Body Tick). Nodes in this order on the finished pose (BPGen animblueprint, nothing
but ModifyBone and TwoBoneIK):
  pelvis       translate (component space) by Pelvis: the body sinks as far as the lowest foot's ground lies under the capsule's
  neck, head   rotate (component space, additive) by NeckRot on three neck bones and HeadRot on the head: parked he looks at Jodi,
               ridden he looks a little the camera's way; a wall beside the neck turns it away
  tail         rotate by TailRot on four tail bones: a wall beside the tail turns it away
  legs         TwoBoneIK per leg (wrist / hock, joint elbow / knee): the foot moved up or down to its own ground (offset in the end
               bone's own space, relative to this frame's animated foot: the animated lift stays)
All alphas: AIK (default 1). Everything eases (FInterpTo), so steps and slopes do not snap."""
from bpdsl import G, fn, param, var, K_GS, K_SYS, E_ACTOR, animblueprint
from id_expr import X, num, VEC, E, E_CHAR, E_SKMC, E_SCENECOMP, E_PC, E_CTRL
from ignisdraconis import names, dragon as S, combat as C

ROT = "struct:/Script/CoreUObject.Rotator"
POST = names.ANIM + "/ABP_ID_Post"
POST_CLASS = POST + ".ABP_ID_Post_C"
POST_PIN = "AsABP ID Post"
LEGS = (("hand_l", "forearm_l", "EffHL"), ("hand_r", "forearm_r", "EffHR"), ("foot_l", "calf_l", "EffFL"), ("foot_r", "calf_r", "EffFR"))
NECK = ("neck_02", "neck_03", "neck_04")
TAIL = ("tail_02", "tail_03", "tail_04", "tail_05")
STEP_MAX = 70.0          # cm a foot is moved at most (more: the leg would stretch or fold too far)
LOOK_MAX = 70.0          # deg the neck turns to her (parked); 30 while ridden
AVOID = 35.0             # deg neck or tail turn away from a wall beside them
EASE_FEET, EASE_LOOK = 10.0, 2.5


def post_abp():
    V0, R0 = "(X=0,Y=0,Z=0)", "(P=0,Y=0,R=0)"
    variables = ([var("Pelvis", VEC, default=V0)] + [var(v, VEC, default=V0) for _, _, v in LEGS]
                 + [var(n, ROT, default=R0) for n in ("NeckRot", "HeadRot", "TailRot", "JawRot")] + [var("AIK", "float", default="1.0")])
    nodes = [{"bone": "pelvis", "kind": "translate", "var": "Pelvis", "alpha_var": "AIK"}]
    nodes += [{"bone": b, "kind": "rotate", "var": "NeckRot", "alpha_var": "AIK"} for b in NECK]
    nodes += [{"bone": "head", "kind": "rotate", "var": "HeadRot", "alpha_var": "AIK"}]
    nodes += [{"bone": "jaw", "kind": "rotate", "var": "JawRot"}]               # stage 4: open while breathing fire (also in the air)
    nodes += [{"bone": b, "kind": "rotate", "var": "TailRot", "alpha_var": "AIK"} for b in TAIL]
    nodes += [{"bone": e, "kind": "twoboneik", "joint_bone": j, "var": v, "alpha_var": "AIK"} for e, j, v in LEGS]
    return animblueprint(POST, names.SKELETON, variables, nodes)


def variables():
    """the dragon's own copies (eased) of what it hands to ABP_ID_Post"""
    return ([var("PostDrop", "float", default="0.0"), var("PostNeck", "float", default="0.0"), var("PostTail", "float", default="0.0")]
            + [var("PostD" + v, "float", default="0.0") for _, _, v in LEGS])


def f_body_tick():
    g = G(); x = X(g, "bt"); dt = "@entry.DT"
    mesh = lambda: x.var("Mesh", cls=E_CHAR, obj=x.me())
    me_loc = x.loc()
    _, _, az = x.brk(me_loc)
    ground = x.sub(az, S.CAPSULE_HH * 100.0)
    ign = [x.var("Driver")]
    steps, ds = [], []
    # feet: the ground under each foot against the ground under the capsule
    for end, _, v in LEGS:
        p = x.call(E_SCENECOMP, "GetSocketLocation", self=mesh(), InSocketName=end)
        px, py, _ = x.brk(p)
        t, hit, hr = x.trace(x.vec(px, py, x.add(ground, 150.0)), x.vec(px, py, x.sub(ground, 150.0)), ignore=ign)
        h = x.hit(hr); _, _, hz = x.brk("@%s.Location" % h)
        d = x.sel(hit, x.m("FClamp", Value=x.sub(hz, ground), Min=num(-STEP_MAX), Max=num(STEP_MAX)), 0.0)
        steps += [t, x.setv("PostD" + v, x.m("FInterpTo", Current=x.var("PostD" + v), Target=d, DeltaTime=dt, InterpSpeed=num(EASE_FEET)))]
        ds.append(x.var("PostD" + v))
    low = x.fmin(x.fmin(ds[0], ds[1]), x.fmin(ds[2], ds[3]))
    steps.append(x.setv("PostDrop", x.fmin(low, 0.0)))
    # look: parked at her (neck base -> her), ridden the camera's way a little
    yaw = x.yaw_of(x.call(E_ACTOR, "K2_GetActorRotation", self=x.me()))
    jodi = x.call(K_GS, "GetPlayerCharacter", PlayerIndex="0")
    nb = x.call(E_SCENECOMP, "GetSocketLocation", self=mesh(), InSocketName="neck_01")
    at_her = x.m("ClampAngle", AngleDegrees=x.m("NormalizeAxis", Angle=x.sub(x.yaw_to(nb, x.loc(jodi)), yaw)),
                 MinAngleDegrees=num(-LOOK_MAX), MaxAngleDegrees=num(LOOK_MAX))
    cam = x.yaw_of(x.call(E_CTRL, "GetControlRotation", self=x.call(K_GS, "GetPlayerController", PlayerIndex="0")))
    lim = x.add(30.0, x.mul(x.var("FireLook"), 30.0))                  # stage 4: breathing fire he turns further to the look
    at_cam = x.m("ClampAngle", AngleDegrees=x.m("NormalizeAxis", Angle=x.sub(cam, yaw)), MinAngleDegrees=x.mul(lim, -1.0), MaxAngleDegrees=lim)
    look = x.sel(x.var("Mounted"), at_cam, x.sel(x.call(K_SYS, "IsValid", Object=jodi), at_her, 0.0))
    # walls beside neck and tail: a trace along each (0.4 m up); hit -> turn away from the wall's side
    right = x.m("GetRightVector", InRot=x.rot(yaw))
    def avoid(a_bone, b_bone):
        a = x.up(x.call(E_SCENECOMP, "GetSocketLocation", self=mesh(), InSocketName=a_bone), 40.0)
        b = x.up(x.call(E_SCENECOMP, "GetSocketLocation", self=mesh(), InSocketName=b_bone), 40.0)
        t, hit, hr = x.trace(a, b, ignore=ign); h = x.hit(hr)
        side = x.dot("@%s.ImpactNormal" % h, right)                 # > 0: the wall faces right (it is on his left): turn right
        return t, x.sel(hit, x.sel(x.gt(side, 0.0), AVOID, -AVOID), 0.0)
    tn, neck_av = avoid("neck_01", "head")
    tt, tail_av = avoid("tail_01", "tail_06")
    steps += [tn, tt,
              x.setv("PostNeck", x.m("FInterpTo", Current=x.var("PostNeck"), Target=x.add(look, neck_av), DeltaTime=dt, InterpSpeed=num(EASE_LOOK))),
              x.setv("PostTail", x.m("FInterpTo", Current=x.var("PostTail"), Target=tail_av, DeltaTime=dt, InterpSpeed=num(EASE_LOOK)))]
    # into the post-process instance
    g.cast("bt_c", POST, x.call(E_SKMC, "GetPostProcessInstance", self=mesh()), pure=True)
    ab = "@bt_c." + POST_PIN
    # stage 4: breathing fire the neck and head also pitch to the camera's look (relative to the body's flight pitch), the jaw opens
    ci = x.nid("cp"); g.call(ci, "/Script/Engine.KismetMathLibrary", "BreakRotator",
                             inp={"InRot": x.call(E_CTRL, "GetControlRotation", self=x.call(K_GS, "GetPlayerController", PlayerIndex="0"))})
    fpitch = x.mul(x.m("ClampAngle", AngleDegrees=x.m("NormalizeAxis", Angle=x.sub("@%s.Pitch" % ci, x.mul(x.var("FPitch"), 0.8))),
                                   MinAngleDegrees="-35.0", MaxAngleDegrees="25.0"), x.var("FireLook"))
    rot = lambda y: x.m("MakeRotator", Roll="0.0", Pitch=x.div(fpitch, 4.0), Yaw=y)
    fit = lambda: x.var("Fit")                                       # the mesh is scaled by Fit: world cm -> its own units
    steps += [x.setv("AIK", x.sub(1.0, x.var("AirA")), cls=POST, obj=ab),          # stage 3: no feet on the ground in the air
              x.setv("Pelvis", x.vec(0.0, 0.0, x.div(x.var("PostDrop"), fit())), cls=POST, obj=ab),
              x.setv("NeckRot", rot(x.div(x.var("PostNeck"), 4.0)), cls=POST, obj=ab),
              x.setv("HeadRot", rot(x.div(x.var("PostNeck"), 4.0)), cls=POST, obj=ab),
              x.setv("TailRot", x.m("MakeRotator", Roll="0.0", Pitch="0.0", Yaw=x.div(x.var("PostTail"), float(len(TAIL)))), cls=POST, obj=ab),
              x.setv("JawRot", x.m("MakeRotator", Roll="0.0", Pitch=x.mul(x.var("FireLook"), -C.JAW_OPEN), Yaw="0.0"), cls=POST, obj=ab)]
    for end, _, v in LEGS:
        r = x.call(E_SCENECOMP, "GetSocketRotation", self=mesh(), InSocketName=end)
        w = x.vec(0.0, 0.0, x.div(x.sub(x.var("PostD" + v), x.var("PostDrop")), fit()))
        steps.append(x.setv(v, x.m("LessLess_VectorRotator", A=w, B=r), cls=POST, obj=ab))      # UnrotateVector: world -> bone space
    g.chain("entry", *steps)
    return fn("Body Tick", [param("DT", "float")], graph=g)
