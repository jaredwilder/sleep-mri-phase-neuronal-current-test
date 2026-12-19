"""Per-run JSON (phase_eeg_coupling.py) -> one row per person: c233_person_stats.csv.

For each stage (sleep = N2/N3, wake = W), voxel set and EEG condition, the person's S is the mean of the run S values
weighted by that run's valid volumes in the stage. Runs dropped by the trigger check are listed, not used.
Usage: python aggregate_persons.py OUT_DIR CSV_PATH
"""
import csv
import glob
import json
import os
import sys
from collections import defaultdict

STAGES = ("sleep", "wake")
SETS = ("brain_phase", "brain_mag", "out_phase")


def main(out_dir: str, csv_path: str) -> None:
    runs = [json.load(open(p)) for p in sorted(glob.glob(os.path.join(out_dir, "*.json"))) if not p.endswith("RUNS.json")]
    conds = None
    per = defaultdict(lambda: {"runs": 0, "vol": {s: 0 for s in STAGES}, "acc": defaultdict(float)})
    dropped = []
    for r in runs:
        pid = r["run"].split("/")[0]
        if "dropped" in r:
            dropped.append((r["run"], r["dropped"]))
            continue
        conds = r["conds"]
        p = per[pid]
        p["runs"] += 1
        for st in STAGES:
            n = r["valid_volumes"][st]
            blk = r.get(st) or {}
            if any(blk.get(s) is None for s in SETS):
                continue
            p["vol"][st] += n
            for s in SETS:
                for c, v in blk[s]["S"].items():
                    p["acc"][(st, s, c)] += n * v
    cols = ["participant_id", "n_runs", "n_vol_sleep", "n_vol_wake"] + [
        f"{st}_{s}_{c}" for st in STAGES for s in SETS for c in conds]
    with open(csv_path, "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(cols)
        for pid in sorted(per):
            p = per[pid]
            row = [pid, p["runs"], p["vol"]["sleep"], p["vol"]["wake"]]
            for st in STAGES:
                for s in SETS:
                    for c in conds:
                        n = p["vol"][st]
                        row.append("%.6f" % (p["acc"][(st, s, c)] / n) if n else "")
            w.writerow(row)
    print(len(per), "persons;", len(runs), "runs read;", len(dropped), "runs dropped")
    for d in dropped:
        print("DROPPED", *d)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
