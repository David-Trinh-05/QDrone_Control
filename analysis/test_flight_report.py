import array
import pathlib
import struct
import tempfile
import unittest

import flight_report as fr


def _el(kind, payload):
    pad = (-len(payload)) % 8
    return struct.pack("<II", kind, len(payload)) + payload + b"\0" * pad


def write_mat(path, name, rows):
    """Minimal MAT-v5 file with one uncompressed double matrix, rows x n (column-major)."""
    n = len(rows[0])
    data = array.array("d")
    for j in range(n):
        data.extend(r[j] for r in rows)
    body = (_el(6, struct.pack("<II", 6, 0)) + _el(5, struct.pack("<2i", len(rows), n))
            + _el(1, name.encode()) + _el(9, data.tobytes()))
    head = b"MATLAB 5.0 MAT-file".ljust(124) + struct.pack("<H", 0x0100) + b"IM"
    path.write_bytes(head + _el(14, body))


def make_flight(tmp, name="s1", glitches=(), truncate=False):
    n = 3000
    t = [i * 0.001 for i in range(n)]
    q = [[0.0] * n for _ in range(23)]
    c = [[0.0] * n for _ in range(20)]
    q[0], c[0] = t, t
    for i in range(1000, 2000):               # powered second
        c[16][i] = 10.0
        q[1][i] = 1.0                          # motor 1 pinned at the limit
        q[2][i] = q[3][i] = q[4][i] = 0.5
        q[14][i] = 0.1                         # rad/s
    q[20] = [12.0] * n
    for g in glitches:
        q[20][g] = 5.0
    write_mat(tmp / f"QDrone_{name}.mat", "QDrone_data", q)
    write_mat(tmp / f"Stabilizer_{name}.mat", "stabilizer_data", c)
    if truncate:
        p = tmp / f"QDrone_{name}.mat"
        p.write_bytes(p.read_bytes()[:-500])


class FlightReport(unittest.TestCase):
    def test_summary_values(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            make_flight(d)
            (name, qp, cp), = fr.find_pairs(d)
            s = fr.summarize(fr.read_matrix(qp, "QDrone_data", 23), fr.read_matrix(cp, "stabilizer_data", 20))
        self.assertAlmostEqual(s["powered_s"], 1.0, places=2)
        self.assertAlmostEqual(s["thrust_mean_N"], 10.0)
        self.assertAlmostEqual(s["motor_at_limit_frac"], 0.25)   # 1 of 4 motors
        self.assertAlmostEqual(s["gyro_rms_deg_s"], 5.7296 / 3 ** 0.5, places=3)
        self.assertEqual(s["battery_min_raw_V"], 12.0)

    def test_battery_glitches_are_filtered(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            make_flight(d, glitches=(1100, 1500, 1501))
            (name, qp, cp), = fr.find_pairs(d)
            s = fr.summarize(fr.read_matrix(qp, "QDrone_data", 23), fr.read_matrix(cp, "stabilizer_data", 20))
        self.assertEqual(s["battery_min_raw_V"], 5.0)
        self.assertGreater(s["battery_below_limit_raw_frac"], 0)
        self.assertEqual(s["battery_below_limit_filtered_frac"], 0)   # 1-2 sample dropouts are removed

    def test_sustained_low_battery_is_kept(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            make_flight(d, glitches=range(1900, 2000))
            (name, qp, cp), = fr.find_pairs(d)
            s = fr.summarize(fr.read_matrix(qp, "QDrone_data", 23), fr.read_matrix(cp, "stabilizer_data", 20))
        self.assertGreater(s["battery_below_limit_filtered_frac"], 0.05)
        self.assertGreater(s["battery_below_flag_filtered_frac"], 0.05)

    def test_truncated_file_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            d = pathlib.Path(d)
            make_flight(d, truncate=True)
            with self.assertRaises(ValueError):
                fr.read_matrix(d / "QDrone_s1.mat", "QDrone_data", 23)

    def test_idle_gap_counts_only_in_command_span(self):
        t = list(range(30))
        q = [[0.] * len(t) for _ in range(23)]
        c = [[0.] * len(t) for _ in range(20)]
        q[0], c[0] = t, t.copy()
        q[20] = [12.] * 10 + [8.] * 10 + [12.] * 10
        c[16] = [5.] * 10 + [0.] * 10 + [5.] * 10
        report = fr.summarize(q, c)
        self.assertEqual(report["battery_span_samples"], 30)
        self.assertEqual(report["powered_samples"], 20)
        self.assertAlmostEqual(report["battery_below_flag_filtered_frac"], 1/3)
        self.assertEqual(report["powered_battery_below_flag_filtered_frac"], 0)
        self.assertEqual(report["powered_battery_below_limit_filtered_frac"], 0)
        c[0][-1] += .1
        with self.assertRaises(ValueError):
            fr.summarize(q, c)

    def test_no_powered_samples(self):
        q = [[0.0, 0.001]] + [[0.0, 0.0]] * 22
        c = [[0.0, 0.001]] + [[0.0, 0.0]] * 19
        self.assertNotIn("thrust_mean_N", fr.summarize(q, c))


if __name__ == "__main__":
    unittest.main()
