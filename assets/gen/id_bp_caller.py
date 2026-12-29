"""BP_ID_Caller, stage 1: the actor the Blueprint Loader spawns once per map. It holds the settings (saved in SG_ID), polls the
call key (a short press calls the dragon, holding it HOLD_S sends it away), finds the spot (stage 1: one point CALL_DIST ahead of
Jodi's view, on the ground), spawns BP_ID_Dragon once and commands it through its variables (Cmd, CmdLoc, CmdYaw, CamScale), and it
implements BPI_AltUIMod (page in scripts/ignisdraconis/ui.py). The dragon's state is mirrored into own variables every tick (DragonParked,
DragonMounted, DragonDist), so the pure Status Text never reads a missing dragon. In the menus there is no Jodi: the cast fails and a
call does nothing."""
import modui as mu
from bpdsl import G, blueprint, fn, param, var, K_GS, K_SYS, K_STR, K_IN, E_ACTOR, P_JODI
from id_expr import X, num, VEC, E_PC, E_CTRL
from id_bp_dragon import CMD_PLACE, CMD_FAR
from ignisdraconis import names, settings as ST, ui as UI

WHITE = "(R=1.0,G=1.0,B=1.0,A=1.0)"


def save_game():
    return blueprint(names.SG, "/Script/Engine.SaveGame", variables=[var(n, t, default=d) for n, t, d in ST.SETTINGS])


def variables():
    return ([var(n, t, default=d) for n, t, d in ST.SETTINGS]
            + [var("Dragon", "object:" + names.DRAGON), var("KeyHeld", "float", default="0.0"), var("KeyFired", "bool"),
               var("Hint", "string", default=""), var("HintUntil", "float", default="0.0"), var("SaveDue", "bool"),
               var("DragonParked", "bool"), var("DragonMounted", "bool"), var("DragonDist", "float", default="0.0"),
               var("DragonLife", "float", default="100.0"), var("DragonWound", "float", default="0.0")])


def _pc(x): return x.call(K_GS, "GetPlayerController", PlayerIndex="0")
def _jodi(x): return x.call(K_GS, "GetPlayerCharacter", PlayerIndex="0")
def _dragon_ok(x): return x.call(K_SYS, "IsValid", Object=x.var("Dragon"))
def _eq(x, key, k): return x.m("EqualEqual_NameName", A=key, B=k)
def _s(x, a, b, pick): return x.m("SelectString", A=a, B=b, bPickA=pick)


def f_load_settings():
    g = G(); x = X(g, "ls")
    ex = x.do(K_GS, "DoesSaveGameExist", SlotName=names.SAVE_SLOT, UserIndex="0"); b = x.br("@%s.ReturnValue" % ex)
    ld = x.do(K_GS, "LoadGameFromSlot", SlotName=names.SAVE_SLOT, UserIndex="0")
    g.cast("ls_cast", names.SG, "@%s.ReturnValue" % ld, pure=False, miss="ignore")
    sg = "@ls_cast.AsSG ID"
    sets = [x.setv(n, x.var(n, cls=names.SG, obj=sg)) for n, _, _ in ST.SETTINGS]
    clamp = x.setv("CamDist", x.m("FClamp", Value=x.var("CamDist"), Min=num(ST.CAM_RANGE[0]), Max=num(ST.CAM_RANGE[1])))
    wclamp = x.setv("WoundSec", x.m("FClamp", Value=x.var("WoundSec"), Min=num(ST.WOUND_RANGE[0]), Max=num(ST.WOUND_RANGE[1])))
    g.chain("entry", ex, b); g.chain(b + ":then", ld, "ls_cast", *sets, clamp, wclamp)
    return fn("Load Settings", graph=g)


def f_save_settings():
    g = G(); x = X(g, "ss")
    mk = x.do(K_GS, "CreateSaveGameObject", SaveGameClass=names.SG_CLASS); sg = "@%s.ReturnValue" % mk
    sets = [x.setv(n, x.var(n), cls=names.SG, obj=sg) for n, _, _ in ST.SETTINGS]
    g.chain("entry", mk, *sets, x.do(K_GS, "SaveGameToSlot", SaveGameObject=sg, SlotName=names.SAVE_SLOT, UserIndex="0"))
    return fn("Save Settings", graph=g)


