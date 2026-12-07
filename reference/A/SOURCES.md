# Reference A: sources, formulas, and choices

Implementation: `ref.py` (`calc(calc_id, inputs)`). Tests: `selftest.py` (166/166 passed on 2026-12-07, Python 3.14; 106 v1 checks + 60 v2 checks).
I wrote this without reading `reference/B/` or any runner code. The scout notes told me where to look. Every constant below was checked against the source named for it.

**Verification tags**
- **[P]**: checked against the primary paper or official document text that I retrieved myself this session. The quoted text is copied from what I retrieved.
- **[P-abs]**: checked against the primary paper's own abstract (PubMed or the publisher), not its full text.
- **[S]**: secondary sources only. I could not retrieve the primary text. These values are **UNVERIFIED against primary**.

Scratch downloads are in `/tmp/clincalc-refA/dl/` and are not kept.

**Rounding.** Built-in `round()` (half-to-even) is never used. MELD rounding uses `round_half_up`, which applies `Decimal(x).quantize(..., ROUND_HALF_UP)` to the exact binary value of the float.

---

## egfr_ckdepi2009 [P]
- **Formula:** `141 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.209 × 0.993^age × 1.018 [F] × 1.159 [black]`
  - κ = 0.7 (F) or 0.9 (M)
  - α = −0.329 (F) or −0.411 (M)
- **Source:** Levey AS et al. Ann Intern Med 2009;150:604–612. Full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC2763564/
  > "The CKD-EPI equation, expressed as a single equation, is GFR = 141 × min(Scr/κ, 1)^α × max(Scr/κ, 1)^-1.209 × 0.993^Age × 1.018 [if female] × 1.159 [if black], where … κ is 0.7 for females and 0.9 for males, α is -0.329 for females and -0.411 for males"
- **Choice: single equation, not Table 2.** Table 2 bakes the sex and race factors into rounded intercepts: 144, 166, 163, 141. The exact values are 143.538, 166.36 and 163.42. Values from the table form can therefore differ by up to 0.32%. I implemented the single equation.
  - selftest checks the single equation against Table 2 within the intercept rounding, and checks exact equality when the unrounded intercept is used.
- **Edge cases:**
  - At Scr = κ, both branches equal 1, so ≤ and < give the same result.
  - `black` defaults to false.
  - No caps, and the result is not rounded.

## egfr_ckdepi2021 [P for the NKF statement; NEJM full text not retrieved]
- **Formula:** `142 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.200 × 0.9938^age × 1.012 [F]`
  - κ = 0.7 (F) or 0.9 (M)
  - α = −0.241 (F) or −0.302 (M)
  - No race term
- **Source:** Inker LA et al. NEJM 2021;385:1737 (PMID 34554658). The paper is paywalled, so I used the National Kidney Foundation statement of the equation: https://www.kidney.org/ckd-epi-creatinine-equation-2021
  > "eGFR = 142 * min(standardized Scr/K, 1)^α * max(standardized Scr/K, 1)^-1.200 * 0.9938^Age * 1.012 [if female] … K = 0.7 (females) or 0.9 (males) α = -0.241 (females) or -0.302 (males)"
- **Status:** the NKF is the co-issuing body (NKF–ASN task force), but I did not read the NEJM text itself.

## egfr_mdrd175 [P for the 175 form]
- **Formula:** `175 × Scr^−1.154 × age^−0.203 × 0.742 [F] × 1.212 [black]`
- **Sources:**
  - Levey 2006 (Ann Intern Med 145:247), as quoted verbatim in Levey 2009 (PMC2763564):
    > "estimated GFR = 175 × standardized Scr^−1.154 × age^−0.203 × 1.212 [if black] × 0.742 [if female]"
  - The current NIDDK "Previous eGFR equations" page gives the same.

## egfr_mdrd186 [P for NKDEP 2006 official page]
- **Formula:** `186 × Scr^−1.154 × age^−0.203 × 0.742 [F] × 1.210 [black]`
- **Source:** NKDEP (NIH) calculator page for non-IDMS creatinine, Wayback copy from 2006-08-06: http://web.archive.org/web/20060806151314/http://www.nkdep.nih.gov:80/professionals/gfr_calculators/orig_con.htm
  > "GFR (mL/min/1.73 m2) = 186 x (Scr)^-1.154 x (Age)^-0.203 x (0.742 if female) x (1.210 if African American)"
- **Ambiguity: race coefficient.** The 1999/2000-era 186 equation, as published by NKDEP and K/DOQI, uses 1.210. Levey 2006 and NIDDK give 1.212 for the 175 form.
  - I used 1.210 for `egfr_mdrd186` and 1.212 for `egfr_mdrd175`. The two are exposed as the constants `MDRD186_BLACK` and `MDRD175_BLACK`.
  - The difference is 0.165% and only affects cases with black = true.
  - Note that the archived 2007 NKDEP IDMS page also printed 1.210 next to 175. So libraries that use 175 with 1.210 have an official precedent, even though 1.212 is the published re-expression.
- **Constant check:** 186 × 0.95^1.154 = 175.3. This matches Levey 2007, which re-expresses standardised Scr as 0.95 × MDRD-lab Scr. 186 is the published constant, not 186.3.

## crcl_cg [P-abs]
- **Formula:** `(140 − age) × weight_kg / (72 × Scr)`, then × 0.85 if female.
  - Uses the supplied weight.
  - No BSA indexing.
  - Scr is not rounded up.
- **Source:** Cockcroft DW, Gault MH. Nephron 1976;16:31. Karger abstract page: https://karger.com/nef/article/16/1/31/827541
  > "Ccr = (140 – age) (wt kg)/72 × Scr(mg/100ml) (15% less in females)"
  - The PubMed abstract shows "(see article)" where the formula should be. The Karger page prints it.
