"""Compare ruler-measured heights with the barometric estimate, from a height session folder.

Usage: python analysis/height_truth_report.py height_sessions/<session> [--window 5]

Reads ground_truth.csv (written by capture_tool/mark_height_truth.m) and height.csv from the
same folder. For each marker it prints the ruler height, and the mean filtered and raw
estimate over the --window seconds before the marker (same epoch, valid rows only), and the
error of each. The A-B-A test (ground, raised, ground) also gets the rise error and the
return error. One session with a few markers shows the error of that session only.
"""
import argparse
import csv
import math
import pathlib
import statistics as st


def window_mean(rows, epoch, t, window, key):
    v = [r[key] for r in rows if r["epoch"] == epoch and t - window < r["target_s"] <= t]
    return st.mean(v) if v else float("nan")


def load_height(path):
    out = []
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                row = dict(target_s=float(r["target_s"]), filt=float(r["height_filtered_m"]),
                           raw=float(r["height_raw_m"]), epoch=int(float(r["epoch"])))
            except (KeyError, ValueError):
                continue
            if r.get("valid") == "1" and all(map(math.isfinite, (row["filt"], row["raw"]))):
                out.append(row)
    return out


def report(folder, window=5.0):
    folder = pathlib.Path(folder)
    height = load_height(folder / "height.csv")
    marks = []
    with open(folder / "ground_truth.csv", newline="") as f:
        for r in csv.DictReader(f):
            t, ep = float(r["target_s"]), int(float(r["epoch"]))
            m = float(r["measured_relative_m"])
            filt, raw = (window_mean(height, ep, t, window, k) for k in ("filt", "raw"))
            marks.append(dict(label=r["label"], measured=m, filt=filt, raw=raw,
                              err_filt=filt - m, err_raw=raw - m))
    return marks


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--window", type=float, default=5.0)
    a = ap.parse_args()
    marks = report(a.folder, a.window)
    if not marks:
        raise SystemExit("no markers in ground_truth.csv")
    print(f"{'label':<16} {'ruler m':>8} | {'filtered':>8} {'error':>7} | {'raw':>8} {'error':>7}   (mean of the last {a.window:g} s)")
    for m in marks:
        print(f"{m['label']:<16} {m['measured']:>8.3f} | {m['filt']:>8.3f} {m['err_filt']:>+7.3f} | {m['raw']:>8.3f} {m['err_raw']:>+7.3f}")
    if len(marks) >= 3:
        g0, up, g1 = marks[0], max(marks, key=lambda m: m["measured"]), marks[-1]
        rise = up["filt"] - g0["filt"]
        print(f"A-B-A: filtered rise {rise:+.3f} m for a ruler rise of {up['measured'] - g0['measured']:+.3f} m; "
              f"return to ground {g1['filt'] - g0['filt']:+.3f} m from the start.")


if __name__ == "__main__":
    main()
