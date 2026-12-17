"""Score a synchronized offline reference and controller trace in one metric frame."""
import argparse
import csv
import json
import math
from pathlib import Path
from statistics import mean

from validation import timing

FIELDS = ("t_s", "x_m", "y_m", "z_m", "target_x_m", "target_y_m", "target_z_m",
          "estimate_z_m", "sensor_valid", "failsafe_active")


def evaluate(rows, band_m=.05):
    if not math.isfinite(band_m) or band_m <= 0:
        raise ValueError("invalid settling band")
    values = [[float(r[k]) for k in FIELDS] for r in rows]
    if any(not all(map(math.isfinite, row)) or any(x not in (0, 1) for x in row[-2:]) for row in values):
        raise ValueError("expected finite coordinates and binary flags")
    times = [r[0] for r in values]
    clock = timing(times)
    errors = [math.dist(r[1:4], r[4:7]) for r in values]
    vertical = [r[3]-r[6] for r in values]
    out = dict(clock=clock, tracking_rmse_m=math.sqrt(mean(x*x for x in errors)),
               altitude_rmse_m=math.sqrt(mean(x*x for x in vertical)),
               estimator_rmse_m=math.sqrt(mean((r[7]-r[3])**2 for r in values)))
    if all(v[4:6] == values[0][4:6] for v in values):
        out["horizontal_drift_m"] = math.dist(values[0][1:3], values[-1][1:3])
        out["horizontal_rms_m"] = math.sqrt(mean(math.dist(r[1:3], r[4:6])**2 for r in values))
    changes = [i for i in range(1, len(values)) if values[i][6] != values[i-1][6]]
    if len(changes) == 1:
        start = changes[0]
        sign = 1 if values[start][6] > values[start-1][6] else -1
        last = max((i for i in range(start, len(values)) if abs(vertical[i]) > band_m), default=start-1)
        out["overshoot_m"] = max(0., max(sign*e for e in vertical[start:]))
        out["settling_band_m"] = band_m
        out["settling_s"] = (times[last+1] - times[start] if last+1 < len(values)
                             and times[-1] - times[last+1] >= 1 and not clock["gaps_over_1p5_periods"] else None)
    intervals = []
    current = None
    max_gap = 1.5 * clock["nominal_period_ms"] / 1000
    for i, r in enumerate(values):
        gap = bool(i and times[i]-times[i-1] > max_gap)
        if current is not None and gap:
            current["coverage_gap"] = True
        if r[8]:
            if current is not None:
                current["first_valid_s"] = times[i]
            current = None
            continue
        if current is None:
            current = dict(start_s=times[i], first_valid_s=None, coverage_gap=gap,
                           already_active=bool(values[i-1][9]) if i and not gap else None,
                           first_active_delay_s=None)
            intervals.append(current)
        if (r[9] and current["already_active"] is False and not current["coverage_gap"]
                and current["first_active_delay_s"] is None):
            current["first_active_delay_s"] = times[i]-current["start_s"]
    out["invalid_intervals"] = intervals
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", type=Path)
    args = parser.parse_args()
    with args.csv.open(newline="") as f:
        print(json.dumps(evaluate(csv.DictReader(f)), indent=2, allow_nan=False))