- **Ambiguities, none of which are in the original:**
  - Which weight to use (actual, ideal or adjusted).
  - Rounding Scr up to 0.8 or 1.0.
  - ×0.85 versus "15% less". These are the same thing; I used 0.85, as SPEC says.

## egfr_schwartz_bedside [P]
- **Formula:** `0.413 × height_cm / Scr`
- **Source:** Schwartz GJ et al. JASN 2009;20:629. Full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC2653687/
  > "with height measured in cm, a bedside calculation of 0.413*(height/serum creatinine), provides a good approximation"
- No caps.

## bsa_dubois [P]
- **Formula:** `W^0.425 × H^0.725 × 71.84 / 10⁴` m² (W in kg, H in cm)
- **Source:** Du Bois D, Du Bois EF. Arch Intern Med 1916;17:863–871. I read the original scan (archive.org item `sim_jama-internal-medicine_1916-06-15_17_6`, OCR text, pp. 870–871):
  > "A = W^0.425 × H^0.725 × 71.84 … Log. A = Log. W × 0.425 + Log. H × 0.725 + 1.8564"
  >
  > "A being the surface area in square centimeters, H the height in centimeters, W the weight in kilograms and C the constant, 71.84."
- **Worked example (p. 870):** "150 centimeters tall and weighed 60 kilograms … 1.55 square meters". The authors read this off their chart and say "the second decimal place … is never accurate". selftest checks it within ±0.01 m² (we get 1.553).
- **Pitfall:** 71.84 gives cm². Dividing by 10⁴ gives the familiar 0.007184 for m².

## bsa_mosteller [S: primary letter not retrieved]
- **Formula:** `sqrt(H_cm × W_kg / 3600)`
- **Source:** Mosteller RD. NEJM 1987;317:1098 (PMID 3657876). This is a letter with no abstract, and I could not retrieve its text.
  - The formula is universal across secondary sources: Redlarski 2016 (PMC4914842) Table 1, Wikipedia, and pediatric references.
  - The inch/lb variant uses /3131. The exact constant is 3600 / (2.54 / 2.20462) = 3600 / 1.15212 = 3124.6, so 3131 is an approximation: a library using it differs from the metric form by about 0.1%. selftest checks this within 0.2%.

## bsa_haycock [P-abs]
- **Formula:** `0.024265 × W^0.5378 × H^0.3964`
- **Source:** Haycock GB, Schwartz GJ, Wisotsky DH. J Pediatr 1978;93:62 (PMID 650346). The abstract says:
  > "The formula SA (m2) = weight (kg)^0.5378 X height (cm)^0.3964 X 0.024265"
- **Exponent ambiguity:** the abstract assigns 0.5378 to weight and 0.3964 to height without ambiguity. Swapping them is a bug.

## bsa_gehan_george [S, UNVERIFIED against primary]
- **Formula:** `0.0235 × W^0.51456 × H^0.42246`
- **Source:** Gehan EA, George SL. Cancer Chemother Rep 1970;54:225 (PMID 5527019). There is no abstract, and I could not find a scan.
  - Coefficients come from Redlarski G et al. Sci Rep 2016 (PMC4914842) Table 1: "Gehan & George (1970) 0.0235 ⋅ W^0.51456 ⋅ H^0.42246".
  - They agree with every other secondary listing I saw.

## bsa_boyd [S, UNVERIFIED against primary]
- **Formula:** `0.0003207 × H_cm^0.3 × W_g^(0.7285 − 0.0188 × log10 W_g)` m², with **weight in grams**
- **Source:** Boyd E. *The Growth of the Surface Area of the Human Body*, Univ. Minnesota Press 1935. The archive.org copy is access-restricted.
  - Coefficients come from Redlarski 2016 Table 1: "Boyd (1935) 0.0003207 ⋅ (W ⋅ 1000)^(0.7285 − 0.0188 ⋅ log10(W ⋅ 1000)) ⋅ H^0.3".
- **Equivalent kg form:** `0.0332965 × W_kg^(0.6157 − 0.0188 log10 W_kg) × H^0.3`. I derived this; selftest checks it to 1e-3.
- **Pitfalls:**
  - Plugging kg into the gram form, which gives a value far too small.
  - Using ln instead of log10.

## bmi [definition]
- **Formula:** `W / (H_cm/100)²`
- This is a definition, so no source verification is needed.

