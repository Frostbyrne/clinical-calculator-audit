# JS / npm runner: notes

Files:
- `runner.mjs`: the runner.
- `run.sh <cases.json> <outdir>`: installs the pinned packages under `/tmp/clincalc-runJS` (or `$CLINCALC_JS_PREFIX`) if they are missing, then runs the runner under `nice -n 19 taskset -c 6,7`.
- `sample_cases.json`: 73 test cases, about 3 per id, covering all 26 SPEC ids.
- `sample_out/`: output of a real run on `sample_cases.json` (node v22.23.4).

Output:
- `<outdir>/results/<lib>.json` uses the format `{"<case id>": value | "ERR:<msg>" | "NA"}`. Every case id appears in every file. `NA` means the library has no mapping for that calc id.
- `<outdir>/provenance.json` holds, per library: package, exact version, weekly downloads, and for each id the exact call, the argument mapping, the conversions applied and the output handling.

**Unit conversions:** none. Every mapped function takes mg/dL, g/dL, kg, cm, ms and bpm, which are our canonical units, so no input conversion is applied anywhere.

**Output handling:** outputs are never post-processed. clixa-core and ceddcozum return only display strings. For those two, the value is `parseFloat` of the leading number in the named result row, and nothing more. Their numbers are therefore rounded by the library itself (precision given per id below).

**Weekly downloads:** from `api.npmjs.org/downloads/point/last-week/<pkg>`, period 2026-11-30 to 2026-12-06, fetched 2026-12-07.

**How each mapping was checked:** I read the published tarball source of every package (`npm pack`, extracted to `/tmp/clincalc-runJS/src`). I did not read GitHub repos. Each mapping below rests on reading the actual function body, not just its name or docs.

## Libraries mapped

### medcalc 0.2.0 (blikblum): 25/week
- `egfr_ckdepi2021`: `ckdEpi({creat, gender, age})`.
  - The source uses 142, 0.9938, −1.200, 1.012 and α −0.241/−0.302, so it is the 2021 equation despite the bare name `ckdEpi`.
  - **Returns a value rounded to 0.1** (`Math.round(x*10)/10`).
  - Sex: `gender === 'M'` means male; anything else is treated as female.
  - Returns `undefined` for non-positive inputs, which the runner records as ERR.
- The package's other exports, `kdigo` (AKI staging) and `gfrStage`, are not in SPEC.

### @precisa-saude/calculadoras-clinicas 1.2.1: 50/week (845/month)
- `egfr_ckdepi2021`: `indices.calculateEGFR({age, sex, biomarkers:{Creatinine}})`.
  - 2021 coefficients confirmed in the source.
  - Unrounded.
  - Creatinine is in mg/dL per the JSDoc and formula. Separately, the package's PhenoAge module uses µmol/L for creatinine; that does not apply to this function.
  - Sex: `'F'` means female; anything else is treated as male.
- `fib4`: `indices.calculateFIB4(...)`. Unrounded; returns null if ALT ≤ 0 or platelets ≤ 0.
- `bmi`: `computeDerivedBiomarkers([{code:'TotalMass', value:kg}], {userContext:{heightCm}})`, entry `BMI`.
  - The value goes through `parseFloat(x.toPrecision(10))` inside the library, so it carries 10 significant digits.
  - If height is outside [50, 250] cm, the library silently omits BMI; the runner records this as ERR.
- Not mapped: ASCVD (out of scope). It uses the White PCE coefficients for every patient.

### clixa-core 0.1.2: 16/week
- The npm license field says "UNLICENSED". I only executed the package; I did not redistribute it.
- Calls go through `runTool(id, inputs)`. The library validates ranges and returns `{ok:false, error}`, which the runner records as `ERR:<error>`.
- Sex encoding is `'m'`/`'f'`.
- Mappings and display precision:

