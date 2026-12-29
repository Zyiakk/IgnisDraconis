"""Stage 2: the gaits, the kneel and Jodi's riding sequences as plain numbers (scripts/ignisdraconis/anims.py, riding.py) and the asset
names they give (names.pak_assets)."""
import os, sys, unittest
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "scripts"))
from ignisdraconis import anims as A, riding as RD, names as N


class Gaits(unittest.TestCase):
    def test_foot_path_closes(self):
        for g in list(A.GAITS.values()) + [A.TURN]:
            tr = A.stance_travel(g) if "speed" in g else 1.0
            a = A.foot_offset(0.0, g["duty"], tr, g["lift"]); b = A.foot_offset(0.999999, g["duty"], tr, g["lift"])
            self.assertAlmostEqual(a[0], b[0], places=4); self.assertAlmostEqual(b[1], 0.0, places=3)

    def test_stance_on_the_ground_slides_at_the_speed(self):
        for g in A.GAITS.values():
            tr = A.stance_travel(g); d = g["duty"]
            dx = A.foot_offset(0.1 * d, d, tr, g["lift"])[0] - A.foot_offset(0.6 * d, d, tr, g["lift"])[0]
            self.assertAlmostEqual(dx / (0.5 * d * g["cycle"]), g["speed"], places=6)

    def test_whole_frames(self):
        for n, L in A.SEQS.items(): self.assertAlmostEqual(A.frames(n) / A.FPS, L, places=6, msg=n)
        for n, L in RD.SEQS.items(): self.assertAlmostEqual(RD.frames(n) / RD.FPS, L, places=6, msg=n)

    def test_blend_space_on_its_grid(self):
        _, lo, hi, grid = A.BS_AXIS; step = (hi - lo) / grid
        for n, v in A.BS_SAMPLES:
            self.assertIn(n, A.SEQS); self.assertAlmostEqual((v - lo) / step, round((v - lo) / step), places=6)

    def test_kneel_weight(self):
        self.assertEqual(A.kneel_weight("A_ID_KneelDown", 0.0), 0.0); self.assertEqual(A.kneel_weight("A_ID_KneelDown", A.KNEEL["down"]), 1.0)
        self.assertEqual(A.kneel_weight("A_ID_KneelHold", 0.3), 1.0); self.assertEqual(A.kneel_weight("A_ID_KneelUp", A.KNEEL["up"]), 0.0)


class Riding(unittest.TestCase):
    def test_keys_in_order_and_span(self):
        for n, kf in RD.KEYS.items():
            ts = [t for t, _ in kf()]
            self.assertEqual(ts[0], 0.0); self.assertAlmostEqual(ts[-1], RD.SEQS[n]); self.assertEqual(ts, sorted(ts))

    def test_ride_loops_and_starts_seated(self):
        k = RD.KEYS["A_ID_Jodi_Ride"](); self.assertEqual(k[0][1], k[-1][1])
        self.assertEqual(RD.KEYS["A_ID_Jodi_Mount"]()[-1][1], RD.SIT); self.assertEqual(RD.KEYS["A_ID_Jodi_Dismount"]()[0][1], RD.SIT)

    def test_waits_for_the_kneel(self):
        for n in RD.KNEELING:
            ks = RD.KEYS[n](); self.assertIn(RD.KNEEL_T, [t for t, _ in ks])
            self.assertEqual(ks[0][1], dict(ks[[t for t, _ in ks].index(RD.KNEEL_T)][1]))

    def test_assets(self):
        a = set(N.pak_assets())
        for n in list(A.SEQS) + list(A.MONTAGES) + [A.KNEEL_MONTAGE]: self.assertIn("Anim/" + n, a)
        for n in list(RD.SEQS) + list(RD.MONTAGES): self.assertIn("Anim/Jodi/" + n, a)
        self.assertIn("Anim/ABP_ID_Dragon", a); self.assertIn("Anim/BS_ID_Ground", a)

    def test_sound_notifies_inside_their_sequences(self):
        """stage 7: every own sound on a sequence lies within it and names a made sound"""
        from ignisdraconis import names
        for seq, evs in A.sound_notifies().items():
            self.assertIn(seq, A.SEQS)
            for t, snd, vol, pitch in evs:
                self.assertTrue(0.0 <= t < A.SEQS[seq], (seq, t)); self.assertIn(snd, names.SOUND_NAMES)
                self.assertTrue(0 < vol <= 1.0 and 0.5 <= pitch <= 2.0)
        self.assertEqual(len(A.sound_notifies()["A_ID_Walk"]), 4)


if __name__ == "__main__":
    unittest.main()
