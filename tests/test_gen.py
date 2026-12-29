import json, os, sys, unittest
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(W, "scripts"), os.path.join(W, "assets", "gen")]
from ignisdraconis.paths import altui_dev
sys.path.insert(0, os.path.join(altui_dev(), "assets", "gen"))
from ignisdraconis import names, dragon as S, settings as ST


def funcs(bp): return {f["name"]: f for f in bp["functions"]}
def vars_(bp): return {v["name"] for v in bp["variables"]}
def comps(bp): return {c["name"]: c for c in bp["components"]}


def text(o):
    """The whole asset as JSON text (graphs included), for searches that do not depend on the DSL's dict layout."""
    return json.dumps(o, default=lambda v: v.json() if hasattr(v, "json") else str(v))


def graphs(bp):
    """(label, graph) of every function graph and the event graph of a generated Blueprint."""
    out = [(f["name"], f["graph"]) for f in bp.get("functions", []) if "graph" in f]
    if bp.get("event_graph"): out.append(("EventGraph", bp["event_graph"]))
    return out


def calls_self(f, name): return '"function": "%s"' % name in text(f)


class ExprTest(unittest.TestCase):
    def test_no_cat_parts(self):
        with open(os.path.join(W, "assets", "gen", "id_expr.py")) as fh: src = fh.read()
        self.assertNotIn("velvetpaws", src); self.assertNotIn("_vp_", src)
        import id_expr
        for gone in ("dbg", "scale", "hh"): self.assertFalse(hasattr(id_expr.X, gone), gone)


class UseTest(unittest.TestCase):
    def test_use_class_overrides_use_item(self):
        import id_bp_use as U
        bp = U.use_class()
        self.assertEqual(bp["path"], names.USE)
        self.assertEqual(vars_(bp), {"Requested", "Who"})
        f = funcs(bp)["Use Item"]; self.assertTrue(f.get("override"))

    def test_augments_only_add_to_game_stubs(self):
        import id_bp_use as U
        for a in U.augments():
            self.assertEqual(a.get("mode"), "augment"); self.assertTrue(a["path"].startswith("/Game/Project/"), a["path"])