| SPEC id | Tool | Result row | Precision | Notes |
|---|---|---|---|---|
| `bmi` | `bmi` | `BMI` | 1 dp | |
| `ibw_devine` | `ibw` | `Ideal body weight` | 1 dp | Height must be 120–230 cm; below 60 in the value is extrapolated |
| `bsa_mosteller` | `bsa` | `Body surface area` | 2 dp | The source is Mosteller (`sqrt(ht*wt/3600)`) |
| `crcl_cg` | `crcl` | `Creatinine clearance` | 1 dp | Age must be 18–110 |
| `egfr_ckdepi2021` | `egfr` | `eGFR` | Integer | 2021 coefficients confirmed |
| `corrected_calcium` | `cca` | `Corrected calcium` | 1 dp | Factor 0.8 |
| `corrected_sodium_katz` | `cna` | `Corrected sodium` | 1 dp | Factor 1.6; glucose must be ≥ 100 or ERR |
| `meld_na` | `meldna` | `MELD-Na` | Integer | See quirk below |
| `qtc_bazett` | `qtc` | `QTc — Bazett` | Integer ms | RR = 60/HR |
| `qtc_fridericia` | `qtc` | `QTc — Fridericia` | Integer ms | RR = 60/HR |

- **Quirk in `meldna`:** MELD(i) is rounded to an **integer** before the Na step (`Math.round(10*(…))`), whereas CASRAI/OPTN round to one decimal. The result is then rounded again and clamped to 6–40. Inputs get floors of 1, Cr is capped at 4, dialysis sets Cr to 4, and Na is bounded to 125–137.
- **Not mapped:**
  - The `MELD (initial)` row of `meldna`. It is an intermediate display row of the MELD-Na tool, it would need a dummy Na, and it is not clamped to 40. It could serve as `meld_classic` if the auditors want it.
  - `chemodose`, `calvert`, `pedbmi`: not SPEC ids.

### ceddcozum 0.3.7: 243/week (alias `childmetrics` 0.3.7 adds 147/week)
- This package is CLI-only: importing `dist/index.js` runs `main()`.
- The runner spawns `node .../ceddcozum/dist/index.js <tool> --args '<json>' --format json` once per case, and parses the named row.
- `childmetrics` depends on ceddcozum and only re-exports it, so I did not run it separately.
- Mappings:
  - `bsa_mosteller`, `bsa_dubois`, `bsa_haycock`: tool `bsa` with `method` set to `mosteller`, `dubois` or `haycock`; rows `Mosteller`, `DuBois`, `Haycock`.
    - Source coefficients: Mosteller sqrt(h·w/3600); DuBois 0.007184·H^0.725·W^0.425; Haycock 0.024265·W^0.5378·H^0.3964.
    - **2 dp** (`toFixed(2)`).
  - `corrected_sodium_katz`: tool `corrected-sodium`, row `Corrected Na`. Factor 1.6; **1 dp**.
- Not mapped:
  - The BMI row in `auxology`: it is pediatric and needs age and sex; I did not check whether it is a plain BMI.
  - Costeff BSA: not a SPEC id.

### periop-calculators 1.3.0: 21/week
- `meld_classic`: `calculateMELDScore({bilirubin, creatinine, inr, dialysis}).score`.
  - Returns an **integer only**: raw → round to 0.1 → clamp 6–40 → `Math.round`.
  - **Observed quirk, reported as-is:** the source caps **bilirubin and INR at 4.0** as well as creatinine (`Math.min(input.bilirubin, 4.0)`, same for INR). Example: sample case 53 (bili 4.2, INR 1.8, Cr 1.9) returns 24, while the reference raw MELD is 24.58.
  - The library throws on bili > 50, Cr > 15 or INR > 10; the runner records ERR.
- `bmi`: `calculateBMI(weightKg, heightCm)`; **1 dp** (`Number(x.toFixed(1))`).
- Not mapped: RCRI, STOP-BANG, Apfel (not SPEC ids).

### @oath-md/oath-mcp 0.2.1: 782/week
- This is an MCP server package, but its `.` export is a plain engine: `run(id, inputs)`. The runner calls that, with no MCP involved.
- Bare numbers are interpreted in each spec's canonical unit, which matches ours (mg/dL, g/dL, kg, cm, U/L, 10^9/L).
- All outputs are **rounded half-even** by the library.
- Sex encoding is `'male'`/`'female'`.
- Integer-typed inputs (`age`) reject non-integers with "Age must be a whole number." The runner records ERR.
- Every result carries a warning that the clinical model review expired after 2026-10-13. The runner ignores warnings.
- Mappings:

