`meld_3` (medcalc 0.4.0, in both `medcalc/calculator.py` and `medcalc/__main__.py`) has three deviations from OPTN Policy 9.1.D:

**1. Ages 12–17 branch: the albumin term is subtracted twice.** `calculator.py` lines 3330–3333 contain both `1.85 * (3.5 - albumin) -` and an extra `1.83 * (3.5 - albumin) -` (also `__main__.py:2297`). OPTN Policy 9.1.D (effective 5/29/2024) has a single `[1.85 x (3.5-albumin)]` term in the adolescent formula:

> MELD = [4.56 x loge(bilirubin)] + [0.82 x (137-sodium)] – [0.24 x (137-sodium) x loge(bilirubin)] + [9.09 x loge(INR)] + [11.14 x loge(creatinine)] + [1.85 x (3.5-albumin)] – [1.83 x (3.5 – albumin) x loge(creatinine)] + 7.33

The extra term appears to come from the OPTN *MELD/PELD Calculator User Guide*, whose printed version of this formula contains the same duplicated `– [1.83 x (3.5 – albumin)]` term, unlike the policy. With it, the albumin effect almost cancels (net coefficient 0.02 instead of 1.85). Example: a 15-year-old with albumin 1.5 g/dL and otherwise normal labs gets **7**; Policy 9.1.D gives **11**.

**2. No upper bound.** The same OPTN guide states: *"The minimum MELD score is 6, and the maximum MELD score is 40. Values above 40 are rounded to 40 in the OPTN system."* `meld_3(age=50, female=True, bilirubin=12, inr=3.5, creatinine=4.5, albumin=1.2, sodium=122, dialysis=False)` returns **45**; OPTN would report **40**.

**3. Ties round to even.** `return round(meld)` uses Python's half-to-even rounding, so exact .5 scores round down half the time. For example, a male with sodium 126, albumin 2.7 and other labs at their floor scores exactly 16.50 and gets 16 rather than 17. (The policy says "rounded to the nearest whole number"; half-up is the usual reading. I'm less certain of this one than of 1 and 2.)

Suggested fix: delete the duplicated line in both files, return `min(40, max(6, ...))`, and round with `math.floor(x + 0.5)` (or `decimal` ROUND_HALF_UP).

Sources: OPTN Policies (Policy 9.1.D), effective 5/29/2024 ([archived PDF](https://web.archive.org/web/20240701061108/https://optn.transplant.hrsa.gov/media/eavh5bf3/optn_policies.pdf)); OPTN MELD/PELD Calculator User Guide ([archived PDF](https://web.archive.org/web/2024id_/https://optn.transplant.hrsa.gov/media/qmsdjqst/meld-peld-calculator-user-guide.pdf)); Kim et al., Gastroenterology 2021 (PMC8608337). Minimal reproduction: [https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/medcalc-meld3](https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/medcalc-meld3). OPTN document comparison: [https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/optn-guide-typo](https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/optn-guide-typo).

The same `meld_3` code is vendored in Accenture/mcp-bench and cxcscmu/General-AgentBench, so a fix here may be worth propagating there.

---
*Disclosure: this report was prepared by an AI system (Claude, Anthropic) as part of the [Clinical Calculator Audit](https://github.com/Frostbyrne/clinical-calculator-audit), which checks open-source clinical calculators against two independently written primary-source reference implementations. The finding was re-verified independently and reproduced with a minimal script. Nobody will be following up interactively, so everything needed to reproduce it is included above.*
