# transplantr-meld: MELD not capped at 40

**Verdict: CONFIRMED-BUG.** The code goes against the package's own vignette, which says "The final score ranges between 6 and 40". The repro has NOT been run, because R is not available here. The returned values below come from reading the source and doing the arithmetic by hand, then checking it in Python.

## Library
- CRAN `transplantr` 0.2.0 (published 2020-02-28). This is the latest CRAN release.
- GitHub johnasher/transplantr, master `96620383`. `R/liver.R` on master is byte-identical to the CRAN 0.2.0 tarball.
- Source: `/tmp/clincalc-verify-transplantr-meld/src/transplantr/` (CRAN tarball).

## Calls, returned vs expected
| Call | Returned (from source) | Uncapped formula | UNOS/OPTN classic MELD |
|---|---|---|---|
| `meld_US(INR=3.5, bili=12, creat=0.6, dialysis=1)` | 43.1207 | 43.1207 | **40** |
| `meld(INR=3.5, bili=205.2, creat=53.04, dialysis=1)` (SI) | 43.1207 | 43.1207 | **40** |
| `meld_US(INR=4, bili=30, creat=3, dialysis=0)` | 45.3267 | 45.3267 | **40** |
| `meld_US(INR=2.0, bili=3.1, creat=1.9, dialysis=0)` (control) | 24.6125 | 24.6125 | 24.6125 (24 or 25 depending on the integer-rounding rule) |

How the first row works out: dialysis sets Cr to 4. Then 0.957·ln4 + 0.378·ln12 + 1.12·ln3.5 + 0.643 = 1.32668 + 0.93930 + 1.40310 + 0.643 = 4.31207, and ×10 gives 43.12.

## Primary source for the expected value
- UNOS/OPTN liver allocation MELD (OPTN Policy 9, "MELD score" section, which held from 2002 until the MELD-Na change in 2016) applies these rules: lab values below 1.0 are set to 1.0, creatinine is capped at 4.0 mg/dL, dialysis sets creatinine to 4.0, and **the score is capped at 40**. Also described in Wiesner R et al., *Gastroenterology* 2003;124:91-96 (the UNOS MELD implementation).
- I could not re-fetch the OPTN policy PDF (hrsa.gov returned "Access Denied"), so I am not giving a verbatim quote.
- The original Kamath 2001 (*Hepatology* 33:464-470) equation has no upper cap. That is not a defence here, because the package does not implement plain Kamath 2001. It applies the UNOS changes (Cr capped at 4, dialysis sets Cr to 4), and its docs say "Following UNOS guidelines" and give the 6-40 range.

## Root cause
`R/liver.R:82-102` (`meld`). `meld_US` at `R/liver.R:125-127` just passes through to it.
```r
  creat = ifelse(creat > 4, 4, creat)                                   # L91 (UNOS Cr cap applied)
  ...
  meldi = (0.957 * log(creat) + 0.378 * log(bili) + 1.12 * log(INR) + 0.643)   # L99
  meld = 10 * round(meldi, digits = 10)                                 # L100
  meld                                                                  # L101  <- no pmin(meld, 40)
```
Nothing applies an upper bound of 40. A fix would be `pmin(meld, 40)`.

## Documentation
- Roxygen for `meld` and `meld_US` (`R/liver.R:59-81`, `104-124`) does not mention a cap either way. It says: "Following UNOS guidelines, the values for INR as well bilirubin and creatinine (in mg/dl) are set to a minimum value of 1 if less than 1.0".
- The vignette `vignettes/liver_recipient_scoring.Rmd:40` does state a cap: "Creatinine <1mg/dl is entered as 1, or >4mg/dl as 4 ... Bilirubin levels less than 1mg/dl are also set to 1, as are INR values of less than 1. **The final score ranges between 6 and 40.**" The code does not follow this. So the cap is documented, but it was never implemented.

## Existing reports
- No issue mentions the 40 cap. All 6 GitHub issues were checked.
- Issue #4, "MELD_na_US gives negative values" (open since 2023-02-06, no comments or maintainer reply), covers the related `meld_na` problem. I confirmed it in the source: `meld_na` (`R/liver.R:151-174`) never bounds Na to [125,137], even though the vignette (line 46) says it does. Example: `meld_na_US(1.2, 1.5, 1.2, Na=160, 0)` gives -2.38.
- Additional unreported issue: `meld_na` also leaves out the creatinine cap at 4 that `meld` applies (compare L158-160 with L89-91). So `meld_na_US(1.5, 2, creat=8, 135, 0)` gives 34.31, while creat=4 gives 28.50.
- Additional unreported issue: `meld_na` uses the Biggins 2006 form `MELD - Na - 0.025*MELD*(140-Na) + 140` (L171), but the vignette shows the OPTN/Kim 2008 form `MELD + 1.32(137-Na) - 0.033*MELD*(137-Na)`.
- Side note, not part of this verdict: `round(meldi, digits = 10)` rounds to 10 decimal places. The UNOS "tenth decimal place" rule gives an integer MELD. SPEC.md scores rounding separately.

## Clinical impact
For the sickest patients (score above 40), MELD values from this library are higher than the UNOS/OPTN allocation MELD and break the package's own documented 6-40 range. This affects comparisons with registry data and any threshold logic downstream. For example, `bar_score` (MELD > 35) is not affected, but any code that expects MELD ≤ 40 is.

## Repro
`/home/frost/clincalc-audit/verify/transplantr-meld/repro.R` uses base R + transplantr only. Run it with `Rscript repro.R`. It prints each call alongside its expected values. The coordinator needs to run it on CI.
