"""BP_ID_DragonUse: a child of the game's ItemComponent that overrides "Use Item" and only notes the request (Requested, Who); the
dragon reads it on its next tick, so the component holds no reference to the dragon class. Plus what the kit's stubs of the game's
classes need for it and for the camera: "Use Item" with the game's signature, the controller's look input, Jodi's view sensitivity
(names and types as in the game, internal design notes and 2026-11-08-blickeingabe-fremde-kamera.md).
The same additions as an earlier map's boat makes; an augment only adds what is missing."""
from bpdsl import G, blueprint, fn, param, var, E_CHARACTER, P_CB, P_CPB, P_ITEMCOMP, P_JODI, P_PC
from ignisdraconis import names


def use_class():
    g = G()
    g.set("sr", "Requested", inp={"Requested": "true"}); g.set("sw", "Who", inp={"Who": "@entry.Player"})
    g.n("ret", "return", inp={"finished": "true"}); g.chain("entry", "sr", "sw", "ret")
    return blueprint(names.USE, P_ITEMCOMP, functions=[fn("Use Item", graph=g, override=True)],
                     variables=[var("Requested", "bool"), var("Who", "object:" + E_CHARACTER)])


def augments():
    # first: a stub of other builds puts Is Alive ? on the kit's Character_Base, which collides with the kit's Jodi and Zombie_Base
    # (compile/cook: "function name ... is already used"); AltUI and SniperAX remove it the same way
    return [blueprint(P_CB, mode="augment", remove_functions=["Is Alive ?"]),
            blueprint(P_ITEMCOMP, mode="augment", functions=[fn("Use Item", [param("Player", "object:" + P_CPB)], [param("finished", "bool")])]),
            blueprint(P_PC, mode="augment", variables=[var("Input Look Values", "struct:/Script/CoreUObject.Vector")]),
            blueprint(P_JODI, mode="augment", variables=[var("View Sensitivity", "float")],
                      functions=[fn("Holster Weapon", [param("immediately", "bool")])]),          # idr-test-10: weapon away on mounting
            blueprint(P_CPB, mode="augment", variables=[var("Wanna Equip", "bool")])]               # (as DeadSk8's Holster)
