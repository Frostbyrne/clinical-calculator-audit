# heval-ckdepi: verification

**Verdict: SPEC-VARIANT** (CKD-EPI 2009 part). Secondary MDRD-175 note at the end.

## Library
- heval, github.com/radioxoma/heval, commit 539b7e8fb13bac5f64ae7bd550fc85d21d2a55d4 (`heval.__version__` = 0.1.6)
- Installed from a /tmp clone into a /tmp venv (`/tmp/clincalc-verify-heval-ckdepi/`)

## Calls and results (`repro.py`, Scr given as mg/dL × 88.4 µmol/L)
`heval.human.egfr_ckd_epi_2009(sex, cCrea_umol, age, black_race)`

| Input | heval | Levey 2009 (0.993^age) | Inker 2021 Table 2 (0.9929^age) |
|---|---|---|---|
| Scr 6.0, 90 y, M, Black | 8.6835 | 8.7625 (−0.90%) | 8.6835 (exact, 4e−16 rel) |
| Scr 1.0, 40 y, M | 93.3509 | 93.7278 (−0.40%) | 93.3509 (exact) |
| Scr 0.6, 60 y, F | 98.4743 | 99.0712 (−0.60%) | 98.4743 (exact) |
| Scr 2.0, 75 y, F, Black | 27.3995 | 27.6072 (−0.75%) | 27.3995 (exact) |

The deviation is (0.9929/0.993)^age. It depends only on age and reaches 0.9% at 90 y. It does not depend on Scr, sex or race.

## Root cause
`heval/human.py:2864` uses `* 0.9929**age`, not the `0.993**age` printed in Levey 2009. Every other coefficient matches Levey 2009: 141, κ 0.7/0.9, α −0.329/−0.411, −1.209, ×1.018 for female, ×1.159 for Black (lines 2856–2866). The unit conversion (88.40, `heval/abg.py:59`) agrees with SPEC's 88.4. It is not the piecewise 141/144/163/166 form.
It was a deliberate change. Commit 218588f (2026-03-24, "Fix eGFR coeffieints") replaced `0.993**age` with `0.9929**age`. The same commit dropped a female double-count (144 × 1.018) and changed the docstring reference to PMID 34554658 (Inker 2021).

## Primary sources
- Levey AS et al. A new equation to estimate glomerular filtration rate. Ann Intern Med 2009;150:604-12, Table 2: `141 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.209 × 0.993^Age × 1.018 [F] × 1.159 [Black]`. NIDDK's "Previous eGFR Equations" page quotes it the same way.
- Inker LA et al. New creatinine- and cystatin C-based equations to estimate GFR without race. N Engl J Med 2021;385:1737-49, **Table 2 "Current and New Equations to Estimate GFR"**, row "2009 CKD-EPI creatinine; eGFRcr(ASR), current": intercept 141, a1 F −0.329 / M −0.411, a2 −1.209, **age coefficient 0.9929 (95% CI 0.9925 to 0.9933)**, female 1.018, Black 1.159. I checked this text in the article PDF.
heval reproduces the Inker 2021 Table 2 version to machine precision, and it cites that paper. 0.9929 is the 4-digit form of the same fitted coefficient, and 0.993 is its 3-digit rounding. Both are published by the equation's authors.

## Documentation
The docstring of `egfr_ckd_epi_2009` cites `https://pubmed.ncbi.nlm.nih.gov/34554658/` (Inker 2021). It does not mention 0.9929 or say that results differ from the 0.993 form. The doctests encode the 0.9929 outputs.

## Clinical impact
At most a 0.9% underestimate compared with the commonly printed 0.993 form, at age 90. This is far below the equation's own error (P30 is about 84%), and it only changes CKD stage for values sitting right on a threshold.

## Secondary: MDRD-175 (`egfr_mdrd`, `heval/human.py:2807–2814`)
`egfr *= 1.210` (line 2813) is applied with the IDMS 175 constant. Levey AS et al., Ann Intern Med 2006;145:247-54, and the NIDDK page both give ×1.212 for the 175 form. 1.210 is the coefficient of the earlier 186 form. Result: Black patients come out 0.165% lower (Scr 1.5, 60 y, M, Black: 57.7630 vs 57.8584). Non-Black results are exact. The docstring cites the Radiometer ABL800 manual (eq. 53/54) as the equation used, and I could not get that manual to check whether it prints 175 with 1.210. This is a small coefficient mismatch for the 175 form. It is clinically negligible and not part of the CKD-EPI verdict.

## Existing reports
None found (`gh issue list -R radioxoma/heval --state all` has no eGFR/CKD/MDRD issues).
