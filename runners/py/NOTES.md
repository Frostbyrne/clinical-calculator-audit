# Python runner notes (runners/py)

Usage: `./run.sh <cases.json> <outdir>`. On first run this creates `/tmp/clincalc-runPy/venv` with the
pinned versions in `requirements.txt` and fetches heval at a pinned commit. It writes:

- `<outdir>/results/<lib>.json`: `{case id: value | "ERR:<msg>" | "NA"}`
- `<outdir>/provenance.json`: one entry per library, giving the version, each calculator id → exact call,
  the argument mapping, any conversions, the output field and notes
- `<outdir>/raw/<lib>.json`: the library's full return value, kept for transparency where it returns a dict

All commands run under `nice -n 19 taskset -c 6,7`. The runner never rounds, clamps or otherwise changes a
library value. Where a library returns a dict or response object, the runner only selects the documented
field, and provenance records which one. Two exceptions are still reported as `ERR:` strings, with the value
kept in the text: non-finite outputs (JSON cannot carry NaN) and medcalc's `{"error": ...}` return dicts.

Status, 2026-12-07, CPython 3.14.6: every library below imported and ran on `sample_cases.json` (72 cases,
3 per id, all 24 SPEC ids). I checked every numeric output against an independent hand formula (see
"Observed on sample cases"). `sample_out/` holds that run. I ran `run.sh` twice: once against the existing
venv, and once from an empty directory, which rebuilt the venv and fetched heval by commit. Both runs gave
identical results.

Common mapping decisions
- **Age typing.** clincalc (`u8`) and medcalc (`age: int`) declare integer age. An integral float such as
  50.0 is passed as int 50; this changes the type only. A non-integral age is passed unchanged, so clincalc
  returns an ERR (sample case 6, age 68.5).
- **Missing `black`.** If `black` is absent it is treated as false. SPEC sets that default only for
  ckdepi2009; the runner applies it to the MDRD ids too.
- **meld3 age.** The SPEC's meld3 has no age input, but clincalc and medcalc both require one. The runner uses
  the case's `age` if present, otherwise **40**. Both libraries only use age to select the 12–17 adolescent
  branch, so every adult age gives the same result.
- **Unit constants used by the runner.** Creatinine µmol/L = mg/dL × 88.4 (heval only). Glucose mmol/L = mg/dL
  / 18.016 (heval only). Height m = cm / 100 (heval; medimetry BSA). Height in = cm / 2.54 (medcalc_server IBW
  only). All other libraries take mg/dL, g/dL, kg and cm directly.

## clincalc 0.5.0 (PyPI, abi3 Rust wheel; source = sdist clincalc-0.5.0.tar.gz)
Call: `clincalc.calculate(name, args)["result"]`. For the Fridericia, Framingham and Hodges QTc values the
runner reads `["working"][...]`. Each calculator was checked against its source in `src/calculators/*.rs`.

| id | clincalc name | notes |
|---|---|---|
| egfr_ckdepi2021 | `egfr` | Confirmed 2021 coefficients (142, 0.9938, −1.200, 1.012). **Result is an integer** (`round() as u32`). |
| crcl_cg | `cockcroft_gault` | Uses the supplied weight and ×0.85 for women. Rounded to 1 dp. |
| bsa_mosteller | `body_surface_area` | Rounded to 2 dp. |
| bmi | `bmi` | Rounded to 1 dp. Rejects weight < 20 kg and height < 50 cm. |
| ibw_devine | `ideal_body_weight` | Rounded to 1 dp. **Rejects height < 152.4 cm** (ERR). Sex enum is `Male`/`Female` (capitalised), unlike egfr's `male`/`female`. |
| qtc_* | `qtc` | All four values are rounded to integers. |
| meld_classic | `meld` | Kamath coefficients with UNOS bounds. `result` = rounded integer clamped to 6–40. |
| meld3 | `meld_3` | Kim 2021 coefficients and OPTN bounds; `result` clamped to 6–40. |
| fib4 | `fib4` | Rounded to 2 dp. |
| corrected_calcium | `corrected_calcium` | mg/dL branch: Ca + 0.8·(4 − alb). Rounded to 2 dp. |
| corrected_sodium_katz / _hillier | `corrected_sodium` (method katz / hillier) | Rounded to 1 dp. **Rejects glucose < 100 mg/dL** (ERR). |

