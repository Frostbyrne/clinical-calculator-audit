# kidney.epi: single-patient ethnicity ignored; age 18 rejected

**Library:** kidney.epi 1.4.0 (CRAN, published 2025-05-31; this is the current version on CRAN as of 2026-12-07).
**Maintainer (DESCRIPTION):** Boris Bikbov <boris.bikbov@scientific-tools.org>. There is no public repo or issue tracker.
**Status:** worked out by reading the CRAN source only. R was not run here, so `repro.R` still has to be run in CI (executed = false).

## (b) A length-1 `ethnicity` is overwritten with "none". Verdict: CONFIRMED-BUG

The call:
    egfr.ckdepi.cr.2009(creatinine = 1.0, age = 50, sex = "Male",
                        ethnicity = "Afroamerican", creatinine_units = "mg/dl")
- Returned (from reading the code): **87.37**, the non-Black value.
- Expected: 163 × (1.0/0.9)^-1.209 × 0.993^50 = **101.00** (Levey AS et al., Ann Intern Med 2009;150:604-12, Table 2).
- With length-2 vectors c("Afroamerican","White"), the same patient gets 101.00.
- The CI quoted 101.26 for its length-2 call. The 2009 formula gives 101.00 for these inputs (163/141 × 87.37), so that call probably used other inputs. This does not affect the finding.

**Root cause.** `R/egfr_ckdepi2009.R:49`:

    # if ethnicity column is not defined
    if(length(ethnicity) == 1) ethnicity <- rep("none", length(creatinine))

The line is meant to catch the default `ethnicity = NA`. But it tests the length, not `is.na`. So any scalar value is thrown away, including a valid label such as "Afroamerican", with no warning. The Black coefficient (163 vs 141, and 166 vs 144 for women) is then never applied, at lines 112-127.

**Not an artifact of how the argument was passed.** The default label is `label_afroamerican = c("Afroamerican")`. Passing "black" without changing the label would also give the non-Black value, but for a different reason: the label does not match. Line 49 overwrites the value before any label is checked, so even the correct label, or a custom `label_afroamerican = "black"`, is lost when only one patient is passed.

**Same line in other functions.**
- `R/egfr_mdrd.R:54` (`egfr.mdrd4`): the 1.212 Black factor is lost.
- `R/egfr_ekfc.R:53` (EKFC `label_african`).
- `R/ktx.kdpi.optn.R:111` (KDRI/KDPI Black donor coefficient).

**Documentation.** Nothing documents this. The docs advertise single-patient use. The man-page example is headed `# for a single patient` and passes `ethnicity = "White"`. The vignette (gfr.Rmd:34) says the functions work "either for a single patient or for a dataset". The @param says: "Specify ethnicity if a study includes African-American subjects".

**Clinical impact.** When one patient is passed, the CKD-EPI 2009 / MDRD eGFR for a Black patient is about 14% (2009) or about 17% (MDRD) lower than the published equation gives, with no warning. The KDPI for a single Black donor is also misstated.

## (a) Age exactly 18 returns NA. Verdict: CONFIRMED-BUG (low severity, boundary off-by-one)

The calls (all with Scr 1.0 mg/dL, male, age 18) return NA, with the warning "1 value is lower or equal than 18":
- `egfr.ckdepi.cr.2009(1.0, 18, "Male", creatinine_units="mg/dl")`: expected 141 × (1/0.9)^-1.209 × 0.993^18 = **109.39** (Levey 2009).
- `egfr.ckdepi.cr.2021(1.0, 18, "Male", creatinine_units="mg/dl")`: expected 142 × (1/0.9)^-1.200 × 0.9938^18 = **111.88** (Inker LA et al., NEJM 2021;385:1737-49).
- `egfr.mdrd4(1.0, 18, "Male", ethnicity="White", creatinine_units="mg/dl", creatinine_method="IDMS")`: expected 175 × 18^-0.203 = **97.32** (Levey AS et al., Clin Chem 2007;53:766-72).

**Root cause.** Each function passes `greater_than = 18` and `adult_equation = 18` together:
- egfr_ckdepi2009.R:72-73
- egfr_ckdepi2021.R:67-68 (and the cr_cys version, 188-189)
- egfr_mdrd.R:84-85
- egfr_all_adults.R:68,166,254
- egfr_other_adults.R:70,177

In `R/service.general.R:34-35`, `greater_than` rejects `x <= threshold`. In `service.general.R:50-51`, `adult_equation` rejects only `x < threshold`, with the message "Use children-specific eGFR equations for children younger than 18 years". So the code's own adult rule includes 18, and the extra strict rule wrongly excludes it.

The CKD-EPI 2009/2021 development cohorts were adults aged 18 and over, and KDIGO applies the adult equations from age 18. In kidney.epi's own CKiD code, age 18 already falls outside the paediatric bands (egfr_ckid.R:131, `age < 18`). As a result, an 18-year-old gets NA from both the adult and the paediatric equations.

**Documentation.** Nothing documents this. The vignette (gfr.Rmd:131) says only that values "not suitable for a given eGFR equation (applicable only to children or only to adults)" are omitted.

**Clinical impact.** Patients aged exactly 18 (integer age) get no eGFR. The output is NA with a warning, not a wrong number, so the harm is missing data rather than a misleading value.

A related point, not counted: `lower_than = max_age (100)` also rejects age 100, though the docs describe 100 as the "maximal age suitable".

## Existing reports
None found. The package has no public tracker, and the NEWS file has no entry about either issue.
