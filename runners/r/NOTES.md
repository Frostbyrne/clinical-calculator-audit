# R runner: notes

Files in this directory:
- `run.R`: the runner.
- `run.sh <cases.json> <outdir>`: wrapper around `run.R`.
- `ci-steps.yml`: GitHub Actions job.
- `sample_cases.json`: 99 cases, 3 per id (ids 0-71 are v1, ids 72-98 are the v2 ids).
- `EXTRA_PACKAGES.txt`: extra CRAN packages the R job must install beyond the workflow's list, one per line. **It is empty on purpose**: every v2 mapping uses cliot or transplantr, which are already installed (see "v2 additions" below).

## Status: written but never executed

R is not installed on the authoring machine, and installing it locally was not allowed. That means **`run.R` has never been run**. I did not use a container to get around that block either. Everything below comes from reading the CRAN source tarballs, downloaded on 2026-12-07 from `https://cran.r-project.org/src/contrib/<pkg>_<ver>.tar.gz`. The only automated check run on `run.R` was a bracket/quote balance check.

**The first CI run is the real test.** In it:
- check the `SMOKE` lines (one known call per package, with hand-computed expected values);
- check the per-library `ERR` counts.

## Output layout (matches `compare.py`)

- `<outdir>/<lib>.json` maps each case id to one of:
  - a number;
  - `"ERR:<msg>"`;
  - `"NA"`.
  It only contains cases whose calculator id the library provides. If a package failed to install, no file is written for it.
- `<outdir>/provenance.json` is merged, not overwritten, so other runners can share the same outdir. It is keyed by library and holds:
  - `version`, `installed`;
  - `calcs.<id>.call`, which is the exact call, with canonical inputs shown as `<name>`;
  - `calcs.<id>.conversions` and `calcs.<id>.notes`;
  - `unmapped`.
- `<outdir>/r_extra/warnings_<lib>.json` holds R warnings captured for each case.
- `<outdir>/r_extra/unmapped_<lib>__<fn>.json` holds outputs of functions that were deliberately not mapped. They are not scored.

How results are encoded:
- `"ERR:library returned NA [warnings: ...]"` means the library itself returned NA, for example because it refused the input.
- `"NA"` is used only where the runner decides the library cannot take that case. There are two such cases:
  - amscorer `meld3` with dialysis=TRUE;
  - cliot `apri` when `ast_uln_ul` is not 40, because cliot hard-codes the ULN.
- Non-finite results become `"ERR:non-finite result ..."`.
- Numbers are written with `jsonlite::toJSON(digits = NA)`, which keeps 15 significant digits.

General mapping rules:
- Each call handles one patient. The exception is kidney.epi; see below.
- Creatinine always stays in mg/dL, because every library accepts it through a units argument or a `_US` wrapper.
- No library output is changed. Rounding, where present, is the library's own and is noted below.

## Per library

### admiral 1.5.0
Ids covered:
- `egfr_ckdepi2021`
- `egfr_mdrd175`
- `crcl_cg`
- `bsa_dubois`, `bsa_mosteller`, `bsa_haycock`, `bsa_gehan_george`, `bsa_boyd`
- `bmi`
- `qtc_bazett`, `qtc_fridericia`, `qtc_framingham`

How the mapping works:
- `compute_egfr(method = "CKD-EPI")` is the 2021 equation in the source (142, 0.9938). There is no 2009 option.
- `MDRD` uses 175 only.
- `creatu = "CV"` is used so that creatinine stays in mg/dL. With mg/dL, `CRCL` selects the textbook `(140-age)*wt/(72*Scr)` branch. With SI units it would instead use the `1.23/1.04` approximation, which I did not exercise.
- Race: black is passed as `"BLACK OR AFRICAN AMERICAN"`, the only value the code tests for; non-black is passed as `"WHITE"`.
- `compute_qtc` takes RR in ms, not heart rate. The runner converts `rr = 60000 / hr_bpm`; this is recorded as a conversion.
- `Sagie` is Framingham.
- admiral has no Hodges method.

All outputs are unrounded.

