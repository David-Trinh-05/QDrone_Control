import unittest
from tracking import FIELDS, evaluate


def step():
    return [dict(zip(FIELDS, [i/2, .01*i, 0, z, 0, 0, int(i>0), z+.04, int(i not in (1,2,5)), int(i==2)]))
            for i,z in enumerate([0, .3, 1.1, .99, 1, 1])]


class Tracking(unittest.TestCase):
    def test_step(self):
        score = evaluate(step())
        self.assertAlmostEqual(score["estimator_rmse_m"], .04)
        self.assertAlmostEqual(score["overshoot_m"], .1)
        self.assertAlmostEqual(score["horizontal_drift_m"], .05)
        self.assertEqual(score["settling_s"], 1.)
        first, second = score["invalid_intervals"]
        self.assertEqual(first["first_active_delay_s"], .5)
        self.assertIsNone(second["first_active_delay_s"])

    def test_invalid(self):
        for field, value in [("t_s", 0), ("z_m", "NaN"), ("sensor_valid", .2)]:
            rows = step()
            rows[1][field] = value
            with self.assertRaises(ValueError):
                evaluate(rows)

    def test_coverage(self):
        self.assertIsNone(evaluate(step()[:-1])["settling_s"])
        rows = step()
        rows[-1]["t_s"] = 10
        self.assertIsNone(evaluate(rows)["settling_s"])
        rows[-1]["target_z_m"] = 0
        self.assertNotIn("settling_s", evaluate(rows))

    def test_censored_or_preexisting_fallback(self):
        for field, value in (("sensor_valid", 0), ("failsafe_active", 1)):
            rows = step()
            rows[0][field] = value
            first, last = evaluate(rows)["invalid_intervals"]
            self.assertIsNone(first["first_active_delay_s"])
            self.assertIsNone(last["first_valid_s"])
            self.assertEqual(first["first_valid_s"], 1.5)
        rows = step()
        rows[1]["t_s"] = .1
        first = evaluate(rows)["invalid_intervals"][0]
        self.assertTrue(first["coverage_gap"])
        self.assertIsNone(first["first_active_delay_s"])