Not provided by clincalc: ckdepi2009, MDRD, Schwartz, the other BSA formulas, meld_na. `ardsnet_predicted_body_weight`
(50/45.5 + 0.91·(h − 152.4)) is a different formula from Devine and is not mapped. `ukeld` is out of scope.

**`clincalc__unrounded`** is not a separate package. It holds clincalc's own unrounded `working` values:
`body_surface_area_m2_unrounded` (bsa_mosteller), `raw_score` (meld_classic, before rounding and the 6–40
clamp) and `raw_policy_score` (meld3). It is there so the comparison can score rounding separately, as SPEC
asks for MELD.

## edc-egfr 1.0.2 (PyPI; github.com/clinicedc/edc-egfr)
| id | call | notes |
|---|---|---|
| egfr_ckdepi2009 | `EgfrCkdEpi(gender, age_in_years, creatinine_value, creatinine_units="mg/dL", ethnicity).value` | Docstring and code both say 2009 (141, 0.993, 1.018, 1.159). Sex is `"M"`/`"F"`, the same as canonical. Ethnicity is `"black"` or `"non_black"`. Unrounded. |
| crcl_cg | `EgfrCockcroftGault(..., weight).value` | Unrounded. **The library's formula is (140 − age)·wt·(1.23 M / 1.05 F) / Scr[µmol/L]**, not /72·×0.85. It converts mg/dL → µmol/L itself using MW 113.12 (×88.402, rounded to 4 dp in edc_reportable). Result: +0.18 % (M) and +0.61 % (F) vs SPEC on the sample cases. |

Quirks:
- **Undeclared dependencies.** The package metadata declares only `arrow`, but importing it needs Django,
  edc-constants, edc-reportable, edc-utils, edc-model-to-dataframe, django-crypto-fields, django-pandas,
  numpy and pandas. I found these by iterating ImportErrors; they are pinned in requirements.txt. It imports
  without `django.setup()`.
- **Silent failure on zero values.** Inputs are validated with truthiness (`if creatinine_value and ...`), so
  a 0 value leads to "insufficient information" errors rather than a numeric error.
- **Age range.** Age must be in [18, 120).

## heval 0.1.6 (GitHub radioxoma/heval @ 539b7e8fb13bac5f64ae7bd550fc85d21d2a55d4; not on PyPI)
Pure functions in `heval/human.py`, importable with no GUI: the Tk GUI lives only in `__main__.py`.
Installed with `pip install --no-deps` from the clone. Sex is `heval.common.HumanSex.MALE/FEMALE`.

| id | function | conversions / notes |
|---|---|---|
| egfr_ckdepi2009 | `egfr_ckd_epi_2009(sex, cCrea, age, black_race)` | cCrea = scr × 88.4; the library divides by `abg.Crea` = 88.40. **Source uses `0.9929**age`, not 0.993.** Result −0.3 to −0.75 % on the sample cases. |
| egfr_ckdepi2021 | `egfr_ckd_epi_2021(sex, cCrea, age)` | 2021 coefficients; matched the reference exactly. |
| egfr_mdrd175 | `egfr_mdrd(sex, cCrea, age, black_skin)` | Constant 175. **Black factor is 1.210 (SPEC/literature: 1.212).** The 186 equation is commented out, so egfr_mdrd186 is not provided. |
| crcl_cg | `ccrea_clearance_cockcroft_gault(sex, cCrea, age, weight)` | Uses the supplied weight. |
| egfr_schwartz_bedside | `egfr_schwartz(cCrea, height)` | height in m = cm / 100; k = 0.413. |
| bsa_dubois | `body_surface_area_dubois(height, weight)` | height in m. |
| bmi | `body_mass_index(height, weight)` | height in m (the function asserts height < 10). |
| corrected_sodium_hillier | `correct_Na_hyperosmolar(cNa, cGlu)` | cGlu in mmol/L = mg/dL / 18.016. **The library converts back with M = 180 (×18.0)**, so the result is slightly low (−0.01 % on the sample cases). Hillier 2.4 is hard-coded and there is no glucose < 100 guard. |

