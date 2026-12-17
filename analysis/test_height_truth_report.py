import pathlib
import tempfile
import unittest

import height_truth_report as ht


def session(d, truth, samples):
    d = pathlib.Path(d)
    (d / "height.csv").write_text("host_utc_s,target_s,height_filtered_m,height_raw_m,vertical_speed_m_s,valid,epoch\n" + "".join(
        f"0,{t},{f},{r},0,{v},{e}\n" for t, f, r, v, e in samples))
    values = {(t, e): (f, r) for t, f, r, v, e in samples if v}
    (d / "ground_truth.csv").write_text("host_utc_s,target_s,epoch,measured_relative_m,estimated_filtered_m,estimated_raw_m,reference_Pa,label\n" + "".join(
        f"0,{t},{e},{m},{values.get((t,e), (0,0))[0]},{values.get((t,e), (0,0))[1]},101325,{lab}\n" for t, e, m, lab in truth))


class HeightTruth(unittest.TestCase):
    def test_errors_use_window_before_marker(self):
        samples = [(t, 0.05, 0.10, 1, 0) for t in range(0, 11)] + [(t, 0.40, 0.60, 1, 0) for t in range(20, 31)]
        samples += [(t, 0.07, 0.09, 1, 0) for t in range(40, 51)]
        truth = [(10, 0, 0.0, "ground_before"), (30, 0, 0.5, "raised_50cm"), (50, 0, 0.0, "ground_after")]
        with tempfile.TemporaryDirectory() as d:
            session(d, truth, samples)
            m = ht.report(d, window=5)
        self.assertAlmostEqual(m[0]["err_filt"], 0.05)
        self.assertAlmostEqual(m[1]["err_filt"], -0.10)
        self.assertAlmostEqual(m[1]["err_raw"], 0.10)
        self.assertAlmostEqual(m[2]["err_filt"], 0.07)

    def test_invalid_rows_and_other_epochs_are_ignored(self):
        samples = [(8, 9.0, 9.0, 0, 0), (9, 5.0, 5.0, 1, 1), (10, 0.2, 0.2, 1, 0)]
        with tempfile.TemporaryDirectory() as d:
            session(d, [(10, 0, 0.0, "g")], samples)
            m, = ht.report(d, window=5)
        self.assertAlmostEqual(m["filt"], 0.2)

    def test_marker_without_samples_is_nan(self):
        with tempfile.TemporaryDirectory() as d:
            session(d, [(10, 0, 0.0, "g")], [])
            m, = ht.report(d)
        self.assertNotEqual(m["filt"], m["filt"])


if __name__ == "__main__":
    unittest.main()
