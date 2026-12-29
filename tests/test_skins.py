import json, os, sys, unittest
import numpy as np
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import skins as SK

COLOURS = ("scale", "tone", "edge", "groove", "rim", "belly", "scar", "crack", "crack_glow", "glow", "horn_base", "horn_tip",
           "membrane", "vein", "membrane_light", "eye")
VALUES = ("edge_metal", "groove_rim", "rim_amount", "crack_amount", "rough_scale", "rough_belly")
STATS = os.path.join(W, "build", "ignisdraconis", "tex", "stats.json")


def lum(c): return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


class SkinsTest(unittest.TestCase):
    def test_four_skins_of_the_spec(self):
        self.assertEqual([s["id"] for s in SK.SKINS], ["ember", "bronze", "ash", "midnight"])
        self.assertEqual(SK.DEFAULT, "ember")

    def test_every_skin_complete(self):
        for s in SK.SKINS:
            for k in COLOURS:
                self.assertEqual(len(s[k]), 3, (s["id"], k)); self.assertTrue(all(0 <= v <= 1 for v in s[k]), (s["id"], k))
            for k in VALUES: self.assertTrue(0 <= s[k] <= 1, (s["id"], k))

    def test_spec_colours(self):
        """spec table: ember nearly black with deep red rims, ivory horns; ash glows in its cracks; midnight has ice-blue eyes
        and silver edges"""
        e = SK.skin("ember"); self.assertLess(lum(e["scale"]), 0.06); self.assertGreater(e["rim"][0], 3 * e["rim"][1])
        self.assertGreater(lum(e["horn_tip"]), 0.5)
        a = SK.skin("ash"); self.assertEqual(a["crack_amount"], 1.0); self.assertGreater(a["crack_glow"][0], 0.5)
        self.assertEqual(sum(s["crack_amount"] for s in SK.SKINS), 1.0)            # only the ash skin has cracks
        m = SK.skin("midnight"); self.assertGreater(m["eye"][2], m["eye"][0]); self.assertGreater(m["edge_metal"], 0.5)
        self.assertGreater(m["scale"][2], m["scale"][0])
        for s in SK.SKINS:
            if s["id"] != "midnight": self.assertGreater(s["eye"][0], s["eye"][2])  # amber

    def test_compose_shapes_and_ranges(self):
        rng = np.random.default_rng(3); a = rng.random((8, 8, 4), np.float32); b = rng.random((8, 8, 4), np.float32)
        for s in SK.SKINS:
            col, r, m, e = SK.compose_skin(s, a, b, 1.0)
            self.assertEqual(col.shape, (8, 8, 3)); self.assertEqual(r.shape, (8, 8)); self.assertEqual(e.shape, (8, 8, 3))
            for x in (col, r, m): self.assertTrue(np.isfinite(x).all() and x.min() >= 0 and x.max() <= 1)
            for f in (SK.compose_horn, SK.compose_membrane, SK.compose_eye):
                for x in f(s, a) if f is not SK.compose_eye else [f(s, a)]: self.assertTrue(np.isfinite(x).all())
        col, r, m = SK.compose_saddle(a); self.assertEqual(col.shape, (8, 8, 3))

    def test_glow_only_when_breathing_fire(self):
        a = np.zeros((2, 2, 4), np.float32); b = np.zeros((2, 2, 4), np.float32); b[..., 3] = 1
        for s in SK.SKINS:
            if s["crack_amount"]: continue
            self.assertEqual(SK.compose_skin(s, a, b, 0.0)[3].max(), 0.0)
            self.assertGreater(SK.compose_skin(s, a, b, 1.0)[3].max(), 0.2)

    def test_alpha_never_zero_in_files(self):
        m = np.zeros((2, 2, 4), np.float32); e = SK.encode_alpha(m)
        self.assertGreater(e[..., 3].min(), 0.0); self.assertTrue(np.allclose(SK.decode_alpha(e), m, atol=1e-6))
        m[..., 3] = 1.0; self.assertTrue(np.allclose(SK.decode_alpha(SK.encode_alpha(m)), m, atol=1e-6))

    @unittest.skipUnless(os.path.isfile(STATS), "no bake yet (tools/blender/id_bake.py)")
    def test_baked_regions(self):
        """belly plates under the body, the glow zone under chest, neck and throat (front half), the scars on the skin"""
        with open(STATS) as fh: st = json.load(fh)
        self.assertLess(st["belly"]["mean_nz"], -0.5); self.assertGreater(st["belly"]["texels"], 1000)
        self.assertLess(st["glow"]["mean_nz"], -0.3); self.assertGreater(st["glow"]["mean"][0], 0.5)
        self.assertGreater(st["scar"]["texels"], 200)
        for f in ("skin_a.png", "skin_b.png", "skin_n.png", "horn_a.png", "horn_n.png", "membrane_a.png", "membrane_n.png",
                  "saddle_a.png", "saddle_n.png", "eye.png"):
            self.assertIn(f, st["files"])


if __name__ == "__main__":
    unittest.main()
