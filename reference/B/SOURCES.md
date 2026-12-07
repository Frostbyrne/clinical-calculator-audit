# Reference B: sources, constants, and choices

These are the sources behind `ref.py` in this directory. It covers all 24 SPEC ids, and `selftest.py` passes 99 of 99 checks.

**Status tags:**
- **[P]** I checked the exact formula and constants this session against the primary source text: the original paper, the official document, or the authors' own abstract.
- **[P-abs]** As [P], but checked only against the primary abstract. That abstract prints the formula.
- **[S]** I could not get the primary text, so the value rests on secondary sources, which are named. Treat it as **UNVERIFIED-primary**.

**Where the copies came from:**
- PMC full texts were fetched as HTML.
- PubMed abstracts came through NCBI E-utilities efetch.
- OPTN documents came from Wayback copies.
- The 1916 and 1920 journal scans are public-domain Internet Archive OCR. The quotes from them below are OCR text, with obvious OCR glyph errors corrected.

**General conventions:**
- **No validation beyond the formula.** The code applies no clinical validity ranges, such as age 18+ or TG < 400. It raises `ValueError` only where a log or power is undefined.
- **No rounding** except in the MELD family.
- **Rounding rule.** Where rounding is required, it rounds half up using `decimal.ROUND_HALF_UP` on the float's shortest repr. Python's `round` would do banker's rounding instead.
- **Booleans.** `black` and `dialysis` default to false when absent.

---

## Kidney

### `egfr_ckdepi2009` [P]

**Formula:**
eGFR = 141 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.209 × 0.993^Age × 1.018 [F] × 1.159 [Black]
- κ = 0.7 (F) or 0.9 (M)
- α = −0.329 (F) or −0.411 (M)

**Source:** Levey AS et al., Ann Intern Med 2009;150:604-12, https://pmc.ncbi.nlm.nih.gov/articles/PMC2763564/. The paper says:
> "The CKD-EPI equation, expressed as a single equation, is GFR = 141 × min(Scr/κ, 1)^α × max(Scr/κ, 1)^-1.209 × 0.993^Age × 1.018 [if female] × 1.159 [if black], where … κ is 0.7 for females and 0.9 for males, α is -0.329 for females and -0.411 for males"

**Edge rule:** the knot is continuous, so `Scr ≤ κ` and `Scr < κ` give the same result.

**Ambiguities:**
1. **Single equation vs Table 2.** Table 2 of the paper prints a piecewise form with rounded intercepts: 144 (= 141 × 1.018), 163 (= 141 × 1.159) and 166 (= 141 × 1.018 × 1.159). Code that copies the table differs from the single equation by up to about 0.3%. `selftest` checks that the two forms agree within 0.5%. **I implement the single equation.**
2. **Age coefficient 0.993 vs 0.9929.** Inker 2021 (NEJM, Table 2, PMC8822996) reprints the 2009 equation with age coefficient **0.9929**, where Levey 2009 printed **0.993**. At age 80, 0.9929^80 / 0.993^80 = 0.992, a 0.8% difference. **I use the 0.993 that Levey 2009 printed.** A library using 0.9929 should be treated as a sourced variant, not a bug.

### `egfr_ckdepi2021` [P]

**Formula:**
eGFR = 142 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.200 × 0.9938^Age × 1.012 [F]
- κ = 0.7 (F) or 0.9 (M)
- α = −0.241 (F) or −0.302 (M)
- No race term.

