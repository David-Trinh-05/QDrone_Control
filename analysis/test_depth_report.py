import array
import pathlib
import tempfile
import unittest

import depth_report as dr

H, W = 6, 8


def depth_frame(fill):
    """Column-major H x W uint16 frame; fill(r, c) gives the value of pixel (r, c)."""
    return array.array("H", [fill(r, c) for c in range(W) for r in range(H)])


def write_session(d, frames, camera_id=3):
    d = pathlib.Path(d)
    blob, rows = b"", ["camera_id,frame_seq,target_s,host_receive_utc_s,epoch,byte_offset,payload_bytes,height,width,channels,bytes_per_element"]
    for i, px in enumerate(frames, 1):
        b = px.tobytes()
        rows.append(f"{camera_id},{i},{i * 0.495:.9f},0,0,{len(blob)},{len(b)},{H},{W},1,2")
        blob += b
    (d / "frames.csv").write_text("\n".join(rows) + "\n")
    (d / f"camera_{camera_id}.bin").write_bytes(blob)


class DepthReport(unittest.TestCase):
    def test_roi_uses_column_major_layout(self):
        # the centre is 2000 mm, the border 500 mm; a row-major read would mix them up
        px = depth_frame(lambda r, c: 2000 if 1 <= r < 4 and 2 <= c < 6 else 500)   # = the roi=0.5 window
        s = dr.frame_stats(H, W, px, roi=0.5)
        self.assertAlmostEqual(s["roi_median_m"], 2.0)
        self.assertAlmostEqual(s["roi_p05_m"], 2.0)

    def test_zero_is_no_depth(self):
        px = depth_frame(lambda r, c: 0 if c < 4 else 1000)
        s = dr.frame_stats(H, W, px, roi=1.0)
        self.assertAlmostEqual(s["valid_frac"], 0.5)
        self.assertAlmostEqual(s["roi_median_m"], 1.0)

    def test_window_without_depth(self):
        s = dr.frame_stats(H, W, depth_frame(lambda r, c: 0), roi=0.5)
        self.assertEqual(s["valid_frac"], 0)
        self.assertNotIn("roi_median_m", s)

    def test_reads_only_depth_frames_from_a_session(self):
        with tempfile.TemporaryDirectory() as d:
            write_session(d, [depth_frame(lambda r, c: 1500), depth_frame(lambda r, c: 3000)])
            got = list(dr.read_depth_frames(d))
        self.assertEqual([g[0] for g in got], [1, 2])
        self.assertEqual(got[1][4][0], 3000)

    def test_session_without_depth_is_empty(self):
        with tempfile.TemporaryDirectory() as d:
            write_session(d, [depth_frame(lambda r, c: 1500)], camera_id=1)
            self.assertEqual(list(dr.read_depth_frames(d)), [])

    def test_header_mismatch_is_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            write_session(d, [depth_frame(lambda r, c: 1500)])
            p = pathlib.Path(d) / "camera_3.bin"
            p.write_bytes(p.read_bytes()[:-4])
            with self.assertRaises(ValueError):
                list(dr.read_depth_frames(d))


if __name__ == "__main__":
    unittest.main()
