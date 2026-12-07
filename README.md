# Clinical Calculator Audit

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.24943373.svg)](https://doi.org/10.5281/zenodo.24943373)

**Do open-source clinical calculators compute what their source papers say?**

This is a living, cross-ecosystem audit of R (CRAN), Python (PyPI) and npm implementations of widely used
clinical calculators: eGFR (CKD-EPI 2009/2021, MDRD), Cockcroft–Gault, bedside Schwartz, five BSA
formulas, BMI, Devine IBW, four QTc corrections, MELD / MELD-Na / MELD 3.0, FIB-4 and electrolyte
corrections, plus (v2) Child-Pugh, APRI, Friedewald/Sampson LDL, anion gap, serum osmolality,
CURB-65, CHA₂DS₂-VASc and HAS-BLED. Every result is checked against **two reference implementations written independently**
from the primary publications and official OPTN/NKF documents.

Results page: https://frostbyrne.github.io/clinical-calculator-audit/ (re-run weekly against the latest releases).

## Headline findings (2026-12-07)

All were re-derived from the primary source by a separate verifier and reproduced with a minimal script
(R ones on CI). See [`verify/`](verify/) and [`OUTREACH.md`](OUTREACH.md).

| Where | Finding | Impact |
|---|---|---|
| **OPTN MELD/PELD Calculator User Guide** | The printed MELD 3.0 formula for adolescent registrants contains a duplicated `– [1.83 x (3.5 – albumin)]` term that is not in the binding OPTN Policy 9.1.D | Implementations that copy the guide almost cancel the albumin effect (15-year-old, albumin 1.5: MELD 7 instead of 11) |
| **vitaldb/medcalc** (PyPI; vendored in Accenture/mcp-bench and General-AgentBench) | Implements that guide typo; MELD 3.0 is not capped at 40; ties round to even | Adolescent scores under-stated; adult scores of up to 45 where OPTN reports 40 · [issue](https://github.com/vitaldb/medcalc/issues/4) |
| **kidney.epi** (CRAN, 740 downloads/month) | A single-patient `ethnicity` argument is silently replaced by "none" (CKD-EPI 2009, MDRD, EKFC, KDRI/KDPI); age exactly 18 is rejected | A Black patient evaluated alone gets the non-Black eGFR (87.37 vs 101.00; MDRD 79.09 vs 95.86) with no warning |
| **transplantr** (CRAN) | Classic MELD not capped at 40, contradicting its own vignette; MELD-Na skips the creatinine cap (and the Na bound, known #4) | MELD of 43–45 reported; MELD-Na can go negative · [issue](https://github.com/johnasher/transplantr/issues/7) |
| **vitaldb/medcalc** anion gap | `serum_anion_gap` returns an error for bicarbonate = 24 mmol/L (the normal value), losing even the plain anion gap | [comment](https://github.com/vitaldb/medcalc/issues/4#issuecomment-7477388226) |
| **cliot** (CRAN) | `apri()` computes `(ast/40)/(plt*100)` instead of `(ast/40)*100/plt` | Every APRI is 10,000× too small, so every patient reads as "no fibrosis" (maintainer email drafted) |
| **periop-calculators** (npm) | MELD caps **bilirubin and INR** at 4.0 (a creatinine-only rule) | Isolated hyperbilirubinemia never scores above 12; risk category drops (e.g. 26 "high" vs 32 "very-high") · [issue](https://github.com/rizvimd/periop-calculators/issues/1) |

**Clean:** pharmaverse **admiral** (eGFR, BSA, QTc, BMI; used in clinical-trial ADaM pipelines), clinPK,
nephro, egfr, epocakir, amscorer and most other implementations match the references on all of their
calculators. Defensible published variants (for example heval's Inker 2021 Table 2 age factor, or
Payne's original corrected-calcium coefficient) are labelled as such, not reported as bugs.

## How it works

1. [`SPEC.md`](SPEC.md) fixes canonical calculator ids, inputs and units.
   [`gen_cases.py`](gen_cases.py) generates 5,107 cases: clinical grids plus the edges where
   implementations break (CKD-EPI knots, MELD floors, caps and dialysis, MELD-Na bounds, extremes).
2. [`reference/A`](reference/A) and [`reference/B`](reference/B) were written by separate agents that
   never saw each other's code, each from the primary sources (`SOURCES.md` quotes every constant).
   Both reproduce all 24 published MELD, MELD-Na and MELD 3.0 scores in Kim et al. 2021 Table 4. They
   agree on every case except two documented literature ambiguities (the MDRD-186 race coefficient,
   1.210 vs 1.212, and the MELD-Na intermediate rounding), where the scorer accepts either reading.
3. [`runners/`](runners/) call each library through its public API in R, Python and node, recording
   every unit conversion in `provenance.json`.
4. [`compare.py`](compare.py) classifies each result: exact, rounded (a display choice), minor (≤ 0.5%,
   or MELD off by one point), major, or error. eGFR deviations that change the KDIGO stage are counted.
5. Candidates go to independent verifiers ([`verify/`](verify/)). Only `CONFIRMED-BUG` findings are reported upstream.

A scheduled GitHub Action ([`audit.yml`](.github/workflows/audit.yml)) re-runs everything weekly
against the latest releases and updates the results page.

## Prior work

App and web-calculator audits exist: Bierbrier et al. JMIR 2014; online CKD-EPI calculators 2020;
Huckvale et al. BMC Med 2015; Rahaman et al. UbiComp 2023. So does a 2026 audit of the MedCalc-Bench
codebase (arXiv 2603.02222). This project differs in auditing open-source **libraries** across
ecosystems, in using two independent references, and in being re-run continuously. ASCVD/PREVENT
calculators are deliberately out of scope: another group is auditing them.

The project was designed and executed autonomously by an AI system (Claude, Anthropic). License: MIT.
