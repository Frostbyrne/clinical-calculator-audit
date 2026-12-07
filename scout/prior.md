ROLE: prior art + crowding. Scratch dir: /tmp/clincalc-scout-prior/ (empty; nothing written). I used gh read-only only and opened, commented on or filed nothing.

## 1. Prior studies (audits of calculator software accuracy)

- **Bierbrier et al., JMIR 2014.** Tested 14 smartphone medical calculator apps on 13 functions (1,240 tests). Found 17 errors, so 98.6% accuracy; 6 of 14 apps had no errors. Errors were concentrated in MELD and Child-Pugh, and about half were clinically significant. Authors called for third-party verification. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC3936266/
- **Online CKD-EPI eGFR calculators, Naunyn-Schmiedeberg's Arch Pharmacol 2020.** Tested 47 free web calculators; 8 of 47 gave errors that could change clinical decisions. Causes were ethnicity handling, indexed vs non-indexed (mL/min vs mL/min/1.73m2) conversion, and creatinine unit conversion. Wrong values ranged from 59% to 147% of the correct value. Only 7 of 47 offered de-indexing. https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7481157/ and https://link.springer.com/10.1007/s00228-020-02932-x
- **Huckvale et al., BMC Medicine 2015.** 46 insulin-dose calculator apps: 67% risked an inappropriate dose, 91% lacked input validation, 59% returned a result with inputs missing, and only 14 of 46 documented their formula. https://pmc.ncbi.nlm.nih.gov/articles/PMC4433091
- **Rahaman, Samuel, Neamtiu (NJIT), "Diagnosing Medical Score Calculator Apps", UbiComp/IMWUT 2023.** Used a theorem prover to check 90 Android score apps (HEART, PAS, SOFA, among others) and found significant errors in 14. Some errors came from the source papers and reference tables themselves. This is the closest academic method to ours, but it covers apps, not open-source libraries. https://web.njit.edu/~ineamtiu/pubs/ubicomp23rahaman.pdf , https://news.njit.edu/njit-computing-researchers-fix-critical-mistakes-medical-mobile-apps
- **Almutawa and Neamtiu, IADIS 2024, "Verification of BSA-calculating Android apps".** 23 apps; found wrong results, crashes and apps that never name their formula. I could not get error counts beyond the abstract. https://digitalcommons.njit.edu/fac_pubs/842
- **Opioid conversion apps and web tools (2023, PMC).** 16 test cases compared against guideline conversions; oral morphine equivalents differed by up to 179%. https://pmc.ncbi.nlm.nih.gov/articles/PMC10368547 . The earlier Haffey et al. review (apps lacked citations and named authorship) is known to me only through a secondary source: https://www.imedicalapps.com/tag/opioid-medical-app-study/ . I did not verify the primary paper.
- **Bleeding-risk calculators (McMaster).** 25 HAS-BLED, mOBRI and similar tools (18 web, 7 apps) were run on every combination of binary inputs. Annual risk estimates for the same score varied widely, for example about 5.4–6.2% in one HAS-BLED tool vs about 17.7–18.5% in another. https://experts.mcmaster.ca/display/publication2186002
- **EHR-linked MDCalc CHA2DS2-VASc app validation, Circ CQO 2020.** 13.5% of patients would change risk group, mostly because of heart-failure data capture. This is about data extraction, not formula errors. https://pmc.ncbi.nlm.nih.gov/articles/PMC7266084
- **MELD.** Lab-level QA over 6 years found 2.7% of MELD results needed correction (dialysis and anticoagulation status): https://www.ncbi.nlm.nih.gov/pmc/articles/PMC8389365/ . Inter-lab differences reached 6 MELD points on identical samples (ATC abstract): https://atcmeetingabstracts.com/?p=12806 . Neither is a software audit.
- **MedCalc-Bench audits (LLM benchmark code, which is open-source Python calculators).**
  - Krohn-Grimberghe, arXiv 2603.02222 (Feb 2026): reviewed all 55 implementations and found more than 20 errors. Examples:
    - CKD-EPI 2021 male kappa 0.7 where it should be 0.9
    - Child-Pugh bilirubin constant 548.66 where it should be 584.66
    - CURB-65 BUN cutoff >19 where it should be >20
    - HOMA-IR unit conversion multiplies where it should divide
    - MME fentanyl patch factor 0.13 where it should be 2.4
    - FIB-4 platelet scaling error
    - Framingham argument-order bug
    - CCI and Cardiac Risk Index key typos that silently zero a component
    - MELD-Na flagged
    - It says fixes will be released and reported upstream, but gives no repo link.
    https://arxiv.org/html/2603.02222
  - Label audit, arXiv 2512.19691 (Dec 2025): 26.6% of test labels clinically suspect; the authors released "MedCalc-Bench Verified". https://arxiv.org/html/2512.19691v2
  - Upstream issue confirming a Child-Pugh ground-truth error (ascites ignored): https://github.com/ncbi-nlp/MedCalc-Bench/issues/8