### clinPK 0.13.0
Ids covered:
- `egfr_ckdepi2009`, `egfr_ckdepi2021`
- `egfr_mdrd175`, `egfr_mdrd186`
- `crcl_cg`
- `egfr_schwartz_bedside`
- all five BSA ids
- `bmi`
- `ibw_devine`

How each id maps to `calc_egfr`:

| Id | `calc_egfr` method |
|---|---|
| `egfr_ckdepi2009` | `ckd_epi` |
| `egfr_ckdepi2021` | `ckd_epi_as_2021` |
| `egfr_mdrd175` | `mdrd` |
| `egfr_mdrd186` | `mdrd_original` |
| `crcl_cg` | `cockcroft_gault` (total body weight, absolute mL/min) |
| `egfr_schwartz_bedside` | `bedside_schwartz` |

Quirks:
- Sex must be `"male"`/`"female"`.
- `bedside_schwartz` demands age and sex, which the formula does not use. The runner passes placeholders: age 10 and `"male"`.
- `calc_ibw` requires age, which selects the child or adult method. The runner passes age 40 so the adult Devine branch is used.

All outputs are unrounded.

### kidney.epi 1.4.0
Ids covered:
- `egfr_ckdepi2009`, `egfr_ckdepi2021`
- `egfr_mdrd175` (`creatinine_method = "IDMS"`), `egfr_mdrd186` (`"non-IDMS"`)
- `crcl_cg`
- `egfr_schwartz_bedside` (`egfr.schwartz.cr(equation_type = "classic")`)

Quirks:
- **Length-1 input drops ethnicity, as read from the source.** In `egfr.ckdepi.cr.2009` and `egfr.mdrd4`, the line `if(length(ethnicity) == 1) ethnicity <- rep("none", length(creatinine))` replaces the ethnicity of a single patient with "none". To avoid this, the runner duplicates every argument to length 2 and reports element 1. The smoke section prints the scalar call next to the length-2 call so CI can confirm the bug. **This is a candidate finding.**
- All results are rounded to 2 decimals by the library.
- Adult equations reject `age <= 18` and `age >= 100`, setting them to NA with a warning. Cases with age 18 will therefore show `ERR:library returned NA`. This is arguably a boundary bug: CKD-EPI applies at 18 and over.
- 2009 uses the published 4-way table constants: 141/144, and 163/166 for black patients.
- Sex labels used: `"Male"`/`"Female"`. Black is passed as `"Afroamerican"`, the default label.
- `egfr.schwartz.cr` requires age and sex arguments even for the classic formula. The runner passes placeholders: age 10 and `"Male"`.

### nephro 1.5
Ids covered:
- `egfr_ckdepi2009` (`CKDEpi.creat`)
- `egfr_ckdepi2021` (`CKDEpi2021.creat`)
- `egfr_mdrd175` (`MDRD4(method = "IDMS")`), `egfr_mdrd186` (`method = "other"`)
- `crcl_cg` (`CG`)
- `egfr_schwartz_bedside` (`Schwartz.Bedside`)

Encodings: sex is 1 for male and 0 for female; ethnicity is 1 for black. Creatinine is in mg/dL. Outputs are unrounded.

`Schwartz.Bedside` requires age, but only to print a warning, so the runner passes 10.

### egfr 2.0.0 (CRAN "egfr")
Ids covered:
- `egfr_ckdepi2009`, `egfr_ckdepi2021`
- `egfr_mdrd175` (175 only)
- `crcl_cg`
- `egfr_schwartz_bedside`
- `bsa_dubois`, `bsa_mosteller`, `bsa_haycock` (`egfr::bsa`)

Sex is passed as `"male"`/`"female"`. Ethnicity is passed as `"black"` or `"non-black"`, and is always supplied. Outputs are unrounded.

### transplantr 0.2.0
Ids covered:
- `egfr_ckdepi2009` (`ckd_epi_US`; there is no 2021 equation)
- `egfr_mdrd186` (`mdrd_US`)
- `crcl_cg` (`cockcroft_US`)
- `egfr_schwartz_bedside` (`schwartz_US`, k = 0.413)
- `meld_classic` (`meld_US`)

