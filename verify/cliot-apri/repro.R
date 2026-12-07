# cliot 1.0.0 (CRAN): apri() divides by (platelets * 100) instead of multiplying by 100 -> 10,000x too small.
suppressMessages(library(cliot))
cat("cliot version:", as.character(packageVersion("cliot")), "\n")
for (x in list(c(80, 100), c(20, 50), c(200, 50))) {
  got <- cliot::apri(ast = x[1], plt = x[2])
  expected <- (x[1] / 40) * 100 / x[2]   # Wai et al. Hepatology 2003 (ULN 40 U/L)
  cat(sprintf("apri(ast=%g, plt=%g) = %g   expected %g   ratio %g\n", x[1], x[2], got, expected, expected / got))
}
