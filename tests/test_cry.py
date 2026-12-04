import math
import unittest

from soundlight import config as C
from soundlight import cry


def sine(f, n=256, fs=C.PITCH_SR):
    return [math.sin(2 * math.pi * f * i / fs) for i in range(n)]


def feed(det, pattern):
    """pattern: list of (voiced, frames). Return all events, then flush."""
    out = []
    i = 0
    for voiced, n in pattern:
        for _ in range(n):
            out += det.update(i, voiced)
            i += 1
    for _ in range(3):
        out += det.update(i, False)
        i += 1
    return out + det.flush()


def bouts(sizes, gap):
    pattern = []
    for s in sizes:
        pattern += [(True, s), (False, gap)]
    return pattern


def kinds(events, kind):
    return [e for e in events if e[0] == kind]


class CryTests(unittest.TestCase):
    def test_nacf_of_400_hz_sine_picks_lag_20(self):
        x = sine(400)
        best = max(range(C.LAG_MIN, C.LAG_MAX + 1), key=lambda lag: cry.nacf(x, lag))
        self.assertEqual(best, 20)
        self.assertGreater(cry.nacf(x, 20), 0.99)

    def test_parabolic_interpolation_within_5_hz(self):
        for f in (300, 350, 430, 480):   # above 500 Hz a lag of 2 periods also fits the range
            best, f0 = cry.pitch(sine(f))
            self.assertAlmostEqual(f0, f, delta=5, msg=str(f))

    def test_lowpass_gain_at_3500_hz(self):
        def gain(f):
            x = [math.sin(2 * math.pi * f * i / C.SR) for i in range(4000)]
            y = cry.lowpass(x)
            rms = lambda v: math.sqrt(sum(a * a for a in v) / len(v))
            return rms(y[2000:]) / rms(x[2000:])
        self.assertAlmostEqual(gain(3500), 10 ** (-3.01 / 20), delta=0.02)   # -3 dB at the corner
        self.assertGreater(gain(500), 0.98)

    def test_cry001_f0_limits(self):
        self.assertFalse(cry.is_voiced(0.9, 249.9, True))
        self.assertTrue(cry.is_voiced(0.9, 250.0, True))
        self.assertTrue(cry.is_voiced(0.9, 700.0, True))
        self.assertFalse(cry.is_voiced(0.9, 700.1, True))

    def test_cry001_nacf_threshold_and_level(self):
        self.assertFalse(cry.is_voiced(0.599, 400.0, True))
        self.assertTrue(cry.is_voiced(0.6, 400.0, True))
        self.assertFalse(cry.is_voiced(0.9, 400.0, False))

    def test_cry002_length_limits(self):
        for frames, ok in ((18, False), (19, True), (125, True), (126, False)):
            ev = feed(cry.CryDetector(), [(True, frames), (False, 5)])
            self.assertEqual(len(kinds(ev, "segment")) == 1, ok, frames)

    def test_cry002_gap_bridge(self):
        one = feed(cry.CryDetector(), [(True, 10), (False, 1), (True, 10)])
        self.assertEqual(len(kinds(one, "segment")), 1)     # a gap of 1 frame is bridged
        two = feed(cry.CryDetector(), [(True, 10), (False, 2), (True, 10)])
        self.assertEqual(kinds(two, "segment"), [])         # a gap of 2 frames splits the run

    def test_cry003_window(self):
        near = feed(cry.CryDetector(), bouts([63, 63, 63], 25))
        self.assertEqual(len(kinds(near, "cry")), 1)
        far = feed(cry.CryDetector(), bouts([63, 63, 63], 150))   # first start leaves the 6 s window
        self.assertEqual(kinds(far, "cry"), [])

    def test_cry003_voiced_fraction(self):
        self.assertEqual(len(kinds(feed(cry.CryDetector(), bouts([50, 50, 50], 10)), "cry")), 1)   # 0.400
        self.assertEqual(kinds(feed(cry.CryDetector(), bouts([50, 50, 49], 10)), "cry"), [])       # 0.397

    def test_cry003_hold_off_30_s(self):
        ev = kinds(feed(cry.CryDetector(), bouts([63] * 30, 25)), "cry")
        self.assertEqual(len(ev), 2)
        self.assertGreaterEqual(ev[1][1] - ev[0][1], C.HOLD_CRY_S)


if __name__ == "__main__":
    unittest.main()