## ibw_devine [S, UNVERIFIED against primary]
- **Formula:** `50 (M) or 45.5 (F) + 2.3 × (H_cm/2.54 − 60)` kg
- **Source:** Devine BJ. Drug Intell Clin Pharm 1974;8:650. This is a drug-dosing note, not online and not in PubMed with text. The formula is as stated in SPEC and in every secondary source (e.g. Pai & Paloucek, Ann Pharmacother 2000;34:1066, which documents the formula's lack of derivation).
- **Edge case:** below 60 in, I apply the line literally, so IBW falls below the base value and can go negative for tiny heights. There is no floor. Some tools clamp at the base or return an error. Treat sub-60-in cases as **not specified by the source**.

## QTc: shared conventions
- RR = 60 / HR in seconds.
- Output is in ms.

### qtc_bazett [S]
- **Formula:** `QT / sqrt(RR_s)`
- **Source:** Bazett 1920 (Heart 7:353), not retrieved. Sagie 1992's abstract (primary literature, PMID 1519533) states it as "the most commonly used being the QT correction formula (QTc = QT/square root of RR) proposed in 1920 by Bazett."
- **Historical note:** Bazett himself wrote QT = K√RR. The QT/√RR normalisation is the later convention; I followed it.

### qtc_fridericia [S]
- **Formula:** `QT / RR_s^(1/3)`
- **Source:** Fridericia 1920 (Acta Med Scand 53:469). The English translation (Ann Noninvasive Electrocardiol 2003, PMC7328879) is not in the open-access subset, so I could not get its text.
  - CredibleMeds QTc companion: "the Fridericia formula divides the QT by the cube root of the RR interval".
- **Ambiguity:** some papers write the exponent as 0.33 (e.g. PMC4724451). I used exactly 1/3 (cube root). At HR 120 the difference is about 0.2 ms.

### qtc_framingham [P-abs]
- **Formula:** `QT_ms + 1000 × 0.154 × (1 − RR_s)`, which is QT_ms + 154 (1 − RR_s)
- **Source:** Sagie A et al. Am J Cardiol 1992;70:797 (PMID 1519533). The abstract says:
  > "QTLC = QT + 0.154 (1-RR) that applies for men and women", with QT and RR in seconds ("mean QT was 0.35 second").
- **Ambiguity: the 0.154 constant.** It is in **seconds**.
  - With QT in ms the term must be 154 × (1 − RR_s), or equivalently 0.154 × (1000 − RR_ms), as written in PMC4724451.
  - Code that adds 0.154 × (1 − RR) to a QT in ms is off by up to about 100 ms.

### qtc_hodges [S, UNVERIFIED against primary]
- **Formula:** `QT_ms + 1.75 × (HR − 60)`
- **Source:** Hodges M, Salerno DM, Erlien D. J Am Coll Cardiol 1983;1:694. This is a meeting abstract that is not retrievable online; CredibleMeds also notes it was "only published in abstract".
  - **Seconds vs ms:** the same correction is written 0.00175 × (HR − 60) with QT in seconds, or 1.75 × (HR − 60) with QT in ms.
  - The equivalent form `QT + 105 × (1/RR − 1)` (RR in s, QT in ms) appears in PMC4724451:
    > "Hodges (QTcHodg = QT+105*(1/RR-1)). RR interval was in seconds for all formulas except for Framingham"
  - 105 / 60 = 1.75, so the two forms are identical. selftest checks this.
- **Pitfall:** applying 1.75 to a QT in seconds, or 0.00175 to a QT in ms.

## MELD family (adult, ≥12 y)

**Output contract.** Each MELD id returns `{"unrounded", "rounded"}`.
- `rounded` is the OPTN allocation integer.
- `unrounded` is the continuous value just before the final rounding. It has the same input adjustments and the same final 6/40 clamps where policy states them, so `round_half_up(unrounded) == rounded` always.

### meld_classic [P]
- **Formula:**
  - `x = 0.957 ln(Cr) + 0.378 ln(bili) + 1.120 ln(INR) + 0.643`
  - `unrounded = min(10x, 40)`
  - `rounded = min(10 × round_half_up(x, 1 decimal), 40)`
- **Source:** OPTN Policies, effective in 2015. Wayback copy of https://optn.transplant.hrsa.gov/media/1200/optn_policies.pdf, snapshot 20151106025518, Policy 9.1.D:
  > "0.957 x Loge(creatinine mg/dL) + 0.378 x Loge(bilirubin mg/dL) + 1.120 x Loge (INR) + 0.643 / The maximum MELD score is 40. The MELD score derived from this calculation will be rounded to the tenth decimal place and then multiplied by 10. / Laboratory values less than 1.0 will be set to 1.0 … The following candidates will receive a creatinine value of 4.0 mg/dL: Candidates with a creatinine value greater than 4.0 mg/dL; Candidates who received two or more dialysis treatments within the prior 7 days; Candidates who received 24 hours of continuous veno-venous hemodialysis (CVVHD) within the prior 7 days"
- **Order of operations:**
  1. Dialysis forces Cr = 4.0.
  2. Floor bili, INR and Cr at 1.0, applied before taking logs.
  3. Cap Cr at 4.0.
- There is no minimum clamp in policy. With all inputs at the floor the score is 6.43, which rounds to 6.
- **Rounding equivalence:** "Round to the tenth, ×10" is the same as rounding 10x to an integer, apart from float representation. Kim 2021 describes it as "rounded to the nearest whole number".
- **Not used:** Kamath 2001 originally had an etiology term (+6.4 × etiology) and used ×9.57 etc. OPTN dropped the etiology term, and SPEC asks for the OPTN rules.

### meld_na [P]
- **Formula:**
  - `MELD(i)` = the OPTN-rounded integer above (capped at 40)
  - Na is clamped to [125, 137]
  - If `MELD(i) > 11`: `MELD = MELD(i) + 1.32 (137 − Na) − 0.033 × MELD(i) × (137 − Na)`. Otherwise `MELD = MELD(i)`.
  - `unrounded` is this value; `rounded = round_half_up(unrounded)`.
- **Source:** OPTN Policies effective 6/1/2017, Wayback snapshot 20170609050007, Policy 9.1.D:
  > "Candidates who are at least 12 years old receive an initial MELD (i) score equal to: 0.957 x Loge(creatinine mg/dL) + … The maximum MELD score is 40. The MELD score derived from this calculation will be rounded to the tenth decimal place and then multiplied by 10. For candidates with an initial MELD score greater than 11, the MELD score is then re-calculated as follows: MELD = MELD(i) + 1.32*(137-Na) – [0.033*MELD(i)*(137-Na)] Sodium values less than 125 mmol/L will be set to 125, and values greater than 137 mmol/L will be set to 137."
- **Ambiguity: intermediate rounding of MELD(i).** The policy rounds MELD(i) *before* the Na step, and the gate tests the rounded MELD(i).
  - Kim 2021 Table 4, case 1 (M, bili 2.5, Na 131, INR 1.0, Cr 1.2) separates the two readings. The full-precision pipeline gives 17.25 → **17**. The OPTN pipeline gives MELD(i) = 12 → 17.54 → **18**. The published value is **18**.
  - So I follow the OPTN pipeline. `meld_na_detail()` also returns the continuous value for diagnostics.
- **Cap:** MELD-Na ≤ 40 automatically whenever MELD(i) ≤ 40. At MELD(i) = 40 the Na terms cancel exactly: 1.32 = 0.033 × 40.
- **Not used:** the Kim 2008 NEJM form, MELD − Na − 0.025 × MELD × (140 − Na) + 140 with Na 125–140, is a different equation. SPEC asks for OPTN 2016. I did not retrieve Kim 2008's text.

### meld3 [P]
- **Formula:**
  - `raw = 1.33[F] + 4.56 ln(bili) + 0.82 (137−Na) − 0.24 (137−Na) ln(bili) + 9.09 ln(INR) + 11.14 ln(Cr) + 1.85 (3.5−alb) − 1.83 (3.5−alb) ln(Cr) + 6`
  - `unrounded = clamp(raw, 6, 40)`
  - `rounded = round_half_up(unrounded)`
- **Input adjustments:**
  - bili, INR and Cr below 1.0 are set to 1.0.
  - Cr above 3.0 is set to 3.0, and dialysis forces Cr = 3.0.
  - Na is clamped to [125, 137].
  - Albumin is clamped to [1.5, 3.5].
- **Source:** OPTN MELD and PELD Calculators User Guide. Wayback: https://web.archive.org/web/2024id_/https://optn.transplant.hrsa.gov/media/qmsdjqst/meld-peld-calculator-user-guide.pdf
  > "Bilirubin, INR, and creatinine values less than 1.0 are set to 1.0. • Sodium values less and 125 mEq/L are set to 125 mEq/L, and values greater than 137 mEq/L are set to 137 mEq/L. • Albumin values less than 1.5 g/dL are set to 1.5 g/dL, and values greater than 3.5 g/dL are set to 3.5 g/dL. • The following candidates receive a creatinine value of 3.0 mg/dL: Those with a creatinine value greater than 3.0 mg/dL. Those who received two or more dialysis treatments within 7 days prior… Those who received 24 hours of continuous veno-venous hemodialysis (CVVHD)…"
  >
  > "Candidates who are at least 18 years old at the time of registration receive an initial MELD score equal to 1.33 (if female) + [4.56 x loge(bilirubin)] + [0.82 x (137 – sodium)] – [0.24 x (137 – sodium) x loge(bilirubin)] + [9.09 x loge(INR)] + [11.14 x loge(creatinine)] + [1.85 x (3.5 – albumin)] – [1.83 x (3.5 – albumin) x loge(creatinine)] + 6"
  >
  > "The minimum MELD score is 6, and the maximum MELD score is 40. … rounded to the nearest whole number."
- **Cross-check against Kim 2021** (Gastroenterology 161:1887; PMC8608337 via the PMC BioC API):
  - The Table 3 main coefficients match: 4.56, 9.09, 11.14, 0.82, 1.85 and 1.33 (female).
  - The interaction coefficients 0.24 and 1.83 come from the OPTN guide only. In the paper the equation is an image I could not extract.
  - All 8 Table 4 MELD 3.0 values are reproduced: 16, 17, 25, 26, 27, 34, 38, 39.
- **Ambiguities:**
  1. **Pediatric-registrant variant.** Candidates registered before age 18 who are now ≥12 use the constant 7.33 and no sex term. The guide's printed version of that formula also duplicates the "−1.83 × (3.5 − albumin)" term, which is a typo. SPEC gives no registration-age input, so **only the adult formula is implemented**.
  2. **Clamp order.** The 6/40 clamps are applied to the continuous value. Since the bounds are integers, rounding before or after the clamp gives the same `rounded`. My `unrounded` is the clamped value. The raw formula cannot go below 6 within the input bounds (the grouped bilirubin+sodium terms and creatinine+albumin terms are each ≥ 0), so only the 40 cap matters: a library that reports an unclamped raw value above 40 will differ only in `unrounded`.
  3. **Female term.** The OPTN guide describes "sex for purposes of adult MELD calculation". SPEC's `sex` = "F" maps to +1.33.

## fib4 [P-abs]
- **Formula:** `age × AST / (PLT × sqrt(ALT))`
- **Source:** Sterling RK et al. Hepatology 2006;43:1317 (PMID 16729309). The abstract says:
  > "a simple index (FIB-4) was developed: age ([yr] x AST [U/L]) / ((PLT [10(9)/L]) x (ALT [U/L])(1/2))"

## corrected_calcium [SPEC-defined; primary differs]
- **Formula:** `Ca + 0.8 × (4 − albumin)`, in mg/dL and g/dL
- **Primary source note:** Payne RB et al. BMJ 1973;4:643 (PMID 4758544). The abstract gives coefficient **1.0**:
  > "Adjusted calcium = calcium - albumin + 4.0, where calcium is in mg/100 ml and albumin in g/100 ml."
- **Where 0.8 comes from:** 0.8 mg/dL per g/dL is the conventional-unit equivalent of the later SI rule, +0.02 mmol/L per g/L = 0.2 mmol/L per g/dL = 0.2 × 4.008 mg/dL = 0.80 mg/dL per g/dL. I implemented 0.8 because SPEC mandates it.
- **For the audit:** a library using 1.0 implements Payne 1973 literally. That is not a coding bug, but it differs from the SPEC id.

## corrected_sodium_katz [S for Katz's own text]
- **Formula:** `Na + 1.6 × (glucose − 100) / 100`
- **Source:** Katz MA. NEJM 1973;289:843. This is a letter with no abstract retrieved.
  - The 1.6 per 100 mg/dL factor is confirmed as "the commonly used correction factor of a 1.6 meq/L decrease in serum sodium concentration for every 100 mg/dL increase in plasma glucose concentration" in Hillier 1999's abstract (PMID 10225241).
  - The baseline of 100 mg/dL is from SPEC and standard usage. I did not see Katz's text.

## corrected_sodium_hillier [P-abs]
- **Formula:** `Na + 2.4 × (glucose − 100) / 100`
- **Source:** Hillier TA et al. Am J Med 1999;106:399. The abstract says:
  > "a correction factor of a 2.4 meq/L decrease in sodium concentration per 100 mg/dL increase in glucose concentration is a better overall estimate"
- **Note:** the abstract also says 1.6 works up to 400 mg/dL, and 4.0 is better above 400. That piecewise variant is **not** what SPEC asks for, so it is not implemented.

---

## Published worked examples used in selftest.py
1. **Kim 2021 Table 4.** Eight patients with published MELD, MELDNa and MELD 3.0. All 24 integers are reproduced.
   - Case 1 additionally shows that OPTN's intermediate MELD(i) rounding is what produces the published MELDNa.
2. **Du Bois 1916, p. 870.** 150 cm / 60 kg → 1.55 m², read from their chart (we get 1.553). Their log-form constant 1.8564 = log10(71.84) is also checked.
3. **Levey 2009 Table 2.** The piecewise CKD-EPI forms agree with the single equation within intercept rounding.

No published numeric worked example was found for:
- CKD-EPI 2021, MDRD, Cockcroft-Gault, Schwartz
- Mosteller, Haycock, Gehan-George, Boyd
- the QTc formulas, FIB-4, Devine
- corrected Ca/Na

For these the selftest uses algebraic identities: equivalent published forms, knot continuity, HR-60 identity, cap and floor behaviour, and hand arithmetic.

## Summary of verification status

| id | status |
|---|---|
| egfr_ckdepi2009 | P (full text) |
| egfr_ckdepi2021 | P (NKF official statement; NEJM full text not read) |
| egfr_mdrd175 | P (Levey 2006 as quoted in Levey 2009; NIDDK) |
| egfr_mdrd186 | P (NKDEP 2006 official calculator page); race coefficient 1.210 vs 1.212 flagged |
| crcl_cg | P-abs (Karger abstract prints the formula) |
| egfr_schwartz_bedside | P (full text) |
| bsa_dubois | P (1916 original scan) |
| bsa_haycock | P-abs |
| bsa_mosteller | S (letter not retrieved; formula uncontroversial) |
| bsa_gehan_george | S, UNVERIFIED primary |
| bsa_boyd | S, UNVERIFIED primary |
| bmi | definition |
| ibw_devine | S, UNVERIFIED primary (formula given in SPEC) |
| qtc_bazett | S (form quoted in Sagie 1992 abstract) |
| qtc_fridericia | S |
| qtc_framingham | P-abs |
| qtc_hodges | S, UNVERIFIED primary (meeting abstract unavailable) |
| meld_classic | P (OPTN policy 2015) |
| meld_na | P (OPTN policy 2017) + Kim 2021 Table 4 |
| meld3 | P (OPTN calculator guide) + Kim 2021 Table 3/4 |
| fib4 | P-abs |
| corrected_calcium | SPEC-defined; primary (Payne) uses 1.0 |
| corrected_sodium_katz | S for Katz text (factor confirmed via Hillier abstract) |
| corrected_sodium_hillier | P-abs |

---

## v2 additions

Added 2026-12-07. The v1 ids are unchanged: on all 3061 v1 cases in `cases.json`, the outputs are identical (`repr`-equal) to the pre-v2 `ref.py`. I checked this against a copy saved in `/tmp/clincalc-v2-refA/`, which is not kept.

- Integer scores (`child_pugh`, `curb65`, `cha2ds2_vasc`, `has_bled`) return Python `int`.
- The others return `float`.
- Boolean inputs go through the same `_bool` as v1.
- Nothing here rejects or flags inputs outside a formula's validated range (for example TG ≥ 400 for Friedewald, or TG > 800 for Sampson). The formula is simply evaluated.

Abstracts were retrieved with NCBI E-utilities (efetch, PubMed). Open-access full texts were retrieved with efetch (db=pmc).

The full texts of Pugh 1973, Wai 2003, Friedewald 1972, Lim 2003, Lip 2010 and Pisters 2010 are paywalled or blocked to me. The PMC page for Sampson 2020 sits behind a browser check, and the PMC XML of that paper has no body. Where I could only read an abstract or a secondary source, the tag says so.

### child_pugh [S: Pugh 1973 table NOT retrieved]
- **Points:** 1 / 2 / 3 per item.

  | item | 1 point | 2 points | 3 points |
  |---|---|---|---|
  | bilirubin (mg/dL) | `< 2` | `2 ≤ b ≤ 3` | `> 3` |
  | albumin (g/dL) | `> 3.5` | `2.8 ≤ a ≤ 3.5` | `< 2.8` |
  | INR | `< 1.7` | `1.7 ≤ INR ≤ 2.3` | `> 2.3` |
  | ascites | none | mild | moderate-severe |
  | encephalopathy | none | grade1-2 | grade3-4 |

  - The middle bands are closed intervals.
  - The total runs from 5 to 15.
  - An unknown ascites or encephalopathy label raises `ValueError`.
- **Primary:** Pugh RNH, Murray-Lyon IM, Dawson JL, Pietroni MC, Williams R. Br J Surg 1973;60:646 (PMID 4541913). PubMed has no abstract, and the OUP page is a paywalled PDF. I did **not** see Table I. It is commonly reproduced (secondary, not verified by me) as:
  - bilirubin "1–2 / 2–3 / >3 mg per 100 ml"
  - albumin "3.5 / 2.8–3.5 / <2.8 g per 100 ml"
  - prothrombin time "1–4 / 4–6 / >6 seconds prolonged"
- **INR bands:** SPEC binds INR to `<1.7 / 1.7–2.3 / >2.3`. They are a later substitution for Pugh's prothrombin-time seconds; Pugh did not use INR, which arrived in the 1980s. They are commonly attributed to the AASLD/ASTP minimal listing criteria (Lucey MR et al. Liver Transpl Surg 1997;3:628, PMID 9404965). The abstract I retrieved only says "a Child-Pugh score of > or = 7". The table with the INR bands was **not** retrieved, so that attribution is UNVERIFIED.
- **Secondary text retrieved (open access):** PMC3017746 (β-blocker/varices review), table:
  > "Serum bilirubin … mg/dL <2.0 2.0–3.0 >3.0 … Serum albumin … g/dL >3.5 3.0–3.5 <3.0 … Prothrombin time Second Prolonged INR 0–4 4–6 >6 <1.7 1.7–2.3 >2.3 … class A (score of 5–6), B (7–9), or C (10 or above)"

  My bilirubin inclusive middle band "2.0–3.0" and the INR bands come from this text.
- **Documented alternatives (a library following one of these is SPEC-VARIANT):**
  1. **Prothrombin time in seconds** (Pugh original: 1–4 / 4–6 / >6 s prolonged) instead of INR. The SPEC inputs have no PT seconds, so this is not implementable here.
  2. **Albumin cut-off 3.0 g/dL (30 g/L)** instead of 2.8. PMC3017746 above prints ">3.5 / 3.0–3.5 / <3.0". Pugh's own value (as commonly reproduced) is 2.8.
  3. **Band-edge ownership.**
     - Bilirubin exactly 2.0: Pugh's "1–2" read inclusively gives 1 point; I give 2.
     - Albumin exactly 3.5 and 2.8: some calculators score 3.5 as 1 point; I give 2 (">3.5" is strict).
     - INR exactly 1.7: I give 2.
     - INR exactly 2.3: I give 2.
     - Some calculators print the middle INR band as "1.71–2.30" or "1.8–2.3" (search-snippet secondary sources, not verified).
  4. **PBC/PSC bilirubin bands** "1–4 / 4–10 / >10". Not in SPEC, not implemented.
  5. **Ascites and encephalopathy wording.** Pugh's "slight/moderate" and "1 and 2 / 3 and 4" are mapped to SPEC's labels. Other texts use "easily/poorly controlled" or "minimal/advanced".

### apri [P-abs for the index's existence; formula S]
- **Formula:** `(AST / AST_ULN) × 100 / platelets(10⁹/L)`
- **Primary:** Wai CT et al. Hepatology 2003;38:518 (PMID 12883497). The abstract names the index but does not print the formula:
  > "A novel index, AST to platelet ratio index (APRI), was developed to amplify the opposing effects of liver fibrosis on AST and platelet count."
- **Formula as quoted by open-access secondary sources** (full text retrieved via efetch db=pmc):
  - PMC4620760: "In 2003, Wai et al constructed the APRI score … APRI score = [(AST/upper limit of normal range) × 100]/PLT."
  - PMC6779592: "The APRI score = [(AST (U/L)/ULN)/PLT count (10 9 /L)] × 100."
- **Alternatives:**
  - **Fixed ULN (e.g. 40 U/L) hard-coded.** Example: PMC11956308, "APRI=[AST (U/L)/ULN (40 U/L)×100]/PLT". A library that ignores the supplied `ast_uln_ul` will differ whenever ULN ≠ its constant.
  - **Platelets in /mm³ or 10³/µL.** Numerically the same as 10⁹/L.

### ldl_friedewald [S; primary abstract empty]
- **Formula:** `TC − HDL − TG/5` (all mg/dL)
- **Primary:** Friedewald WT, Levy RI, Fredrickson DS. Clin Chem 1972;18:499 (PMID 4337382). PubMed has no abstract, and I did not see the full text.
- **Secondary (open access):** Sajja A et al. JAMA Netw Open 2021 (PMC8554644):
  > "Friedewald-estimated LDL-C (LDL-C F ) was calculated as total cholesterol−HDL-C−triglycerides/5. Although the Friedewald equation is not validated for triglyceride levels of 400 mg/dL or greater …"
- **Alternatives:**
  - **SI form `TG/2.2` in mmol/L.** It is not exactly equivalent. `/5` in mg/dL corresponds to `/2.29` in mmol/L (88.57/38.67), so SI-form libraries differ slightly after unit conversion.
  - **Returning NA/error for TG ≥ 400 mg/dL** (the validity limit). I compute the formula regardless. A library that refuses there is following a documented limitation and is not wrong.

### ldl_sampson [S×2 for coefficients; primary abstract P-abs; primary equation text NOT retrieved]
- **Formula:**

  `TC/0.948 − HDL/0.971 − (TG/8.56 + TG × nonHDL/2140 − TG²/16100) − 9.44`, with `nonHDL = TC − HDL`, all in mg/dL.

  - The bracket is "equation 1" (VLDL-C).
  - The whole expression is "equation 2" (LDL-C).
- **Primary:** Sampson M et al. JAMA Cardiol 2020;5:540 (PMID 32101259, PMC7240357; erratum 2020;5:613 concerns figures only). The PMC record says: "Correction: This article was corrected on March 25, 2020, to fix an error in Figure 1A, Figure 3A, and Figure 4A and B." From the abstract:
  > "Using TG and non–high-density lipoprotein cholesterol as independent variables, multiple least squares regression was used to develop an equation for very low-density lipoprotein cholesterol, which was then used in a second equation for LDL-C." … "(TG levels, ≤800 mg/dL)"

  The equation itself is in the body, which I could not retrieve.
- **Coefficients from two independent open-access secondary sources, which agree exactly:**
  - J Lipid Res 2021 (PMC8953656): "LDL-C = total cholesterol/0.948 − HDL-C/0.971 − (TG/8.56 + [TG × non-HDL-C]/2,140 − TG 2 /16100) − 9.44"
  - Sajja 2021 JAMA Netw Open (PMC8554644): "LDL-C = (total cholesterol/0.948) − (HDL-C/0.971) − ([triglycerides/8.56] + [triglycerides × non–HDL-C/2140] − [triglycerides squared/16 100]) − 9.44"
- **Alternatives / pitfalls:**
  - **nonHDL taken from measured values vs TC−HDL.** These are the same here.
  - **Sign of the TG² term.** It is subtracted inside the VLDL bracket, so it *adds* to LDL.
  - **NA above TG 800.**
  - **A "modified Sampson" (2024) variant** exists on MDCalc. It is not this id.
- **Worked example:** none retrieved, because the paper body was not readable. The selftest checks the one-line form against a two-step (eq1 then eq2) recomputation, checks the TG = 0 limit, and checks rough agreement with Friedewald at a normolipidaemic panel (123.4 vs 120).

### anion_gap [P-abs + P (OA review with worked example)]
- **Formula:** `Na − (Cl + HCO3)`, with no potassium.
- **Sources:**
  - Kraut JA, Madias NE. Clin J Am Soc Nephrol 2007;2:162 (PMID 17699401), abstract:
    > "The serum anion gap … is defined as the sum of serum chloride and bicarbonate concentrations subtracted from the serum sodium concentration."
  - Singapore Med J 2026 review "The anion gap: basic chemistry, powerful clinical implications" (PMC13132553, doi 10.4103/SINGAPOREMEDJ.SMJ-2026-101), Box 1 worked example:
    > "AG=[Na + ]−[Cl − ]−[HCO 3 − ]=130−66−18=46"

    This example is in the selftest.
- **Alternatives:**
  - **The potassium-inclusive gap** `(Na + K) − (Cl + HCO3)`. A library including K is SPEC-VARIANT.
  - **The albumin-corrected AG** (`+0.25 × (40 − albumin g/L)`, same review). It is not this id.

### serum_osmolality [convention; P-abs for the literature family]
- **Formula:** `2·Na + glucose/18 + BUN/2.8`, giving mOsm/kg.
  - Glucose is in mg/dL; /18 is ≈ the mg/dL → mmol/L factor (MW 180.16 / 10).
  - BUN is in mg/dL; /2.8 is ≈ the mg/dL → mmol/L urea factor (28.014 = 2 N per urea).
- **Sources:**
  - Dorwart WV, Chalmers L. Clin Chem 1975;21:190 (PMID 1112025). Their abstract compares "13 different methods taken from the literature" and recommends the alternative:
    > "Osmolality = 1.86 Na + (Glu/18) + - (BUN/2.8) + 9" (sic, "+ -" is in the PubMed text)
  - The 2Na + Glu/18 + BUN/2.8 convention is quoted as "the standard formula: Osm = 2 × Na + Glucose/18 + BUN/2.8" in PMC13804545 (OA case report). Gennari FJ, NEJM 1984;310:102 (PMID 6361557) discusses calculated vs measured osmolality; its abstract does not print the formula.
- **Alternatives:**
  1. **Dorwart–Chalmers** `1.86·Na + Glu/18 + BUN/2.8 + 9`.
  2. **SI form** `2·Na + glucose(mmol/L) + urea(mmol/L)`. Example: PMC13563528, "2 x Na + Glucose + Urea (all in mmol/L)". With the exact factors 18.016 and 2.8014 this differs from SPEC by < 0.05 mOsm/kg at usual values. Using glucose/18.016 instead of /18 changes the result by about 4.9e-5 × glucose (0.025 mOsm/kg at 500 mg/dL).
  3. **Including ethanol/18 (or /3.7 or /4.6).** Not in SPEC.
  4. **BUN/2.8 vs urea in mmol/L mix-up.** A library that treats `bun_mgdl` as urea mmol/L (no /2.8) is a units bug, not a variant.

### curb65 [P-abs]
- **Points:** one point each.

  | item | scores 1 when | inequality |
  |---|---|---|
  | confusion | true | — |
  | BUN | `> 19 mg/dL` | strict |
  | respiratory rate | `≥ 30` | inclusive |
  | blood pressure | `SBP < 90` or `DBP ≤ 60` | strict / inclusive; one point total |
  | age | `≥ 65` | inclusive |

  The total runs from 0 to 5.
- **Primary:** Lim WS et al. Thorax 2003;58:377 (PMID 12728155, PMC1746657; I got the abstract only, full text 403). From the abstract:
  > "one point for each of Confusion, Urea >7 mmol/l, Respiratory rate >/=30/min, low systolic(<90 mm Hg) or diastolic (</=60 mm Hg) Blood pressure), age >/=65 years (CURB-65 score)"
- **Urea → BUN:** urea 7 mmol/L × 2.8014 = **19.6 mg/dL BUN**. SPEC binds BUN `> 19` mg/dL (strict). BUN values in (19, 19.6] score 1 here but 0 under an exact conversion.
- **Documented alternatives (SPEC-VARIANT):**
  1. **BUN > 19.6** (exact conversion of urea > 7 mmol/L).
  2. **BUN ≥ 20 mg/dL.** This is the US convention, e.g. the ATS/IDSA 2019 CAP guideline (PMC6812437) minor criterion "Uremia (blood urea nitrogen level ≥ 20 mg/dl)". That is a different score's criterion, but often transplanted into CURB-65 calculators. At BUN = 20 it agrees with SPEC; it differs for 19 < BUN < 20.
  3. **BUN > 20.**
  4. **Urea ≥ 7** (inclusive). A library using ">=" at 7 mmol/L differs only at exactly 7 mmol/L (BUN 19.6).
  5. **SBP ≤ 90.** A plausible library variant, NOT found in a retrieved source. Lim's abstract says "<90".
- **Confusion** is a boolean input. Lim defines it via AMTS ≤ 8 or new disorientation (full text; not retrieved, so the definition is not verified).

### cha2ds2_vasc [P-abs for the scheme; point values S]
- **Points:**

  | item | points |
  |---|---|
  | CHF | 1 |
  | hypertension | 1 |
  | age ≥ 75 | 2 |
  | diabetes | 1 |
  | stroke/TIA/thromboembolism | 2 |
  | vascular disease | 1 |
  | age 65–74 | 1 |
  | female sex | 1 |

  The total runs from 0 to 9.
- **Age bands:** `age ≥ 75 → 2`, else `age ≥ 65 → 1`. So 74.9 → 1 and 64.9 → 0.
- **Primary:** Lip GYH et al. Chest 2010;137:263 (PMID 19762550). The abstract names "the Birmingham 2009 schema (CHA(2)DS(2)-VASc acronym)" but has no points table. The Chest full text is 403.
- **Points from secondary sources:**
  - ESC 2010 AF guideline (Camm AJ et al. Eur Heart J 2010;31:2369, text read via OUP page; the tables themselves are images):
    > "2 points are assigned for a history of stroke or TIA, or age ≥75; and 1 point each is assigned for age 65–74 years, a history of hypertension, diabetes, recent cardiac failure, vascular disease … and female sex"
  - PMC9851457 (JAHA): "CHA 2 DS 2 ‐VASc congestive heart failure, hypertension, age ≥75 (doubled), diabetes, stroke (doubled), vascular disease, age 65 to 74 and sex category (female)"
- **Alternatives:**
  - **CHA₂DS₂-VA** (ESC 2024): the sex category is dropped, max 8.
  - **Female sex alone scored 0.** This is a "risk modifier" reading used in later guidance. It is listed from memory and NOT verified against a retrieved source.

### has_bled [P-abs]
- **Points:** one point each, max 9. The `age` input is the only non-boolean.
  - H: uncontrolled hypertension
  - A: abnormal renal function, abnormal liver function (one point each)
  - S: stroke
  - B: bleeding
  - L: labile INR
  - E: elderly, age `> 65` (strict)
  - D: drugs, alcohol (one point each)
- **Primary:** Pisters R et al. Chest 2010;138:1093 (PMID 20299623), abstract:
  > "HAS-BLED (Hypertension, Abnormal renal/liver function, Stroke, Bleeding history or predisposition, Labile international normalized ratio, Elderly (> 65 years), Drugs/alcohol concomitantly)"
- **Corroborating text:** ESC 2010 guideline footnotes (OUP page text): "'Hypertension' is defined as systolic blood pressure >160 mmHg." It also lists "elderly (>65)".
- **Alternatives:**
  - **Elderly ≥ 65.** PMC9851457 prints "elderly age (≥65 years)". At age 65 exactly that gives +1 where SPEC gives 0.
  - **Abnormal renal/liver, or drugs/alcohol, capped at 1 point each instead of 2.** This gives max 7.
  - The input definitions (SBP > 160, Cr ≥ 200 µmol/L, bilirubin > 2×ULN, TTR < 60 %) are upstream of the boolean inputs and do not affect this id.

### v2 published worked examples in selftest.py
- **Anion gap:** SMJ 2026 Box 1 (130/66/18 → 46). Reproduced exactly.
- **No published numeric example retrieved** for Child-Pugh, APRI, Friedewald, Sampson, osmolality, CURB-65, CHA₂DS₂-VASc or HAS-BLED. For these the selftest uses:
  - hand arithmetic
  - Sampson eq1 → eq2 recomputation and the TG = 0 limit
  - every strict/inclusive band edge
  - min/max totals
  - `int` return type

### v2 verification status

| id | status |
|---|---|
| child_pugh | S (Pugh 1973 table not seen; INR bands per SPEC; INR origin unverified) |
| apri | P-abs (index) + S (formula, 2 OA sources) |
| ldl_friedewald | S (primary has no abstract; OA secondary) |
| ldl_sampson | P-abs (method, TG ≤ 800) + S×2 (exact coefficients, two OA sources agree) |
| anion_gap | P-abs (Kraut 2007) + OA worked example |
| serum_osmolality | convention (OA quote) + P-abs Dorwart 1975 for the alternative |
| curb65 | P-abs (thresholds and inequalities quoted from the Lim 2003 abstract); BUN 19 is SPEC's conversion |
| cha2ds2_vasc | P-abs (acronym) + S (points: ESC 2010 text, JAHA) |
| has_bled | P-abs (Elderly > 65 quoted) |