def f_save_soon():
    g = G(); x = X(g, "sn")
    g.chain("entry", x.setv("SaveDue", "true"), x.timer("Save Now", ST.SAVE_SOON))     # a new timer on the same event restarts it
    return fn("Save Soon", graph=g)


def f_hint():
    g = G(); x = X(g, "hi")
    g.chain("entry", x.setv("Hint", "@entry.Text"), x.setv("HintUntil", x.add(x.now(), ST.HINT_S)))
    return fn("Show Hint", [param("Text", "string")], graph=g)


def f_ensure_dragon():
    """Spawns the dragon once per map at the caller's location; it hides itself in its own BeginPlay until a command places it."""
    g = G(); x = X(g, "es")
    b = x.br(x.not_(_dragon_ok(x)))
    tf = x.m("MakeTransform", Location=x.loc(), Rotation=x.rot(0.0), Scale="1.0,1.0,1.0")
    g.n("es_sp", "spawn", **{"class": names.DRAGON_CLASS, "in": {"SpawnTransform": tf, "CollisionHandlingOverride": "AlwaysSpawn"}})
    g.chain("entry", b); g.chain(b + ":then", "es_sp", x.setv("Dragon", "@es_sp.ReturnValue"))
    return fn("Ensure Dragon", graph=g)


def f_find_spot():
    """Stage 1: the ground under the point CALL_DIST ahead of Jodi along her view's yaw; the dragon broadside, port side towards her."""
    g = G(); x = X(g, "fs")
    yaw = x.yaw_of(x.call(E_CTRL, "GetControlRotation", self=_pc(x)))
    ahead = x.m("GetForwardVector", InRot=x.rot(yaw))
    p = x.vadd(x.loc(_jodi(x)), x.vmul(ahead, ST.CALL_DIST))
    t, hit, hr = x.trace(x.up(p, ST.CALL_TRACE), x.up(p, -ST.CALL_TRACE), ignore=[_jodi(x), x.var("Dragon")])
    h = x.hit(hr)
    g.chain("entry", t, x.ret(Hit=hit, Loc=x.up("@%s.Location" % h, ST.CALL_LIFT), Yaw=x.add(yaw, ST.CALL_YAW)))
    return fn("Find Spot", outputs=[param("Hit", "bool"), param("Loc", VEC), param("Yaw", "float")], graph=g)


def f_call_dragon():
    g = G(); x = X(g, "cs")
    g.cast("cs_cj", P_JODI, _jodi(x), pure=False, miss="ignore")          # no Jodi (menus): nothing happens
    es = x.do_self("Ensure Dragon")
    bm = x.br(x.var("Mounted", cls=names.DRAGON, obj=x.var("Dragon")))
    fs = x.do_self("Find Spot"); bh = x.br("@%s.Hit" % fs)
    dragon = lambda: x.var("Dragon")
    place = [x.setv("CmdLoc", "@%s.Loc" % fs, cls=names.DRAGON, obj=dragon()), x.setv("CmdYaw", "@%s.Yaw" % fs, cls=names.DRAGON, obj=dragon()),
             x.setv("Cmd", CMD_PLACE, cls=names.DRAGON, obj=dragon())]
    g.chain("entry", "cs_cj", es, bm)
    g.chain(bm + ":then", x.do_self("Show Hint", Text=UI.HINT_ABOARD))
    g.chain(bm + ":else", fs, bh); g.chain(bh + ":then", *place); g.chain(bh + ":else", x.do_self("Show Hint", Text=UI.HINT_NO_SPOT))
    return fn("Call Dragon", graph=g)


def f_send_away():
    g = G(); x = X(g, "sa")
    bv = x.br(_dragon_ok(x)); bm = x.br(x.var("Mounted", cls=names.DRAGON, obj=x.var("Dragon")))
    g.chain("entry", bv); g.chain(bv + ":then", bm)
    g.chain(bm + ":then", x.do_self("Show Hint", Text=UI.HINT_LAND_FIRST))
    g.chain(bm + ":else", x.setv("Cmd", CMD_FAR, cls=names.DRAGON, obj=x.var("Dragon")))
    return fn("Send Away", graph=g)


