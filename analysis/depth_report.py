"""Range statistics of the RealSense depth frames in a QDrone_Capture session folder.

Usage: python analysis/depth_report.py capture_sessions/<session> [--roi 0.33] [--unit-m 0.001]

Reads frames.csv and camera_3.bin written by capture_tool/QDroneCapture.m (camera id 3 =
depth; uint16, little-endian, column-major height x width, as in the capture preview).
The unit is assumed to be millimetres (the preview scales by 4000, i.e. 4 m); change
--unit-m if your RealSense depth scale differs. 0 means "no depth" and is not counted.
Per frame: fraction of valid pixels, and the median / 5th / 95th percentile range in a
centred window covering --roi of the width and height. This says nothing about mounting:
a forward-facing camera gives obstacle distance, not height above ground.
"""
import argparse
import array
import csv
import pathlib
import statistics as st
import sys

DEPTH_ID = 3


def read_depth_frames(session):
    """Yield (frame_seq, target_s, height, width, pixels) for each depth frame of a session."""
    session = pathlib.Path(session)
    with open(session / "frames.csv", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["camera_id"] == str(DEPTH_ID)]
    if not rows:
        return
    blob = (session / f"camera_{DEPTH_ID}.bin").read_bytes()
    for r in rows:
        off, n = int(r["byte_offset"]), int(r["payload_bytes"])
        h, w = int(r["height"]), int(r["width"])
        if int(r["bytes_per_element"]) != 2 or int(r["channels"]) != 1 or n != h * w * 2 or off + n > len(blob):
            raise ValueError(f"depth frame {r['frame_seq']}: header does not match the data file")
        px = array.array("H")
        px.frombytes(blob[off:off + n])
        if sys.byteorder == "big":
            px.byteswap()
        yield int(float(r["frame_seq"])), float(r["target_s"]), h, w, px


def frame_stats(h, w, px, roi=0.33, unit_m=0.001):
    """Valid fraction of the whole frame and range percentiles (m) in the centred ROI."""
    valid = sum(1 for v in px if v)
    r0, r1 = int(h * (1 - roi) / 2), int(h * (1 + roi) / 2)
    c0, c1 = int(w * (1 - roi) / 2), int(w * (1 + roi) / 2)
    vals = sorted(v for c in range(c0, c1) for v in px[c * h + r0:c * h + r1] if v)   # column-major
    out = dict(valid_frac=valid / (h * w), roi_valid_frac=len(vals) / max((r1 - r0) * (c1 - c0), 1))
    if vals:
        q = lambda p: vals[int(p * (len(vals) - 1))] * unit_m
        out.update(roi_median_m=q(0.5), roi_p05_m=q(0.05), roi_p95_m=q(0.95))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("session")
    ap.add_argument("--roi", type=float, default=0.33)
    ap.add_argument("--unit-m", type=float, default=0.001)
    a = ap.parse_args()
    frames = [(seq, t, frame_stats(h, w, px, a.roi, a.unit_m)) for seq, t, h, w, px in read_depth_frames(a.session)]
    if not frames:
        raise SystemExit("no depth frames in this session (was it recorded with include_realsense=true?)")
    print(f"{'seq':>5} {'target s':>9} {'valid':>6} {'roi valid':>9} | {'median m':>8} {'p05':>6} {'p95':>6}")
    for seq, t, s in frames:
        rng = f"{s['roi_median_m']:>8.2f} {s['roi_p05_m']:>6.2f} {s['roi_p95_m']:>6.2f}" if "roi_median_m" in s else "      no valid depth in the window"
        print(f"{seq:>5} {t:>9.2f} {s['valid_frac']:>6.2f} {s['roi_valid_frac']:>9.2f} | {rng}")
    meds = [s["roi_median_m"] for _, _, s in frames if "roi_median_m" in s]
    print(f"{len(frames)} frames, mean valid fraction {st.mean(s['valid_frac'] for _, _, s in frames):.2f}"
          + (f", median of window medians {st.median(meds):.2f} m" if meds else ""))


if __name__ == "__main__":
    main()