The `_US` wrappers are used throughout so inputs stay in mg/dL.

Quirks:
- `mdrd` uses the constant 186 with a black factor of **1.21** (published: 1.212).
- `meld_US` returns the **unrounded** score with no cap at 40.

Not mapped:
- **`meld_na` / `meld_na_US`.** The code computes `MELD - Na - 0.025*MELD*(140-Na) + 140` (the Kim 2008 form), with no Na bounds and no Scr cap at 4. The docs cite Biggins 2006. Neither matches SPEC `meld_na` (OPTN 2016), and the documentation and code disagree about which variant this is. Its outputs on `meld_na` cases go to `r_extra/unmapped_transplantr__meld_na_US.json`. Known upstream issue #4 is related.
- **`ibw`.** It is `height_m^2 * 23` (male) or `21.5` (female), a BMI-based formula, **not Devine**. No output is produced.

### epocakir 1.0.0
Ids covered:
- `egfr_ckdepi2009` (`eGFR_adult_SCr`, numeric method). The source uses the 2009 constants (141, 1.159). There is no 2021 creatinine equation.
- `egfr_schwartz_bedside` (`eGFR_child_SCr`). The numeric method computes `41.3 * height / SCr` with height in **metres**, so the runner converts `height_cm / 100`; this is recorded.

Arguments are passed positionally so that S3 dispatch happens on a numeric first argument. Male and black are passed as logicals. Outputs are unrounded.

epocakir depends on `units`, which needs the system library `libudunits2`. `ci-steps.yml` installs it.

### cliot 1.0.0
All of cliot is in one 53k-line file. I checked that none of the functions used here is defined twice.

Ids covered:

| Id | Function / field |
|---|---|
| `egfr_ckdepi2009` | `ckd_epi_gfr()$eGFR_2009_Creatinine` |
| `egfr_ckdepi2021` | `ckd_epi_gfr()$eGFR_2021_Creatinine` |
| `egfr_mdrd175` | `mdrd_gfr_equation` |
| `crcl_cg` | `cockcroft_gault_crcl`, without height |
| `egfr_schwartz_bedside` | `revised_schwartz_gfr` |
| five BSA ids and `bmi` | `body_mass_index_bsa` |
| `ibw_devine` | `body_weight_calculations()$Ideal_Body_Weight_kg` |
| `qtc_bazett`, `qtc_fridericia`, `qtc_framingham`, `qtc_hodges` | `calculate_qtc` |
| `meld_classic` | `meld_score_pre_2016` |
| `meld_na` | `meld_na_score_liver` |
| `fib4` | `fib4` |
| `corrected_calcium` | `calcium_correction_hypoalbuminemia` |
| `corrected_sodium_katz`, `corrected_sodium_hillier` | `sodium_correction_hyperglycemia` with `correction_factor` 1.6 and 2.4 |

Rounding done by the library:

| Output | Rounding |
|---|---|
| eGFR | 1 decimal |
| BSA, BMI | 2 decimals |
| QTc | integer |
| MELD | integer, capped at 40 |
| IBW | 1 decimal |
| corrected Ca | 2 decimals |
| corrected Na | 1 decimal |

Quirks:
- Corrected sodium is not corrected at all when glucose ≤ 100 mg/dL.
- Cockcroft-Gault switches to IBW or adjusted weight if `height_cm` is passed, so the runner does not pass it.
- `meld_score_original` is a duplicate of `meld_score_pre_2016`, and `calculate_meld_score` is a duplicate of `meld_na_score_liver`.
- `body_weight_calculations` needs `actual_weight`, which is unused for IBW. The runner passes 70 as a placeholder.
- cliot has no MELD 3.0.

### amscorer 0.1.0
Ids covered:
- `meld_classic` (`meld_pre_2016`)
- `meld_na` (`meld_NA`)
- `meld3` (`meld_3`)

Each takes a one-row data.frame. All outputs are rounded to integers by the library and capped at 40.

