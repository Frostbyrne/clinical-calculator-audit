# OPTN MELD/PELD Calculator User Guide prints the adolescent MELD 3.0 formula with a duplicated albumin term (CONFIRMED-BUG, documentation)

**Documents compared** (both official OPTN documents, retrieved from the Internet Archive because
optn.transplant.hrsa.gov redirects to an HRSA page that returns HTTP 403 to automated clients):

1. **OPTN Policies, Policy 9.1.D**, effective 5/29/2024 (binding allocation policy):
   https://web.archive.org/web/20240701061108/https://optn.transplant.hrsa.gov/media/eavh5bf3/optn_policies.pdf

   > Candidates who are currently at least 12 years old and were less than 18 years old at the time of
   > registration receive a MELD score equal to:
   > MELD = [4.56 x loge(bilirubin)] + [0.82 x (137-sodium)] – [0.24 x (137-sodium) x loge(bilirubin)] +
   > [9.09 x loge(INR)] + [11.14 x loge(creatinine)] + [1.85 x (3.5-albumin)] – [1.83 x (3.5 – albumin) x
   > loge(creatinine)] + 7.33

2. **OPTN MELD/PELD Calculator User Guide** (2024 copy):
   https://web.archive.org/web/2024id_/https://optn.transplant.hrsa.gov/media/qmsdjqst/meld-peld-calculator-user-guide.pdf

   > [4.56 x loge(bilirubin)] + [0.82 x (137 – sodium)] – [0.24 x 137 – sodium) x
   > loge(bilirubin)] + [9.09 x loge(INR)] + 11.14 x loge(creatinine)] + [1.85 x (3.5 –
   > albumin)] – **[1.83 x (3.5 – albumin)]** – [1.83 x (3.5 – albumin) x
   > loge(creatinine)] + 7.33

The guide adds a second `– [1.83 x (3.5 – albumin)]` term that does not appear in Policy 9.1.D (and has
unbalanced brackets). Taken literally, it cancels almost all of the albumin effect for adolescent
registrants (net coefficient 0.02 instead of 1.85).

**Propagation:** `vitaldb/medcalc` (PyPI `medcalc` 0.4.0, `meld_3`, calculator.py:3332 and
__main__.py:2297) implements the guide's version literally. The same code is vendored in
Accenture/mcp-bench and cxcscmu/General-AgentBench (AI-agent benchmarks). See ../medcalc-meld3/.

**Impact:** for a 15-year-old registrant with albumin 1.5 g/dL and otherwise normal labs, the literal
guide formula gives MELD 7 instead of 11 (Policy 9.1.D).

**Verdict:** CONFIRMED-BUG (documentation): the user guide disagrees with the binding policy text.
Verified by reading both PDFs (pdftotext) on 2026-12-07.