Not mapped:
- **IBW.** `HumanModel.body_weight_ideal` and `ibw_hamilton` use reverse-engineered Hamilton ventilator lines
  (0.9079·h − 88.022 M; 0.9049·h − 92.006 F), described in the source as "looks like Devine". That is not the
  Devine formula, so it is not mapped to ibw_devine.
- **Katz sodium.** It is commented out in the source.

## medimetry 0.4.0 (PyPI; github.com/nerdocs/medimetry; 287 downloads/month; released 2026-11-26)
Every function is called with `rounded=False` (the default), so outputs are unrounded. Gender is
`medimetry.Gender.MALE/FEMALE`. Race is `EthnicalRace.AFRICAN_AMERICAN` if `black`, otherwise `OTHER`.

| id | function | notes |
|---|---|---|
| egfr_ckdepi2009 | `renal.ckd_epi_2009` | Explicit 2009 function. |
| egfr_ckdepi2021 | `renal.ckd_epi_2021` | The explicit id is used, not the moving alias `renal.ckd_epi`, which follows "the newest" equation. |
| egfr_mdrd175 | `renal.mdrd` | 175 / 0.742 / 1.212. |
| crcl_cg | `renal.cockcroft_gault(age, weight, creatinine, gender)` | |
| bsa_dubois / mosteller / haycock / gehan_george / boyd | `anthropometric.bsa_*(weight, height_m)` | height in m = cm / 100. Boyd uses the kg form 0.0333·W^(0.6157 − 0.0188·log10 W)·H^0.3; I have not checked it against Boyd's gram form. |
| bmi | `anthropometric.bmi_from_cm(weight, height_cm)` | |
| qtc_* | `cardiac.qtc_correction(qt, hr, QtcCorrectionType.X)` | |
| corrected_calcium | `lytes.calcium_correction(total_calcium, albumin)` | **Source formula is Ca − albumin + 4.0 (coefficient 1.0, not 0.8)**, cited as "Payne 1973". I mapped it because the function is unambiguous about what it computes and presents itself as the albumin correction. Sample deviation: +3.3 % at albumin 2.5. |

The README lists FIB-4 and MELD-Na, but neither exists in the 0.4.0 source.

## medcalc 0.4.0 (PyPI MCP server; 1,103 downloads/month; released 2026-03-24; SNU authors; sdist only, no public repo found)
This is not MedCalc-Bench code: it has its own implementation with Korean comments.

Packaging problems:
- **Breaks on a fresh install.** `mcp` is declared unpinned, and with mcp ≥ 2 (`mcp.server.fastmcp` removed)
  `import medcalc` fails. The runner venv pins `mcp==1.30.0`.
- **Two disagreeing modules.** `medcalc/calculator.py` has 63 tools and matches the README's "59 tools". The
  `medcalc` console script runs `medcalc/__main__.py`, which registers 22 tools that return rounded dicts.
  `__main__` also defines `bmi_bsa_calculator` twice; FastMCP keeps the **first**, but the module attribute
  is the second.

The runner therefore reports two surfaces:
- **`medcalc`**: tool functions from `medcalc.calculator.mcp._tool_manager._tools[name].fn`, which return
  plain floats.