def f_poll_key():
    """Held HOLD_S: send away (once per press). Let go before that: call."""
    g = G(); x = X(g, "pk")
    bv = x.br(x.and_(x.call(K_SYS, "IsValid", Object=_pc(x)), x.call(K_IN, "Key_IsValid", Key=x.var("CallKey"))))
    # only while Jodi (or the dragon she rides) is the view: not while a free camera flies with the same keys
    bd = x.br(x.and_(x.call(E_PC, "IsInputKeyDown", self=_pc(x), Key=x.var("CallKey")),
                     x.or_(x.sees(x.call(K_GS, "GetPlayerPawn", PlayerIndex="0")), x.sees(x.var("Dragon")))))
    bl = x.br(x.and_(x.ge(x.var("KeyHeld"), ST.HOLD_S), x.not_(x.var("KeyFired"))))
    bs = x.br(x.and_(x.gt(x.var("KeyHeld"), 0.0), x.not_(x.var("KeyFired"))))
    reset = lambda: [x.setv("KeyHeld", 0.0), x.setv("KeyFired", "false")]
    g.chain("entry", bv); g.chain(bv + ":then", bd); g.chain(bv + ":else", *reset())      # no controller or invalid key: start clean
    g.chain(bd + ":then", x.setv("KeyHeld", x.add(x.var("KeyHeld"), "@entry.DT")), bl)
    g.chain(bl + ":then", x.setv("KeyFired", "true"), x.do_self("Send Away"))
    g.chain(bd + ":else", bs); g.chain(bs + ":then", x.do_self("Call Dragon"), *reset()); g.chain(bs + ":else", *reset())
    return fn("Poll Key", [param("DT", "float")], graph=g)


def f_mirror():
    """The dragon's state into own variables (Status Text is pure and must not read a missing dragon); the camera factor to the dragon."""
    g = G(); x = X(g, "mi"); dragon = lambda: x.var("Dragon")
    bv = x.br(_dragon_ok(x)); bj = x.br(x.call(K_SYS, "IsValid", Object=_jodi(x)))
    g.chain("entry", bv)
    g.chain(bv + ":then", x.setv("DragonParked", x.var("Parked", cls=names.DRAGON, obj=dragon())),
            x.setv("DragonMounted", x.var("Mounted", cls=names.DRAGON, obj=dragon())),
            x.setv("CamScale", x.var("CamDist"), cls=names.DRAGON, obj=dragon()),
            x.setv("LookSkin", x.m("FTrunc", A=x.m("FClamp", Value=x.var("Skin"), Min="0.0", Max=num(len(names.SKIN_IDS) - 1))),
                   cls=names.DRAGON, obj=dragon()),
            x.setv("LookSaddle", x.gt(x.var("Saddle"), 0.5), cls=names.DRAGON, obj=dragon()),
            # stage 5: the fight settings to the dragon, his life and wound back
            x.setv("DamageOn", x.gt(x.var("DamageOn"), 0.5), cls=names.DRAGON, obj=dragon()),
            x.setv("GuardOn", x.gt(x.var("GuardOn"), 0.5), cls=names.DRAGON, obj=dragon()),
            x.setv("BurnFollowersS", x.gt(x.var("BurnFollowers"), 0.5), cls=names.DRAGON, obj=dragon()),
            x.setv("BurnJodiS", x.gt(x.var("BurnJodi"), 0.5), cls=names.DRAGON, obj=dragon()),
            x.setv("WoundWait", x.var("WoundSec"), cls=names.DRAGON, obj=dragon()),
            x.setv("FlyCam", x.gt(x.var("FlyCam"), 0.5), cls=names.DRAGON, obj=dragon()),
            x.setv("DragonLife", x.var("Life", cls=names.DRAGON, obj=dragon())),
            x.setv("DragonWound", x.var("WoundLeft", cls=names.DRAGON, obj=dragon())), bj)
    g.chain(bj + ":then", x.setv("DragonDist", x.dist(x.loc(_jodi(x)), x.loc(dragon()))))
    g.chain(bv + ":else", x.setv("DragonParked", "false"), x.setv("DragonMounted", "false"))
    return fn("Mirror", graph=g)


