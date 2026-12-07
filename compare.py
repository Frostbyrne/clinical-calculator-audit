"""Score library results against the two independent references.

Usage: compare.py cases.json results_dir/ out.json
  results_dir contains refA.json, refB.json (from run_refs.py) and <lib>.json files from runners.
"""
import json
import math
import os
import sys
from collections import Counter, defaultdict

cases = {c["id"]: c for c in json.load(open(sys.argv[1]))}
rdir = sys.argv[2]


def load(name):
    return {int(k): v for k, v in json.load(open(os.path.join(rdir, name))).items()}


def val(v, rounded=False):
    if isinstance(v, dict):
        return v.get("rounded" if rounded else "unrounded")
    return v


def stage(egfr):  # KDIGO GFR category
    for cut, s in ((90, "G1"), (60, "G2"), (45, "G3a"), (30, "G3b"), (15, "G4")):
        if egfr >= cut:
            return s
    return "G5"


from decimal import Decimal, ROUND_HALF_UP


def rhu(x):
    return int(Decimal(repr(x)).quantize(Decimal("1"), rounding=ROUND_HALF_UP))


A, B = load("refA.json"), load("refB.json")
ref, ref_disagree, alt = {}, [], {}
for cid in cases:
    calc = cases[cid]["calc"]
    a, b = A.get(cid), B.get(cid)
    if calc.startswith("meld"):  # MELD is judged on the integer score; refs must agree on it
        if not (isinstance(a, dict) and isinstance(b, dict)) or a["rounded"] != b["rounded"]:
            ref_disagree.append(cid)
            continue
        ref[cid] = a
        continue
    if not isinstance(val(a), (int, float)) or not isinstance(val(b), (int, float)):
        ref_disagree.append(cid)
        continue
    if abs(val(a) - val(b)) > 1e-9 * max(1, abs(val(a))):
        if calc == "egfr_mdrd186" and cases[cid]["inputs"].get("black"):  # 1.210 vs 1.212: both have precedent
            ref[cid], alt[cid] = a, b
            continue
        ref_disagree.append(cid)
        continue
    ref[cid] = a


def classify(got, r, calc, cid=None):
    if isinstance(got, str) or got is None or (isinstance(got, float) and not math.isfinite(got)):
        return "error"
    if calc.startswith("meld"):
        d = abs(rhu(got) - r["rounded"])
        return "exact" if d == 0 else ("minor" if d == 1 else "major")
    if cid in alt and abs(got - val(alt[cid])) <= 1e-9 * max(1, abs(got)):
        return "exact"
    rv = val(r)
    targets = [rv] + ([val(r, True)] if isinstance(r, dict) else [])
    for t in targets:
        if abs(got - t) <= 1e-9 * max(1, abs(t)):
            return "exact"
    for t in targets:
        for k in range(0, 4):
            if abs(got - round(rv, k)) <= 1e-9 * max(1, abs(rv)):
                return "rounded"
    rel = abs(got - rv) / max(abs(rv), 1e-12)
    return "minor" if rel <= 0.005 else "major"


out = {"ref_disagreements": ref_disagree, "libs": {}}
for f in sorted(os.listdir(rdir)):
    if f in ("refA.json", "refB.json") or not f.endswith(".json") or f == "provenance.json":
        continue
    lib = f[:-5]
    res = load(f)
    per = defaultdict(Counter)
    worst = {}
    staging = Counter()
    for cid, got in res.items():
        if cid not in ref:
            continue
        calc = cases[cid]["calc"]
        if got == "NA":
            continue
        g = got if not isinstance(got, dict) else val(got)
        cls = classify(g, ref[cid], calc, cid)
        per[calc][cls] += 1
        if cls in ("major", "minor", "error"):
            rv = ref[cid]["rounded"] if calc.startswith("meld") else val(ref[cid])
            rel = math.inf if cls == "error" else abs(g - rv) / max(abs(rv), 1e-12)
            if calc not in worst or rel > worst[calc]["rel"]:
                worst[calc] = {"id": cid, "inputs": cases[cid]["inputs"], "got": g, "ref": rv, "rel": rel, "class": cls}
            if calc.startswith("egfr_") and cls != "error" and stage(g) != stage(rv):
                staging[calc] += 1
    out["libs"][lib] = {"per_calc": {k: dict(v) for k, v in per.items()}, "worst": worst,
                        "stage_changes": dict(staging)}
json.dump(out, open(sys.argv[3], "w"), indent=1, default=str)
print(f"reference disagreements: {len(ref_disagree)}")
for lib, d in out["libs"].items():
    bad = {c: v for c, v in d["per_calc"].items() if v.get("major") or v.get("error")}
    print(f"{lib:28s} calcs={len(d['per_calc'])} major/error in: {sorted(bad)}")
