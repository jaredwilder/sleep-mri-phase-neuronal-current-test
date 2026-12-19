import csv
import io

import pytest

from arena import c233_phase_coupling_adapter as A

CONDS = ["true", "shift+30", "shift+60", "shift+90", "shift-30", "shift-60", "shift-90", "lag-4"]


def _stats(tmp_path, n=12, wake=400, sleep=500):
    cols = ["participant_id", "n_runs", "n_vol_sleep", "n_vol_wake"] + [
        f"{st}_{s}_{c}" for st in ("sleep", "wake") for s in ("brain_phase", "brain_mag", "out_phase") for c in CONDS]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    for i in range(n):
        row = [f"sub-{i:05d}", 3, sleep if i else 100, wake]
        for st in ("sleep", "wake"):
            for s in ("brain_phase", "brain_mag", "out_phase"):
                for c in CONDS:
                    v = 3.0
                    if st == "sleep" and s == "brain_phase" and c == "true":
                        v = 5.0
                    if st == "sleep" and s == "brain_phase" and c == "lag-4":
                        v = 3.5
                    row.append(v)
        w.writerow(row)
    p = tmp_path / "c233_person_stats.csv"
    p.write_text(out.getvalue())
    return p


def test_pairs_and_eligibility(tmp_path):
    p = _stats(tmp_path)
    t1 = A.build_table(p, "H1")
    assert t1["rows"] == 11 and t1["eligibility"]["dropped_under_min_volumes"] == ["sub-00000"]
    first = list(csv.DictReader(io.StringIO(t1["table_csv"])))[0]
    assert float(first["baseline"]) == 3.0 and float(first["followup"]) == 5.0
    r2 = list(csv.DictReader(io.StringIO(A.build_table(p, "H2")["table_csv"])))[0]
    assert float(r2["followup"]) == 2.0 and float(r2["baseline"]) == 0.0
    r5 = list(csv.DictReader(io.StringIO(A.build_table(p, "H5")["table_csv"])))[0]
    assert float(r5["baseline"]) == 3.5
    assert A.build_table(p, "H1")["unit"] == A.UNIT
    assert t1["table_csv"].splitlines()[0] == "case_id,baseline,followup"


def test_refusals(tmp_path):
    with pytest.raises(ValueError):
        A.build_table(_stats(tmp_path, n=5), "H1")
    with pytest.raises(ValueError):
        A.build_table(_stats(tmp_path), "H9")
    with pytest.raises(ValueError):
        A.build_table(_stats(tmp_path, wake=100), "H4")