| SPEC id | Engine id | Output | Precision | Notes |
|---|---|---|---|---|
| `egfr_ckdepi2021` | `gfr` | `gfr` | 2 dp | 2021 coefficients confirmed; age must be an integer, 18–120 |
| `crcl_cg` | `creatinine_clearance` | `creatinine_clearance` | 1 dp | Age must be an integer, 18–120 |
| `bsa_mosteller` | `bsa` | `bsa` | 2 dp | |
| `bsa_dubois` | `bsa_dubois` | `bsa` | 2 dp | |
| `bmi` | `bmi` | `bmi` | 2 dp | |
| `ibw_devine` | `ibw` | `ibw` | 1 dp | Hard limit: height ≥ 152.4 cm (60 in), else ERR |
| `corrected_calcium` | `corrected_calcium` | `corrected_calcium` | 1 dp | Factor 0.8 |
| `fib4` | `fib4` | `fib4_score` | 2 dp | Requires `assessment_context`; the runner passes the constant `'stable_ambulatory'` |
| `meld3` | `meld` | `meld` | Integer | See below |

- `fib4`: `assessment_context` only changes the screen interpretation, not the score (checked in the source). Age must be an integer ≥ 18.
- `meld3`:
  - The source is OPTN MELD 3.0: coefficients 1.33/4.56/0.82/0.24/9.09/11.14/1.85/1.83, Cr clamped 1–3, dialysis sets Cr to 3, Na bounded 125–137, albumin bounded 1.5–3.5, output clamped 6–40.
  - The library requires `age_at_registration`, which is not a canonical input. The runner passes the **constant 40**, which selects the adult formula (1.33 female term, constant 6), as SPEC describes.

## Considered but not mapped
- **@liujunb/calculator-service 1.0.3** (9/week): an MCP stdio server with a minified bundle (BMI etc.). Not evaluated; it would need an MCP client harness, and usage is tiny.
- **Not opened** (appeared in npm search; usage is tiny or they are MCP/agent products): @yuancanxiao/mcp-medical-calc (19/week, MCP), medorqis (40/week, "AI skills"), @nutrifit/widgets (82/week, UI widgets).
- **No npm search hits:** dedicated eGFR, CKD-EPI, MDRD, BSA, Mosteller, QTc or MELD packages. Searches covered egfr, ckd-epi, gfr, bsa, mosteller, body-surface-area, qtc, bazett, meld, creatinine clearance, cockcroft, fib-4, ideal body weight, medical/clinical calculator, and keywords:egfr/gfr/bsa/qtc/meld/medical-calculator/clinical-calculator/nephrology/cardiology/creatinine. Hits named "bsa", "qtc" or "meld" were unrelated (Bethesda archives, Qt, Meld templating).
- **ASCVD-only packages** (e.g. ascvdcalc): skipped as instructed.
- **No ambiguous-variant functions were found** in the mapped libraries. Every eGFR function's coefficients were read and are the 2021 equation, so nothing was withheld for ambiguity.

## SPEC ids with no JS implementation found
`egfr_ckdepi2009`, `egfr_mdrd175`, `egfr_mdrd186`, `egfr_schwartz_bedside`, `bsa_gehan_george`, `bsa_boyd`, `qtc_framingham`, `qtc_hodges`, `corrected_sodium_hillier`. These are `NA` in every result file.

## What was verified and what was not
- **Executed:** `run.sh sample_cases.json sample_out` ran every adapter on node v22.23.4.
  - Counts: medcalc 4 cases, precisa 10, clixa-core 31 (1 ERR), ceddcozum 12, periop 6, oath-mcp 28 (2 ERR).
  - The ERRs are library validation errors and are expected: clixa glucose < 100; oath non-integer age 45.5; oath height 150 < 152.4.
  - Unrounded or finely rounded outputs agree with the computed vectors in `scout/specs.md`. Examples: CKD-EPI 2021 M50/1.0 = 91.69; BSA 170/70: DuBois 1.81, Mosteller 1.82, Haycock 1.83; FIB-4 1.667; corrected Ca 9.6; Katz 138.0; MELD 3.0 Kim example = 16; MELD-Na example = 29.
- **Not verified:**
  - Behaviour on the real `cases.json`, which does not exist yet.
  - Very large case files with ceddcozum: one node spawn per case, roughly 0.1–0.3 s each.
  - Whether the GitHub sources match the published tarballs; I only read the tarballs.
- **Assumptions to watch:**
  - medcalc, precisa and clixa accept any numeric age. oath-mcp requires an integer age.
  - The runner throws ERR if `sex` is not exactly "M" or "F".
  - Booleans: `dialysis` is passed as `!!dialysis`.
