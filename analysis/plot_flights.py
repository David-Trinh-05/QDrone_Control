"""Bar chart of per-flight gyro RMS and low-voltage sample fractions from flight_report.py --json files.

Usage: python analysis/plot_flights.py out.png report1.json [report2.json ...]
Needs matplotlib (not used by CI). Only powered sessions are drawn.
"""
import json
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt


def load(paths):
    rows = {}
    for p in paths:
        with open(p) as f:
            rows.update({k: v for k, v in json.load(f).items() if "thrust_mean_N" in v})
    return rows


def label(name):  # "05-Nov-2026 13-04-40" -> "05 Nov 13:04"
    d, t = name.split()
    return f"{d[:2]} Nov {t[:2]}:{t[3:5]}"


def main(out, paths):
    rows = load(paths)
    names = list(rows)
    order = sorted(names, key=lambda n: (int(n[:2]), n.split()[1]))
    y = range(len(order))[::-1]
    fig, (a, b) = plt.subplots(1, 2, figsize=(9, 4.2), sharey=True)
    base, alert = "#4c78a8", "#e45756"
    a.barh(y, [rows[n]["gyro_rms_deg_s"] for n in order], color=base)
    a.set_xlabel("Gyro RMS while powered (°/s)")
    b.barh(y, [100 * rows[n]["battery_below_flag_filtered_frac"] for n in order],
           color=[alert if rows[n]["battery_below_flag_filtered_frac"] > 0 else base for n in order])
    b.set_xlabel("Command-span samples below 10.5 V (%)")
    b.set_xlim(0, 100)
    a.set_yticks(list(y))
    a.set_yticklabels([label(n) for n in order])
    for ax in (a, b):
        ax.spines[["top", "right"]].set_visible(False)
        ax.grid(axis="x", alpha=0.3)
    fig.suptitle("QDrone recordings, 4-6 Nov 2026 (baseline, before the current Flow Assist pair)", fontsize=10)
    fig.tight_layout()
    fig.savefig(out, dpi=150)


if __name__ == "__main__":
    if len(sys.argv) < 3:
        raise SystemExit(__doc__)
    main(sys.argv[1], sys.argv[2:])
