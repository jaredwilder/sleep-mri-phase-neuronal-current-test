"""One-call pulse of the c233 stream on Netcup: runs done/failed, bytes done vs total, network rate, ETA, CPU share,
disk held, server load. Usage (on Netcup): python3 pulse.py [/srv/data/c233/out]"""
import glob
import json
import os
import re
import sys
import time

out = sys.argv[1] if len(sys.argv) > 1 else "/srv/data/c233/out"
runs = {r["prefix"].split("/")[-1]: r["bytes"] for r in json.load(open(os.path.join(out, "RUNS.json")))}
done = {os.path.basename(p)[:-5] for p in glob.glob(os.path.join(out, "*.json")) if not p.endswith("RUNS.json")}
failed, errs = [], {}
for p in glob.glob(os.path.join(out, "*.log")):
    t = open(p, errors="replace").read()
    if "Error" in t:
        s = os.path.basename(p)[:-4]
        failed.append(s)
        m = re.findall(r"(\w+Error[^\n]*)", t)
        errs[s] = m[-1][:90] if m else "?"
dropped = [s for s in done if "dropped" in open(os.path.join(out, s + ".json")).read()]


def rx():
    for line in open("/proc/net/dev"):
        if re.match(r"\s*(eth|ens|enp)", line):
            return int(line.split(":")[1].split()[0])


a, t0 = rx(), time.time()
time.sleep(int(os.environ.get("PULSE_SECS", "60")))
rate = (rx() - a) / (time.time() - t0) / 1e6
gb_total = sum(runs.values()) / 1e9
gb_done = sum(runs[s] for s in done if s in runs) / 1e9
gb_fail = sum(runs.get(s, 0) for s in failed) / 1e9
left = gb_total - gb_done - gb_fail
held = sum(os.path.getsize(p) for p in glob.glob(os.path.join(out, "*"))) / 1e6
load = open("/proc/loadavg").read().split()[0]
print(f"runs {len(done)}/{len(runs)} done ({len(dropped)} dropped by trigger check), {len(failed)} failed | "
      f"{gb_done:.0f}/{gb_total:.0f} GB | net {rate:.0f} MB/s | ETA {left * 1000 / max(rate, 1) / 3600:.1f} h | "
      f"disk held {held:.1f} MB | load {load}")
for s, e in sorted(errs.items()):
    print("  FAIL", s, e)
