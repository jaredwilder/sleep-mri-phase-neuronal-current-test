import csv
import io

from arena import c233_phase_coupling_adapter as A

CONDS = ["true", "shift+30", "shift+60", "shift+90", "shift-30", "shift-60", "shift-90", "lag-4"]


def test_table_has_the_evaluators_exact_paired_header(tmp_path):
    cols = ["participant_id", "n_runs", "n_vol_sleep", "n_vol_wake"] + [
        f"{st}_{s}_{c}" for st in ("sleep", "wake") for s in ("brain_phase", "brain_mag", "out_phase") for c in CONDS]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(cols)
    for i in range(11):
        w.writerow([f"sub-{i:05d}", 2, 500, 500] + [3.0] * (len(cols) - 4))
    p = tmp_path / "stats.csv"
    p.write_text(out.getvalue())
    t = A.build_table(p, "H1")
    assert t["table_csv"].splitlines()[0] == "case_id,baseline,followup"
    assert t["eligibility"]["runs_and_sleep_volumes"]["sub-00001"] == [2, 500]
