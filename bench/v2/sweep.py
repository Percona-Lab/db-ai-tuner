#!/usr/bin/env python3
"""v2 sweep orchestrator: runs a plan of points with run.py, resumable.

  sweep.py run plan.json          run every point not yet in results.jsonl, in plan order
  sweep.py status plan.json       done / skipped / remaining

A plan is a JSON list of points: {"engine","mode","mem","knob","rows","pattern","tag"} (knob/tag optional).
Points with the same (engine, mode, knob, rows, pattern, tag) form a series over mem (pool or cache size), run in plan
order. A series stops early (the rest is recorded as "skipped") once a point ends in stall / hang / start failure, or
once two consecutive points are both >5% below the best of the series so far: throughput has clearly peaked.
A pristine data set is loaded (run.py load) the first time a point needs it.
"""
import json, os, subprocess, sys

RUN = os.path.join(os.path.dirname(os.path.abspath(__file__)), "run.py")
OUT = os.environ.get("V2_OUT", "/root/v2/out")
BASE = os.environ.get("V2_BASE", "/var/lib/v2base")


def pid(p):
    return (f"{p['engine']}-{p['mode']}-{p['mem']}" + (f"-k{p['knob']}" if p.get("knob") else "") +
            f"-{p['pattern']}-r{p['rows'] // 1000000}m" + (f"-{p['tag']}" if p.get("tag") else ""))


def series_key(p):
    return (p["engine"], p["mode"], str(p.get("knob", "")), p["rows"], p["pattern"], p.get("tag", ""))


def results():
    r = {}
    if os.path.exists(os.path.join(OUT, "results.jsonl")):
        for line in open(os.path.join(OUT, "results.jsonl")):
            if line.strip():
                x = json.loads(line)
                r[x["id"]] = x
    return r


def stopped(series_points, res):
    """True once the series should not continue (see the module docstring)."""
    done = [res[pid(p)] for p in series_points if pid(p) in res]
    if any(x.get("outcome") in ("stall", "hang", "start-failed") for x in done):
        return True
    tps = [x.get("tps") or 0 for x in done if x.get("outcome") == "ok"]
    if len(tps) >= 3:
        best = max(tps)
        if tps[-1] < 0.95 * best and tps[-2] < 0.95 * best and tps.index(best) < len(tps) - 2:
            return True
    return False


def main():
    cmd, plan_file = sys.argv[1], sys.argv[2]
    plan = json.load(open(plan_file))
    for p in plan:
        p["mem"] = int(p["mem"]) if float(p["mem"]) == int(float(p["mem"])) else p["mem"]
    if cmd == "status":
        res = results()
        done = sum(1 for p in plan if pid(p) in res)
        print(f"{done}/{len(plan)} done; " + ", ".join(f"{k}={v}" for k, v in
              sorted({o: sum(1 for p in plan if res.get(pid(p), {}).get('outcome') == o) for o in
                      {x.get('outcome') for x in res.values()}}.items())))
        return
    for i, p in enumerate(plan):
        res = results()
        if pid(p) in res:
            continue
        sk = series_key(p)
        before = [q for q in plan[:i] if series_key(q) == sk]
        if stopped(before, res):
            with open(os.path.join(OUT, "results.jsonl"), "a") as f:
                f.write(json.dumps({"id": pid(p), **p, "outcome": "skipped"}) + "\n")
            continue
        if not os.path.isdir(os.path.join(BASE, f"{p['engine']}-r{p['rows'] // 1000000}m")):
            subprocess.run([sys.executable, RUN, "load", "--engine", p["engine"], "--rows", str(p["rows"])], check=True)
        args = [sys.executable, RUN, "point", "--engine", p["engine"], "--mode", p["mode"], "--mem", str(p["mem"]),
                "--rows", str(p["rows"]), "--pattern", p["pattern"]]
        if p.get("knob"):
            args += ["--knob", str(p["knob"])]
        if p.get("tag"):
            args += ["--tag", p["tag"]]
        if p.get("threads"):
            args += ["--threads", str(p["threads"])]
        r = subprocess.run(args)
        if r.returncode and pid(p) not in results():
            with open(os.path.join(OUT, "results.jsonl"), "a") as f:
                f.write(json.dumps({"id": pid(p), **p, "outcome": "start-failed", "rc": r.returncode}) + "\n")
    print("SWEEPDONE")


if __name__ == "__main__":
    main()
