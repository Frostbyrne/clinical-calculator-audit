"""Evaluate cases.json with both independent reference implementations -> results/refA.json, refB.json."""
import importlib.util
import json
import math
import os
import sys

cases = json.load(open(sys.argv[1]))
outdir = sys.argv[2]
os.makedirs(outdir, exist_ok=True)
here = os.path.dirname(os.path.abspath(__file__))
for who in ("A", "B"):
    spec = importlib.util.spec_from_file_location(f"ref{who}", os.path.join(here, "reference", who, "ref.py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    out = {}
    for c in cases:
        try:
            v = mod.calc(c["calc"], dict(c["inputs"]))
            if isinstance(v, dict):
                v = {k: float(x) for k, x in v.items() if k in ("unrounded", "rounded")}
            else:
                v = float(v)
                if not math.isfinite(v):
                    v = "ERR:nonfinite"
        except Exception as e:  # noqa: BLE001
            v = f"ERR:{type(e).__name__}: {e}"
        out[str(c["id"])] = v
    json.dump(out, open(os.path.join(outdir, f"ref{who}.json"), "w"))
    print(who, sum(isinstance(v, str) for v in out.values()), "errors of", len(out))
