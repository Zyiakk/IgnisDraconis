import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from ignisdraconis import rig as R, dragon as D


class RigTest(unittest.TestCase):
    def test_names_unique_parents_first(self):
        seen = set()
        for n, p, h, t in R.BONES:
            self.assertNotIn(n, seen, n)
            if p: self.assertIn(p, seen, (n, p))
            seen.add(n)

    def test_mirror_symmetric(self):
        by = {n: (h, t) for n, _, h, t in R.BONES}
        for n, (h, t) in by.items():
            if n.endswith("_l"):
                self.assertLess(h[1] + t[1], 0.0, n)
                self.assertEqual(by[n[:-2] + "_r"], (R.mirror(h), R.mirror(t)))
            elif not n.endswith("_r"):
                self.assertEqual((h[1], t[1]), (0.0, 0.0), n)

    def test_six_limbs(self):
        names = {n for n, _, _, _ in R.BONES}
        for side in "lr":
            for b in ("upperarm", "forearm", "thigh", "calf", "wing_upper", "wing_fore", "wing_f1_b", "wing_f4_b"):
                self.assertIn("%s_%s" % (b, side), names)

    def test_spec_size(self):
        self.assertTrue(20.0 <= R.HEAD_TIP[0] - R.TAIL_TIP[0] <= 21.5)             # about 20.7 m with the tail (user 2026-12-27: longer, tail clearly longer)
        self.assertTrue(33.0 <= R.span() <= 35.0, R.span())                         # about 34 m span (user 2026-12-27: wings 30 % bigger, then clearly wider)
        withers = max(z + up for x, z, w, up, down, e in R.BODY if -2.0 < x < 2.0)
        self.assertTrue(2.3 <= withers <= 2.8, withers)                             # shoulder height about 2.5 m (user 2026-12-27: legs a third shorter)

    def test_feet_on_the_ground(self):
        for b in ("fingers_l", "toes_l"):
            self.assertLess(R.bone(b)[3][2], 0.08, b)

    def test_leg_tops_inside_the_body(self):
        """user 2026-12-27: the tops of upper arm and thigh stuck out of the slimmed flank; their joints sit well inside the body"""
        for b in ("upperarm_l", "thigh_l"):
            x, y, z = R.bone(b)[2]
            w = next(st for st in reversed(R.BODY) if st[0] <= x)[2]
            self.assertLess(-y, w * 0.6, b)

    def test_wings_on_the_flank_saddle_free(self):
        """user 2026-12-27: the wings root at the front of the upper flank (over the front leg), below the back's top where the
        saddle sits; no dorsal spike on the saddle place"""
        h = R.bone("wing_root_l")[2]; up = R.bone("upperarm_l")[2]
        back = max(z + u for x, z, w, u, d, e in R.BODY if abs(x - h[0]) < 0.4)
        self.assertLess(h[2], back - 0.25); self.assertLess(h[1], -0.3)
        self.assertLess(abs(h[0] - up[0]), 0.6)
        seat = D.SEAT[0]                                                            # the final frame (stage 1c)
        self.assertFalse([x for x in R.DORSAL_X if abs(x - seat) < 0.6])

    def test_tail_above_the_ground(self):
        for x, z, w, u, d, e in R.BODY:
            self.assertGreater(z - d, 0.05, x)

    def test_no_bulge_at_the_neck_base(self):
        """User's counter-example (a reference picture): from the chest forward the underside rises steadily and
        the neck only gets thinner - no round crop under the neck base."""
        neck = [s for s in R.BODY if s[0] >= 1.25]
        under = [z - down for x, z, w, up, down, e in neck]
        self.assertEqual(under, sorted(under))
        for a, b in zip(neck, neck[1:]):
            self.assertLess(b[4], a[4]); self.assertLess(b[2], a[2])
        # only thinner forward: depth below, height above and width shrink station by station (a crop would grow one of them)
        for a_, b_ in zip(neck, neck[1:]):
            self.assertLessEqual(b_[3] + b_[4], a_[3] + a_[4])

    def test_body_stations_ordered_and_closed(self):
        xs = [s[0] for s in R.BODY]
        self.assertEqual(xs, sorted(xs))
        self.assertAlmostEqual(R.BODY[0][0], R.TAIL_TIP[0])
        self.assertAlmostEqual(R.HEAD[-1][0], R.HEAD_TIP[0])

    def test_wing_membrane_points(self):
        self.assertEqual(len(R.WING_FINGERS), len(R.WING_SAG))
        tips = [t for t, _ in R.WING_FINGERS]
        self.assertEqual(tips, sorted(tips, key=lambda p: p[1]))                    # leading tip outermost, then inwards
        self.assertLess(R.WING_BODY[1], 0.0)


if __name__ == "__main__":
    unittest.main()