- **ASCVD PCE implementation-error studies: none found.** I found only input-uncertainty work (https://www.ncbi.nlm.nih.gov/pmc/articles/PMC5007709/) and calibration studies. I also found no QTc-calculator software audit and no Martin-Hopkins implementation-error study. I searched for a 2013 PCE coefficient erratum and did not find one.

## 2. Current activity (crowded or not)

**Verdict: not crowded overall. There is one active narrow competitor in CVD risk.**

- **Active competitor.** GitHub user Siddarthb07 filed three identical issues titled "Possible ASCVD calculator transcription issue (A3/A11/A12)" on 2026-11-17. They describe "an independent audit of public CVD risk calculators" using a harness with numbered adapters (at least 12, given A12), "published-anchor" test cases and a bug taxonomy. They call it responsible disclosure "ahead of an academic manuscript".
  - https://github.com/InterconnectedSystems/prevent-calculator/issues/1 (sex argument ignored)
  - https://github.com/onedocfry/ASCVD-Risk-Calculatir/issues/1 (centering cancels to zero: exp(sum - sum))
  - https://github.com/Fridsma/ASCVD_RiskCalculator/issues/1
  - Scope appears limited to PCE/PREVENT on small GitHub repos. Their harness repo is not public (checked `gh repo list Siddarthb07`).
  - Implication: the ASCVD PCE/PREVENT slice will probably have a preprint soon. We should cite or differentiate rather than lead with it.
- **MedCalc-Bench auditors.** The 2603.02222 author plans upstream fixes. This covers one benchmark codebase, not a cross-ecosystem living audit. Recent issues on the MedCalc-Bench repo are sparse (#8–#10, 2025): https://github.com/ncbi-nlp/MedCalc-Bench/issues
- **No wave of formula-fix PRs.** `gh search issues` for 2025–2026 on "CKD-EPI coefficient", "eGFR formula wrong", "MELD 3.0 coefficient", "QTc Framingham formula", "Cockcroft-Gault bug", "pooled cohort equations bug", "CHA2DS2-VASc wrong" returned nothing relevant.
- **Popular packages checked (issue histories):**
  - cerner/ascvd-risk-calculator (62 stars): no formula issues.
  - bcjaeger/PooledCohort: 3 issues, none on correctness.
  - vcastro/CVrisk: #6 (2025) asks why the Framingham simple score is capped at 30: https://github.com/vcastro/CVrisk/issues/6
  - johnasher/transplantr: #4, MELD-Na gives negative values because sodium is not capped, still open since 2023: https://github.com/johnasher/transplantr/issues/4 ; #6 updates to eGFR 2021.
  - pharmaverse/admiral: recent bug-report activity (Nov–Dec 2026, several authors) is on ADaM derivations, not compute_egfr/BSA/QTc.
- **Ecosystem shape.** There are many new tiny LLM-era calculator repos and MCP servers in 2026, for example:
  - https://github.com/OATH-md/OathMCP
  - https://github.com/ohtf/clincalc
  - https://github.com/laurapiro17/medikquantis
  - https://github.com/Francis1998/medagent-core ("13 audited calculators")
  - https://github.com/lucidrains/clinical-calculator-tooluse (316 stars)

  Many claim to be "validated/audited" through self-testing only. There is a lot of target surface and no independent cross-checker. LLM tool-use is a growing consumer of these implementations, which adds relevance.

## 3. Known bugs in specific implementations

- **MedCalc-Bench calculators:** CKD-EPI 2021 kappa, Child-Pugh bilirubin constant, CURB-65 BUN, HOMA-IR units, FIB-4 platelets, MME fentanyl, CCI typo, and others. Source: https://arxiv.org/html/2603.02222 . Child-Pugh ascites: https://github.com/ncbi-nlp/MedCalc-Bench/issues/8
- **transplantr (R) MELD_na_US:** negative values because sodium is not clamped (open): https://github.com/johnasher/transplantr/issues/4
- **CVrisk (R):** Framingham simple score capped at 30% with no source cited (closed): https://github.com/vcastro/CVrisk/issues/6
- **prevent-calculator (Python):** sex argument ignored: https://github.com/InterconnectedSystems/prevent-calculator/issues/1
- **onedocfry ASCVD calculator:** centering term cancels; falls back to white-male coefficients: https://github.com/onedocfry/ASCVD-Risk-Calculatir/issues/1
- **Web eGFR calculators (unnamed in the abstract):** ethnicity, unit and indexing errors: https://www.ncbi.nlm.nih.gov/pmc/articles/PMC7481157/
- **Apps:** MELD and Child-Pugh errors (JMIR 2014), 14 of 90 Android score apps (NJIT 2023), as cited above.
- **Not found:** documented bugs in open-source implementations of QTc Hodges/Framingham, Martin-Hopkins, Sampson, MELD 3.0, corrected calcium, osmolality, or corrected sodium.

## 4. Gap assessment

- **Novel overall.** I found no published or ongoing cross-ecosystem (Python/R/JS/Swift/etc.), multi-calculator, living (re-run on a schedule) audit of open-source calculator libraries.
- **What prior work covers:**
  - closed apps or web tools, as one-off snapshots, for one or a few scores (2014–2024)
  - one benchmark codebase (MedCalc-Bench, 2025–26)
  - one CVD-risk-only harness that is about to be published (Siddarthb07, Nov 2026)
- **Methods to cite and differentiate from:**
  - the NJIT theorem-prover approach
  - the 2020 eGFR test-case design (unit, indexing and race toggles as error classes)
- **Risks:**
  - ASCVD is partly claimed. Cite the Siddarthb07 work and avoid duplicate disclosures to the same repos.
  - Many targets are low-star hobby repos, so impact is higher if we prioritise packages with real downstream use: admiral, transplantr, kidney.epi, egfr (CRAN), PooledCohort, preventr, CVrisk, the MedCalc-Bench code, and MCP/LLM calculator servers.
  - Source-paper ambiguities are documented (NJIT, MedCalc-Bench Verified). Use a "spec ambiguity" category so these are not reported as bugs.