- **`medcalc_server`**: the tool functions the `medcalc` server actually registers, from
  `medcalc.__main__.mcp._tool_manager._tools[name].fn`. They are called directly, without the MCP transport,
  so there is no pydantic argument coercion. The runner then selects the documented dict key.

| id | medcalc (calculator.py) | medcalc_server (__main__) |
|---|---|---|
| egfr_ckdepi2021 | `egfr_epi(scr, age, male)` | same |
| egfr_mdrd175 | `mdrd_gfr(scr, age, is_black, is_female)` | not present |
| bmi | `bmi_calculator(weight, height_cm)` | `bmi_bsa_calculator(weight, height)["bmi"]`, round 1 dp |
| bsa_mosteller | `bsa_calculator(weight, height_cm)` | `["bsa"]`, round 2 dp |
| corrected_calcium | `corrected_calcium(ca, alb)` | `["corrected_calcium"]`, round 2 dp |
| qtc_* | `qtc_calculator(qt, hr, formula)` | `["qtc"]`, round 1 dp |
| ibw_devine | `ibw_calculator(weight_kg, height_cm, male)` | `ibw_abw_calculator(weight_kg, height_inches = cm/2.54, male)["ideal_body_weight_kg"]`, round 1 dp |
| corrected_sodium_katz / hillier | `corrected_sodium_katz/_hillier(na, glu)` | `corrected_sodium(na, glu)["katz"/"hillier"]`, round 2 dp |
| meld3 | `meld_3(age, female, bili, inr, scr, alb, na, dialysis)` | same function body |
| fib4 | `fib4_index(age, ast, alt, plt)` | not present |

Behaviour of the medcalc functions:
- **IBW.** The IBW functions need `weight_kg`, which SPEC's ibw_devine does not supply. The runner passes the
  case's `weight_kg` if present, otherwise NaN. Weight only affects ABW and an `ibw <= 0` fallback (weight ×
  0.5); in that fallback NaN would come back as an ERR. Below 60 in the library extrapolates linearly rather
  than refusing.
- **Corrected sodium below normal glucose.** When glucose < 100 the library returns the measured Na
  unchanged, so it applies no negative correction.
- **meld_3.** Uses Python `round()`, which rounds halves to even, and has no 6–40 clamp. The 12–17 branch
  contains a duplicated `- 1.83*(3.5-alb)` term; that branch is not reached with the adult default age.
- **Error handling.** Exceptions are caught and returned as `{"error": msg}`; the runner reports these as ERR.
- **Not mapped: crcl_cg.** `crcl_cockcroft_gault(age, weight, height_in_inches, scr, sex)` does not use the
  supplied weight: it uses actual, IBW or adjusted weight depending on BMI band. That is a different variant
  from SPEC's crcl_cg, so it is not mapped.

## Packages considered and not run
- **MedCalc-Bench / `medcalc-bench`** on PyPI: skipped by instruction (already audited).
- **`ascvd`, `pyascvd`**: skipped, ASCVD-only.
- **`meld`** on PyPI: a single-cell genomics package, unrelated.
- **`human-physiology-ai999x` 1.6.7** (1,106 downloads/month): a sympy-based "physiology solver" engine with a
  knowledge-pack SQLite and natural-language procedures, not plain calculator functions. Its listing claims
  CKD-EPI 2021, CG and four BSA formulas. **I did not install or read it in depth.** It is a candidate for a
  later pass.
- **Search coverage.** PyPI's own search page was blocked by a JS challenge. Discovery relied on the scout
  inventory, the PyPI JSON API for about 50 guessed names, and a web search restricted to pypi.org. Other
  small packages may exist.

## Not verified / caveats
- Wheels were used throughout. I read the clincalc Rust source from its sdist; I did not rebuild it, so I am
  assuming the abi3 wheel was built from that source. Spot values match the source formulas exactly.
