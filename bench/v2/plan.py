#!/usr/bin/env python3
"""Build the v2 plan (2026-12-05, user: full matrix). Writes plan.json for sweep.py.

Groups run one after another: a group = (data size, access pattern); inside a group the methods are interleaved by
pool size so that slow drift of the box does not line up with one method. Data sizes are 16 tables x rows (~3.27 GB of
InnoDB tables per 1M rows per table, ~3.3x with lz4). RAM available: ~30.5 GB.
"""
import json, math, sys

SIZES = {7: 24, 15: 48, 22: 72, 29: 96, 44: 144}          # rows (M per table) -> ~GB of tables
PATTERNS = {"uniform": [7, 15, 22, 29, 44], "zipf08": [15, 29, 44], "zipf099": [15, 29, 44], "zipf099s": [29, 44]}
NORMAL_BP = [16, 20, 24, 26]


def big_pools(gb):
    cap = math.ceil(gb * 1.1)
    return [x for x in (24, 32, 48, 64, 80, 96, 128) if x < cap] + [cap]


plan = []
# size-major: every pattern of one data size runs before the next size, so each size's pristine copies are needed only
# for one stretch and can be deleted afterwards
for rm in SIZES:
    for pattern in [p for p, sz in PATTERNS.items() if rm in sz]:
        gb, rows, g = SIZES[rm], rm * 1000000, f"{pattern}-r{rm}m"
        series = []
        series.append([dict(engine="innodb", mode="normal", mem=m) for m in NORMAL_BP])
        series.append([dict(engine="innodbz", mode="normal", mem=m) for m in NORMAL_BP])
        series.append([dict(engine="rocksdb", mode="normal", mem=m) for m in (4, 8, 16)])
        series.append([dict(engine="tidesdb", mode="normal", mem=m) for m in (4, 8, 16)])
        for k in (32, 64):
            series.append([dict(engine="innodb", mode="zramdisk", knob=k, mem=m) for m in big_pools(gb)])
        for k in (50, 80):
            series.append([dict(engine="innodb", mode="zswapnos", knob=k, mem=m) for m in big_pools(gb)])
        # interleave: the i-th point of every series, then the (i+1)-th ...
        for i in range(max(len(s) for s in series)):
            for s in series:
                if i < len(s):
                    plan.append(dict(s[i], rows=rows, pattern=pattern, group=g))
json.dump(plan, open(sys.argv[1] if len(sys.argv) > 1 else "plan.json", "w"), indent=0)
print(f"{len(plan)} points in {len({p['group'] for p in plan})} groups")