def f_cam_zoom():
    """idr-test-4 round 1 (2026-12-29), as DeadBMX's Cam Zoom: the mouse wheel zooms the dragon's camera while Jodi rides it, only without a
    mouse cursor (AltUI's panel, the game's menus). This frame's notches (up positive = closer) scale CamDist by CAM_ZOOM_STEP ** -notches
    within CAM_RANGE; saved soon; Mirror hands it to the dragon (CamScale), Helm glides the arm there. Jodi's game input is off while she
    rides (Board), so neither her view nor AltUI's own wheel zoom reads the wheel meanwhile."""
    g = G(); x = X(g, "cz"); pc = lambda: _pc(x)
    bv = x.br(x.and_(_dragon_ok(x), x.call(K_SYS, "IsValid", Object=pc())))
    bm = x.br(x.and_(x.var("Mounted", cls=names.DRAGON, obj=x.var("Dragon")), x.not_(x.var("bShowMouseCursor", cls=E_PC, obj=pc())),
                     x.sees(x.var("Dragon"))))                                    # not while a free camera holds the view
    wa = x.call(E_PC, "GetInputAnalogKeyState", self=pc(), Key=ST.WHEEL_AXIS)
    bn = x.br(x.m("NotEqual_FloatFloat", A=wa, B="0.0"))
    z = x.m("FClamp", Value=x.mul(x.var("CamDist"), x.m("MultiplyMultiply_FloatFloat", Base=num(ST.CAM_ZOOM_STEP), Exp=x.mul(wa, -1.0))),
            Min=num(ST.CAM_RANGE[0]), Max=num(ST.CAM_RANGE[1]))
    g.chain("entry", bv); g.chain(bv + ":then", bm); g.chain(bm + ":then", bn)
    g.chain(bn + ":then", x.setv("CamDist", z), x.do_self("Save Soon"))
    return fn("Cam Zoom", graph=g)


def f_status_text():
    """ui.status: a hint while it lasts, else wounded (seconds left), Away, Riding / Waiting with his life."""
    g = G(); x = X(g, "tx")
    i2s = lambda f: x.call(K_STR, "Conv_IntToString", InInt=x.m("FTrunc", A=f))
    cat = lambda *parts: _cat(x, parts)
    life = i2s(x.var("DragonLife"))
    p = UI.PARKED.replace("%%", "%").split("%d")
    parked = cat(p[0], i2s(x.div(x.var("DragonDist"), 100.0)), p[1], life, p[2])
    a = UI.ABOARD.replace("%%", "%").split("%d"); aboard = cat(a[0], life, a[1])
    w = UI.WOUNDED.split("%d"); wounded = cat(w[0], i2s(x.add(x.var("DragonWound"), 0.999)), w[1])
    where = _s(x, wounded, _s(x, UI.AWAY, _s(x, aboard, parked, x.var("DragonMounted")), x.not_(x.var("DragonParked"))),
               x.gt(x.var("DragonWound"), 0.0))
    g.chain("entry", x.ret(Out=_s(x, x.var("Hint"), where, x.lt(x.now(), x.var("HintUntil")))))
    return fn("Status Text", outputs=[param("Out", "string")], graph=g, pure=True)


def _cat(x, parts):
    out = parts[0]
    for p in parts[1:]: out = x.call(K_STR, "Concat_StrStr", A=out, B=p)
    return out


def f_get_value():
    g = G(); x = X(g, "gv"); out = "0.0"
    for k, (_, scale, _, _) in UI.VALUES.items(): out = x.sel(_eq(x, "@entry.Key", k), x.mul(x.var(k), scale), out)
    g.chain("entry", x.ret(Value=out))
    return fn(mu.GET_VALUE, graph=g)


def f_get_color():
    g = G(); x = X(g, "gc"); g.chain("entry", x.ret(Color=WHITE))          # no colour fields yet
    return fn(mu.GET_COLOR, graph=g)


def f_get_text():
    g = G(); x = X(g, "gt"); g.chain("entry", x.ret(Text=x.self_fn("Status Text")))   # the only text field is the status line
    return fn(mu.GET_TEXT, graph=g)


def f_get_key():
    g = G(); x = X(g, "gk"); g.chain("entry", x.ret(Pressed=x.var(UI.KEYS[0])))
    return fn(mu.GET_KEY, graph=g)


