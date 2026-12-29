"""stage 3: the flight rule (scripts/ignisdraconis/flight.py) behaves as the plan says"""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "scripts"))
from ignisdraconis import flight as F, anims as A


def run(s, secs, **kw):
    for _ in range(int(secs * 30)): F.step(s, 1 / 30, **kw)
    return s


class Flight(unittest.TestCase):
    def fresh(self, speed=0.0): return {"speed": speed, "pitch": 0.0, "z": 50.0}

    def test_w_reaches_cruise_in_a_few_seconds(self):
        s = run(self.fresh(), 3.0, fw=1.0)
        self.assertAlmostEqual(s["speed"], F.CRUISE, places=3)

    def test_glide_slows_and_sinks_but_does_not_stop(self):
        s = run(self.fresh(F.CRUISE), 10.0)
        self.assertAlmostEqual(s["speed"], F.GLIDE, places=3); self.assertLess(s["z"], 50.0 - 10.0)

    def test_s_brakes_to_a_hover_that_holds(self):
        s = run(self.fresh(F.CRUISE), 3.0, fw=-1.0); self.assertEqual(s["speed"], 0.0)
        z = s["z"]; run(s, 5.0); self.assertEqual(s["speed"], 0.0); self.assertAlmostEqual(s["z"], z, places=6)

    def test_dive_is_fast_and_nose_down(self):
        s = run(self.fresh(F.CRUISE), 5.0, dive=True, want_pitch=0.0)
        self.assertGreater(s["speed"], 40.0); self.assertLess(s["pitch"], F.DIVE_PITCH + 1.0)

    def test_ctrl_near_the_ground_lands(self):
        s = self.fresh(F.CRUISE); landed = False
        for _ in range(30 * 8):
            F.step(s, 1 / 30, up=-1.0, ground=s["z"] - 0.0)
            if s["land"]: landed = True; break
            if s["z"] < 0: break
        self.assertTrue(landed)

    def test_no_landing_while_climbing_or_diving(self):
        self.assertFalse(F.wants_landing(1.0, 1.0, 1.0, False)); self.assertFalse(F.wants_landing(1.0, 1.0, 0.0, True))

    def test_air_pose_samples(self):
        self.assertEqual({F.air_pose(0, 0, False), F.air_pose(10, 1, False), F.air_pose(10, 0, False), F.air_pose(10, 0, True)},
                         {v for _, v in A.AIR_SAMPLES})

    def test_follow_speed(self):
        self.assertEqual(F.follow_speed(10.0, 0.0), 10.0); self.assertGreater(F.follow_speed(10.0, 20.0), 10.0)
        self.assertEqual(F.follow_speed(40.0, 100.0), F.DIVE); self.assertEqual(F.follow_speed(0.0, -50.0), 0.0)

    def test_takeoff_and_land_fit_their_sequences(self):
        self.assertLess(A.TAKEOFF["leap"], A.TAKEOFF["length"] - 0.35); self.assertLess(A.LAND["touch"], A.LAND["length"])
        # the capsule sinks LAND_H in the time to touchdown at a sane speed
        self.assertLess(F.LAND_H / A.LAND["touch"], 15.0)


if __name__ == "__main__":
    unittest.main()