class DragonTest(unittest.TestCase):
    def setUp(self):
        import id_bp_dragon as DR
        self.DR = DR; self.bp = DR.dragon_bp()

    def test_a_character(self):
        self.assertEqual(self.bp["parent"], "/Script/Engine.Character")
        d = self.bp["defaults"]
        self.assertEqual((d["AutoPossessAI"], d["AutoPossessPlayer"], d["bCanBeDamaged"]), ("Disabled", "Disabled", False))

    def test_components_from_the_measure_table(self):
        c = comps(self.bp)
        self.assertEqual(set(c), {"Body", "Saddle", "Use", "Seat", "Arm", "Cam", "Breath", "WindSnd", "Hull", "HullNeck", "HullTail"})
        # Breath: stage 4, WindSnd: 7, Hull*: 2026-12-29 (block figures instead of the mesh's physics asset)
        for n in ("Hull", "HullNeck", "HullTail"):
            self.assertEqual(c[n]["parent"], "Body", n); b = c[n]["properties"]["BodyInstance"]
            self.assertIn('Channel="Pawn",Response=ECR_Block', b); self.assertIn('Channel="WorldStatic",Response=ECR_Ignore', b)
            self.assertIn('Channel="Camera",Response=ECR_Ignore', b)
        self.assertNotIn("parent", c["Body"])                                     # under the inherited capsule (the root)
        self.assertIn("Z=%r" % (-S.CAPSULE_HH * 100.0), str(c["Body"]))           # the table's ground under the capsule's middle
        for n in ("Saddle", "Use", "Seat", "Arm"): self.assertEqual(c[n]["parent"], "Body", n)
        sx, sy, sz = S.cm(S.SEAT)
        self.assertIn("X=%r,Y=%r,Z=%r" % (sx, sy, sz), str(c["Seat"]))
        self.assertIn(repr(S.ARM_PARK * 100.0), str(c["Arm"]))
        self.assertIn(names.obj(names.SK_SADDLE), str(c["Saddle"])); self.assertIn("NoCollision", str(c["Saddle"]))
        self.assertIn(names.obj(names.MESH_USE), str(c["Use"])); self.assertIn(names.USE, str(c["Use"]))

    def test_saddle_follows_the_dragon_and_the_look_applies(self):
        eg = text(self.bp["event_graph"])
        self.assertIn('"SetMasterPoseComponent"', eg); self.assertIn("Apply Look", eg)
        al = text(funcs(self.bp)["Apply Look"])
        for p in names.PARTS:
            for sid in names.SKIN_IDS: self.assertIn(names.obj(names.mi(p, sid)), al)
        for slot in names.DRAGON_SLOTS: self.assertIn('"%s"' % slot, al)
        self.assertIn('"SetVisibility"', al)

    def test_inherited_components(self):
        sub = {s["component"]: s for s in self.DR.dragon_subobjects()}
        self.assertEqual(set(sub), {"CapsuleComponent", "CharacterMovement", "Mesh"})
        self.assertTrue(all(s["path"] == names.DRAGON for s in sub.values()))
        cap = sub["CapsuleComponent"]["properties"]
        self.assertEqual((cap["CapsuleRadius"], cap["CapsuleHalfHeight"]), (S.CAPSULE_R * 100.0, S.CAPSULE_HH * 100.0))
        self.assertIn('CollisionProfileName="Pawn"', cap["BodyInstance"])
        self.assertTrue(sub["CharacterMovement"]["properties"]["bRunPhysicsWithNoController"])
        mesh = sub["Mesh"]["properties"]
        self.assertEqual(mesh["SkeletalMesh"], names.obj(names.SK_DRAGON)); self.assertIn("Z=%r" % (-S.CAPSULE_HH * 100.0), mesh["RelativeLocation"])
        self.assertIn("NoCollision", mesh["BodyInstance"])       # 2026-12-29: the Hull components block (its wing bodies were a wall)

    def test_interface_to_the_caller(self):
        self.assertTrue({"Cmd", "CmdLoc", "CmdYaw", "CamScale", "Parked", "Mounted", "LookSkin", "LookSaddle"} <= vars_(self.bp))
        self.assertEqual((self.DR.CMD_NONE, self.DR.CMD_PLACE, self.DR.CMD_FAR), (0, 1, 2))

    def test_functions(self):
        self.assertEqual(set(funcs(self.bp)), {"Seat Escort", "Unseat Escort", "Escort Step", "AltUI Vehicle Summon", "AltUI Vehicle State", "Fly In",
                                               "Life Tick", "Get Wounded", "Guard Tick", "Fire Manager", "In Cone", "Breathe Fire", "Flames On", "Flames Off", "Melee Start", "Strike", "Combat Tick", "Show Ember",
                                               "Start TakeOff", "Start Land", "Go Far", "Flight Tick", "Flight Look", "Fit Rider", "Board", "Leave Seat", "Helm", "Do Command", "Apply Look", "Ride Input", "Anim Tick",
                                               "Phase Tick", "Start Dismount", "Body Tick"})

    def test_fit_rider_scales_mesh_body_and_seat(self):
        """idr-test-2 2.4: the dragon at her body scale (Mesh, Body by h, Seat by 1/h), at placing and boarding"""
        fr = text(funcs(self.bp)["Fit Rider"])
        self.assertEqual(fr.count('"SetRelativeScale3D"'), 3)
        for f in ("Board", "Do Command"): self.assertIn("Fit Rider", text(funcs(self.bp)[f]))

    def test_movement_off_while_far_on_when_placed(self):
        dc = text(funcs(self.bp)["Do Command"])
        self.assertIn('"Go Far"', dc); self.assertIn('"DisableMovement"', text(funcs(self.bp)["Go Far"]))   # stage 3: far via Go Far
        self.assertIn("MOVE_Falling", dc); self.assertIn('"Fly In"', dc); self.assertIn("MOVE_Flying", text(funcs(self.bp)["Fly In"]))
        self.assertIn('"DisableMovement"', text(self.bp["event_graph"]))

    def test_no_gamepad(self):
        self.assertNotIn("Gamepad", text(self.bp)); self.assertNotIn("gamepad", text(self.bp))

    def test_no_possess(self):
        self.assertNotIn("Possess", text(self.bp).replace("AutoPossessAI", "").replace("AutoPossessPlayer", ""))


