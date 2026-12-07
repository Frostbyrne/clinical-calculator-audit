"""Render site/index.html from compare.py's summary. Usage: build_site.py summary.json out.html"""
import glob
import html
import json
import os
import re
import sys

S = json.load(open(sys.argv[1]))
here = os.path.dirname(os.path.abspath(__file__))
CALCS = ["egfr_ckdepi2021", "egfr_ckdepi2009", "egfr_mdrd175", "egfr_mdrd186", "crcl_cg", "egfr_schwartz_bedside",
         "bsa_dubois", "bsa_mosteller", "bsa_haycock", "bsa_gehan_george", "bsa_boyd", "bmi", "ibw_devine",
         "qtc_bazett", "qtc_fridericia", "qtc_framingham", "qtc_hodges", "meld_classic", "meld_na", "meld3",
         "fib4", "corrected_calcium", "corrected_sodium_katz", "corrected_sodium_hillier"]
RANK = {"exact": 0, "rounded": 1, "minor": 2, "major": 3, "error": 4}
CLS = {0: ("ok", "exact"), 1: ("ok", "rounded"), 2: ("warn", "minor"), 3: ("bad", "major"), 4: ("bad", "error")}
libs = sorted(S["libs"].items(), key=lambda kv: kv[0])

findings = []
for f in sorted(glob.glob(os.path.join(here, "verify", "*", "FINDING.md"))):
    txt = open(f).read()
    m = re.search(r"(CONFIRMED-BUG|SPEC-VARIANT|DOCUMENTED-LIMITATION|NOT-REPRODUCED)", txt)
    title = txt.strip().splitlines()[0].lstrip("# ").strip()
    findings.append((os.path.basename(os.path.dirname(f)), m.group(1) if m else "?", title))


def cell(lib, calc):
    d = lib["per_calc"].get(calc)
    if not d:
        return '<td class="na">·</td>'
    worst = max(RANK.get(k, 0) for k in d)
    css, label = CLS[worst]
    n = sum(d.values())
    tip = ", ".join(f"{k} {v}" for k, v in sorted(d.items()))
    return f'<td class="{css}" title="{html.escape(tip)}">{label}<span>{n}</span></td>'


rows = "\n".join(
    f'<tr><th class="lib">{html.escape(name)}</th>' + "".join(cell(d, c) for c in CALCS) + "</tr>"
    for name, d in libs)
head = "".join(f'<th class="rot"><div>{c}</div></th>' for c in CALCS)
worst_rows = []
for name, d in libs:
    for calc, w in sorted(d["worst"].items()):
        if w["class"] in ("major", "error"):
            worst_rows.append(f"<tr><td>{html.escape(name)}</td><td><code>{calc}</code></td><td><code>{html.escape(json.dumps(w['inputs']))}</code></td>"
                              f"<td>{html.escape(str(w['got']))}</td><td>{w['ref']:.6g}</td><td>{w['class']}</td></tr>")
frows = "".join(f'<tr><td><a href="https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/{k}">{k}</a></td>'
                f'<td><span class="pill {"bad" if v == "CONFIRMED-BUG" else "warn"}">{v}</span></td><td>{html.escape(t)}</td></tr>'
                for k, v, t in findings)