Quirks:
- `meld_NA` uses the **integer-rounded** MELD from `meld_pre_2016` as MELD(i). OPTN uses MELD(i) rounded to 0.1. It is mapped anyway: it is unambiguously meant to be OPTN MELD-Na, so the difference is a deviation to score, not a variant ambiguity.
- `meld_3` has **no dialysis input**. Cases with dialysis=TRUE are reported as `"NA"`; non-dialysis cases are evaluated normally.
- Sex is 1 for male and 0 for female, as documented. Internally the code flips this to a female indicator.

## v2 additions (SPEC "v2 additions")

These were added on 2026-12-07. As with v1, they come only from reading the CRAN source: cliot 1.0.0 (`R/neelpackage.R` plus `man/*.Rd`) and transplantr 0.2.0 (`R/liver.R`). **None of them has been executed.** The v1 mappings were left unchanged.

The v2 mappings use stricter input helpers (`req`, `rnum`, `b01`, `relabel`). A missing or wrongly typed canonical input becomes a runner `ERR:`, never a silent default. Booleans are converted from `true`/`false` to 1/0, which is the encoding cliot documents ("Numeric (0 or 1)").

| Id | cliot 1.0.0 | transplantr 0.2.0 |
|---|---|---|
| `child_pugh` | `child_pugh_score(...)$Child_Pugh_Score` | - |
| `apri` | `apri(ast, plt)` (only when ULN = 40; see below) | `apri(ast, plt, ast_uln)` |
| `ldl_friedewald` | `calculate_ldl(..., units = "mg/dL")$LDL_Cholesterol` | - |
| `ldl_sampson` | - | - |
| `anion_gap` | `calculate_anion_gap(na, cl, hco3)$Anion_Gap` | - |
| `serum_osmolality` | `calculate_serum_osmolality(na, glu, bun, ethanol = 0)$Calculated_Osmolality` | - |
| `curb65` | `curb65_pneumonia_severity(..., bun_units = "mg/dL")$CURB65_Score` | - |
| `cha2ds2_vasc` | `cha2ds2_vasc_score(...)$CHA2DS2_VASc_Score` | - |
| `has_bled` | `has_bled_score(...)$HAS_BLED_Score` | - |

I checked that each cliot function used here is defined exactly once in the 53k-line file. cliot exports everything through `exportPattern("^[[:alpha:]]+")`.

### cliot: encodings and quirks
- **`child_pugh`**:
  - Ascites labels are mapped `none`/`mild`/`moderate-severe` to `"none"`/`"slight"`/`"moderate"`. These are the documented options, worth +1/+2/+3.
  - Encephalopathy labels are mapped `none`/`grade1-2`/`grade3-4` to `"none"`/`"grade_1_2"`/`"grade_3_4"`.
  - `pbc_or_psc = 0`, so the standard bilirubin cut-offs (2 and 3 mg/dL) apply rather than the PBC/PSC ones (4 and 10).
  - The cut-offs read from the source match SPEC: bilirubin <2 / 2-3 / >3; albumin >3.5 / 2.8-3.5 / <2.8; INR <1.7 / 1.7-2.3 / >2.3.
- **`apri`. Candidate finding.**
  - The source is `x <- (ast / 40) / (plt * 100)`. It divides by 100 where it should multiply.
  - Results are therefore 10^4 times smaller than Wai 2003 APRI, `(AST/ULN) * 100 / plt`. The Rd cites Wai 2003 and gives interpretation thresholds of 0.7 and 1.0.
  - Example: AST 80, platelets 100 should give 2.0; the source gives 2e-04.
  - The function also has no ULN argument (40 is hard-coded), so cases with `ast_uln_ul != 40` are reported as `"NA"`.
  - Smoke lines print both values so CI can confirm.
- **`ldl_friedewald`**:
  - Computes TC - HDL - TG/5, rounded to 2 decimals by the library.
  - TG > 400 only sets a `Validity` text note; a number is still returned and scored.
  - cliot has no Sampson or Martin-Hopkins option.
