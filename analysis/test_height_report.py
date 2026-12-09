import csv
import math
import os
import tempfile
import unittest

import height_report as h


def write(rows):
    fd, path = tempfile.mkstemp(suffix=".csv")
    with os.fdopen(fd, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["target_s", "height_raw_m", "height_filtered_m", "valid"])
        w.writerows(rows)
    return path


class HeightReport(unittest.TestCase):
    def test_splits_runs_and_skips_invalid(self):
        rows = [(0, 1, 1, 1), (1, 1, 1, 1), (2, "NaN", "NaN", 1), (3, 5, 5, 0), (0, 2, 2, 1), (1, 2, 2, 1)]
        path = write(rows)
        runs = h.load_runs(path)
        os.remove(path)
        self.assertEqual([len(r) for r in runs], [2, 2])

    def test_known_drift_and_noise(self):
        # raw alternates +-1 around a ramp of 0.01 m/s, filtered is the ramp itself
        rows = [(t, 0.01 * t + (1 if t % 2 else -1), 0.01 * t, 1) for t in range(0, 121)]
        path = write(rows)
        r = h.report(h.load_runs(path), 30)[0]
        os.remove(path)
        self.assertAlmostEqual(r["drift_filt"], 0.9, places=6)   # means 90 s apart: 90 * 0.01
        self.assertAlmostEqual(r["step_std_filt"], 0.0, places=9)
        self.assertGreater(r["step_std_raw"], 1.5)

    def test_short_run_has_no_drift(self):
        path = write([(t, 0, 0, 1) for t in range(0, 40)])
        r = h.report(h.load_runs(path), 30)[0]
        os.remove(path)
        self.assertTrue(math.isnan(r["drift_raw"]))


if __name__ == "__main__":
    unittest.main()
