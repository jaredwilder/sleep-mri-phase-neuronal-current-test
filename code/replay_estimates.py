"""Recompute every registered estimate from the frozen per-person table, without the server.

Usage: python replay_estimates.py ../frozen/c233_person_stats.csv
For H1-H5 it builds the same paired table as the live adapter (c233_phase_coupling_adapter.build_table), then prints
n, the mean paired difference (followup - baseline) and a 95% percentile bootstrap interval over persons
(10,000 draws, seed 233). The signed verdicts on the server are the record; this script lets anyone check them.
Standard library only.
"""
import csv
import io
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))
import c233_phase_coupling_adapter as A  # noqa: E402

BAR = 0.5


def main(path: str) -> None:
    for hyp in A.HYPS:
        t = A.build_table(Path(path), hyp)
        rows = list(csv.DictReader(io.StringIO(t["table_csv"])))
        d = [float(r["followup"]) - float(r["baseline"]) for r in rows]
        rng = random.Random(233)
        boots = sorted(sum(rng.choice(d) for _ in d) / len(d) for _ in range(10000))
        lo, hi = boots[249], boots[9749]
        mean = sum(d) / len(d)
        word = "clears the bar" if lo > BAR else "does not clear the bar"
        print(f"{hyp}  n={len(d):2d}  mean diff {mean:9.3f}  95% [{lo:9.3f}, {hi:9.3f}]  {word} (lower bound vs {BAR})"
              f"  persons up {sum(x > 0 for x in d)}/{len(d)}  data_sha256 {t['data_sha256'][:16]}")


if __name__ == "__main__":
    main(sys.argv[1])
