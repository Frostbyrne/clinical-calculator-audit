# cliot 1.0.0: `apri()` is 10,000 times too small (CONFIRMED-BUG)

**Library:** CRAN `cliot` 1.0.0 ("Clinical Indices and Outcomes Tools", 526 downloads/month; maintainer per
DESCRIPTION: Neel Agarwal). No public repository or issue tracker (only the read-only CRAN mirror).

**Source** (`R/neelpackage.R`, line 235 of the CRAN tarball):

```r
apri<-function(ast, plt){
  ...
    x <- (ast / 40) / (plt * 100)
```

**Expected:** APRI = (AST / ULN) × 100 / platelet count (10⁹/L) (Wai CT et al., Hepatology 2003;38:518–526).
The code divides by 100 instead of multiplying, so every value is 10⁴ too small. For example,
`apri(80, 100)` returns 2e-04 instead of 2.

**Impact:** APRI > 1.5 suggests significant fibrosis and > 2 cirrhosis, while < 0.5 rules fibrosis out.
With this bug every patient, however cirrhotic, scores ~0.0001, which reads as "no fibrosis".

**Verification:** found by the audit runner (12 of 12 APRI cases wrong by exactly 10⁴); source read from the
CRAN tarball; repro.R runs on CI (audit workflow, "Minimal R repros" step). cliot's other v2 scores
(Child-Pugh 900 cases, CURB-65 128, CHA₂DS₂-VASc 320, HAS-BLED 512) match both references exactly.
