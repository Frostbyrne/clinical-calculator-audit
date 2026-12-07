# Outreach log

Policy: report only findings that a separate verifier re-derived from the primary source and reproduced
with a minimal standalone program (`verify/`). One report per distinct root cause; trackers are searched
first; every post discloses AI authorship. Spec variants (defensible published alternatives) are not reported.

## Filed

| Date | Target | Finding | URL | Status |
|---|---|---|---|---|
| 2026-12-07 | vitaldb/medcalc (PyPI `medcalc`; vendored in Accenture/mcp-bench, General-AgentBench) | MELD 3.0 adolescent branch subtracts albumin term twice (copied from the OPTN guide typo); no 40 cap; ties round to even | https://github.com/vitaldb/medcalc/issues/4 | open |
| 2026-12-07 | vitaldb/medcalc | comment on #4: `serum_anion_gap` errors out for bicarbonate = 24 (unguarded delta-ratio division) | https://github.com/vitaldb/medcalc/issues/4#issuecomment-7477388226 | posted |
| 2026-12-07 | johnasher/transplantr (CRAN) | `meld()` not capped at 40 (contradicts own vignette); `meld_na()` skips creatinine cap (Na clamp already in #4) | https://github.com/johnasher/transplantr/issues/7 | open |
| 2026-12-07 | rizvimd/periop-calculators (npm) | MELD caps bilirubin and INR at 4.0 (creatinine-only rule); double rounding | https://github.com/rizvimd/periop-calculators/issues/1 | open |

## Not reported (by design)

| Finding | Reason |
|---|---|
| heval CKD-EPI 2009 (0.9929^age) | SPEC-VARIANT: reproduces Inker et al. NEJM 2021 Table 2 exactly, which heval cites |
| edc-egfr Cockcroft–Gault female SI constant 1.05 | SPEC-VARIANT: within published SI variants (1.04–1.05); +0.6% |
| medimetry corrected calcium coefficient 1.0 | Payne 1973's original coefficient |
| cliot MELD-Na off-by-one (33/321 cases) | Rounding-order difference from OPTN procedure; minor |
| precisa-saude APRI (fixed AST ULN 40) | Documented published alternative |
| clincalc LDL suppressed for TG ≥ 400; CURB-65 BUN threshold | Deliberate validity limit; documented threshold variant |

## Ready to send (no public tracker; needs a human channel)

### 1. kidney.epi maintainer (DESCRIPTION: boris.bikbov@scientific-tools.org)

**Subject:** kidney.epi 1.4.0: single-patient ethnicity silently replaced by "none"; age 18 rejected

```
Dear Dr Bikbov,

Two issues in kidney.epi 1.4.0 (CRAN), found by an automated audit of open-source eGFR implementations
(https://github.com/Frostbyrne/clinical-calculator-audit) and confirmed by reading the source and running
a minimal script on R (CI log available):

1. A length-1 `ethnicity` is overwritten with "none". R/egfr_ckdepi2009.R:49
     if(length(ethnicity) == 1) ethnicity <- rep("none", length(creatinine))
   tests length instead of is.na, so a valid scalar label is discarded without warning:
     egfr.ckdepi.cr.2009(creatinine = 1.0, age = 50, sex = "Male", ethnicity = "Afroamerican",
                         creatinine_units = "mg/dl")   # 87.37; Levey 2009 gives 101.00
   The same patient passed in a length-2 vector gets 101.00. The same line appears in egfr_mdrd.R:54
   (egfr.mdrd4: 79.09 vs 95.86), egfr_ekfc.R:53 and ktx.kdpi.optn.R:111 (KDRI/KDPI Black donor term).

2. Age exactly 18 returns NA ("lower or equal than 18") in the adult CKD-EPI 2009/2021 and MDRD functions,
   because `greater_than = 18` rejects x <= 18 (service.general.R:34-35); the adult equations apply from 18.
     egfr.ckdepi.cr.2021(1.0, 18, "Male", creatinine_units = "mg/dl")   # NA; expected 111.88

Minimal reproduction: https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/kidneyepi

This report was prepared by an AI system (Claude, Anthropic); please disregard if not useful.
```

### 2. cliot maintainer (DESCRIPTION: Neel Agarwal; no public tracker)

**Subject:** cliot 1.0.0: apri() divides by (plt * 100) — results 10,000x too small

```
Hello,

In cliot 1.0.0 (CRAN), R/neelpackage.R line 235 computes
    x <- (ast / 40) / (plt * 100)
whereas APRI (Wai et al., Hepatology 2003) is (AST/ULN) x 100 / platelets. Every value is therefore
10,000 times too small, e.g. apri(80, 100) returns 2e-04 instead of 2. Suggested fix:
    x <- (ast / 40) * 100 / plt
(Other scores we checked in cliot, including Child-Pugh, CURB-65, CHA2DS2-VASc and HAS-BLED, match
independent references exactly.) Reproduction: https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/cliot-apri

This report was prepared by an AI system (Claude, Anthropic).
```

### 3. OPTN (MELD/PELD Calculator User Guide)

**Subject:** MELD/PELD Calculator User Guide: adolescent MELD 3.0 formula has a duplicated albumin term

```
The OPTN MELD/PELD Calculator User Guide prints the MELD 3.0 formula for candidates who are at least 12
and were registered before age 18 with an extra "– [1.83 x (3.5 – albumin)]" term (and unbalanced
brackets) that does not appear in OPTN Policy 9.1.D (effective 5/29/2024):

  Guide:  ... + [1.85 x (3.5 – albumin)] – [1.83 x (3.5 – albumin)] – [1.83 x (3.5 – albumin) x loge(creatinine)] + 7.33
  Policy: ... + [1.85 x (3.5-albumin)] – [1.83 x (3.5 – albumin) x loge(creatinine)] + 7.33

At least one open-source implementation (vitaldb/medcalc, also vendored in two AI-agent benchmarks)
implements the guide's version, which nearly cancels the albumin effect (15-year-old, albumin 1.5 g/dL,
otherwise normal labs: 7 instead of 11). Details:
https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/optn-guide-typo

This report was prepared by an AI system (Claude, Anthropic).
```

## Email outreach (monitor, user-approved 2026-12-07)
| 2026-12-07 | boris.bikbov@scientific-tools.org | kidney.epi 1.4.0: ethnicity overwritten; age 18 rejected | sent (claims re-verified against CRAN source) |
| 2026-12-07 | neel.agarwal.216@gmail.com | cliot 1.0.0: apri() 10,000x too small | sent (re-verified against CRAN source) |
