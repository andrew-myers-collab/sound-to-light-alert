import unittest

from soundlight import lights


def starts(pattern):
    return [on for on, _ in pattern]


def max_in_one_second(times):
    return max(sum(1 for t in times if s <= t < s + 1.0) for s in times)


class LightTests(unittest.TestCase):
    def test_doorbell_pattern(self):
        p = lights.doorbell_pattern(10.0)
        self.assertEqual(p, [(10.0, 10.3), (11.0, 11.3), (12.0, 12.3)])
        lt = lights.Lights()
        lt.doorbell(10.0)
        self.assertEqual(lt.state(10.1), (True, False))
        self.assertEqual(lt.state(10.5), (False, False))
        self.assertEqual(lt.state(12.1), (True, False))
        self.assertEqual(lt.state(13.1), (False, False))

    def test_cry_pattern(self):
        p = lights.cry_pattern(0.0)
        self.assertEqual(len(p), 60)
        self.assertEqual(p[0], (0.0, 0.1))
        self.assertEqual(p[1], (0.5, 0.6))
        self.assertLess(p[-1][0], 30.0)
        lt = lights.Lights()
        lt.cry(0.0)
        self.assertEqual(lt.state(0.05), (False, True))
        self.assertEqual(lt.state(0.3), (False, False))
        lt.cry(20.0)                                   # a new segment extends the pattern to 50 s
        self.assertTrue(lt.cry_active(49.9))
        self.assertFalse(lt.cry_active(50.0))

    def test_at_most_three_flashes_in_any_second(self):
        bell = starts(lights.doorbell_pattern(0.0))
        amber = starts(lights.cry_pattern(0.0))
        self.assertLessEqual(max_in_one_second(bell), 3)
        self.assertLessEqual(max_in_one_second(amber), 3)
        self.assertLessEqual(max_in_one_second(sorted(bell + amber)), 3)   # both lights together


if __name__ == "__main__":
    unittest.main()
