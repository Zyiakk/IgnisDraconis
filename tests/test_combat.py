"""stage 4: the melee choice and the ember (scripts/ignisdraconis/combat.py)"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from ignisdraconis import combat as C, anims as A


class Combat(unittest.TestCase):
    def test_by_position(self):
        self.assertEqual(C.choose([(5, 4)]), "Bite")
        self.assertEqual(C.choose([(-80, 4)]), "ClawL")
        self.assertEqual(C.choose([(80, 4)]), "ClawR")
        self.assertEqual(C.choose([(170, 10)]), "TailWhipR")
        self.assertEqual(C.choose([(-170, 10)]), "TailWhipL")

    def test_nearest_in_reach_decides_and_none_bites(self):
        self.assertEqual(C.choose([(170, 10), (80, 3)]), "ClawR")
        self.assertEqual(C.choose([(5, 30), (80, 3)]), "ClawR")      # the far one in front is out of reach
        self.assertEqual(C.choose([]), "Bite"); self.assertEqual(C.choose([(5, 30)]), "Bite")

    def test_hits_inside_their_montage(self):
        for m in C.MELEE:
            self.assertLess(C.HIT[m], C.LENGTH[m]); self.assertEqual(A.SEQS["A_ID_" + m], C.LENGTH[m])

    def test_ember_drains_and_refills(self):
        e, idle = 1.0, 0.0
        for _ in range(int(C.EMBER_EMPTY * 30) + 2): e, idle = C.ember_step(e, True, idle, 1 / 30)
        self.assertEqual(e, 0.0); self.assertFalse(C.can_start_fire(e))
        for _ in range(int((C.EMBER_WAIT + C.EMBER_FILL) * 30) + 2): e, idle = C.ember_step(e, False, idle, 1 / 30)
        self.assertEqual(e, 1.0)

    def test_guard(self):
        self.assertEqual(C.guard_action(5, 4), "Bite")
        self.assertEqual(C.guard_action(5, 12), "fire")
        self.assertEqual(C.guard_action(60, 12), "turn")
        self.assertEqual(C.guard_action(5, 40), None)
        self.assertEqual(C.guard_action(170, 10), "TailWhipR")
        self.assertEqual(C.guard_action(-170, 10), "TailWhipL")

    def test_life(self):
        self.assertGreater(C.wounded_after(1), 60.0); self.assertLess(C.wounded_after(8), 15.0); self.assertIsNone(C.wounded_after(0))
        lo, hi = C.WOUND_RANGE; self.assertTrue(lo <= C.WOUND_WAIT <= hi)


if __name__ == "__main__":
    unittest.main()
