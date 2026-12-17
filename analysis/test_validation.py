import tempfile
from pathlib import Path
import unittest

from test_height_truth_report import session
from validation import timing, aba


class Validation(unittest.TestCase):
    def test_gap_and_reset(self):
        result = timing([0, .001, .002, .005, .006])
        self.assertEqual(result["gaps_over_1p5_periods"], 1)
        self.assertAlmostEqual(result["p99_abs_jitter_us"], 2000)
        for times in ([], [0], [0, 0], [1, 0], [0, float("nan")]):
            with self.assertRaises(ValueError):
                timing(times)

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)
        self.truth = [(10, 0, 0, "A"), (20, 0, .5, "B"), (30, 0, 0, "A")]
        self.samples = [(t, value, value+.1, 1, 0) for end, value in [(10, .1), (20, .55), (30, .08)]
                        for t in range(end-4, end+1)]

    def test_signed_errors(self):
        session(self.folder, self.truth, self.samples)
        report = aba(self.folder)
        self.assertAlmostEqual(report["filt"]["rise_error_m"], -.05)
        self.assertAlmostEqual(report["raw"]["return_error_m"], -.02)
        self.assertLess(report["filt"]["marker_rmse_m"], report["raw"]["marker_rmse_m"])

    def test_bad_windows(self):
        for end in [(30, 1, 0, "A"), (30, 0, .5, "B"), (22, 0, 0, "A"), (30, 0, "NaN", "A")]:
            session(self.folder, self.truth[:2]+[end], self.samples)
            with self.assertRaises(ValueError):
                aba(self.folder)
        session(self.folder, self.truth, self.samples[:-4])
        with self.assertRaises(ValueError):
            aba(self.folder)
