"""Conjecture #233 adapter: EEG-locked fMRI phase coupling, one case per person (OpenNeuro ds005127).

Reads c233_person_stats.csv, built from the public complex fMRI and EEG by phase_eeg_coupling.py +
aggregate_persons.py (vault: oracle/evidence/neuronal-current-mri-phase-vault-20261219; the 497 GB of complex images
are streamed from OpenNeuro, which the loop door cannot fetch, so the per-person statistics arrive by the upload door).

One row per person. The hypothesis argument picks which pair of statistics becomes baseline and followup; the pairs
are frozen here, exactly as registered on question ask_b05da21ce474 (2026-12-19 18:39 UTC):
  H1  followup = sleep brain phase S at true timing; baseline = mean S over the six +-30/60/90 s shifts
  H2  followup = sleep brain phase excess;            baseline = sleep brain magnitude excess
  H3  followup = sleep brain phase excess;            baseline = sleep outside-head phase excess
  H4  followup = sleep brain phase excess;            baseline = wake brain phase excess
  H5  followup = sleep brain phase S at true timing; baseline = S with the EEG lagged 4 s
  excess = S(true) - mean S(six shifts).
Eligibility, frozen: at least 300 valid sleep volumes (and 300 wake volumes for H4). Refuses rather than guesses.
Standard library only.
"""
from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path

UNIT = "voxel-mean squared correlation x 10^4"
MIN_VOL = 300
MIN_CASES = 10
SHIFTS = ["shift+30", "shift+60", "shift+90", "shift-30", "shift-60", "shift-90"]
HYPS = ("H1", "H2", "H3", "H4", "H5")


def _excess(row: dict, stage: str, vset: str) -> float:
    true = float(row[f"{stage}_{vset}_true"])
    return true - sum(float(row[f"{stage}_{vset}_{s}"]) for s in SHIFTS) / len(SHIFTS)


def _pair(row: dict, hyp: str) -> tuple[float, float]:
    if hyp == "H1":
        return (sum(float(row[f"sleep_brain_phase_{s}"]) for s in SHIFTS) / len(SHIFTS),
                float(row["sleep_brain_phase_true"]))
    if hyp == "H2":
        return _excess(row, "sleep", "brain_mag"), _excess(row, "sleep", "brain_phase")
    if hyp == "H3":
        return _excess(row, "sleep", "out_phase"), _excess(row, "sleep", "brain_phase")
    if hyp == "H4":
        return _excess(row, "wake", "brain_phase"), _excess(row, "sleep", "brain_phase")
    if hyp == "H5":
        return float(row["sleep_brain_phase_lag-4"]), float(row["sleep_brain_phase_true"])
    raise ValueError("hypothesis must be one of %s" % (HYPS,))


def build_table(stats_path: Path, hypothesis: str = "H1") -> dict:
    stats_path = Path(stats_path)
    if hypothesis not in HYPS:
        raise ValueError("hypothesis must be one of %s" % (HYPS,))
    raw = stats_path.read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8")))
    need = {"participant_id", "n_runs", "n_vol_sleep", "n_vol_wake", "sleep_brain_phase_true", "sleep_brain_phase_lag-4"}
    if not need <= set(reader.fieldnames or []):
        raise ValueError("unreviewed header: missing %s" % sorted(need - set(reader.fieldnames or [])))
    rows, dropped, seen = [], [], set()
    for r in reader:
        pid = r["participant_id"]
        if pid in seen:
            raise ValueError("duplicate person %s" % pid)
        seen.add(pid)
        nv_s, nv_w = int(r["n_vol_sleep"]), int(r["n_vol_wake"])
        if nv_s < MIN_VOL or (hypothesis == "H4" and nv_w < MIN_VOL):
            dropped.append(pid)
            continue
        base, follow = _pair(r, hypothesis)
        rows.append((pid, int(r["n_runs"]), nv_s, base, follow))
    if len(rows) < MIN_CASES:
        raise ValueError("only %d eligible persons; the floor is %d" % (len(rows), MIN_CASES))
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["case_id", "baseline", "followup"])  # the evaluator's exact paired schema
    for pid, nr, nv, b, f in rows:
        w.writerow([pid, "%.6f" % b, "%.6f" % f])
    data = out.getvalue().encode("utf-8")
    spec = "c233;%s;min_vol=%d;shifts=%s;lag=-4s" % (hypothesis, MIN_VOL, ",".join(SHIFTS))
    return {
        "status": "ADAPTER_TABLE_BUILT_NOT_A_VERDICT",
        "release": "openneuro:ds005127:2.0.3:c233_person_stats:%s" % hashlib.sha256(raw).hexdigest()[:16],
        "source_url": "https://openneuro.org/datasets/ds005127/versions/2.0.3",
        "level": "patient",
        "unit": UNIT,
        "hypothesis": hypothesis,
        "eligibility": {"persons": len(rows), "dropped_under_min_volumes": dropped,
                        "runs_and_sleep_volumes": {pid: [nr, nv] for pid, nr, nv, _, _ in rows}},
        "groups": {"baseline": "control statistic (%s)" % hypothesis, "followup": "registered statistic (%s)" % hypothesis},
        "rows": len(rows),
        "shape": "paired",
        "source_sha256": hashlib.sha256(raw).hexdigest(),
        "layout_sha256": hashlib.sha256(b"c233_person_stats.csv").hexdigest(),
        "mapping_sha256": hashlib.sha256(spec.encode()).hexdigest(),
        "split_sha256": hashlib.sha256(("paired;one-row-per-person;" + spec).encode()).hexdigest(),
        "data_sha256": hashlib.sha256(data).hexdigest(),
        "table_csv": data.decode("utf-8"),
    }
