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
