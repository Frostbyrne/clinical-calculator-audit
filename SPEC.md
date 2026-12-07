# Calculator contract (v1)

All inputs in these canonical units; each runner converts to its library's units. Outputs in the units
listed. `sex` is "M" or "F". Every reference implementation and every runner uses these exact ids.

| id | inputs | output |
|---|---|---|
| `egfr_ckdepi2009` | scr_mgdl, age, sex, black (bool, default false) | mL/min/1.73 m² (unrounded) |
| `egfr_ckdepi2021` | scr_mgdl, age, sex | mL/min/1.73 m² (race-free creatinine equation, Inker 2021) |
| `egfr_mdrd175` | scr_mgdl, age, sex, black | mL/min/1.73 m² (IDMS-traceable, constant 175) |
| `egfr_mdrd186` | scr_mgdl, age, sex, black | mL/min/1.73 m² (original, constant 186) |
| `crcl_cg` | scr_mgdl, age, sex, weight_kg | mL/min (Cockcroft-Gault with the supplied weight, ×0.85 female, no BSA indexing) |
| `egfr_schwartz_bedside` | scr_mgdl, height_cm | mL/min/1.73 m² (0.413 × height / Scr) |
| `bsa_dubois` / `bsa_mosteller` / `bsa_haycock` / `bsa_gehan_george` / `bsa_boyd` | weight_kg, height_cm | m² |
| `bmi` | weight_kg, height_cm | kg/m² |
| `ibw_devine` | height_cm, sex | kg (50 or 45.5 + 2.3 kg per inch over 60 in) |
| `qtc_bazett` / `qtc_fridericia` / `qtc_framingham` / `qtc_hodges` | qt_ms, hr_bpm | ms |
| `meld_classic` | bili_mgdl, inr, scr_mgdl, dialysis (bool) | MELD (UNOS/OPTN pre-2016 rules: values <1 set to 1, Scr capped at 4, dialysis ⇒ Scr 4; report the **unrounded** score and the rounded integer separately) |
| `meld_na` | bili_mgdl, inr, scr_mgdl, na_mmol, dialysis | MELD-Na (OPTN 2016 rules: Na bounded to [125, 137]; Na term applied only if MELD(i) > 11) |
| `meld3` | bili_mgdl, inr, scr_mgdl, na_mmol, albumin_gdl, sex, dialysis | MELD 3.0 (Kim 2021 / OPTN 2023 bounds) |
| `fib4` | age, ast_ul, alt_ul, platelets_1e9l | unitless: age × AST / (platelets × √ALT) |
| `corrected_calcium` | ca_mgdl, albumin_gdl | mg/dL: Ca + 0.8 × (4 − albumin) |
| `corrected_sodium_katz` / `corrected_sodium_hillier` | na_mmol, glucose_mgdl | mmol/L: Na + 1.6 (Katz) or 2.4 (Hillier) × (glucose − 100)/100 |

Unit conversions where a library needs SI: creatinine µmol/L = mg/dL × 88.4; bilirubin µmol/L =
mg/dL × 17.1; calcium mmol/L = mg/dL × 0.2495; albumin g/L = g/dL × 10; glucose mmol/L = mg/dL / 18.016.
Record any conversion a runner applies, because a library's own conversion constant can itself be the bug.

Result format for runners: `{"<case id>": value | "ERR:<message>" | "NA"}` written as JSON, plus a
`provenance.json` mapping each calculator id to the exact library function and arguments used.

## Case file

`cases.json` is a list of `{"id": int, "calc": "<id>", "inputs": {<canonical inputs>}}`, for example
`{"id": 7, "calc": "egfr_ckdepi2021", "inputs": {"scr_mgdl": 1.0, "age": 50, "sex": "F"}}`.
For MELD ids a runner reports the library's value as-is; the comparison scores rounding separately.

## v2 additions

| id | inputs | output |
|---|---|---|
| `child_pugh` | bili_mgdl, albumin_gdl, inr, ascites ("none"/"mild"/"moderate-severe"), encephalopathy ("none"/"grade1-2"/"grade3-4") | integer points 5–15 (Pugh 1973 with INR criteria: <1.7 / 1.7–2.3 / >2.3) |
| `apri` | ast_ul, ast_uln_ul, platelets_1e9l | (AST/ULN) × 100 / platelets (Wai 2003) |
| `ldl_friedewald` | tc_mgdl, hdl_mgdl, tg_mgdl | mg/dL: TC − HDL − TG/5 (Friedewald 1972) |
| `ldl_sampson` | tc_mgdl, hdl_mgdl, tg_mgdl | mg/dL: Sampson et al. JAMA Cardiol 2020 NIH equation 2 |
| `anion_gap` | na_mmol, cl_mmol, hco3_mmol | mmol/L: Na − (Cl + HCO3) (no potassium) |
| `serum_osmolality` | na_mmol, glucose_mgdl, bun_mgdl | mOsm/kg: 2·Na + glucose/18 + BUN/2.8 |
| `curb65` | confusion, bun_mgdl, rr, sbp, dbp, age | integer 0–5 (Lim 2003: BUN > 19 mg/dL [urea > 7 mmol/L], RR ≥ 30, SBP < 90 or DBP ≤ 60, age ≥ 65) |
| `cha2ds2_vasc` | age, sex, chf, htn, stroke_tia, vascular, diabetes | integer 0–9 (Lip 2010) |
| `has_bled` | htn_uncontrolled, abnormal_renal, abnormal_liver, stroke, bleeding, labile_inr, age, drugs, alcohol | integer 0–9 (Pisters 2010; elderly = age > 65) |

Boolean inputs are true/false. Where the literature has competing thresholds (e.g. CURB-65 urea vs BUN
conversion, HAS-BLED "elderly"), each reference documents its choice in SOURCES.md, and the scorer
treats a library that follows a documented alternative as SPEC-VARIANT, not a bug.
