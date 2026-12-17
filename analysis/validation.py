"""Offline checks for recorded QUARC timebases and independent height markers."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean, median
import struct

from flight_report import find_pairs, read_matrix
from height_truth_report import epoch_id, load_height


def timing(times):
    if len(times) < 2 or not all(map(math.isfinite, times)):
        raise ValueError("need at least two finite target times")
    periods = [b - a for a, b in zip(times, times[1:])]
    if min(periods) <= 0:
        raise ValueError("clock reset or duplicate sample")
    period = median(periods)
    jitter = sorted(abs(dt - period) for dt in periods)
    return dict(samples=len(times), span_s=times[-1] - times[0],
                mean_logged_hz=len(periods) / (times[-1] - times[0]),
                nominal_period_ms=period * 1000, max_period_ms=max(periods) * 1000,
                p99_abs_jitter_us=jitter[math.ceil(.99 * len(jitter))-1] * 1e6,
                gaps_over_1p5_periods=sum(dt > 1.5 * period for dt in periods))


def clock_audit(folder):
    sessions, skipped = [], []
    folder = Path(folder)
    names = [{p.stem[len(prefix):] for p in folder.glob(prefix+"*.mat")}
             for prefix in ("QDrone_", "Stabilizer_")]
    for side, missing in enumerate(("Stabilizer", "QDrone")):
        for name in sorted(names[side] - names[1-side]):
            skipped.append(dict(session=name, reason=f"missing {missing} file"))
    for name, qp, cp in find_pairs(folder):
        try:
            q = read_matrix(qp, "QDrone_data", 23)
            c = read_matrix(cp, "stabilizer_data", 20)
            if q[0] != c[0]:
                raise ValueError("unmatched target timestamps")
            stats = timing(q[0])
            sessions.append(dict(session=name, **stats,
                                 thrust_over_4N_samples=sum(v > 4 for v in c[16])))
        except (ValueError, IndexError, struct.error) as exc:
            skipped.append(dict(session=name, reason=str(exc)))
    if not sessions:
        raise ValueError(f"no usable paired clocks ({len(skipped)} sessions rejected)")
    return dict(sessions=sessions, skipped=skipped)


def aba(folder, window=5.0):
    """Require three disjoint, sufficiently sampled plateaus in the same epoch."""
    if not math.isfinite(window) or window <= 0:
        raise ValueError("invalid averaging window")
    if (folder / "VALIDATION_ONLY.txt").exists():
        raise ValueError("observer validation fixture cannot establish hardware accuracy")
    height = load_height(folder / "height.csv")
    with (folder / "ground_truth.csv").open(newline="") as stream:
        truth = list(csv.DictReader(stream))
    if len(truth) != 3:
        raise ValueError("expected exactly three A-B-A markers")
    epochs = [epoch_id(m["epoch"]) for m in truth]
    stamps = [float(m["target_s"]) for m in truth]
    ruler = [float(m["measured_relative_m"]) for m in truth]
    if not all(map(math.isfinite, stamps + ruler)) or len(set(epochs)) != 1:
        raise ValueError("markers must be finite and share an integer epoch")
    pressures = [float(m["reference_Pa"]) for m in truth]
    if not all(math.isfinite(v) and v > 0 for v in pressures) or len(set(pressures)) != 1:
        raise ValueError("missing or changed pressure reference across A-B-A")
    if ruler[1] <= ruler[0] or not math.isclose(ruler[0], ruler[2], abs_tol=1e-6):
        raise ValueError("expected measured A, raised B, same A")
    if min(b-a for a, b in zip(stamps, stamps[1:])) < window:
        raise ValueError("unordered or overlapping markers")
    rows = [row for row in height if row["epoch"] == epochs[0]]
    timing([row["target_s"] for row in rows])
    means = []
    for marker, t, measured in zip(truth, stamps, ruler):
        # mark_height_truth records the same observer sample as height.csv.
        # MATLAB prints %.9f for markers and %.12g for the height stream.
        anchor = min(rows, key=lambda r: abs(r["target_s"] - t))
        for key, recorded in (("target_s", "target_s"), ("filt", "estimated_filtered_m"),
                              ("raw", "estimated_raw_m")):
            if not math.isclose(anchor[key], float(marker[recorded]), abs_tol=1e-9, rel_tol=1e-11):
                raise ValueError(f"marker has no matching observer sample for {key}")
        t = anchor["target_s"]
        samples = [r for r in rows if t-window < r["target_s"] <= t]
        boundary = [t-window, *[s["target_s"] for s in samples], t]
        if len(samples) < 5 or max(b-a for a, b in zip(boundary, boundary[1:])) > window / 4:
            raise ValueError("sparse, stale or missing marker window")
        means.append(dict(measured_m=measured, n=len(samples),
                          **{k: mean(r[k] for r in samples) for k in ("filt", "raw")}))
    report = dict(window_s=window, markers=means)
    for key in ("filt", "raw"):
        a, b, c = [m[key] - m["measured_m"] for m in means]
        report[key] = dict(marker_rmse_m=math.sqrt((a*a+b*b+c*c)/3),
                           rise_error_m=b-a, return_error_m=c-a)
    return report


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("mode", choices=("clock", "aba"))
    parser.add_argument("folder", type=Path)
    args = parser.parse_args()
    try:
        result = (aba if args.mode == "aba" else clock_audit)(args.folder)
        print(json.dumps(result, allow_nan=False, indent=2))
    except (ValueError, TypeError, KeyError, OSError) as error:
        parser.exit(1, f"Cannot validate recording. {error}\n")