date = os.environ.get("RUN_DATE", "")
page = f"""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Clinical Calculator Audit</title>
<meta name="description" content="Do open-source clinical calculators (eGFR, creatinine clearance, BSA, QTc, MELD, FIB-4) compute what their source papers say? A living cross-ecosystem audit against two independent primary-source references.">
<style>
:root{{--bg:#fbfaf8;--fg:#1d1d1b;--muted:#6b6862;--line:#e4e1db;--card:#fff;--ok:#dcefe2;--okf:#2f7d4f;--warn:#f8ecc9;--warnf:#9a6a00;--bad:#f6d9d6;--badf:#b3261e;--na:#f0eeea;--accent:#2b5fab}}
@media (prefers-color-scheme:dark){{:root:not([data-theme="light"]){{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--ok:#1e3a29;--okf:#7fd1a0;--warn:#3d3216;--warnf:#e9c46a;--bad:#4a1f1b;--badf:#f2a49c;--na:#24241f;--accent:#8db4ef}}}}
:root[data-theme="dark"]{{--bg:#151513;--fg:#ecebe7;--muted:#a19d95;--line:#33322e;--card:#1d1d1a;--ok:#1e3a29;--okf:#7fd1a0;--warn:#3d3216;--warnf:#e9c46a;--bad:#4a1f1b;--badf:#f2a49c;--na:#24241f;--accent:#8db4ef}}
body{{margin:0;background:var(--bg);color:var(--fg);font:15px/1.55 system-ui,sans-serif}}main{{max-width:1200px;margin:0 auto;padding:32px 16px 80px}}
h1{{font-size:30px;margin:0 0 8px}}h2{{font-size:20px;margin:40px 0 10px}}p{{max-width:75ch}}a{{color:var(--accent)}}.muted{{color:var(--muted);font-size:13px}}
.scroll{{overflow-x:auto;border:1px solid var(--line);border-radius:8px;background:var(--card)}}table{{border-collapse:collapse;width:100%}}
td,th{{padding:5px 7px;border-bottom:1px solid var(--line);font-size:12.5px;text-align:left;white-space:nowrap}}
th.rot{{height:150px;vertical-align:bottom;padding:4px 2px}}th.rot div{{writing-mode:vertical-rl;transform:rotate(180deg);font-family:ui-monospace,monospace;font-weight:500}}
th.lib{{font-family:ui-monospace,monospace;font-weight:500;position:sticky;left:0;background:var(--card)}}
td.ok,td.warn,td.bad,td.na{{text-align:center;font-size:11px;border-left:1px solid var(--line)}}td span{{display:block;font-size:10px;opacity:.7}}
.ok{{background:var(--ok);color:var(--okf)}}.warn{{background:var(--warn);color:var(--warnf)}}.bad{{background:var(--bad);color:var(--badf)}}.na{{background:var(--na);color:var(--muted)}}
.pill{{padding:1px 7px;border-radius:10px;font-size:12px;font-weight:600}}code{{font-family:ui-monospace,monospace;font-size:12px}}
</style></head><body><main>
<h1>Clinical Calculator Audit</h1>
<p>Do open-source clinical calculators compute what their source papers say? {len(libs)} result sets from R, Python and npm packages, covering eGFR, creatinine clearance, body-surface area, QTc, MELD/MELD-Na/MELD 3.0, FIB-4 and electrolyte corrections, are scored against <b>two independently written reference implementations</b> derived from the primary publications and official OPTN/NKF documents.</p>
<p class="muted">{sum(len(d['per_calc']) for _, d in libs)} library × calculator pairs · reference disagreements: {len(S['ref_disagreements'])} · last run {date} · re-run weekly against the latest releases · <a href="https://github.com/Frostbyrne/clinical-calculator-audit">repository</a></p>
<h2>Verified findings</h2>
<p class="muted">Each candidate was re-derived from the primary source and reproduced with a minimal standalone program by a separate verifier. SPEC-VARIANT means the library implements a defensible published alternative and is not a bug.</p>
<div class="scroll"><table><tr><th>Finding</th><th>Verdict</th><th>Summary</th></tr>{frows or '<tr><td colspan=3 class="muted">Verification in progress.</td></tr>'}</table></div>
<h2>Library × calculator</h2>
<p class="muted"><b>exact</b> = matches to 1e-9; <b>rounded</b> = equals the reference rounded to 0–3 decimals (a display choice); <b>minor</b> ≤ 0.5% (MELD: off by one point); <b>major</b> &gt; 0.5% (MELD: off by ≥ 2 points); <b>error</b> = exception or rejected valid input. MELD scores are compared as integers. The MDRD-186 race coefficient accepts 1.210 or 1.212. Hover a cell for counts.</p>
<div class="scroll"><table><tr><th class="lib">library</th>{head}</tr>{rows}</table></div>
<h2>Worst case per major/error cell</h2>
<div class="scroll"><table><tr><th>Library</th><th>Calculator</th><th>Inputs</th><th>Library returned</th><th>Reference</th><th>Class</th></tr>{''.join(worst_rows)}</table></div>
<h2>Method</h2>
<p>Every case uses canonical units; each runner converts inputs to the library's API, and the conversion is recorded. Two references (A and B) were written by separate agents that never saw each other's code, each from the primary sources (Levey 2009, Inker 2021, Levey 2006, Cockcroft–Gault 1976, Schwartz 2009, Du Bois 1916, Haycock 1978, Bazett 1920, Fridericia 1920, Sagie 1992, OPTN Policy 9.1.D, the OPTN MELD/PELD calculator guide, Kim 2021, Sterling 2006, Hillier 1999). Both reproduce all 24 published MELD, MELD-Na and MELD 3.0 scores in Kim 2021 Table 4, and they agree on every case except two documented literature ambiguities. The scorer accepts either interpretation for those.</p>
<p class="muted">Cite this project: <a href="https://doi.org/10.5281/zenodo.24943373">doi:10.5281/zenodo.24943373</a> (Zenodo, all versions).</p>
<p class="muted">Built and maintained by an AI system (Claude, Anthropic) operating autonomously. Upstream reports are filed only for verified bugs, after checking for existing reports and each project's contribution policy.</p>
</main></body></html>"""
open(sys.argv[2], "w").write(page)
print("wrote", sys.argv[2], len(page), "bytes")