- The sample cases are for smoke testing only. They are not the audit's case file, and no reference
  implementation was compared beyond my own one-line formulas in the check.
- egfr_mdrd186, meld_na and (for most libraries) the Schwartz and Haycock/Gehan-George/Boyd ids have no Python
  implementation among these libraries except as listed above. Their results are `NA`.

## v2 additions (SPEC "v2 additions", 2026-12-07)

The v1 mappings were left as they were. After the v2 edits I re-ran `sample_cases.json`: `results/` and
`raw/` are byte-identical to `sample_out/`, and every v1 provenance entry is unchanged.

v2 smoke file: `sample_cases_v2.json` (33 cases, ids 2001-2083, 3-4 per v2 id, including boundary cases).
The same file is in `runners/js/`. Output: `sample_out_v2/`. It was run with
`CLINCALC_RUNPY_DIR=/tmp/clincalc-v2-runners/py ./run.sh sample_cases_v2.json <out>`, which built a fresh
venv from `requirements.txt` (no new dependencies) on CPython 3.14.6. I checked every numeric output against
my own one-line formula. Every value matched except the differences listed below, each of which is explained.

**New field `runner_derived_inputs`.** Some libraries take a pre-thresholded boolean instead of the raw value,
for example `elderly: bool` instead of age. For those calculators the runner applies the SPEC threshold
itself, and the provenance lists the affected inputs under `runner_derived_inputs`. For those inputs the
library is only tested on its summation, so the comparison should not credit or blame the library for that
threshold.

New constant: **BUN mg/dL → urea mmol/L = BUN / 2.8**. clincalc curb65 is the only calculator that uses it.

| v2 id | clincalc | medcalc (calculator.py) | medcalc_server (__main__) | medimetry | heval |
|---|---|---|---|---|---|
| child_pugh | `child_pugh` (see interface defect below) | `child_pugh_score` | `child_pugh_score` | `metabolic.child_pugh_score` | — |
| apri | — | — | — | — | — |
| ldl_friedewald | `ldl_cholesterol` → `result.ldl_friedewald` | `ldl_calculated` | — | — | — |
| ldl_sampson | `ldl_cholesterol` → `result.ldl_sampson_nih` | — | — | — | — |
| anion_gap | `anion_gap` (no K, no albumin) | `serum_anion_gap` → `['Anion Gap']` | — | — | `abg.calculate_anion_gap(K=0, ctAlb=None)` |
| serum_osmolality | — | `serum_osmolarity(ethanol=0)` | — | — | not mapped (no urea term) |
| curb65 | `curb65` (urea = BUN/2.8) | `curb65_score` (all 4 thresholds runner-derived) | — | — | — |
| cha2ds2_vasc | `cha2ds2vasc` (not `cha2ds2_va`) | `chads2_vasc_score` (int) | `chads2_vasc_score` → `['score']` | `cardiovasc.chads_vasc_score` | — |
| has_bled | `hasbled` (elderly runner-derived) | `has_bled_score` (elderly runner-derived) | — | — | — |

edc-egfr has no v2 calculators.