**Source:** Inker LA et al., NEJM 2021;385:1737-49 (author manuscript at https://pmc.ncbi.nlm.nih.gov/articles/PMC8822996/), Table 2, row "2021 CKD-EPI creatinine (2009 CKD-EPI creatinine fit without race); eGFRcr(AS)". The row reads:
> "142 (139 to 144) | F: −0.241 …; M: −0.302 … | −1.200 … | 0.9938 … | 1.012"

The table footnote says:
> "eGFR = μ × min(Scr/κ,1)^a1 × max(Scr/κ,1)^a2 × … × c^Age × d [if female] … κ is 0.7 for female participants and 0.9 for male participants"

### `egfr_mdrd175` [P-abs]

**Formula:**
eGFR = 175 × Scr^−1.154 × Age^−0.203 × 0.742 [F] × 1.212 [Black]

**Source:** Levey AS et al., Clin Chem 2007;53:766-72 (PMID 17332152). The abstract says:
> "standardized S(cr) = 0.95 x original MDRD Study S(cr). The reexpressed 4-variable MDRD Study equation for S(cr) (mg/dL) is GFR = 175 x standardized S(cr)^(-1.154) x age^(-0.203) x 1.212 (if black) x 0.742 (if female)"

The same equation is quoted in full text in Levey 2009 (PMC2763564):
> "estimated GFR = 175 × standardized Scr^−1.154 × age^−0.203 × 1.212 [if black] × 0.742 [if female]"

The related paper is Levey 2006 (Ann Intern Med 145:247, PMID 16908915). Its abstract does not print the equation.

### `egfr_mdrd186` [P-abs, via mirror]

**Formula:**
eGFR = 186 × Scr^−1.154 × Age^−0.203 × 0.742 [F] × 1.212 [Black]

**Source:** Levey AS, Greene T, Kusek JW, Beck GJ, "A simplified equation to predict glomerular filtration rate from serum creatinine", J Am Soc Nephrol 2000;11:155A, abstract A0828. I read the abstract text through the EPA HERO record at https://hero.epa.gov/hero/index.cfm/reference/details/reference_id/658418, which quotes it:
> "GFR = 186 x Pcr-1.154 x age-0.203 x 1.212 (if black) x 0.742 (if female)"

**Consistency check:** 186 × 0.95^1.154 = 175.3, which matches the 175 re-expression (tested in `selftest`).

**Ambiguities:**
- Some secondary restatements of K/DOQI 2002 print the race factor as **1.210** or **1.21** instead of 1.212. I follow the authors' abstract (1.212).
- The original 1999 paper (Ann Intern Med 130:461) is the 6-variable equation, not this one.

### `crcl_cg` [S for the constant 72]

**Formula:**
CrCl = (140 − age) × weight_kg / (72 × Scr) × 0.85 [F]

**Source:** Cockcroft DW, Gault MH, Nephron 1976;16:31-41 (PMID 1244564).
- The abstract confirms only the structure: "A formula has been developed to predict creatinine clearance (Ccr) from serum creatinine (Scr) in adult males: (see article) (15% less in females)."
- The constant 72 and the explicit ×0.85 come from the universal restatement. The NKF KDOQI CG page (kidney.org) says "15% adjustment for females estimated rather than scientifically quantified" but does not print the equation.
- **I could not access the original text.**

**Choices:**
- The weight is the supplied weight, per SPEC. The weight question (actual, ideal or adjusted) is not settled by the paper.
- No Scr floor or round-up to 1.0.
- No BSA indexing.
- Age > 140 gives a negative value, returned as-is.

### `egfr_schwartz_bedside` [P]

**Formula:**
eGFR = 0.413 × height_cm / Scr

**Source:** Schwartz GJ et al., JASN 2009;20:629-37, https://pmc.ncbi.nlm.nih.gov/articles/PMC2653687/. The abstract says:
> "with height measured in cm, a bedside calculation of 0.413*(height/serum creatinine), provides a good approximation to the estimated GFR formula."

The results section prints the same thing as "41.3[height/Scr]" with height in metres.

---

## Body size (weight in kg, height in cm, result in m²)

### `bsa_dubois` [P]

**Formula:**
BSA = 71.84 × W^0.425 × H^0.725 / 10⁴, which equals 0.007184 × W^0.425 × H^0.725.

**Source:** Du Bois D, Du Bois EF, Arch Intern Med 1916;17:863-71 (p. 871, summary). Copy: Internet Archive `sim_jama-internal-medicine_1916-06-15_17_6`. The summary says:
> "A = W^0.425 × H^0.725 × C. A being the surface area in square centimeters, H the height in centimeters, W the weight in kilograms and C the constant, 71.84."

On p. 870 the authors give it in log form: "Log. A = Log. W × 0.425 + Log. H × 0.725 + 1.8564".

**Ambiguity:** 10^1.8564 = 71.85, not 71.84. That is the authors' own rounding. **I use 71.84**, the explicit constant. The two differ by 0.01%.

**Published example** (tested): on p. 870, 150 cm and 60 kg gives "1.55 square meters". My formula gives 1.548.

### `bsa_mosteller` [S]

**Formula:**
BSA = √(H × W / 3600)

**Source:** Mosteller RD, NEJM 1987;317:1098 (letter, PMID 3657876). NEJM returned 403 and PubMed has no abstract.
- Secondary sources: PMC5313586 (Schlich et al. 2017), Table 1, "0.0167 × height^0.5 × weight^0.5". Note 1/60 = 0.01667.
- Universal restatements give √(cm × kg / 3600).
- `selftest` confirms Mosteller agrees with Gehan-George, which it is said to simplify, within 1.5% for adults.
- **UNVERIFIED-primary**, but this formula has no known competing variant except the inch/pound form (/3131).

### `bsa_haycock` [P-abs]

**Formula:**
BSA = 0.024265 × W^0.5378 × H^0.3964

**Source:** Haycock GB, Schwartz GJ, Wisotsky DH, J Pediatr 1978;93:62-6 (PMID 650346). The abstract says:
> "The formula SA (m2) = weight (kg)^0.5378 X height (cm)^0.3964 X 0.024265"

**Ambiguity (exponent swap):** this is the classic Haycock bug, where W gets 0.3964 and H gets 0.5378. The abstract is unambiguous: **weight 0.5378, height 0.3964**.

### `bsa_gehan_george` [S]

**Formula:**
BSA = 0.0235 × W^0.51456 × H^0.42246

**Source:** Gehan EA, George SL, Cancer Chemother Rep 1970;54:225-35 (PMID 5527019). I could not obtain the paper and PubMed has no abstract.
- Secondary source: PMC5313586, Table 1, "0.0235 × height^0.42246 × weight^0.51456".
- **UNVERIFIED-primary.**

### `bsa_boyd` [S]

**Formula:**
S(cm²) = 3.207 × H^0.3 × W_g^(0.7285 − 0.0188·log10 W_g), where W_g is weight in grams. In m²:
BSA = 0.0003207 × H^0.3 × (1000W)^(0.7285 − 0.0188·log10(1000W))

**Source:** Boyd E, *The Growth of the Surface Area of the Human Body*, Univ. Minnesota Press, 1935. The only scan (Internet Archive `growthofsurfacea0000boyd`) is access-restricted, so I did not read it.
- Secondary source: Redlarski et al., Sci Rep 2016;6:27966, Table 1: "0.0003207 · (W·1000)^(0.7285 − 0.0188·log10(W·1000)) · H^0.3" (W kg, H cm).

**Ambiguities:**
1. **Two different "Boyd" formulas circulate.** Schlich et al. (PMC5313586) list Boyd (1935) as **0.01787 × H^0.5 × W^0.4838**, and another review gives 0.017827 × H^0.5 × W^0.4838. At 70 kg and 170 cm this simplified form gives about 1.8 m², close to but not equal to the log form. **I implement the log form**, which Redlarski 2016 attributes to Boyd 1935 and which is the form most calculators use. Haycock 1978 compared against Boyd, but its abstract prints "Body" (an evident typo) and does not say which form it used. A library implementing the power form should be classed as a *variant*, not wrong, unless it claims the log form.
2. **Base of the log.** The log is log10, not ln.
3. **Weight units.** Weight in the exponent must be in **grams**.

### `bmi` [definition]

**Formula:**
BMI = W / (H/100)²

This is the standard Quetelet index. No primary-source check is needed.

### `ibw_devine` [S]

**Formula:**
IBW = 50 (M) or 45.5 (F) + 2.3 × (H/2.54 − 60) kg

**Source:** Devine BJ, Drug Intell Clin Pharm 1974;8:650-5. Not obtainable.
- Secondary source: Pai MP, Paloucek FP, Ann Pharmacother 2000;34:1066, "The origin of the 'ideal' body weight equations".
- The SPEC states the same constants.
- **UNVERIFIED-primary.**

**Choices:**
- 1 inch = 2.54 cm exactly.
- **No clamp below 60 in.** Below 60 in the formula is extended linearly, so IBW falls below the base. Devine defines the increment only "per inch over 5 feet", so behaviour under 152.4 cm is **ambiguous**. Libraries may clamp at the base or return an error. Cases under 152.4 cm should be scored as "ambiguous" rather than "wrong".

---

## QTc (inputs qt_ms and hr_bpm, output in ms; RR = 60/HR in seconds)

### `qtc_bazett` [P for the law]

**Formula:**
QTc = QT / √RR

**Source:** Bazett HC, Heart 1920;7:353-70, p. 370. Copy: Internet Archive `heartjournalfors07londuoft`. The paper says:
> "[the duration of systole is given] by the formula: Systole = K √cycle. The normal value for K is 0.37 for men and 0.40 for women."

QT/√RR is the later normalisation of Bazett's K. Bazett never wrote "QTc".

**Units:** RR must be in **seconds**. `selftest` checks that a subject exactly on Bazett's male norm gets 370 ms at every HR.

### `qtc_fridericia` [P for the law]

**Formula:**
QTc = QT / RR^(1/3)

**Source:** Fridericia LS, Acta Med Scand 1920;53:469-86, p. 481. Copy: Internet Archive `actamedicascandi53stocuoft`. The paper says:
> "s = 8,22 ∛p, wo s die Ventrikelelektrokardiogrammdauer, p die Pulsperiodendauer, beide in 1/100 Sekunden"

and continues: "… dem Kubikwurzel der Pulsperiodendauer proportional".

The fitted exponent was 0.3558, which Fridericia replaced with 1/3. **I use exactly 1/3.**

### `qtc_framingham` [P-abs]

**Formula:**
QTc = QT_ms + 154 × (1 − RR_s)

**Source:** Sagie A et al., Am J Cardiol 1992;70:797-801 (PMID 1519533). The abstract says:
> "QTLC = QT + 0.154 (1-RR)"

The abstract gives QT and RR in seconds ("mean QT was 0.35 second").

**Unit ambiguity:** 0.154 applies in seconds, so in ms it becomes 154 ms × (1 − RR_s). The common bug is adding 0.154 × (1 − RR) to QT in ms, which gives QTc ≈ QT.

### `qtc_hodges` [S]

**Formula:**
QTc = QT_ms + 1.75 × (HR − 60)

**Source:** Hodges M, Salerno D, Erlien D, "Bazett's QT correction reviewed: evidence that a linear QT correction for heart rate is better", J Am Coll Cardiol 1983;1:694. This is a meeting abstract that is not online.
- Secondary sources: MDCalc QTc review and PMC4380641 (PMC7485365 was seen only in a search summary). Some write it as QT + 1.75 × (60/RR − 60).
- **UNVERIFIED-primary.**

**Unit ambiguity:** with QT in seconds the coefficient is 0.00175. A library adding 1.75 × (HR − 60) to QT in seconds, or 0.00175 to QT in ms, is wrong by a factor of 1000.

---

## MELD family

Inputs are bili_mgdl, inr, scr_mgdl, na_mmol, albumin_gdl, sex and dialysis. Every MELD id returns `{"unrounded", "rounded"}`.

### `meld_classic` [P] (OPTN Policy 9.1.D, pre-2016)

**Formula:**
MELD(i) = 0.957 ln(Cr) + 0.378 ln(bili) + 1.120 ln(INR) + 0.643, then ×10.

**Source:** OPTN Policies effective 12/4/2014, §9.1.D. Wayback copy: https://web.archive.org/web/2014id_/https://optn.transplant.hrsa.gov/ContentDocuments/OPTN_Policies.pdf. The text says:
> "0.957 x Loge(creatinine mg/dL) + 0.378 x Loge(bilirubin mg/dL) + 1.120 x Loge (INR) + 0.643
> The maximum MELD score is 40. The MELD score derived from this calculation will be rounded to the tenth decimal place and then multiplied by 10.
> Laboratory values less than 1.0 will be set to 1.0 …
> The following candidates will receive a creatinine value of 4.0 mg/dL: Candidates with a creatinine value greater than 4.0 mg/dL; … two or more dialysis treatments within the prior week; … 24 hours of … CVVHD within the prior week"

Kim 2021 (PMC8608337) restates it as 9.57/3.78/11.20/6.43, which is the same equation.

**Edge rules, in order:**
1. Bilirubin, INR and Cr below 1.0 are set to 1.0 **before** taking the log.
2. Cr above 4.0 is set to 4.0.
3. Dialysis sets Cr to 4.0, regardless of the measured value.

**Outputs:**
- `unrounded` = min(10 × MELD(i), 40).
- `rounded` = min(round_half_up(MELD(i), 1 decimal) × 10, 40).

The cap at 40 is applied to **both** fields, because the policy states a maximum of 40. Kamath 2001's etiology term was dropped by UNOS and is not implemented.

### `meld_na` [P] (OPTN Policy 9.1.D, effective 1/2016–2023)

**Formula:**
MELD = MELD(i) + 1.32 × (137 − Na) − [0.033 × MELD(i) × (137 − Na)], applied only if MELD(i) > 11.

**Source:** OPTN Policies effective 1/21/2016, 11/10/2016 and 12/12/2017, §9.1.D (Wayback copies of /media/1200/optn_policies.pdf). The text says:
> "For candidates with an initial MELD score greater than 11, the MELD score is then re-calculated as follows: MELD = MELD(i) + 1.32*(137-Na) – [0.033*MELD(i)*(137-Na)]. Sodium values less than 125 mmol/L will be set to 125, and values greater than 137 mmol/L will be set to 137."

The rounding and cap sentence ("rounded to the tenth decimal place and then multiplied by 10") **precedes** the recalculation in the policy text.

**Ambiguity: rounding order.** This is the main MELD ambiguity. The policy can be read in two ways:
- **Policy-literal:** round MELD(i) to an integer on the ×10 scale, gate on it being > 11, apply the Na step to that integer, then round the result.
- **Smooth:** carry MELD(i) unrounded throughout.

**Evidence:** Kim 2021, Table 4 (PMC8608337) prints eight MELD/MELDNa pairs.
- The policy-literal order reproduces **all 8**.
- The smooth order gets 3 of 8 wrong. Case 1 (bili 2.5, INR 1.0, Cr 1.2, Na 131) gives a published MELDNa of 18. Policy-literal: 12 → 17.544 → 18. Smooth: 11.638 → 17.254 → 17.

On random inputs (bili 0.5–20, INR 0.8–4, Cr 0.5–5, Na 120–142) the two readings give different integers in about **12%** of cases.

**What I return:**
- `rounded` follows the **policy-literal** order: integer MELD(i) → gate > 11 → Na step → round half up → cap 40.
- `unrounded` = continuous 10 × MELD(i) put through the Na step with **no** intermediate rounding, capped at 40. The > 11 gate is decided on the policy-rounded MELD(i), so the branch matches the official integer. This keeps `unrounded` comparable to libraries that do not round in between. A consequence: `round(unrounded)` can differ from `rounded` (about 12% of random cases). That is intended, so score the two fields separately.

**Other readings available:** `ref.meld_na_variants()` exposes the policy, smooth and hybrid values so the comparison stage can tell which reading a library used.

**Other edge rules:**
- The cap at 40 is applied after the Na step. For MELD(i) ≥ 40 the result is ≥ 40 for any Na, so the cap order does not change any output.
- The policy gives no explicit final rounding rule for MELD-Na. Kim 2021 says "rounded to the nearest whole number", which I follow, rounding half up.
- **Not implemented:** Kim 2008's own published form, "MELDNa = MELD − Na − [0.025 × MELD × (140 − Na)] + 140" with Na bounded 125–140 (PMC4374557), is *not* the OPTN form. A library using it differs by design. Classify that as using the wrong version, not as an arithmetic error.

### `meld3` [P] (OPTN, July 2023 onward)

**Formula:**
MELD 3.0 = 1.33 [F] + 4.56 ln(bili) + 0.82 (137 − Na) − 0.24 (137 − Na) ln(bili) + 9.09 ln(INR) + 11.14 ln(Cr) + 1.85 (3.5 − alb) − 1.83 (3.5 − alb) ln(Cr) + 6

**Source:** OPTN "MELD and PELD Calculators User Guide". Wayback copy: https://web.archive.org/web/2024id_/https://optn.transplant.hrsa.gov/media/qmsdjqst/meld-peld-calculator-user-guide.pdf. The guide says:
> "unrounded values entered for the candidate will be used … Bilirubin, INR, and creatinine values less than 1.0 are set to 1.0. Sodium values less [than] 125 mEq/L are set to 125 mEq/L, and values greater than 137 mEq/L are set to 137 mEq/L. Albumin values less than 1.5 g/dL are set to 1.5 g/dL, and values greater than 3.5 g/dL are set to 3.5 g/dL. The following candidates receive a creatinine value of 3.0 mg/dL: … creatinine value greater than 3.0 mg/dL … two or more dialysis treatments within 7 days … 24 hours of … CVVHD"
>
> "1.33 (if female) + [4.56 x loge(bilirubin)] + [0.82 x (137 – sodium)] – [0.24 x (137 – sodium) x loge(bilirubin)] + [9.09 x loge(INR)] + [11.14 x loge(creatinine)] + [1.85 x (3.5 – albumin)] – [1.83 x (3.5 – albumin) x loge(creatinine)] + 6"
>
> "The minimum MELD score is 6, and the maximum MELD score is 40. … rounded to the nearest whole number."

The coefficients are identical in Kim 2021 (PMC8608337), eq. after Fig. 1, "which is rounded to the nearest integer".

**Outputs:**
- `unrounded` = raw value clamped to [6, 40].
- `rounded` = round_half_up(raw), clamped to [6, 40]. Clamping and rounding commute for integer bounds.

**Ambiguities:**
1. **Pediatric-registrant variant not implemented.** Candidates registered before 18 and now ≥ 12 use the constant 7.33 and drop the sex term. SPEC has no registration-age input, so I implement only the adult formula.
2. **Typo in the guide.** The guide's printed pediatric formula contains a **duplicated "– [1.83 x (3.5 – albumin)]" term**. A library that copied it would be wrong for the adult formula only if it reused that line.
3. **Cr cap differs by version:** 3.0 here, against 4.0 in classic MELD and MELD-Na. **Na bounds** are 125–137 in both MELD-Na and MELD 3.0.

**Published examples:** all 8 cases in Kim 2021 Table 4 are reproduced for MELD, MELDNa and MELD 3.0 (24 checks in `selftest`).

---

## Miscellaneous

### `fib4` [P-abs]

**Formula:**
FIB-4 = age × AST / (PLT × √ALT)

**Source:** Sterling RK et al., Hepatology 2006;43:1317-25 (PMID 16729309). The abstract says:
> "FIB-4 … age ([yr] x AST [U/L]) / ((PLT [10(9)/L]) x (ALT [U/L])(1/2))"

### `corrected_calcium` [SPEC form; the primary source differs]

**Formula:**
Ca + 0.8 × (4 − albumin), in mg/dL and g/dL, exactly as SPEC defines it.

**Ambiguity:** Payne RB et al., BMJ 1973;4:643-6 (PMID 4758544, PMC1587636), the usual citation, published a coefficient of **1.0**. The abstract says:
> "Adjusted calcium = calcium - albumin + 4.0, where calcium is in mg/100 ml and albumin in g/100 ml"

I did not find a primary source for 0.8. It is the widespread clinical convention. **I follow SPEC (0.8).** A library using Payne's 1.0, or a reference albumin of 4.4, is a documented variant.

**Unit conversion:** SI libraries need Ca mmol/L = mg/dL × 0.2495 and albumin g/L = 10 × g/dL. In SI the formula becomes Ca + 0.02 × (40 − alb g/L), using 0.8 × 0.2495 / 10 = 0.01996 ≈ 0.02. That rounding is a source of tiny discrepancies.

### `corrected_sodium_katz` / `corrected_sodium_hillier`

**Formulas:**
- Katz: Na + 1.6 × (glucose − 100) / 100
- Hillier: Na + 2.4 × (glucose − 100) / 100

**Sources:**
- **Katz MA**, NEJM 1973;289:843-4 (PMID 4763428). This is a letter with no abstract, and the text was not obtainable. [S]
- **Hillier TA et al.**, Am J Med 1999;106:399-403 (PMID 10225241). [P-abs] The abstract says:
  > "the commonly used correction factor of a 1.6 meq/L decrease in serum sodium concentration for every 100 mg/dL increase in plasma glucose concentration … a correction factor of a 2.4 meq/L decrease in sodium concentration per 100 mg/dL increase in glucose concentration is a better overall estimate"

  This confirms both factors, 1.6 attributed as the "commonly used" one.

**Ambiguities:**
1. **Baseline glucose of 100 mg/dL.** It is taken from SPEC and is [S], because neither abstract states a baseline.
2. **Hillier's nonlinear rule not implemented.** Hillier also says "if the glucose concentration was >400 mg/dL, a correction factor of 4.0 was better". SPEC fixes 2.4, so I do not implement the 4.0 piecewise rule.
3. **Glucose below 100.** The formulas apply linearly below 100 mg/dL, which gives a negative correction.

---

## Summary of verification status

| id | status |
|---|---|
| egfr_ckdepi2009, egfr_ckdepi2021, egfr_schwartz_bedside | [P] full text |
| egfr_mdrd175, egfr_mdrd186 | [P-abs] (186 via HERO mirror of the 2000 JASN abstract) |
| crcl_cg | [S] for the 72 constant; structure and ×0.85 [P-abs] |
| bsa_dubois | [P] 1916 original, plus worked example |
| bsa_haycock | [P-abs] |
| bsa_mosteller, bsa_gehan_george, bsa_boyd | [S] UNVERIFIED-primary (Boyd also has two competing published forms) |
| bmi | definition |
| ibw_devine | [S] UNVERIFIED-primary |
| qtc_bazett, qtc_fridericia | [P] 1920 originals (the law; the QTc normalisation is standard) |
| qtc_framingham | [P-abs] |
| qtc_hodges | [S] UNVERIFIED-primary |
| meld_classic, meld_na | [P] OPTN policy text, plus Kim 2021 Table 4 |
| meld3 | [P] OPTN user guide and Kim 2021, plus Table 4 |
| fib4 | [P-abs] |
| corrected_calcium | SPEC form; primary source (Payne) says 1.0, so it is a documented deviation |
| corrected_sodium_hillier | [P-abs] |
| corrected_sodium_katz | [S] (1.6 confirmed through the Hillier abstract; baseline 100 from SPEC) |
