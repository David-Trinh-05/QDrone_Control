"""Noise and drift of the barometric height filter, per run, from a height.csv log.

Usage: python analysis/height_report.py height.csv [--drift-window 30]

A run is a stretch of rows where target_s keeps increasing; a restart of the
clock starts a new run. Only rows with valid == 1 and finite heights count.
Smooth is not the same as accurate: this has no ground-truth height.
"""
import argparse
import csv
import math
import statistics as st


def load_runs(path):
    runs, last = [], None
    with open(path, newline="") as f:
        for r in csv.DictReader(f):
            try:
                t = float(r["target_s"])
                raw, filt = float(r["height_raw_m"]), float(r["height_filtered_m"])
            except (KeyError, ValueError):
                continue
            if r.get("valid") != "1" or not all(map(math.isfinite, (t, raw, filt))):
                continue
            if last is None or t < last:
                runs.append([])
            runs[-1].append((t, raw, filt))
            last = t
    return runs


def step_std(v):
    """Std of the difference between consecutive samples."""
    return st.pstdev([b - a for a, b in zip(v, v[1:])]) if len(v) > 2 else float("nan")


def drift(t, v, window):
    """Mean of the last `window` s minus mean of the first; nan if the run is shorter than 2 windows."""
    if t[-1] - t[0] < 2 * window:
        return float("nan")
    head = [x for s, x in zip(t, v) if s <= t[0] + window]
    tail = [x for s, x in zip(t, v) if s >= t[-1] - window]
    return st.mean(tail) - st.mean(head)


def report(runs, window=30.0):
    out = []
    for i, run in enumerate(runs, 1):
        t, raw, filt = ([r[k] for r in run] for k in range(3))
        out.append(dict(run=i, n=len(run), seconds=t[-1] - t[0],
                        step_std_raw=step_std(raw), step_std_filt=step_std(filt),
                        drift_raw=drift(t, raw, window), drift_filt=drift(t, filt, window)))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("csv")
    ap.add_argument("--drift-window", type=float, default=30.0)
    a = ap.parse_args()
    rows = report(load_runs(a.csv), a.drift_window)
    if not rows:
        raise SystemExit("no valid samples found")
    print(f"{'run':>3} {'samples':>7} {'sec':>6} | {'step std raw':>12} {'filt':>6} | {'drift raw':>9} {'filt':>6}  (m)")
    for r in rows:
        print(f"{r['run']:>3} {r['n']:>7} {r['seconds']:>6.0f} | {r['step_std_raw']:>12.3f} {r['step_std_filt']:>6.3f} | "
              f"{r['drift_raw']:>9.3f} {r['drift_filt']:>6.3f}")
    print(f"drift = mean of last {a.drift_window:g} s minus first {a.drift_window:g} s; nan = run too short.")


if __name__ == "__main__":
    main()
