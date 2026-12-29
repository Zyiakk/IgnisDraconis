import os, re, sys, unittest
W = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(W, "scripts"))
from ignisdraconis import dragon as S, rig as R


def box(c, s): return [(c[i] - s[i] / 2.0, c[i] + s[i] / 2.0) for i in range(3)]


def saddle_const(name):
    """a constant of tools/blender/id_saddle.py (it needs bpy, so it is read as text)"""
    with open(os.path.join(W, "tools", "blender", "id_saddle.py")) as fh: src = fh.read()
    m = re.search(r"^%s = ([^#\n]+)" % name, src, re.M); return eval(m.group(1))


class DragonTest(unittest.TestCase):
    def test_spec_size(self):
        length, span, withers = S.size()
        self.assertTrue(20.0 <= length <= 21.5, length); self.assertTrue(33.0 <= span <= 35.0, span); self.assertTrue(2.3 <= withers <= 2.8)

    def test_capsule_inside_the_torso_from_the_ground(self):
        self.assertLessEqual(S.CAPSULE_R, min(S.half_width(x) for x in (-0.5, 0.0, 0.5, 1.0)))
        self.assertTrue(S.body_top(0.0) - 0.1 <= 2.0 * S.CAPSULE_HH <= S.body_top(0.0) + 0.3)   # ground to just over the back

    def test_seat_on_the_saddle(self):
        """her feet on the seat: over the back by the pad and the seat's lowest rise, within the seat and the crest's gap"""
        x0, x1 = saddle_const("SEAT_X"); self.assertTrue(x0 + 0.2 < S.SEAT_X < x1 - 0.2)
        self.assertAlmostEqual(S.SEAT_LIFT, saddle_const("PAD_T") + 0.07, places=3)
        self.assertEqual(S.SEAT[1], 0.0); self.assertAlmostEqual(S.SEAT[2], S.body_top(S.SEAT_X) + S.SEAT_LIFT, places=3)
        self.assertFalse([x for x in R.DORSAL_X if abs(x - S.SEAT_X) < 0.6])

    def test_exit_beside_the_dragon_on_the_ground(self):
        self.assertEqual(S.EXIT[2], 0.0); self.assertLess(S.EXIT[1], 0.0)                     # left (port) side
        self.assertGreater(-S.EXIT[1], S.half_width(S.EXIT[0]) + 1.0)
        for b in ("fingers_l", "toes_l"):                                                       # clear of the feet
            h, t = R.bone(b)[2], R.bone(b)[3]
            self.assertGreater(abs(S.EXIT[1] - t[1]), 0.6, b)

    def test_use_box_reachable_from_the_exit_side(self):
        ub = box(*S.USE_BOX)
        self.assertLess(ub[1][0], -S.half_width(S.USE_BOX[0][0]) - 0.2)                        # sticks out of the flank
        self.assertTrue(0.3 <= ub[1][0] - S.EXIT[1] <= 1.2)                                     # the game's focus reaches about 1.2 m
        self.assertTrue(ub[2][0] < 1.6 < ub[2][1]); self.assertTrue(ub[0][0] <= S.EXIT[0] <= ub[0][1])

    def test_cm(self):
        self.assertEqual(S.cm((1.0, -0.5, 0.25)), (100.0, -50.0, 25.0))


if __name__ == "__main__":
    unittest.main()
