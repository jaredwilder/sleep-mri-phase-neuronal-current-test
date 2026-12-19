"""Robustness tests R1-R4 of AUDIT-PLAN.md, read from the frozen per-run result files.

Usage: python robustness.py OUT_DIR AUDIT_DIR
An eligible run has a brain-phase sleep result and at least 300 valid N2/N3 volumes (the person-level floor of the
registered analysis, applied per run here because R1 and R4 work run by run).
"""
import csv
import glob
import json
import math
import os
import random
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import aggregate_persons  # noqa: E402
import replay_estimates  # noqa: E402

K = 12
SHIFTS = ["shift+30", "shift+60", "shift+90", "shift-30", "shift-60", "shift-90"]


def load(out_dir):
    runs = []
    for p in sorted(glob.glob(os.path.join(out_dir, "*.json"))):
        if p.endswith("RUNS.json"):
            continue
        r = json.load(open(p))
        if "dropped" in r or not r.get("sleep") or r["sleep"].get("brain_phase") is None:
            continue
        if r["valid_volumes"]["sleep"] < 300:
            continue
        runs.append(r)
    return runs


def r1(runs, rng):
    nz = max(len(r["sleep"]["brain_phase"]["best_offset_true"]) for r in runs)
    offs = [[r["sleep"]["brain_phase"]["best_offset_true"][z] if z < len(r["sleep"]["brain_phase"]["best_offset_true"]) else None
             for z in range(nz)] for r in runs]

    def stat(rot):
        Rs, mean_k = [], []
        for z in range(nz):
            vals = [(o[z] + u) % K for o, u in zip(offs, rot) if o[z] is not None]
            if len(vals) < 5:
                continue
            c = sum(math.cos(2 * math.pi * v / K) for v in vals) / len(vals)
            s = sum(math.sin(2 * math.pi * v / K) for v in vals) / len(vals)
            Rs.append(math.hypot(c, s))
            mean_k.append(round((math.atan2(s, c) / (2 * math.pi) * K) % K, 2))
        Rs.sort()
        return Rs[len(Rs) // 2], mean_k, Rs

    obs, mean_k, allR = stat([0] * len(offs))
    null = sorted(stat([rng.randrange(K) for _ in offs])[0] for _ in range(1000))
    p99 = null[989]
    p = (1 + sum(x >= obs for x in null)) / 1001
    return {"runs": len(offs), "slices": nz, "median_R": round(obs, 4), "null_p99": round(p99, 4),
            "null_median": round(null[500], 4), "p": round(p, 4), "line": "median R above null 99th percentile",
            "passed": obs > p99, "per_slice_mean_offset_index": mean_k, "per_slice_R": [round(x, 3) for x in allR]}


def by_night(out_dir, audit_dir, ses):
    tmp = os.path.join(audit_dir, f"_runs_{ses}")
    os.makedirs(tmp, exist_ok=True)
    for p in glob.glob(os.path.join(out_dir, f"*_{ses}_*.json")):
        dst = os.path.join(tmp, os.path.basename(p))
        if not os.path.exists(dst):
            with open(p) as a, open(dst, "w") as b:
                b.write(a.read())
    csv_path = os.path.join(audit_dir, f"c233_person_stats_{ses}.csv")
    aggregate_persons.main(tmp, csv_path)
    return csv_path


def replay_text(csv_path):
    r = subprocess.run([sys.executable, os.path.join(HERE, "replay_estimates.py"), csv_path], capture_output=True, text=True)
    return r.stdout + r.stderr


def r3(csv_path, audit_dir):
    rows = list(csv.DictReader(open(csv_path)))
    lines = []
    for i, drop in enumerate(rows):
        p = os.path.join(audit_dir, "_loo.csv")
        with open(p, "w", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=rows[0].keys())
            w.writeheader()
            for j, r in enumerate(rows):
                if j != i:
                    w.writerow(r)
        lines.append("drop " + drop["participant_id"] + "\n" + replay_text(p))
    return "\n".join(lines)


def r4(runs):
    xs, ys = [], []
    for r in runs:
        S = r["sleep"]
        ex = lambda s: S[s]["S"]["true"] - sum(S[s]["S"][c] for c in SHIFTS) / 6
        xs.append(ex("brain_mag"))
        ys.append(ex("brain_phase"))
    n = len(xs)
    mx, my = sum(xs) / n, sum(ys) / n
    sxy = sum((a - mx) * (b - my) for a, b in zip(xs, ys))
    sxx = sum((a - mx) ** 2 for a in xs)
    syy = sum((b - my) ** 2 for b in ys)
    r = sxy / math.sqrt(sxx * syy)
    return {"runs": n, "pearson_r_phase_excess_vs_mag_excess": round(r, 4), "r_squared": round(r * r, 4),
            "mean_phase_excess": round(my, 3), "mean_mag_excess": round(mx, 3)}


def main(out_dir, audit_dir):
    os.makedirs(audit_dir, exist_ok=True)
    rng = random.Random(233)
    runs = load(out_dir)
    res = {"R1_slice_timing": r1(runs, rng), "R4_phase_vs_magnitude_per_run": r4(runs)}
    full = os.path.join(audit_dir, "c233_person_stats_all.csv")
    aggregate_persons.main(out_dir, full)
    text = ["== full table ==", replay_text(full)]
    for ses in ("ses-1", "ses-2"):
        text += [f"== R2 {ses} only ==", replay_text(by_night(out_dir, audit_dir, ses))]
    text += ["== R3 leave one person out ==", r3(full, audit_dir)]
    json.dump(res, open(os.path.join(audit_dir, "ROBUSTNESS.json"), "w"), indent=1)
    open(os.path.join(audit_dir, "ROBUSTNESS-REPLAYS.txt"), "w").write("\n".join(text))
    print(json.dumps({k: {kk: vv for kk, vv in v.items() if not isinstance(vv, list)} for k, v in res.items()}, indent=1))
    print("\n".join(text[:6]))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