class CallerTest(unittest.TestCase):
    def setUp(self):
        import id_bp_caller as C
        import modui as MU
        self.C = C; self.MU = MU; self.bp = C.caller_bp()

    def test_settings_on_caller_and_save_game(self):
        want = {n for n, _, _ in ST.SETTINGS}
        self.assertTrue(want <= vars_(self.bp)); self.assertEqual(vars_(self.C.save_game()), want)

    def test_implements_the_mod_interface(self):
        MU = self.MU
        self.assertEqual(self.bp["interfaces"], [MU.INTERFACE])
        self.assertTrue({MU.GET_VALUE, MU.GET_COLOR, MU.GET_TEXT, MU.GET_KEY, MU.GET_GREYED} <= set(funcs(self.bp)))

    def test_functions(self):
        self.assertTrue({"Load Settings", "Save Settings", "Save Soon", "Ensure Dragon", "Find Spot", "Call Dragon", "Send Away", "Poll Key",
                         "Mirror", "Show Hint", "Status Text"} <= set(funcs(self.bp)))

    def test_status_text_is_pure(self):
        self.assertTrue(funcs(self.bp)["Status Text"].get("pure"))

    def test_talks_to_the_dragon_through_variables_only(self):
        for name, f in funcs(self.bp).items():
            for dragon_fn in ("Board", "Leave Seat", "Helm", "Do Command"): self.assertFalse(calls_self(f, dragon_fn), (name, dragon_fn))
        # no call node on the dragon's class either: only get/set nodes (and the spawn node) may name it
        for gname, g in graphs(self.bp):
            for n in g["nodes"]:
                if n["kind"] == "call": self.assertNotIn(n.get("class"), (names.DRAGON, names.DRAGON_CLASS), (gname, n["id"]))

    def test_find_spot_ignores_jodi_and_the_dragon(self):
        g = funcs(self.bp)["Find Spot"]["graph"]; nodes = {n["id"]: n for n in g["nodes"]}
        tr = [n for n in g["nodes"] if n.get("function") == "LineTraceSingle"][0]
        arr = nodes[tr["in"]["ActorsToIgnore"].lstrip("@").split(".")[0]]
        self.assertEqual((arr["kind"], arr["count"]), ("make_array", 2))
        getters = [nodes[v.lstrip("@").split(".")[0]] for v in arr["in"].values()]
        self.assertIn("Dragon", [n.get("var") for n in getters if n["kind"] == "get"])

    @staticmethod
    def _sets(g, start):
        """Variables set by the exec chain that begins with `start` (an id or "id:pin")."""
        nodes = {n["id"]: n for n in g["nodes"]}
        for ch in g["exec"]:
            if ch[0] == start: return {nodes[i]["var"] for i in ch[1:] if nodes[i]["kind"] == "set"}
        return None

    def test_key_changed_resets_the_press_state(self):
        g = self.bp["event_graph"]; nodes = {n["id"]: n for n in g["nodes"]}
        bk = [c[1] for c in g["exec"] if c[0] == "ok"][0]
        got = self._sets(g, bk + ":then")
        self.assertTrue({"CallKey", "KeyHeld", "KeyFired"} <= got, got)
        fired = [n for n in g["nodes"] if n["kind"] == "set" and n["var"] == "KeyFired" and n["in"].get("KeyFired") == "true"]
        self.assertTrue(fired)

    def test_poll_key_invalid_path_resets_both(self):
        g = funcs(self.bp)["Poll Key"]["graph"]
        bv = [c[1] for c in g["exec"] if c[0] == "entry"][0]
        self.assertEqual(self._sets(g, bv + ":else"), {"KeyHeld", "KeyFired"})

    def test_no_gamepad(self):
        self.assertNotIn("Gamepad", text(self.bp))