- **`anion_gap`**: `albumin` is not passed, so the plain Na - (Cl + HCO3) is used, rounded to 1 decimal.
- **`serum_osmolality`**: computes 2*Na + glucose/18 + BUN/2.8 with `ethanol = 0`, rounded to 1 decimal.
- **`curb65`**:
  - BUN is in mg/dL, with the criterion BUN > 19.
  - The other criteria are RR >= 30; SBP < 90 or DBP <= 60; age >= 65. All match SPEC.
  - The mmol/L path (`bun * 2.8`) is not exercised.
- **`cha2ds2_vasc`**:
  - Sex is passed as `"male"`/`"female"`; the library lower-cases it, and the docs say `"Male"`/`"Female"`.
  - Age points are >=75 for 2 and >=65 for 1; stroke/TIA is worth 2.
- **`has_bled`. Caveat.**
  - The library takes `elderly_gt_65` as a 0/1 flag, not an age.
  - The runner derives the flag as `age > 65`, following SPEC and the library's Rd ("Age > 65 years").
  - The age threshold is therefore the runner's, not the library's, and is **not under test** for cliot. Only the summing of the nine items is tested.
  - `hypertension` is documented as "uncontrolled SBP > 160", so `htn_uncontrolled` is passed to it.
- All v2 outputs are integers, except LDL (2 decimals), the anion gap (1 decimal) and osmolality (1 decimal), which are rounded by the library.

### transplantr: `apri`
- The source is `ast / ast_uln / plt * 100`, which is Wai 2003 APRI.
- ULN is passed through from `ast_uln_ul`.
- Output is unrounded.
- The package's own test expects `apri(38, 150, 40)` to give 0.63.

### Packages searched, and why `EXTRA_PACKAGES.txt` is empty
I grepped the R sources of every package already used for these terms: Child-Pugh, APRI, Friedewald, Sampson, anion gap, osmolality, CURB, CHA2DS2, HAS-BLED. Only cliot and transplantr matched. admiral, clinPK, kidney.epi, nephro, egfr, epocakir and amscorer implement none of the v2 ids.

I also searched the titles in the CRAN package list (`available_packages_by_name`, 2026-12-07) for clinical-score, liver, lipid, AF and pneumonia keywords. I then downloaded and grepped clintools, clinical, MAFLD, RiskScorescvd, clinpubr, clinmon and CVrisk; none implements a v2 id. clinpubr's only match was a vignette column name, and CVrisk's was an LDL input to the PCE equations.

I found no CRAN package with a Sampson (NIH equation 2) LDL. This search was title-based plus targeted greps, not a full-text grep of all of CRAN, so a package that hides such a function behind an unrelated title could have been missed.

## Ids no R library here provides

- `qtc_hodges`: only cliot provides it.
- `meld3`: only amscorer provides it.
- `fib4`, `corrected_calcium`, `corrected_sodium_*`: only cliot provides them.
- `ldl_sampson`: **no R package** found (see v2 additions).
- `child_pugh`, `ldl_friedewald`, `anion_gap`, `serum_osmolality`, `curb65`, `cha2ds2_vasc`, `has_bled`: only cliot provides them. `apri` comes from cliot and transplantr.

## Not verified / open items

- Nothing was executed. Possible problems include:
  - argument-name typos;
  - S3 dispatch (epocakir);
  - data.frame column handling (amscorer);
  - whether `admiraldev` assertions accept integer-typed JSON numbers. The runner coerces with `as.numeric`, so I expect yes.
- I picked CRAN versions from the CRAN index on 2026-12-07. CI will install whatever is current. `provenance.json` records the version that was actually installed.
- These kidney.epi behaviours, read from the source, still need CI confirmation:
  - the length-1 ethnicity drop;
  - rejection of age 18.
- The admiral SI-unit CRCL branch, and every library's SI-unit paths, are not exercised. All calls use mg/dL.
- v2: none of the nine v2 mappings has been executed. The `SMOKE map ...` lines run canonical inputs through the runner's own mapping functions; they check label and boolean conversion and the ULN rule against hand-computed SPEC values. They are the first thing to check in CI.
- v2: the cliot APRI defect (division by `plt * 100`) was read from the source and has not been executed.
