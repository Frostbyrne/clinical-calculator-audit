# Minimal repro for kidney.epi 1.4.0 (CRAN). Run: Rscript repro.R
# Requires: install.packages("kidney.epi")
library(kidney.epi)
cat("kidney.epi version:", as.character(packageVersion("kidney.epi")), "\n\n")

## (b) single-patient ethnicity silently discarded (egfr_ckdepi2009.R:49)
# Black male, 50 y, Scr 1.0 mg/dL. Expected (Levey 2009): 163*(1/0.9)^-1.209*0.993^50 = 101.00
one <- egfr.ckdepi.cr.2009(creatinine = 1.0, age = 50, sex = "Male",
                           ethnicity = "Afroamerican", creatinine_units = "mg/dl")
cat("2009 single Black male    :", one, " (expected 101.00; non-Black value is 87.37)\n")
two <- egfr.ckdepi.cr.2009(creatinine = c(1.0, 1.0), age = c(50, 50), sex = c("Male", "Male"),
                           ethnicity = c("Afroamerican", "White"), creatinine_units = "mg/dl")
cat("2009 same patient in len-2:", two, " (expected 101.00 87.37)\n")
mdrd1 <- egfr.mdrd4(creatinine = 1.0, age = 50, sex = "Male", ethnicity = "Afroamerican",
                       creatinine_units = "mg/dl", creatinine_method = "idms")
cat("MDRD175 single Black male :", mdrd1, " (expected 95.86; non-Black 79.09)\n\n")

## (a) age exactly 18 excluded (greater_than = 18 => x <= 18 rejected; service.general.R:35)
cat("2009 age 18 male Scr 1.0  :", egfr.ckdepi.cr.2009(1.0, 18, "Male", creatinine_units = "mg/dl"),
    " (expected 109.39)\n")
cat("2021 age 18 male Scr 1.0  :", egfr.ckdepi.cr.2021(1.0, 18, "Male", creatinine_units = "mg/dl"),
    " (expected 111.88)\n")
cat("MDRD175 age 18 male Scr1.0:", egfr.mdrd4(1.0, 18, "Male", ethnicity = c("White"),
    creatinine_units = "mg/dl", creatinine_method = "idms"), " (expected 97.32)\n")
cat("2009 age 18.01 (control)  :", egfr.ckdepi.cr.2009(1.0, 18.01, "Male", creatinine_units = "mg/dl"), "\n")
