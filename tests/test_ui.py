import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from ignisdraconis import ui as UI, settings as ST

TYPES = ["Header", "Button", "Toggle", "Slider", "Choice", "Number", "Color", "Text", "Info", "Key", "Tab"]   # AltUI modui.TYPES


class UiTest(unittest.TestCase):
    def test_rows_prefixed_and_unique(self):
        rows = UI.field_rows()
        self.assertEqual(len(rows), len(UI.FIELDS))
        self.assertTrue(all(r.startswith("ID_") for r in rows))
        self.assertEqual([r["Key"] for r in rows.values()], [k for k, _, _, _, _ in UI.FIELDS])
        self.assertTrue(all(r["Entry"] == UI.ENTRY and r["Type"] in TYPES for r in rows.values()))

    def test_order_ascending(self):
        orders = [o for _, _, _, o, _ in UI.FIELDS]
        self.assertEqual(orders, sorted(orders)); self.assertEqual(len(orders), len(set(orders)))

    def test_slider_has_range(self):
        r = UI.field_rows()["ID_WoundSec"]
        self.assertEqual((r["Min"], r["Max"]), ST.WOUND_RANGE); self.assertEqual(r["Min"], 10.0)      # idr-test-5: down to 10 s
        self.assertEqual(UI.default("WoundSec"), 20.0)

    def test_camera_by_wheel_not_on_page(self):
        # 2026-12-29: the mouse wheel zooms (the caller's Cam Zoom); CamDist is saved but has no field
        self.assertNotIn("CamDist", {k for k, _, _, _, _ in UI.FIELDS}); self.assertLess(ST.CAM_RANGE[0], 0.2)

    def test_fly_by_keys_default(self):
        self.assertIn("FlyCam", UI.TOGGLES); self.assertEqual(UI.default("FlyCam"), 0.0)

    def test_every_setting_has_a_field(self):
        keys = {k for k, _, _, _, _ in UI.FIELDS}
        self.assertTrue({n for n, _, _ in ST.SETTINGS} - {"CamDist"} <= keys)
        self.assertEqual(set(UI.VALUES) | set(UI.KEYS) | {"CamDist"}, {n for n, _, _ in ST.SETTINGS})

    def test_skin_choice_and_saddle_toggle(self):
        from ignisdraconis import skins as SK
        rows = UI.field_rows()
        self.assertEqual(rows["ID_Skin"]["Options"], [s["name"] for s in SK.SKINS]); self.assertEqual(rows["ID_Saddle"]["Type"], "Toggle")
        self.assertEqual((UI.default("Skin"), UI.default("Saddle")), (0.0, 1.0))         # spec: ember on black, saddle on
        self.assertEqual(UI.from_ui("Skin", 7.0), 3.0)

    def test_entry_row(self):
        self.assertEqual(UI.entry_rows("/Game/X.X_C"), {"IgnisDraconis": {"Caption": "Ignis Draconis", "Actor": "/Game/X.X_C", "Order": 0}})

    def test_value_round_trip_and_clamp(self):
        self.assertEqual(UI.to_ui("WoundSec", 30.0), 30.0)
        self.assertEqual(UI.from_ui("WoundSec", 900.0), 300.0); self.assertEqual(UI.from_ui("WoundSec", 0.0), 10.0)

    def test_status(self):
        self.assertEqual(UI.status("", False, False, 0.0), "Away")
        self.assertEqual(UI.status("", True, False, 1234.0, 80.4), "Waiting, 12 m away, life 80 %")
        self.assertEqual(UI.status("", True, True, 0.0, 100.0), "Riding, life 100 %")
        self.assertEqual(UI.status("", False, False, 0.0, 100.0, 61.2), "Wounded, back in 62 s")
        self.assertEqual(UI.status(UI.HINT_NO_SPOT, True, False, 500.0), "No place to land")


if __name__ == "__main__":
    unittest.main()
