"""Stage 5: life, wounding and guard in BP_ID_Dragon (the rules and numbers: scripts/ignisdraconis/combat.py, stage 5 part).
  Life Tick    every tick while shown: zombies close to his body hurt him (DamageOn), he heals after REGEN_WAIT; at 0: Get Wounded
  Get Wounded  she is thrown off, he leaves (taking off on the ground), WoundLeft = the page's wait; called meanwhile he does not come
  Guard Tick   every tick while parked, nobody aboard, on the ground, GuardOn: the nearest alive zombie within GUARD_RANGE -> an attack
               in reach (GuardMelee), else he turns on the spot to it and breathes fire at it once it is ahead (GuardFire, GuardAim)
The page's settings arrive from BP_ID_Caller's Mirror: DamageOn, WoundWait (s), GuardOn, BurnFollowersS, BurnJodiS."""
from bpdsl import G, fn, param, var, K_SYS, K_GS, E_ACTOR, P_CB
from id_expr import X, num, VEC, E_CHAR, E_SCENECOMP
from ignisdraconis import combat as C, anims as A, flight as F
import id_bp_combat as CB


def variables():
    return [var("DamageOn", "bool", default="true"), var("WoundWait", "float", default=repr(C.WOUND_WAIT)),
            var("GuardOn", "bool", default="true"), var("BurnFollowersS", "bool"), var("BurnJodiS", "bool"),
            var("Life", "float", default=repr(C.LIFE)), var("WoundLeft", "float", default="0.0"), var("SinceHurt", "float", default="100.0"),
            var("Biters", "int", default="0"), var("GuardFire", "bool"), var("GuardMelee", "bool"), var("GuardAim", VEC),
            var("GBest", "float", default="0.0"), var("GTarget", "object:" + P_CB)]


def f_life_tick():
    g = G(); x = X(g, "lt"); dt = "@entry.DT"
    me = x.loc()
    head = CB._sock(x, "head")
    a, fe, cc, c = CB._cb_loop(g, x, "l")
    near = x.or_(x.le(x.dist(me, x.loc(c)), C.HURT_R * 100.0), x.le(x.dist(head, x.loc(c)), C.HURT_HEAD_R * 100.0))
    b = x.br(x.and_(CB._is_zombie(g, x, c), x.gt(x.var("Health", P_CB, c), 0.0), near))
    count = x.setv("Biters", x.addi(x.var("Biters"), 1))
    hurt = x.and_(x.var("DamageOn"), x.gti(x.var("Biters"), 0), x.le(x.var("WoundLeft"), 0.0))
    bh = x.br(hurt)
    dmg = [x.setv("Life", x.sub(x.var("Life"), x.mul(x.mul(x.i2f(x.var("Biters")), C.ZOMBIE_DPS), dt))), x.setv("SinceHurt", 0.0)]
    heal = [x.setv("SinceHurt", x.add(x.var("SinceHurt"), dt)),
            x.setv("Life", x.sel(x.ge(x.var("SinceHurt"), C.REGEN_WAIT), x.fmin(x.add(x.var("Life"), x.mul(C.REGEN, dt)), C.LIFE), x.var("Life")))]
    bw = x.br(x.and_(x.le(x.var("Life"), 0.0), x.le(x.var("WoundLeft"), 0.0)))
    g.chain("entry", x.setv("Biters", 0), a, fe); g.chain(fe, cc, b); g.chain(b + ":then", count)
    g.chain(fe + ":Completed", bh); g.chain(bh + ":then", *dmg, bw); g.chain(bh + ":else", *heal, bw)
    g.chain(bw + ":then", x.do_self("Get Wounded"))
    return fn("Life Tick", [param("DT", "float")], graph=g)