### What the source shows, per library
- **clincalc 0.5.0** (Rust source `src/calculators/*.rs` from the sdist):
  - **Interface defect (child_pugh).** `get_schema('child_pugh')` documents encephalopathy as
    `none|grade1-2|grade3-4`. The Rust enum is `#[serde(rename_all="kebab-case")]` on `Grade1To2`/`Grade3To4`,
    so `calculate()` accepts only `grade1-to2|grade3-to4`. It rejects the schema's own values with
    `unknown variant 'grade1-2'` (observed). `calculate()` also does not enforce the schema: cha2ds2vasc
    accepted age 10 even though the schema minimum is 18. The runner passes the accepted spelling so the
    arithmetic can be scored. The thresholds themselves match SPEC.
  - **LDL.** One call returns Friedewald, Martin-Hopkins and Sampson-NIH, each rounded to 1 dp. Friedewald is
    reported only when TG < 400, and Sampson only when 16 ≤ TG ≤ 800. Negative estimates are returned as `null`
    rather than clamped. A `null` is reported as `ERR:...null...`. Sample cases 2022 (TG 450) and 2023 (TG 500,
    Friedewald −10) are ERR for Friedewald by design. The Sampson coefficients in the source match SPEC exactly
    (0.948, 0.971, 8.56, 2140, 16100, 9.44).
  - **Anion gap.** Na + K − Cl − HCO3, with K = 0 when omitted. Rounded to 1 dp.
  - **CURB-65.** Takes `urea_mmol_l`, with the threshold > 7 mmol/L. The runner converts BUN/2.8, so BUN in
    (19, 19.6] mg/dL scores 0 where SPEC scores 1. Sample case 2062 (BUN 19.5) gives 3 instead of 4. This is
    the urea-threshold alternative that SPEC calls SPEC-VARIANT. Age is `u8`.
  - **CHA2DS2-VASc.** Age `u8` (non-integer age → ERR); age ≥ 75 scores 2 and ≥ 65 scores 1.
  - **HAS-BLED.** Sums nine booleans, one of which is `elderly_over_65`, so that input is runner-derived.
  - Not provided: APRI, serum osmolality.
- **medcalc 0.4.0:**
  - **Anion gap bug.** `serum_anion_gap` computes the delta ratio `/(24 − HCO3)` unconditionally. With
    **HCO3 = 24, a normal value, it raises ZeroDivisionError**. The library catches that and returns
    `{'error': 'division by zero'}`, so the plain anion gap is lost: sample case 2040 is ERR. Its required
    `albumin` argument only feeds the corrected outputs; the runner passes 4.0.
  - **Friedewald.** `ldl_calculated` has no TG ≥ 400 guard and no negative-value guard (2023 → −10.0).
  - **Osmolality.** `serum_osmolarity` uses the SPEC formula plus ethanol/4.6; the runner passes ethanol = 0.
  - **CURB-65 and HAS-BLED.** Both take only pre-thresholded booleans and simply sum them. All of their
    thresholds are runner-derived.
  - **Child-Pugh.** Uses the strings `absent|slight|moderate`. **Any other string silently scores 3** through
    `.get(..., 3)`. Encephalopathy is given as a grade integer; the runner passes 0, 1 or 3.
  - **medcalc_server.** `__main__` registers only `child_pugh_score` and `chads2_vasc_score` (the latter
    returns a dict). None of the other v2 tools are registered by the console script.
- **medimetry 0.4.0:**
  - `child_pugh_score` and `chads_vasc_score` were both read; their thresholds match SPEC.
  - The ascites enum is `NONE|SLIGHT|MODERATE` (mapped from none|mild|moderate-severe).
  - There is no lipid, anion-gap, osmolality, CURB-65, HAS-BLED or APRI function.
- **heval:**
  - `abg.calculate_anion_gap` is unrounded. The runner passes `ctAlb=None` to rule out any albumin correction.
    The default `ctAlb` equals the reference albumin, so the correction would be zero anyway.
  - `abg.calculate_osmolarity` = 2·Na + glucose (mmol/L), with **no urea term**. That is a different formula,
    so it is not mapped.

### Not verified (v2)
- Only these 33 smoke cases were run, and only my own one-line formulas were used to check them. No reference
  implementation was used.
- Boundary behaviour was exercised only where the sample cases include it: Child-Pugh at exactly 2.0, 3.0, 2.8,
  3.5, 1.7 and 2.3; CURB-65 at BUN 19 and 19.5, RR 29 and 30, SBP 90, DBP 60 and 61, age 64 and 65; HAS-BLED at
  ages 65 and 66.
- I did not search for new Python packages for the v2 ids. Only the five libraries that were already mapped
  were examined.
