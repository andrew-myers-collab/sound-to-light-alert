import json
import math
import os
import random
import tempfile
import unittest

from soundlight import cli, config as C
from soundlight import doorbell, synth, wavio
from tests import common


def unit(i):
    v = [0.0] * C.BANDS
    v[i] = 1.0
    return v


def near(vec, noise, seed):
    rng = random.Random(seed)
    v = [a + rng.uniform(-noise, noise) for a in vec]
    n = math.sqrt(sum(a * a for a in v))
    return [a / n for a in v]


class DoorbellTests(unittest.TestCase):
    def test_lrn001_template(self):
        base = [math.sin(i) for i in range(C.BANDS)]
        n = math.sqrt(sum(a * a for a in base))
        base = [a / n for a in base]
        recs = [(near(base, 0.01, s), d) for s, d in ((1, 1.5), (2, 1.8), (3, 1.6))]
        tpl, reason = doorbell.learn(recs, "front")
        self.assertIsNone(reason)
        self.assertEqual(tpl.n, 3)
        self.assertAlmostEqual(tpl.dur_min_s, 0.8 * 1.5)
        self.assertAlmostEqual(tpl.dur_max_s, 1.2 * 1.8)
        self.assertAlmostEqual(math.sqrt(sum(a * a for a in tpl.bands)), 1.0)
        self.assertGreater(doorbell.cosine(tpl.bands, base), 0.99)

    def test_lrn002_disagreeing_files(self):
        tpl, reason = doorbell.learn([(unit(3), 1.5), (unit(20), 1.5), (unit(3), 1.5)], "x")
        self.assertIsNone(tpl)
        self.assertTrue(reason.startswith("LRN002"))
        # the real sample set also disagrees: a bell against a cry
        bell = common.path("learn_1.wav")
        tpl, reason = cli.learn_template([bell, common.path("cry.wav")], "x")
        self.assertIsNone(tpl)
        self.assertTrue(reason.startswith("LRN002"))

    def test_lrn002_silence(self):
        tpl, reason = doorbell.learn([(unit(3), 1.5), None], "x")
        self.assertIsNone(tpl)
        self.assertIn("no event", reason)
        d = tempfile.mkdtemp()
        quiet = os.path.join(d, "quiet.wav")
        wavio.write(quiet, synth.noise(random.Random(1), 3 * C.SR, synth.NOISE_DB))
        tpl, reason = cli.learn_template([common.path("learn_1.wav"), quiet], "x")
        self.assertIsNone(tpl)
        self.assertTrue(reason.startswith("LRN002"))

    def test_dbl001_similarity_edge(self):
        tpl = doorbell.Template("t", unit(0), 1.0, 2.0, 3)
        def vec(c):
            v = [0.0] * C.BANDS
            v[0] = c
            v[1] = math.sqrt(1 - c * c)
            return v
        self.assertIsNotNone(doorbell.DoorbellDetector([tpl]).match(0.0, 1.5, vec(C.SIM_MIN + 1e-6)))
        self.assertIsNone(doorbell.DoorbellDetector([tpl]).match(0.0, 1.5, vec(C.SIM_MIN - 1e-6)))

    def test_dbl001_duration_window(self):
        tpl = doorbell.Template("t", unit(0), 1.0, 2.0, 3)
        for dur, ok in ((0.99, False), (1.0, True), (2.0, True), (2.01, False)):
            hit = doorbell.DoorbellDetector([tpl]).match(0.0, dur, unit(0))
            self.assertEqual(hit is not None, ok, dur)

    def test_five_second_hold_off(self):
        det = doorbell.DoorbellDetector([doorbell.Template("t", unit(0), 1.0, 2.0, 3)])
        self.assertIsNotNone(det.match(10.0, 1.5, unit(0)))
        self.assertIsNone(det.match(14.9, 1.5, unit(0)))
        self.assertIsNotNone(det.match(15.0, 1.5, unit(0)))
        # the real file: two rings 3 s apart give one doorbell
        kinds = [e["kind"] for e in common.all_events("bell_twice.wav")]
        self.assertEqual(kinds.count("doorbell"), 1)

    def test_template_json_round_trip(self):
        tpl = common.template()
        d = json.loads(json.dumps(tpl.to_dict()))
        self.assertEqual(sorted(d), ["bands", "dur_max_s", "dur_min_s", "n", "name"])
        self.assertEqual(len(d["bands"]), 48)
        back = doorbell.Template.from_dict(d)
        self.assertEqual(back.bands, tpl.bands)
        self.assertEqual((back.name, back.n), ("front", 3))
        self.assertEqual((back.dur_min_s, back.dur_max_s), (tpl.dur_min_s, tpl.dur_max_s))

    def test_other_chime_below_sim_min(self):
        sounds = [e for e in common.all_events("other_chime.wav") if e["kind"] == "sound"]
        self.assertEqual(len(sounds), 1)
        sim = doorbell.cosine(common.template().bands, sounds[0]["vec"])
        self.assertLess(sim, C.SIM_MIN)


if __name__ == "__main__":
    unittest.main()
