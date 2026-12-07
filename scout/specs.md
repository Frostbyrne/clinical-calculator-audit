# Clinical calculators: reference specs from primary sources

Each formula has a confidence tag:
- **[V]**: I checked the formula text against the primary source or an official document fetched during this session.
- **[S]**: confirmed only from a secondary source, which is cited.
- **[M]**: from memory. I could not check it this session, so verify it before using it in an audit.

**Where the numbers come from.** Values marked "published" are printed in the source. Values marked "computed" are my own arithmetic from the cited formula, using a small script at `/tmp/clincalc-scout-refspecs/scripts/v.py`. Treat computed values as cross-checks, not authoritative test vectors.

**Not found:** a published worked example for CKD-EPI 2009 or 2021, MDRD, Cockcroft-Gault, Schwartz, BSA, QTc, FIB-4, APRI, HOMA-IR, corrected Na/Ca, anion gap, osmolality, or Child-Pugh. The NKF page for 2021 gives no example (https://www.kidney.org/ckd-epi-creatinine-equation-2021).

**Access problems:** OPTN pages at optn.transplant.hrsa.gov return a 301 redirect to an HRSA page that answers 403. I got the official MELD/PELD Calculator User Guide from a Wayback Machine copy (https://web.archive.org/web/2024id_/https://optn.transplant.hrsa.gov/media/qmsdjqst/meld-peld-calculator-user-guide.pdf). Wayback rate-limited the fetch of the 2017 OPTN policy notice.

---

## 1. eGFR CKD-EPI 2009 (creatinine) [V]
- **Source:** Levey AS et al., Ann Intern Med 2009;150:604-12. doi:10.7326/0003-4819-150-9-200905050-00006 (PMID 19414839). Full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC2763564
- **Formula:** eGFR = 141 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.209 × 0.993^Age × 1.018 [female] × 1.159 [Black]
  - κ = 0.7 for females, 0.9 for males
  - α = −0.329 for females, −0.411 for males
  - Scr in mg/dL (IDMS-standardised); result in mL/min/1.73 m²
- **Piecewise table (paper's Table 2):** uses rounded leading constants. White/other female 144, Black female 166, Black male 163, White/other male 141.
- **Computed vectors (mine):**
  - Male, 50 y, Scr 1.0 → 87.37
  - Female, 50 y, Scr 1.0 → 65.64
  - Female, 60 y, Scr 0.6 → 99.07
- **Pitfalls:**
  - The piecewise "144" is 141 × 1.018 = 143.538 rounded. The table form gives 65.85 against 65.64 from the single equation for F50/1.0. Expect differences of about 0.3% depending on which form an implementation copied, and similar drift for 166 and 163.
  - Sex-specific κ and α are often swapped.
  - µmol/L input must be divided by 88.4 first.
  - The race coefficient is still present in legacy code.
  - Some code tests the knot as Scr ≤ κ, some as Scr < κ. Both give the same value at the knot, so this is harmless.

## 2. eGFR CKD-EPI 2021 race-free (creatinine) [V]
- **Source:** Inker LA et al., NEJM 2021;385:1737-49. doi:10.1056/NEJMoa2102953 (PMID 34554658). NKF statement: https://www.kidney.org/ckd-epi-creatinine-equation-2021
- **Formula:** eGFR = 142 × min(Scr/κ,1)^α × max(Scr/κ,1)^−1.200 × 0.9938^Age × 1.012 [female]
  - κ = 0.7 for females, 0.9 for males
  - α = −0.241 for females, −0.302 for males
  - No race term
- **Computed vectors (mine):**
  - Male, 50 y, Scr 1.0 → 91.69
  - Female, 50 y, Scr 1.0 → 68.63
  - Female, 60 y, Scr 0.6 → 102.69
  - Male, 70 y, Scr 2.0 → 35.24
- **Pitfalls:**
  - Mixing in 2009 constants: 141 vs 142, 0.993 vs 0.9938, −1.209 vs −1.200, 1.018 vs 1.012.
  - Keeping a race multiplier.
  - Labelling one equation as the other.
  - The NEJM paper also contains the 2021 creatinine–cystatin C equation. I did not retrieve its coefficients here.

## 3. MDRD (4-variable) [V for 175 form; S for 186 history]
- **Sources:**
  - Original: Levey et al., Ann Intern Med 1999;130:461-70.
  - IDMS re-expression: Levey et al., Ann Intern Med 2006;145:247-54, doi:10.7326/0003-4819-145-4-200608150-00004 (PMID 16908915).
  - Formula as quoted in https://pmc.ncbi.nlm.nih.gov/articles/PMC2763564
- **IDMS-traceable form:** eGFR = 175 × Scr^−1.154 × Age^−0.203 × 0.742 [female] × 1.212 [Black]
- **Non-standardised creatinine:** the constant is 186. The 2007 Clin Chem re-expression derived standardised Scr = 0.95 × MDRD-lab Scr (secondary: Levey 2007 Clin Chem 53:766).
- **Computed vectors (mine):**
  - Male, 50 y, Scr 1.0 → 79.09 with 175, 84.07 with 186
  - Female, 60 y, Scr 1.2 → 45.82
- **Pitfalls:**
  - Using 186 with IDMS creatinine (about 6% overestimate).
  - Using the 6-variable MDRD by mistake.
  - Many labs report >60 as ">60" instead of a number.

## 4. Cockcroft-Gault CrCl [V for structure; M for the exact 72 constant]
- **Source:** Cockcroft DW, Gault MH, Nephron 1976;16:31-41. doi:10.1159/000180580 (PMID 1244564). The abstract confirms the male formula and "15% less in females"; the equation itself is shown only as "(see article)".
- **Formula:** CrCl (mL/min) = (140 − age) × weight(kg) / (72 × Scr mg/dL), × 0.85 if female
  - Not BSA-normalised
  - With Scr in µmol/L, the constant becomes 0.8136 (= 72/88.4), often written as ×1.23 in the numerator.
- **Computed vector (mine):** Male, 60 y, 72 kg, Scr 1.0 → 80; female → 68.
- **Pitfalls:**
  - Which weight to use (actual, ideal or adjusted) is not settled by the original paper.
  - Rounding low Scr up to 1.0 in older patients is a practice convention, not part of the original.
  - The original used Jaffe (non-IDMS) creatinine.
  - Reporting the result per 1.73 m².

## 5. Bedside Schwartz (2009) [V]
- **Source:** Schwartz GJ et al., JASN 2009;20:629-37. doi:10.1681/ASN.2008030287 (PMID 19158356). Full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC2653687
- **Formula:** eGFR = 0.413 × height(cm) / Scr(mg/dL)
  - Enzymatic, IDMS-traceable creatinine
  - Derived in children aged 1–16 with CKD (CKiD cohort)
- **Computed vector (mine):** 120 cm, Scr 0.5 → 99.1.
- **Pitfalls:**
  - Using the old Schwartz k values (0.33, 0.45, 0.55, 0.70) with IDMS creatinine.
  - Height entered in metres or inches.
  - Accuracy degrades at high GFR: reported unreliable above height/Scr of about 251 (inulin study, cited via search: https://serval.unil.ch/resource/serval:BIB_5EAF2802DF05.P001/REF.pdf).

## 6. Body surface area [S for coefficients; V for citations]
- **DuBois & DuBois 1916** (Arch Intern Med 17:863; not in PubMed):
  - BSA (m²) = 0.007184 × W(kg)^0.425 × H(cm)^0.725
  - Derived from n = 9.
- **Mosteller 1987** (NEJM 317:1098, doi:10.1056/NEJM198710223171717, PMID 3657876):
  - BSA = √(H cm × W kg / 3600)
  - Inch/pound variant: /3131
- **Haycock 1978** (J Pediatr 93:62-6, doi:10.1016/S0022-3476(78)80601-5, PMID 650346):
  - BSA = 0.024265 × W^0.5378 × H^0.3964
- **Secondary source for coefficients:** https://pmc.ncbi.nlm.nih.gov/articles/PMC4914842
- **Computed vector (mine):** 170 cm, 70 kg → DuBois 1.8097, Mosteller 1.8181, Haycock 1.8257.
- **Pitfalls:**
  - DuBois sometimes written with 71.84 (gives cm²).
  - W and H exponents swapped (0.425 vs 0.725).
  - Height in metres.

## 7. QTc
- **Bazett 1920 (Heart 7:353)** [M]: QTc = QT / √RR. RR in **seconds**; the result is in QT's units.
- **Fridericia 1920 (Acta Med Scand 53:469)** [M]: QTc = QT / RR^(1/3).
- **Framingham** (Sagie et al., Am J Cardiol 1992;70:797-801, doi:10.1016/0002-9149(92)90562-D, PMID 1519533) [S]:
  - QTc = QT + 0.154 × (1 − RR), all in seconds; equals QT(ms) + 154 × (1 − RR s).
  - Coefficient checked via search summary only.
- **Hodges** (Hodges, Salerno, Erlinen, JACC 1983;1:694, abstract only) [S]:
  - QTc = QT(ms) + 1.75 × (HR − 60), equivalent to QT + 105 × (1/RR − 1).
  - Secondary source: https://pmc.ncbi.nlm.nih.gov/articles/PMC4724451
- **Computed vector (mine):** QT 400 ms, HR 75 (RR 0.8 s) → Bazett 447.2, Fridericia 430.9, Framingham 430.8, Hodges 426.25.
- **Pitfalls:**
  - RR in ms inside the square or cube root (dimensionally wrong; gives about 12.6 for Bazett).
  - Framingham coefficient applied as 0.154 with QT in ms.
  - Inconsistent derivation of RR from HR (60/HR).

## 8. MELD family
**Primary/official sources:**
- Kamath 2001 Hepatology 33:464, doi:10.1053/jhep.2001.22172
- Kim 2008 NEJM 359:1018, doi:10.1056/NEJMoa0801209
- Kim 2021 Gastroenterology 161:1887, doi:10.1053/j.gastro.2021.08.050 (PMC: https://pmc.ncbi.nlm.nih.gov/articles/PMC8608337)
- OPTN MELD/PELD Calculator User Guide (archived copy above)

**MELD, OPTN pre-2016** [S]:
- MELD(i) = 0.957 ln(Cr) + 0.378 ln(bili) + 1.120 ln(INR) + 0.643, rounded to the tenth decimal place, then ×10.
- Lab values below 1.0 are set to 1.0.
- Cr is capped at 4.0. Cr is set to 4.0 if there were ≥2 dialyses in the prior week (or, per OPTN, 24 h of CVVHD).
- Maximum 40.
- Sources: clinicaltrials.gov SAP quoting OPTN Policy 9.1.D (https://cdn.clinicaltrials.gov/large-docs/76/NCT03462576/SAP_001.pdf) and CASRAI (https://casrai.org/guides/meld-score).
- Kim 2021 quotes the ×10 form with constant 6.43.
- Kamath's original also had an etiology term (+6.4 × etiology), which UNOS dropped [M].

**MELD-Na, OPTN 2016–2023** [S]:
- MELD-Na = MELD + 1.32 × (137 − Na) − 0.033 × MELD × (137 − Na)
- Na bounded to 125–137.
- Applied only if MELD(i) > 11. CASRAI says MELD(i) is rounded to one decimal before this step.
- Kim 2008's own published form differs: MELD − Na − 0.025 × MELD × (140 − Na) + 140, with Na 125–140 [M; not visible in the abstract]. Implementations mixing the two forms are a classic bug.

**MELD 3.0, current OPTN** [V, user guide text]:
- Formula: 1.33 [female] + 4.56 ln(bili) + 0.82 (137 − Na) − 0.24 (137 − Na) ln(bili) + 9.09 ln(INR) + 11.14 ln(Cr) + 1.85 (3.5 − alb) − 1.83 (3.5 − alb) ln(Cr) + 6
- Uses unrounded inputs.
- Bili, INR and Cr below 1.0 are set to 1.0.
- Na bounded to 125–137 mEq/L; albumin bounded to 1.5–3.5 g/dL.
- **Cr is set to 3.0** if Cr > 3.0, or ≥2 dialyses within 7 days before the test, or 24 h of CVVHD.
- Final score rounded to the nearest whole number, minimum 6, maximum 40.
- Candidates registered before age 18 and now ≥12: the female term is replaced by constant 7.33 (= 6 + 1.33, regardless of sex). The guide's printed version of this formula has a typographical duplicate of the "1.83 × (3.5 − albumin)" term. Flag this if code copies the guide literally.

**MELD 3.0 without albumin** (Kim 2021) [V]:
- 1.40 [female] + 4.85 ln(bili) + 0.88 (137 − Na) − 0.25 (137 − Na) ln(bili) + 9.66 ln(INR) + 10.47 ln(Cr) + 6

**Test vectors:**
- *Published:* Kim 2021 Table 4, male, bili 2.5, Na 131, INR 1.0, Cr 1.2, alb 3.8 → MELD 3.0 = 16. My computation gives 15.81, which rounds to 16.
- *Computed (mine):* female, Cr 1.9, bili 4.2, INR 1.8, Na 128, alb 2.6 → old MELD 24.58, MELD-Na 29.17 (29), MELD 3.0 31.26 (31).

**Pitfalls:**
- Cr cap of 4.0 (old) vs 3.0 (MELD 3.0).
- Missing the dialysis/CVVHD override.
- Albumin not capped at 3.5, so the (3.5 − alb) term goes negative.
- Na bounds of 125–140 vs 125–137.
- Intermediate rounding of MELD(i) in MELD-Na.
- The MELD > 11 gate for MELD-Na.
- Floors applied after taking the log instead of before.
- Banker's rounding (Python `round`, numpy) at .5.
- Missing the 6 and 40 clamps.
- Pediatric-registrant constant 7.33.

## 9. Child-Pugh [M for cut-points; V for citation]
- **Source:** Pugh RN et al., Br J Surg 1973;60:646-9. doi:10.1002/bjs.1800600817 (PMID 4541913).
- **Scoring (1/2/3 points each):**

| Item | 1 point | 2 points | 3 points |
|---|---|---|---|
| Bilirubin (mg/dL) | <2 | 2–3 | >3 |
| Albumin (g/dL) | >3.5 | 2.8–3.5 | <2.8 |
| PT prolongation (s) | <4 | 4–6 | >6 |
| Ascites | none | slight | moderate |
| Encephalopathy | none | grade 1–2 | grade 3–4 |

- **Classes:** A = 5–6, B = 7–9, C = 10–15.
- **Variants:** for PBC/PSC, bilirubin cut-points are 1–4 / 4–10 / >10. The INR cut-points <1.7 / 1.7–2.3 / >2.3 are a later adaptation, not Pugh 1973.
- **Pitfalls:**
  - Boundary inclusivity (bili = 2.0, alb = 3.5, alb = 2.8) varies between sources, and I could not verify the original's wording.
  - INR vs PT-seconds substitution.
  - µmol/L bilirubin conversions (34 and 51 µmol/L).

## 10. LDL-C
**Conversion factors** (NHANES 2017–18 documentation: https://wwwn.cdc.gov/Nchs/Data/Nhanes/Public/2017/DataFiles/P_TRIGLY.htm):
- LDL/TC/HDL mg/dL → mmol/L: × 0.02586
- TG mg/dL → mmol/L: × 0.01129
- **Pitfall:** in mmol/L, Friedewald uses TG/2.2, not TG/5.

**Friedewald** [V]:
- Source: Friedewald, Levy, Fredrickson, Clin Chem 1972;18:499-502 (PMID 4337382).
- LDL = TC − HDL − TG/5 (mg/dL). Not valid for TG ≥ 400.

**Martin-Hopkins** [V for structure; S for table sizes]:
- Source: Martin SS et al., JAMA 2013;310:2061-8. doi:10.1001/jama.2013.280532 (PMID 24240933).
- LDL = TC − HDL − TG / factor. The factor is the median TG:VLDL-C ratio from a **180-cell table** stratified by TG and non-HDL-C, published with the paper.
- ACC commentary: the grid went from about 2000 cells to 360, then to 180 (https://www.acc.org/Latest-in-Cardiology/Articles/2014/07/18/18/48/Derivation-and-Validation-of-a-Novel-Method-for-More-Accurate-Estimation-of-LDL-C).
- NHANES states it uses a **360-cell** table. Different labs and implementations may use the 180- or 360-cell version, which is a real source of discrepancies.
- Valid for TG < 400. Official free calculator: LDLcalculator.com (per https://www.hopkinsmedicine.org/news/articles/app-makes-calculating-ldl-cholesterol-easy-for-physicians).
- I did not retrieve the cell values themselves.

**Extended Martin-Hopkins** [S]:
- Source: Sajja A et al., JAMA Netw Open 2021;4:e2128817. doi:10.1001/jamanetworkopen.2021.28817 (PMID 34709388).
- Covers TG 400–799 using **240** additional strata factors (per Clin Chem 2024;70(2):392 commentary: https://dbpia.nl.go.kr/clinchem/article/70/2/392/7475067). Factors are in the supplement eTables.
- No separate "2024 extended version" was found; the 2024 item is the commentary.

**Newer: ML-simplified Martin/Hopkins** [S]:
- JAMA Cardiol, published online 15 July 2026, doi:10.1001/jamacardio.2026.2314.
- A MARS-derived single-line formula. Coefficients not retrieved.
- Coverage: https://www.eurekalert.org/news-releases/1135955

**Sampson-NIH equation 2** [V, NHANES text]:
- Source: Sampson M et al., JAMA Cardiol 2020;5:540-8. doi:10.1001/jamacardio.2020.0013 (PMID 32101259).
- LDL = TC/0.948 − HDL/0.971 − (TG/8.56 + TG × (TC − HDL)/2140 − TG²/16100) − 9.44
- Valid for TG ≤ 800.

**Computed vectors (mine):** TC 200, HDL 40, TG 150 → Friedewald 130.0, Sampson 133.0.

**Pitfalls:**
- Martin-Hopkins stratum boundary inclusivity.
- Using the 180-cell vs 360-cell table.
- Applying the method above TG 400 without the extended table.
- Sign or parenthesis errors in Sampson's TG² term.
- Applying mg/dL constants to mmol/L inputs.

## 11. FIB-4 [V]
- **Source:** Sterling RK et al., Hepatology 2006;43:1317-25. doi:10.1002/hep.21178 (PMID 16729309).
- **Formula:** FIB-4 = age(yr) × AST(U/L) / (PLT(10⁹/L) × √ALT(U/L))
- **Cut-offs:** <1.45 and >3.25.
- **Computed vector (mine):** age 50, AST 40, ALT 36, PLT 200 → 1.667.
- **Pitfalls:**
  - Missing square root on ALT.
  - Platelets entered in /µL instead of 10⁹/L.
  - Age-specific cut-offs (e.g. ≥65 y) are later additions.

## 12. APRI [V citation; M exact form]
- **Source:** Wai CT et al., Hepatology 2003;38:518-26. doi:10.1053/jhep.2003.50346 (PMID 12883497).
- **Formula:** APRI = (AST / AST upper limit of normal) × 100 / PLT(10⁹/L). The abstract names the index but not the formula.
- **Computed vector (mine):** AST 80, ULN 40, PLT 150 → 1.333.
- **Pitfalls:**
  - Hard-coding the ULN (40 vs a lab-specific value).
  - Omitting ×100.

## 13. Corrected calcium [V]
- **Source:** Payne RB et al., BMJ 1973;4:643-6. doi:10.1136/bmj.4.5893.643 (PMID 4758544).
- **What Payne published:** adjusted Ca = Ca − albumin + 4.0, with Ca in mg/100 mL and albumin in g/100 mL. The coefficient is **1.0**.
- **Common clinical form:** Ca + 0.8 × (4.0 − alb), or in SI units Ca(mmol/L) + 0.02 × (40 − alb g/L). This is **not** Payne's published coefficient; I did not find its origin.
- **Computed vector (mine):** Ca 8.0, alb 2.0 → 9.6 with 0.8 vs 10.0 with Payne's original.
- **Pitfall:** implementations disagree on 0.8 vs 1.0, on the reference albumin (4.0 vs 4.4), and on units.

## 14. Anion gap [V for albumin correction]
- **Formula:** AG = Na − (Cl + HCO3). A K-inclusive variant is also used [M].
- **Albumin-adjusted** (Figge J et al., Crit Care Med 1998;26:1807-10, doi:10.1097/00003246-199811000-00019, PMID 9824071): AG + 0.25 × (normal alb − observed alb) in g/L, or 2.5 in g/dL. "Normal albumin" is a lab parameter (4.0 or 4.4 g/dL in practice).
- **Computed vector (mine):** Na 140, Cl 104, HCO3 24 → 12.
- **Pitfalls:**
  - K included without saying so.
  - Using 2.5 with g/L albumin.

## 15. Serum osmolality [M formula; V citation]
- **Formula:** Calc Osm = 2Na + glucose(mg/dL)/18 + BUN(mg/dL)/2.8. In SI units: 2Na + glucose + urea (mmol/L).
- **Citation:** Dorwart & Chalmers, Clin Chem 1975;21:190-4 (PMID 1112025) compared formulas. I could not confirm the precise attribution of this exact form.
- **Computed vector (mine):** Na 140, glucose 180, BUN 28 → 300.
- **Pitfalls:**
  - BUN vs urea (urea mg/dL = BUN × 2.14).
  - Constants 18 vs 18.0182 and 2.8 vs 2.8014.
  - Ethanol term (/3.7 or /4.6) optional.

## 16. Ideal and adjusted body weight [M; primary source not in PubMed]
- **Devine 1974** (Drug Intell Clin Pharm 8:650): IBW = 50 kg (men) or 45.5 kg (women) + 2.3 kg per inch over 60 in.
- **Adjusted BW:** IBW + 0.4 × (TBW − IBW). The 0.4 factor has no single primary source; 0.3 and 0.25 also appear.
- **Pitfalls:**
  - Height < 60 in gives IBW below the base value, or a negative extension.
  - cm-to-inch conversion (2.54).
  - Using ABW when TBW < IBW.

## 17. BMI [M]
- **Formula:** weight(kg) / height(m)²; in imperial units, 703 × lb / in².
- **Pitfall:** height in cm without dividing by 100.

## 18. ASCVD Pooled Cohort Equations [V, coefficients and worked example]
- **Source:** Goff DC Jr et al., 2013 ACC/AHA Guideline on the Assessment of Cardiovascular Risk, Appendix Table A. doi:10.1016/j.jacc.2013.11.005. Full text: https://pmc.ncbi.nlm.nih.gov/articles/PMC4700825/
- **Risk formula:** Risk = 1 − S10^exp(IndSum − Mean).
- **Coefficients by group** (WF = White women, AAF = African American women, WM = White men, AAM = African American men; "—" means the term is not in that model):

| Term | WF | AAF | WM | AAM |
|---|---|---|---|---|
| ln age | −29.799 | 17.114 | 12.344 | 2.469 |
| ln age² | 4.884 | — | — | — |
| ln TC | 13.540 | 0.940 | 11.853 | 0.302 |
| ln age × ln TC | −3.114 | — | −2.664 | — |
| ln HDL | −13.578 | −18.920 | −7.990 | −0.307 |
| ln age × ln HDL | 3.149 | 4.475 | 1.769 | — |
| ln treated SBP | 2.019 | 29.291 | 1.797 | 1.916 |
| ln age × ln treated SBP | — | −6.432 | — | — |
| ln untreated SBP | 1.957 | 27.820 | 1.764 | 1.809 |
| ln age × ln untreated SBP | — | −6.087 | — | — |
| Smoker | 7.574 | 0.691 | 7.837 | 0.549 |
| ln age × smoker | −1.665 | — | −1.795 | — |
| Diabetes | 0.661 | 0.874 | 0.658 | 0.645 |
| Mean (coef × value) | −29.18 | 86.61 | 61.18 | 19.54 |
| S10 (baseline survival) | 0.9665 | 0.9533 | 0.9144 | 0.8954 |

- **Range:** ages 40–79; TC, HDL and SBP in mg/dL and mmHg.
- **Published test vector:** age 55, TC 213, HDL 50, untreated SBP 120, nonsmoker, no diabetes → WF 2.1%, AAF 3.0%, WM 5.3%, AAM 6.1%. Published individual sums: −29.67, 86.16, 60.69, 18.97. My script reproduces all four: 2.05%, 3.03%, 5.38%, 6.07%.
- **Pitfalls:**
  - Treated and untreated SBP terms both applied.
  - Using log10 instead of ln.
  - The ln-age² term exists only for WF.
  - Interaction terms built with raw age instead of ln(age).
  - Other races should use the White equations (guideline convention [M]).
  - Out-of-range ages not rejected.
  - The published means are rounded to 2 decimals, so some implementations differ in the third decimal.
- **Context:** the 2026 ACC/AHA dyslipidemia guideline (13 March 2026) reportedly replaces PCE with AHA PREVENT-ASCVD (https://acc.org/about-acc/press-releases/2026/03/13/18/01/accaha-issue-updated-guideline-for-managing-lipids-cholesterol). PCE remains widely implemented.

## 19. CHA2DS2-VASc [V citation; M points]
- **Source:** Lip GY et al., Chest 2010;137:263-72. doi:10.1378/chest.09-1584 (PMID 19762550).
- **Points:**
  - CHF 1
  - Hypertension 1
  - Age ≥75: 2
  - Diabetes 1
  - Stroke/TIA/thromboembolism 2
  - Vascular disease (MI, PAD, aortic plaque) 1
  - Age 65–74: 1
  - Female 1
  - Maximum 9
- **Version change:** the 2024 ESC AF guideline (Eur Heart J 2024;45:3314-414, doi:10.1093/eurheartj/ehae176, PMID 39210723) introduced CHA2DS2-VA, which drops the sex point (maximum 8) [M on the detail].
- **Pitfalls:**
  - Age points double-counted (both 65–74 and ≥75).
  - Female point awarded alone being treated as risk.
  - Confusion with CHADS2.

## 20. HAS-BLED [V citation; S/M items]
- **Source:** Pisters R et al., Chest 2010;138:1093-100. doi:10.1378/chest.10-0134 (PMID 20299623). The abstract confirms the acronym and Elderly > 65.
- **Points, 1 each:**
  - Uncontrolled hypertension (SBP > 160) [M]
  - Abnormal renal function (dialysis, transplant, or Cr ≥ 200 µmol/L) [M]
  - Abnormal liver function (cirrhosis, or bilirubin > 2× ULN with AST/ALT/ALP > 3× ULN) [M]
  - Stroke
  - Bleeding history
  - Labile INR
  - Elderly > 65
  - Drugs (antiplatelets/NSAIDs)
  - Alcohol (≥8 drinks/week) [M]
  - Maximum 9
- **Pitfalls:**
  - A and D are worth 1 point each per sub-item (up to 2 each), not 1 per letter.
  - Age > 65 vs ≥ 65.

## 21. CURB-65 [V]
- **Source:** Lim WS et al., Thorax 2003;58:377-82. doi:10.1136/thorax.58.5.377 (PMID 12728155).
- **Points, 1 each:**
  - Confusion
  - Urea > 7 mmol/L
  - Respiratory rate ≥ 30/min
  - SBP < 90 or DBP ≤ 60 mmHg
  - Age ≥ 65
- **Published 30-day mortality by score:** 0 → 0.7%, 1 → 3.2%, 2 → 3%, 3 → 17%, 4 → 41.5%, 5 → 57%.
- **Pitfalls:**
  - Urea in mmol/L vs BUN mg/dL. US adaptations use BUN > 19 mg/dL [M].
  - Strict vs non-strict inequalities.

## 22. HOMA-IR [V citation; M constants]
- **Source:** Matthews DR et al., Diabetologia 1985;28:412-9. doi:10.1007/BF00280883 (PMID 3899825).
- **Formula:** HOMA-IR = fasting glucose (mmol/L) × fasting insulin (µU/mL) / 22.5. With glucose in mg/dL, use /405.
- **Computed vector (mine):** glucose 5.5 mmol/L, insulin 10 → 2.444.
- **Pitfalls:**
  - Insulin pmol/L → µU/mL factor: 6.0 vs 6.945 both appear.
  - Confusion with HOMA2 (the Oxford computer model, not a closed form).
  - Mixing glucose units.

## 23. Corrected sodium (hyperglycemia) [V]
- **Katz** (NEJM 1973;289:843-4, doi:10.1056/NEJM197310182891607, PMID 4763428): Na + 1.6 × (glucose − 100)/100, glucose in mg/dL.
- **Hillier** (Am J Med 1999;106:399-403, doi:10.1016/S0002-9343(99)00055-8, PMID 10225241): factor 2.4 overall. 1.6 works up to glucose 400 mg/dL; 4.0 is better above 400.
- **Computed vector (mine):** Na 130, glucose 600 → Katz 138.0, Hillier 142.0.
- **Pitfalls:**
  - The baseline glucose of 100 is often omitted.
  - mmol/L glucose used without conversion (/18).
  - Unlabelled choice between 1.6 and 2.4.

---

**Things I could not source this session:**
- The Martin-Hopkins 180/360/240 cell values.
- The OPTN 2016 MELD-Na policy text itself (secondary sources only).
- The verbatim text of Kim 2008 MELD-Na.
- The original Bazett, Fridericia, DuBois and Devine texts.
- The verbatim ESC 2024 CHA2DS2-VA wording.
- The CKD-EPI 2021 cystatin coefficients.
- The coefficients of the 2026 ML Martin/Hopkins equation.

**Scratch files:**
- `/tmp/clincalc-scout-refspecs/scripts/v.py` (vector calculator)
- `/tmp/clincalc-scout-refspecs/dl/guide.txt` (text of the OPTN user guide)