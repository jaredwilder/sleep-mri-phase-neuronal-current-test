"""Conjecture #233 paired adapter: the same frozen pairs as c233_phase_coupling_adapter, in the evaluator's exact
paired_mean_difference schema (case_id,baseline,followup). The per-person run and volume counts move into the
eligibility block. Question ask_b05da21ce474. Standard library only.
"""
from __future__ import annotations

import csv
import hashlib
import io
from pathlib import Path

try:
    from . import c233_phase_coupling_adapter as A
except ImportError:
    import c233_phase_coupling_adapter as A

UNIT = A.UNIT


def build_table(stats_path: Path, hypothesis: str = "H1") -> dict:
    t = A.build_table(stats_path, hypothesis)
    rows = list(csv.DictReader(io.StringIO(t["table_csv"])))
    out = io.StringIO(newline="")
    w = csv.writer(out, lineterminator="\n")
    w.writerow(["case_id", "baseline", "followup"])
    for r in rows:
        w.writerow([r["case_id"], r["baseline"], r["followup"]])
    data = out.getvalue().encode("utf-8")
    t = dict(t)
    t["eligibility"] = dict(t["eligibility"], runs_and_sleep_volumes={r["case_id"]: [int(r["n_runs"]), int(r["n_volumes"])] for r in rows})
    t["data_sha256"] = hashlib.sha256(data).hexdigest()
    t["table_csv"] = data.decode("utf-8")
    return t
