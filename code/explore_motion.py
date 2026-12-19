"""EXPLORATORY (decided after the H4 result was seen): does a run's sleep phase-coupling excess track head motion?

Reads each eligible run's frozen result and its published motion parameters
(derivatives/afni_proc_motionpars/<sub>/<ses>/<stem>.1D: 6 columns per volume, rotations in degrees then shifts in mm),
computes mean framewise displacement (rotations on a 50 mm sphere), and reports the Spearman correlation across runs,
with a 10,000-draw permutation p. Usage: python explore_motion.py RUNS_DIR OUT_JSON
"""
import glob
import json
import math
import os
import random
import sys
import urllib.request

S3 = "https://s3.amazonaws.com/openneuro.org/ds005127/derivatives/afni_proc_motionpars/"
SHIFTS = ["shift+30", "shift+60", "shift+90", "shift-30", "shift-60", "shift-90"]


def fd(prefix):
    sub, ses, stem = prefix.split("/")
    txt = urllib.request.urlopen(f"{S3}{sub}/{ses}/{stem}.1D", timeout=60).read().decode()
    rows = [[float(x) for x in l.split()] for l in txt.splitlines() if l.strip() and not l.startswith("#")]
    d = []
    for a, b in zip(rows, rows[1:]):
        d.append(sum(abs(b[i] - a[i]) * (math.pi / 180 * 50 if i < 3 else 1) for i in range(6)))
    return sum(d) / len(d)


def rank(v):
    o = sorted(range(len(v)), key=lambda i: v[i])
    r = [0] * len(v)
    for k, i in enumerate(o):
        r[i] = k
    return r


def corr(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    return sum((x - ma) * (y - mb) for x, y in zip(a, b)) / math.sqrt(sum((x - ma) ** 2 for x in a) * sum((y - mb) ** 2 for y in b))


def main(runs_dir, out):
    xs, ys, used = [], [], []
    for p in sorted(glob.glob(os.path.join(runs_dir, "*.json"))):
        r = json.load(open(p))
        if not isinstance(r, dict) or "dropped" in r or not r.get("sleep") or not r["sleep"].get("brain_phase") or r["valid_volumes"]["sleep"] < 300:
            continue
        S = r["sleep"]["brain_phase"]["S"]
        try:
            m = fd(r["run"])
        except Exception as e:
            print("no motion file", r["run"], e)
            continue
        xs.append(m)
        ys.append(S["true"] - sum(S[c] for c in SHIFTS) / 6)
        used.append(r["run"])
    rx, ry = rank(xs), rank(ys)
    rho = corr(rx, ry)
    rng = random.Random(233)
    perm = sum(abs(corr(rx, rng.sample(ry, len(ry)))) >= abs(rho) for _ in range(10000))
    res = {"label": "EXPLORATORY, chosen after H4 was read", "runs": len(xs), "spearman_rho_phase_excess_vs_mean_fd": round(rho, 4),
           "perm_p_two_sided": round((perm + 1) / 10001, 5), "mean_fd_mm_median": round(sorted(xs)[len(xs) // 2], 4)}
    json.dump(res, open(out, "w"), indent=1)
    print(json.dumps(res, indent=1))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
