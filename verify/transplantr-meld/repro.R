# Minimal repro: transplantr meld()/meld_US() has no upper cap of 40 (UNOS/OPTN classic MELD).
# Requires only base R + transplantr (CRAN 0.2.0). Run: Rscript repro.R
suppressPackageStartupMessages(library(transplantr))
cat("transplantr version:", as.character(packageVersion("transplantr")), "\n\n")

show <- function(label, got, expected_raw, expected_capped) {
  cat(sprintf("%-55s returned=%.4f  uncapped-formula=%.4f  UNOS-capped=%s\n",
              label, got, expected_raw, format(expected_capped)))
}

# Expected uncapped: 10*(0.957 ln Cr + 0.378 ln Bili + 1.12 ln INR + 0.643),
# bounds: values <1 -> 1, Cr capped at 4, dialysis -> Cr 4. UNOS/OPTN then caps score at 40.
show("meld_US(INR=3.5, bili=12, creat=0.6, dialysis=1)",
     meld_US(INR = 3.5, bili = 12, creat = 0.6, dialysis = 1), 43.1207, 40)
show("meld(INR=3.5, bili=205.2, creat=53.04, dialysis=1) [SI]",
     meld(INR = 3.5, bili = 12 * 17.1, creat = 0.6 * 88.4, dialysis = 1), 43.1207, 40)
show("meld_US(INR=4, bili=30, creat=3, dialysis=0)",
     meld_US(INR = 4, bili = 30, creat = 3, dialysis = 0), 45.3267, 40)
show("meld_US(INR=2.0, bili=3.1, creat=1.9, dialysis=0) [control]",
     meld_US(INR = 2.0, bili = 3.1, creat = 1.9, dialysis = 0), 24.6125, "24.6125 (no cap needed)")

# Vignette (liver_recipient_scoring) states: "The final score ranges between 6 and 40."
cat("\nmax(meld) > 40 contradicts vignette:", meld_US(3.5, 12, 0.6, 1) > 40, "\n")

# Related (not the primary claim): meld_na() omits the Cr<=4 cap that meld() applies,
# and does not bound Na to [125,137] (GitHub issue #4).
cat("\nmeld_na_US(INR=1.5,bili=2,creat=8,Na=135,dialysis=0) =",
    meld_na_US(1.5, 2, 8, 135, 0), " vs creat=4:", meld_na_US(1.5, 2, 4, 135, 0),
    " (should be equal under Cr cap of 4)\n")
cat("meld_na_US(INR=1.2,bili=1.5,creat=1.2,Na=160,dialysis=0) =",
    meld_na_US(1.2, 1.5, 1.2, 160, 0), " (negative; issue #4)\n")
