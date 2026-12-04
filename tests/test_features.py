import cmath
import math
import random
import unittest

from soundlight import config as C
from soundlight import features, fft


class FeatureTests(unittest.TestCase):
    def test_fft_equals_direct_dft(self):
        rng = random.Random(3)
        for n in (8, 64):
            x = [rng.uniform(-1, 1) for _ in range(n)]
            re, im = list(x), [0.0] * n
            fft.fft(re, im)
            for k in range(n):
                d = sum(x[t] * cmath.exp(-2j * math.pi * k * t / n) for t in range(n))
                self.assertAlmostEqual(re[k], d.real, places=9)
                self.assertAlmostEqual(im[k], d.imag, places=9)

    def test_band_edges(self):
        e = features.band_edges()
        self.assertEqual(len(e), C.BANDS + 1)
        self.assertAlmostEqual(e[0], 200.0)
        self.assertAlmostEqual(e[-1], 6000.0)
        ratios = [e[i + 1] / e[i] for i in range(C.BANDS)]
        self.assertAlmostEqual(max(ratios), min(ratios), places=9)

    def test_band_vector_unit_length(self):
        rng = random.Random(5)
        power = [rng.uniform(0.001, 1.0) for _ in range(C.N // 2 + 1)]
        v = features.band_vector(power)
        self.assertEqual(len(v), 48)
        self.assertAlmostEqual(math.sqrt(sum(a * a for a in v)), 1.0, places=9)
        self.assertAlmostEqual(sum(v), 0.0, places=9)

    def test_floor_rules(self):
        f = features.NoiseFloor()
        self.assertFalse(f.update(-60.0))
        self.assertEqual(f.floor, -60.0)           # starts at the first frame
        f.update(-70.0)
        self.assertEqual(f.floor, -70.0)           # falls at once
        f.update(-60.0)
        self.assertAlmostEqual(f.floor, -70.0 + 0.01 * 10.0)   # rises 1 % of the gap
        before = f.floor
        self.assertTrue(f.update(before + 15.0))   # loud frame
        self.assertEqual(f.floor, before)          # floor stays on a loud frame

    def test_evt001_bridge_and_minimum(self):
        def run(pattern):
            finder = features.EventFinder()
            found = []
            for i, loud in enumerate(pattern):
                ev = finder.update(i, loud)
                if ev:
                    found.append(ev)
            ev = finder.flush()
            if ev:
                found.append(ev)
            return found
        quiet = lambda n: [False] * n
        loud = lambda n: [True] * n
        self.assertEqual(len(run(loud(10) + quiet(9) + loud(10))), 1)    # 0.144 s gap bridged
        self.assertEqual(len(run(loud(10) + quiet(10) + loud(10))), 2)   # 0.160 s gap splits
        self.assertEqual(run(loud(6) + quiet(20)), [])                    # 0.096 s is too short
        self.assertEqual(run(loud(7) + quiet(20)), [(0, 6)])              # 0.112 s is long enough

    def test_level_of_full_scale_sine(self):
        x = [math.sin(2 * math.pi * 1000 * i / C.SR) for i in range(C.N)]   # 32 whole cycles
        self.assertAlmostEqual(features.level_db(x), 0.0, delta=0.01)
        self.assertAlmostEqual(features.level_db([0.0] * C.N), -116.99, delta=0.01)


if __name__ == "__main__":
    unittest.main()