def f_get_greyed():
    g = G(); x = X(g, "gg"); out = "false"
    for k, toggle in UI.GREYED.items(): out = x.or_(out, x.and_(_eq(x, "@entry.Key", k), x.lt(x.var(toggle), 0.5)))
    g.chain("entry", x.ret(Greyed=out))
    return fn(mu.GET_GREYED, graph=g)


def event_graph():
    g = G(); x = X(g, "eg")
    g.event("bp", E_ACTOR, "ReceiveBeginPlay"); g.chain("bp", x.do_self("Load Settings"))
    g.event("tk", E_ACTOR, "ReceiveTick"); g.chain("tk", x.do_self("Poll Key", DT="@tk.DeltaSeconds"), x.do_self("Cam Zoom"), x.do_self("Mirror"))
    g.custom("sn", "Save Now"); b = x.br(x.var("SaveDue"))
    g.chain("sn", b); g.chain(b + ":then", x.setv("SaveDue", "false"), x.do_self("Save Settings"))
    g.event("ep", E_ACTOR, "ReceiveEndPlay"); be = x.br(x.var("SaveDue"))
    g.chain("ep", be); g.chain(be + ":then", x.setv("SaveDue", "false"), x.do_self("Save Settings"))
    # On AltUI Changed: the wound slider, the choice and toggles, the two buttons (also from the quick menu)
    g.event("oc", mu.INTERFACE_CLASS, mu.ON_CHANGED)
    _, wsc, wlo, whi = UI.VALUES["WoundSec"]
    bw = x.br(_eq(x, "@oc.Key", "WoundSec"))
    b2 = x.br(_eq(x, "@oc.Key", UI.BUTTON_CALL)); b3 = x.br(_eq(x, "@oc.Key", UI.BUTTON_AWAY))
    g.chain("oc", bw)
    g.chain(bw + ":then", x.setv("WoundSec", x.m("FClamp", Value=x.div("@oc.Value", wsc), Min=num(wlo), Max=num(whi))), x.do_self("Save Soon"))
    # the two look fields: stored (rounded and clamped) and saved soon; Mirror hands them to the dragon
    looks = []
    for k in ["Skin"] + UI.TOGGLES:
        _, sc, lo_, hi_ = UI.VALUES[k]; looks.append((k, x.br(_eq(x, "@oc.Key", k)), sc, lo_, hi_))
    g.chain(bw + ":else", looks[0][1])
    for i, (k, bk, sc, lo_, hi_) in enumerate(looks):
        g.chain(bk + ":then", x.setv(k, x.m("FClamp", Value=x.m("Conv_IntToFloat", InInt=x.m("Round", A=x.div("@oc.Value", sc))), Min=num(lo_), Max=num(hi_))),
                x.do_self("Save Soon"))
        g.chain(bk + ":else", looks[i + 1][1] if i + 1 < len(looks) else b2)
    g.chain(b2 + ":then", x.do_self("Call Dragon"))
    g.chain(b2 + ":else", b3); g.chain(b3 + ":then", x.do_self("Send Away"))
    # On AltUI Key Changed: the call key, saved at once
    g.event("ok", mu.INTERFACE_CLASS, mu.ON_KEY); bk = x.br(_eq(x, "@ok.Key", UI.KEYS[0]))
    # a newly bound key may still be held down: neither call on release nor send away while held (Poll Key's release path resets both)
    g.chain("ok", bk); g.chain(bk + ":then", x.setv(UI.KEYS[0], "@ok.Pressed"), x.setv("KeyHeld", 0.0), x.setv("KeyFired", "true"),
                               x.do_self("Save Settings"))
    return g


def caller_bp():
    return blueprint(names.CALLER, E_ACTOR, variables=variables(), event_graph=event_graph(), defaults={"bCanBeDamaged": False},
                     interfaces=[mu.INTERFACE],
                     functions=[f_load_settings(), f_save_settings(), f_save_soon(), f_hint(), f_ensure_dragon(), f_find_spot(), f_call_dragon(),
                                f_send_away(), f_poll_key(), f_cam_zoom(), f_mirror(), f_status_text(), f_get_value(), f_get_color(), f_get_text(),
                                f_get_key(), f_get_greyed()])
