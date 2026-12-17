"""Per-flight summary of QUARC log pairs (QDrone_*.mat + Stabilizer_*.mat) from the Stabilizer models.

Usage: python analysis/flight_report.py saved_data/Stabilizer_QDrone_048378 [--json out.json]

Row layout (same as pid_diagnostics/analyze_qgc_yaw.py):
  QDrone_data      23 rows: 0 time, 1-4 motor commands 0..1, 14-16 gyro rad/s, 20 battery V
  stabilizer_data  20 rows: 0 time, 16 thrust command N
"Powered" means thrust command > --thrust-min N. The logs have no arm gate, so this is
a command-based selection, not proof that the vehicle was airborne.
Battery: a median filter (9 samples) removes isolated 1-2 sample dropouts before the
comparison with the per-cell limit; readings that stay low for longer are kept and count.
The Stabilizer models raise their Low Battery flag below 10.5 V (--flag-v).
Legacy battery fractions cover every sample between the first and last above-threshold
command. powered_battery_* restricts that same filtered series to above-threshold rows.
"""
import argparse
import array
import json
import math
import pathlib
import statistics as st
import struct


def read_matrix(path, expected_name, rows):
    """Read one uncompressed MAT-v5 double matrix as a list of `rows` columns-major rows."""
    raw = pathlib.Path(path).read_bytes()
    if len(raw) < 136 or raw[126:128] != b"IM":
        raise ValueError("empty or unsupported MAT file")
    kind, size = struct.unpack_from("<II", raw, 128)
    if kind != 14 or size + 136 != len(raw):
        raise ValueError("expected one uncompressed MAT-v5 matrix (file may be truncated)")
    elements, pos = [], 136
    while pos < len(raw):
        kind, size = struct.unpack_from("<II", raw, pos)
        if kind >> 16:
            elements.append((kind & 65535, raw[pos + 4:pos + 4 + (kind >> 16)]))
            pos += 8
        else:
            if pos + 8 + size > len(raw):
                raise ValueError("incomplete MAT element")
            elements.append((kind, raw[pos + 8:pos + 8 + size]))
            pos += 8 + ((size + 7) // 8) * 8
    nr, nc = struct.unpack("<2i", elements[1][1])
    if nr != rows or elements[2][1].decode() != expected_name or elements[3][0] != 9:
        raise ValueError("unexpected variable, dimensions or data type")
    data = array.array("d")
    data.frombytes(elements[3][1])
    if len(data) != nr * nc:
        raise ValueError("sample count does not match dimensions")
    return [data[i::nr] for i in range(nr)]


def median_filter(v, window=9):
    h = window // 2
    return [st.median(v[max(0, i - h):i + h + 1]) for i in range(len(v))]


def summarize(q, c, thrust_min=4.0, cells=3, cell_min_v=3.0, flag_v=10.5):
    if len(q[0]) < 2 or list(q[0]) != list(c[0]):
        raise ValueError("expected matching paired target clocks")
    if (not all(map(math.isfinite, q[0])) or any(b <= a for a, b in zip(q[0], q[0][1:]))
            or not all(map(math.isfinite, c[16]))):
        raise ValueError("invalid target times or thrust commands")
    n = len(q[0])
    idx = [i for i in range(n) if c[16][i] > thrust_min]
    out = dict(duration_s=q[0][-1] - q[0][0], powered_s=0., powered_samples=len(idx))
    if not idx:
        return out
    # Estimate duration from observed samples at the nominal period. Do not
    # allocate unobserved gaps to either command state.
    dt = st.median(b-a for a, b in zip(q[0], q[0][1:]))
    out["powered_s"] = len(idx) * dt
    out["thrust_mean_N"] = st.mean(c[16][i] for i in idx)
    out["gyro_rms_deg_s"] = math.degrees(math.sqrt(
        st.mean(q[k][i] ** 2 for i in idx for k in (14, 15, 16))))
    out["motor_at_limit_frac"] = st.mean(
        q[k][i] <= 1e-6 or q[k][i] >= 1 - 1e-6 for i in idx for k in range(1, 5))
    lo, hi = idx[0], idx[-1] + 1
    raw = list(q[20][lo:hi])
    if not all(map(math.isfinite, raw)):
        raise ValueError("non-finite voltage in command span")
    filt = median_filter(raw)
    limit = cells * cell_min_v
    out["battery_span_samples"] = len(raw)
    out["powered_battery_below_flag_filtered_frac"] = st.mean(filt[i-lo] < flag_v for i in idx)
    out["powered_battery_below_limit_filtered_frac"] = st.mean(filt[i-lo] < limit for i in idx)
    out["battery_start_V"] = q[20][0]
    out["battery_min_raw_V"] = min(raw)
    out["battery_min_filtered_V"] = min(filt)
    out["battery_below_limit_raw_frac"] = st.mean(x < limit for x in raw)
    out["battery_below_limit_filtered_frac"] = st.mean(x < limit for x in filt)
    out["battery_limit_V"] = limit
    out["battery_below_flag_filtered_frac"] = st.mean(x < flag_v for x in filt)   # model's Low Battery flag
    out["battery_flag_V"] = flag_v
    return out


def find_pairs(folder):
    for qp in sorted(pathlib.Path(folder).glob("QDrone_*.mat")):
        cp = qp.with_name("Stabilizer_" + qp.name[len("QDrone_"):])
        if cp.exists():
            yield qp.name[len("QDrone_"):-4], qp, cp


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("folder")
    ap.add_argument("--thrust-min", type=float, default=4.0)
    ap.add_argument("--flag-v", type=float, default=10.5)
    ap.add_argument("--json")
    a = ap.parse_args()
    rows, skipped = {}, []
    for name, qp, cp in find_pairs(a.folder):
        try:
            rows[name] = summarize(read_matrix(qp, "QDrone_data", 23),
                                   read_matrix(cp, "stabilizer_data", 20), a.thrust_min, flag_v=a.flag_v)
        except (ValueError, struct.error, IndexError) as e:
            skipped.append((name, str(e)))
    flights = {k: v for k, v in rows.items() if "thrust_mean_N" in v}
    if not flights:
        raise SystemExit("no powered flights found")
    print("Battery fractions use all samples from first to last above-threshold command.")
    print("See powered_battery_* in --json for above-threshold samples alone.")
    print(f"{'session':<22} {'dur s':>6} {'powered s':>9} {'thrust N':>8} {'gyro rms':>8} {'at limit':>8} | "
          f"{'bat min raw':>11} {'filt':>5} {'<9V raw':>7} {'filt':>5} {'<10.5V':>6}")
    for k, v in flights.items():
        print(f"{k:<22} {v['duration_s']:>6.0f} {v['powered_s']:>9.1f} {v['thrust_mean_N']:>8.2f} "
              f"{v['gyro_rms_deg_s']:>8.1f} {v['motor_at_limit_frac']:>8.3f} | "
              f"{v['battery_min_raw_V']:>11.2f} {v['battery_min_filtered_V']:>5.2f} "
              f"{v['battery_below_limit_raw_frac']:>7.3f} {v['battery_below_limit_filtered_frac']:>5.3f} "
              f"{v['battery_below_flag_filtered_frac']:>6.3f}")
    print(f"{len(rows) - len(flights)} sessions without powered samples; "
          f"{len(skipped)} skipped as unreadable: {', '.join(n for n, _ in skipped) or '-'}")
    if a.json:
        pathlib.Path(a.json).write_text(json.dumps(rows, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
