"""Sleep against wake, per voxel set: the coupling excess (S true minus the mean of the six shifted controls) and the
raw brain-phase S at true timing, shifted and 4 s lag, over the persons with 300+ valid volumes in both stages.

Usage: python stage_summary.py ../frozen/c233_person_stats.csv ../audit/STAGE-SUMMARY.json
"""
import csv
import json
import statistics as st
import sys

SHIFTS = ["shift+30", "shift+60", "shift+90", "shift-30", "shift-60", "shift-90"]


def main(path, out):
    rows = [r for r in csv.DictReader(open(path)) if int(r["n_vol_sleep"]) >= 300 and int(r["n_vol_wake"]) >= 300]
    f = lambda r, k: float(r[k])
    ex = lambda r, s, v: f(r, f"{s}_{v}_true") - sum(f(r, f"{s}_{v}_{c}") for c in SHIFTS) / 6
    res = {"persons": len(rows)}
    for s in ("sleep", "wake"):
        for v in ("brain_phase", "brain_mag", "out_phase"):
            xs = [ex(r, s, v) for r in rows]
            res[f"{s}_{v}_excess"] = {"mean": round(st.mean(xs), 1), "median": round(st.median(xs), 1)}
        res[f"{s}_brain_phase_S_median"] = {
            "true": round(st.median(f(r, f"{s}_brain_phase_true") for r in rows), 1),
            "shift_mean": round(st.median(sum(f(r, f"{s}_brain_phase_{c}") for c in SHIFTS) / 6 for r in rows), 1),
            "lag-4": round(st.median(f(r, f"{s}_brain_phase_lag-4") for r in rows), 1)}
    res["wake_over_sleep_phase_excess_ratio"] = round(res["wake_brain_phase_excess"]["mean"] / res["sleep_brain_phase_excess"]["mean"], 2)
    res["sleep_lag_share_of_true"] = round(res["sleep_brain_phase_S_median"]["lag-4"] / res["sleep_brain_phase_S_median"]["true"], 3)
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