def f_get_wounded():
    g = G(); x = X(g, "gw")
    bm = x.br(x.var("Mounted"))
    bg = x.br(x.eqi(x.var("Fly"), F.GROUND))
    leave = [x.setv("WoundLeft", x.var("WoundWait")), x.setv("Life", C.LIFE), x.setv("GuardFire", "false"), x.setv("GuardMelee", "false"),
             x.do_self("Flames Off"), x.setv("Melee", -1), bm]
    import id_bp_dragon as D
    g.chain("entry", D.roar(x, pitch=1.25, vol=1.0), *leave)                          # stage 7: a pained roar
    g.chain(bm + ":then", x.do_self("Leave Seat"), bg); g.chain(bm + ":else", bg)
    g.chain(bg + ":then", x.do_self("Start TakeOff"), x.setv("Auto", F.AUTO_DEPART))
    g.chain(bg + ":else", x.setv("Auto", F.AUTO_DEPART), x.setv("FlyT", 0.0))
    return fn("Get Wounded", graph=g)


def f_guard_tick():
    g = G(); x = X(g, "gd"); dt = "@entry.DT"
    me = x.loc()
    yaw = CB._yaw(x)
    a, fe, cc, c = CB._cb_loop(g, x, "g")
    d = x.dist2d(me, x.loc(c))
    take = x.br(x.and_(CB._is_zombie(g, x, c), x.gt(x.var("Health", P_CB, c), 0.0), x.le(d, C.GUARD_RANGE * 100.0), x.lt(d, x.var("GBest"))))
    pick = [x.setv("GBest", d), x.setv("GTarget", c)]
    tgt = lambda: x.var("GTarget")
    have = x.br(FI_valid(x, tgt()))
    ang = x.m("NormalizeAxis", Angle=x.sub(x.yaw_to(me, x.loc(tgt())), yaw))
    dm = x.div(x.var("GBest"), 100.0)
    ab = x.abs_(ang)
    reach = x.or_(x.and_(x.le(ab, C.FRONT), x.le(dm, C.BITE_R)), x.and_(x.gt(ab, C.FRONT), x.le(ab, C.SIDE), x.le(dm, C.CLAW_R)),
                  x.and_(x.gt(ab, C.SIDE), x.le(dm, C.TAIL_R)))
    bmel = x.br(reach)
    ahead = x.and_(x.le(ab, C.GUARD_AIM), x.le(dm, C.FIRE_RANGE))
    jaw = CB._mouth(x)
    aim = x.normal(x.vsub(x.up(x.loc(tgt()), C.GUARD_AIM_UP * 100.0 - 90.0), jaw))
    lim = x.mul(A.TURN_RATE, dt)
    turn = x.do(E_ACTOR, "K2_SetActorRotation", self=x.me(), NewRotation=x.rot(x.add(yaw, x.m("FClamp", Value=ang, Min=x.mul(lim, -1.0), Max=lim))),
                bTeleportPhysics="false")
    want_turn = x.setv("WantTurn", x.seli(x.gt(ab, C.GUARD_AIM), x.seli(x.gt(ang, 0.0), 1, -1), 0))
    none = [x.setv("GuardFire", "false"), x.setv("WantTurn", 0)]
    g.chain("entry", x.setv("GBest", 1.0e7), x.setv("GTarget", "None"), a, fe); g.chain(fe, cc, take); g.chain(take + ":then", *pick)
    g.chain(fe + ":Completed", have)
    g.chain(have + ":else", *none)
    g.chain(have + ":then", bmel)
    g.chain(bmel + ":then", x.setv("GuardMelee", "true"), x.setv("GuardFire", "false"), x.setv("WantTurn", 0))
    g.chain(bmel + ":else", x.setv("GuardFire", ahead), x.setv("GuardAim", aim), turn, want_turn)
    return fn("Guard Tick", [param("DT", "float")], graph=g)


def FI_valid(x, o): return x.call(K_SYS, "IsValid", Object=o)


def functions():
    return [f_life_tick(), f_get_wounded(), f_guard_tick()]