class WiringTest(unittest.TestCase):
    """Every id an exec chain, a link or an "@id.Pin" input names exists in its graph; no id twice. A function graph's own entry
    (parameters and the start of its exec chain) is not a node: "entry" is valid only there."""

    @staticmethod
    def _refs(v):
        if isinstance(v, str):
            if v.startswith("@"): yield v[1:].split(".")[0]
        elif isinstance(v, dict):
            for x in v.values(): yield from WiringTest._refs(x)
        elif isinstance(v, (list, tuple)):
            for x in v: yield from WiringTest._refs(x)

    def check(self, label, g, is_fn):
        ids = [n["id"] for n in g["nodes"]]
        self.assertEqual(len(ids), len(set(ids)), (label, "duplicate ids"))
        ok = set(ids) | ({"entry"} if is_fn else set())
        for ch in g["exec"]:
            for i in ch: self.assertIn(i.split(":")[0], ok, (label, "exec", i))
        for n in g["nodes"]:
            for r in self._refs(n.get("in", {})): self.assertIn(r, ok, (label, n["id"], r))
        for a, b in g["links"]:
            for e in (a, b): self.assertIn(e.split(".")[0].split(":")[0], ok, (label, "link", a, b))

    def test_every_graph_of_every_asset(self):
        import gen_ignisdraconis as GEN
        seen = 0
        for a in GEN.build():
            for f in a.get("functions", []):
                if "graph" in f: self.check("%s/%s" % (a["path"], f["name"]), f["graph"], True); seen += 1
            if a.get("event_graph"): self.check(a["path"] + "/EventGraph", a["event_graph"], False); seen += 1
        self.assertGreater(seen, 20)

    def test_cast_outputs_in_the_engine_spelling(self):
        """A cast's output is "As" + the class's display name, underscores shown as spaces ("AsSG ID", "AsTKA Controller")."""
        import gen_ignisdraconis as GEN, re
        seen = 0
        for a in GEN.build():
            for label, g in graphs(a):
                casts = {n["id"] for n in g["nodes"] if n.get("kind") == "cast"}
                for c in casts:
                    for pin in re.findall(r'"@?%s\.(As[^"]*)"' % re.escape(c), text(g)):
                        self.assertNotIn("_", pin, (a["path"], label, pin)); seen += 1
        self.assertGreaterEqual(seen, 3)

    def test_no_function_named_like_a_variable(self):
        """BPGen cannot resolve a call_self to a function that shares its name with a variable of the Blueprint (the call node gets
        no pins: "pin not found ... pins:" at the first compile, 2026-11-24 "Hint")."""
        import gen_ignisdraconis as GEN
        norm = lambda n: n.lower().replace(" ", "").replace("_", "")      # as BPGen compares names (BPGenGraph.cpp Norm)
        for a in GEN.build():
            fns = {norm(f["name"]): f["name"] for f in a.get("functions", [])}
            vs = {norm(v["name"]): v["name"] for v in a.get("variables", [])}
            vs.update({norm(c["name"]): c["name"] for c in a.get("components", []) if "name" in c})   # 2026-12-28: a component too ("Breath")
            clash = sorted((fns[k], vs[k]) for k in set(fns) & set(vs))
            self.assertFalse(clash, (a["path"], clash))
        self.assertEqual(norm("Show_hint"), norm("Show Hint"))


class BuildTest(unittest.TestCase):
    def test_order_classes_before_tables(self):
        import gen_ignisdraconis as GEN
        paths = [a["path"] for a in GEN.build()]
        i = lambda p: len(paths) - 1 - paths[::-1].index(p)      # the full build of a class (stage 6 declares some first)
        self.assertLess(i(names.USE), i(names.DRAGON)); self.assertLess(i(names.DRAGON), i(names.CALLER)); self.assertLess(i(names.SG), i(names.CALLER))
        for t in ("/AltUI_Entries", "/AltUI_Fields", "/TKA_BlueprintLoader", "/TKA_Mod_Table"):
            self.assertLess(i(names.CALLER), i(names.ROOT + t), t)

    def test_loader_row_names_the_caller(self):
        import gen_ignisdraconis as GEN
        t = [a for a in GEN.build() if a["path"] == names.ROOT + "/TKA_BlueprintLoader"][0]
        self.assertEqual(t["rows"], {names.MOD: {"Actor Class": names.CALLER_CLASS}})

    def test_pak_assets_cover_every_created_asset(self):
        import gen_ignisdraconis as GEN
        made = {a["path"][len(names.ROOT) + 1:] for a in GEN.build() if a["path"].startswith(names.ROOT) and a.get("mode") != "augment"}
        self.assertTrue(made <= set(names.pak_assets()), made - set(names.pak_assets()))

    def test_subobject_defaults_after_the_dragon(self):
        import gen_ignisdraconis as GEN
        a = GEN.build(); kinds = [(x["type"], x["path"]) for x in a]
        first = len(kinds) - 1 - kinds[::-1].index(("blueprint", names.DRAGON))      # after the full build
        subs = [i for i, k in enumerate(kinds) if k == ("subobject_defaults", names.DRAGON)]
        self.assertEqual(len(subs), 3); self.assertTrue(all(i > first for i in subs))

if __name__ == "__main__":
    unittest.main()
