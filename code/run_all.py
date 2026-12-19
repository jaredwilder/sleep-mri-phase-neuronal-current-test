"""Run phase_eeg_coupling.py on every ds005127 complex sleep run, N workers, skipping runs already done.

Usage: python3 run_all.py OUT_DIR [WORKERS]
Writes OUT_DIR/<stem>.json per run and OUT_DIR/RUNS.json (the run list with S3 sizes).
"""
import json
import os
import re
import subprocess
import sys
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))


def list_runs():
    tok, runs = None, []
    while True:
        u = "https://s3.amazonaws.com/openneuro.org?list-type=2&prefix=ds005127/sub-&max-keys=1000"
        if tok:
            u += "&continuation-token=" + urllib.parse.quote(tok)
        t = urllib.request.urlopen(u, timeout=120).read().decode()
        for k, s in re.findall(r"<Key>([^<]*)</Key>.*?<Size>(\d+)", t.replace("<Contents>", "\n<Contents>")):
            if "/func-complex/" in k and "task-sleep" in k and k.endswith("_bold.nii.gz"):
                parts = k.split("/")
                runs.append({"prefix": f"{parts[1]}/{parts[2]}/{parts[4][:-len('_bold.nii.gz')]}", "bytes": int(s)})
        m = re.search(r"<NextContinuationToken>([^<]*)", t)
        if not m:
            break
        tok = m.group(1)
    return sorted(runs, key=lambda r: r["prefix"])


def one(out_dir, r):
    stem = r["prefix"].split("/")[-1]
    out = os.path.join(out_dir, stem + ".json")
    if os.path.exists(out):
        return stem, "skip"
    try:  # claim the run so a second runner on the same folder never repeats it
        os.close(os.open(os.path.join(out_dir, stem + ".claim"), os.O_CREAT | os.O_EXCL))
    except FileExistsError:
        return stem, "claimed"
    log = os.path.join(out_dir, stem + ".log")
    with open(log, "w") as fh:
        p = subprocess.run([sys.executable, os.path.join(HERE, "phase_eeg_coupling.py"), r["prefix"], out],
                           stdout=fh, stderr=subprocess.STDOUT)
    return stem, p.returncode


def main():
    out_dir = sys.argv[1]
    workers = int(sys.argv[2]) if len(sys.argv) > 2 else 4
    os.makedirs(out_dir, exist_ok=True)
    runs = list_runs()
    json.dump(runs, open(os.path.join(out_dir, "RUNS.json"), "w"), indent=1)
    print(len(runs), "runs", sum(r["bytes"] for r in runs) / 1e9, "GB", flush=True)
    if os.environ.get("C233_REVERSE"):
        runs = runs[::-1]
    with ThreadPoolExecutor(workers) as ex:
        for stem, rc in ex.map(lambda r: one(out_dir, r), runs):
            print(stem, rc, flush=True)


if __name__ == "__main__":
    main()
