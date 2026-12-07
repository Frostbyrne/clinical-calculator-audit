#!/usr/bin/env Rscript
# R runner for the clincalc audit (see ../../SPEC.md).
#
# Usage:  Rscript run.R <cases.json> <outdir> [--smoke]
#   (v1 ids plus the SPEC "v2 additions" ids; see NOTES.md for which library covers which id)
#   Writes <outdir>/<lib>.json for each installed library, merges this runner's entries into
#   <outdir>/provenance.json, and writes side outputs to <outdir>/r_extra/ (warnings per case,
#   and outputs of functions that were deliberately NOT mapped to an id; see NOTES.md).
#   --smoke   only run the per-package smoke calls (prints, writes nothing).
#
# Rules followed here:
#   * Only base R + jsonlite + the audited packages. Every library call is wrapped in tryCatch,
#     so one failure never aborts the run.
#   * Inputs are converted from canonical units only where a library cannot take canonical units;
#     each conversion is recorded in provenance.json. Library outputs are never post-processed
#     (no rounding, capping, or unit changes; all outputs are already in canonical units).
#   * Every call is made per case (one patient at a time), except kidney.epi, which is called with
#     the patient duplicated into a length-2 vector (see NOTES.md: with length-1 input kidney.epi
#     silently drops the ethnicity argument).

suppressPackageStartupMessages(library(jsonlite))

argv <- commandArgs(trailingOnly = TRUE)
smoke_only <- "--smoke" %in% argv
argv <- argv[argv != "--smoke"]
if (!smoke_only && length(argv) < 2) {
  stop("usage: Rscript run.R <cases.json> <outdir> [--smoke]")
}

LIBS <- c("admiral", "clinPK", "kidney.epi", "nephro", "egfr", "transplantr",
          "epocakir", "cliot", "amscorer")

have <- vapply(LIBS, function(p) requireNamespace(p, quietly = TRUE), logical(1))
lib_version <- function(p) if (have[[p]]) as.character(utils::packageVersion(p)) else NA_character_

# ----------------------------------------------------------------------------------------------
# small helpers for input mapping
# ----------------------------------------------------------------------------------------------
num <- function(x) as.numeric(x)
blk <- function(x) isTRUE(x$black)              # canonical default black = false
dia <- function(x) isTRUE(x$dialysis)           # canonical default dialysis = false
is_m <- function(x) identical(x$sex, "M")
chk_sex <- function(x) {
  if (!(identical(x$sex, "M") || identical(x$sex, "F"))) stop("runner: canonical sex must be 'M' or 'F'")
}
RUNNER_NA <- structure(list(), class = "runner_na")   # runner decides the library cannot take this case
first_or_stop <- function(v) {
  if (is.null(v) || length(v) == 0) stop("runner: library returned an empty result")
  v
}

# ----------------------------------------------------------------------------------------------
# mapping table: one entry per (library, calculator id)
#   call  : exact library call (canonical input names in angle brackets)
#   conv  : unit / encoding conversions applied by the runner
#   notes : variant, rounding, quirks
#   fn    : function(inputs) -> scalar library output
# ----------------------------------------------------------------------------------------------
MAP <- list()
add <- function(lib, calc, call, conv, notes, fn) {
  MAP[[length(MAP) + 1]] <<- list(lib = lib, calc = calc, call = call, conv = conv, notes = notes, fn = fn)
}

# ---------------------------------------- admiral ---------------------------------------------
add("admiral", "egfr_ckdepi2021",
    "admiral::compute_egfr(creat = <scr_mgdl>, creatu = \"CV\", age = <age>, sex = <sex>, method = \"CKD-EPI\")",
    c("creatinine passed in mg/dL with creatu = \"CV\" (no conversion)", "sex passed as \"M\"/\"F\" unchanged"),
    "Source (R/compute_kidney.R) implements 2021 race-free CKD-EPI: 142, kappa 0.7/0.9, alpha -0.241/-0.302, -1.200, 0.9938^age, x1.012 female. Unrounded.",
    function(x) { chk_sex(x)
      admiral::compute_egfr(creat = num(x$scr_mgdl), creatu = "CV", age = num(x$age), sex = x$sex, method = "CKD-EPI") })
add("admiral", "egfr_mdrd175",
    "admiral::compute_egfr(creat = <scr_mgdl>, creatu = \"CV\", age = <age>, sex = <sex>, race = if (<black>) \"BLACK OR AFRICAN AMERICAN\" else \"WHITE\", method = \"MDRD\")",
    c("creatinine in mg/dL (creatu = \"CV\")", "black=TRUE -> race \"BLACK OR AFRICAN AMERICAN\" (the only value the source tests for); black=FALSE -> \"WHITE\""),
    "Source uses constant 175 (IDMS), x0.742 female, x1.212 black. Unrounded.",
    function(x) { chk_sex(x)
      admiral::compute_egfr(creat = num(x$scr_mgdl), creatu = "CV", age = num(x$age), sex = x$sex,
                            race = if (blk(x)) "BLACK OR AFRICAN AMERICAN" else "WHITE", method = "MDRD") })
add("admiral", "crcl_cg",
    "admiral::compute_egfr(creat = <scr_mgdl>, creatu = \"CV\", age = <age>, weight = <weight_kg>, sex = <sex>, method = \"CRCL\")",
    c("creatinine in mg/dL (creatu = \"CV\"; this selects the (140-age)*wt/(72*Scr) branch)"),
    "mL/min, not BSA-indexed, x0.85 female. Unrounded. (With SI units the source uses 1.23/1.04 constants instead; not exercised.)",
    function(x) { chk_sex(x)
      admiral::compute_egfr(creat = num(x$scr_mgdl), creatu = "CV", age = num(x$age), weight = num(x$weight_kg),
                            sex = x$sex, method = "CRCL") })
for (m in list(c("bsa_dubois", "DuBois-DuBois"), c("bsa_mosteller", "Mosteller"), c("bsa_haycock", "Haycock"),
               c("bsa_gehan_george", "Gehan-George"), c("bsa_boyd", "Boyd"))) local({
  calc <- m[1]; meth <- m[2]
  add("admiral", calc,
      sprintf("admiral::compute_bsa(height = <height_cm>, weight = <weight_kg>, method = \"%s\")", meth),
      character(0), "height cm, weight kg; unrounded m^2.",
      function(x) admiral::compute_bsa(height = num(x$height_cm), weight = num(x$weight_kg), method = meth))
})
add("admiral", "bmi", "admiral::compute_bmi(height = <height_cm>, weight = <weight_kg>)",
    character(0), "weight / (height^2/10000); unrounded.",
    function(x) admiral::compute_bmi(height = num(x$height_cm), weight = num(x$weight_kg)))
for (m in list(c("qtc_bazett", "Bazett"), c("qtc_fridericia", "Fridericia"), c("qtc_framingham", "Sagie"))) local({
  calc <- m[1]; meth <- m[2]
  add("admiral", calc,
      sprintf("admiral::compute_qtc(qt = <qt_ms>, rr = 60000 / <hr_bpm>, method = \"%s\")", meth),
      c("RR interval derived from heart rate: rr_ms = 60000 / hr_bpm (admiral takes RR in ms, not HR)"),
      if (meth == "Sagie") "Sagie = Framingham: 1000*(QT/1000 + 0.154*(1 - RR/1000)). Unrounded ms." else "Unrounded ms.",
      function(x) admiral::compute_qtc(qt = num(x$qt_ms), rr = 60000 / num(x$hr_bpm), method = meth))
})

# ---------------------------------------- clinPK ----------------------------------------------
cpk_sex <- function(x) { chk_sex(x); if (is_m(x)) "male" else "female" }
add("clinPK", "egfr_ckdepi2009",
    "clinPK::calc_egfr(method = \"ckd_epi\", sex = <\"male\"|\"female\">, age = <age>, scr = <scr_mgdl>, scr_unit = \"mg/dl\", race = <\"black\"|\"other\">, verbose = FALSE)$value",
    c("sex M/F -> \"male\"/\"female\"", "black -> race \"black\"/\"other\""),
    "Source egfr_ckd_epi(): 141*(scr/K)^(a1 if scr<K else -1.209)*0.993^age*1.018(F)*1.159(black) = CKD-EPI 2009. relative=NULL -> per 1.73 m^2 as computed. Unrounded.",
    function(x) first_or_stop(clinPK::calc_egfr(method = "ckd_epi", sex = cpk_sex(x), age = num(x$age), scr = num(x$scr_mgdl),
                                 scr_unit = "mg/dl", race = if (blk(x)) "black" else "other", verbose = FALSE)$value))
add("clinPK", "egfr_ckdepi2021",
    "clinPK::calc_egfr(method = \"ckd_epi_as_2021\", sex = <\"male\"|\"female\">, age = <age>, scr = <scr_mgdl>, scr_unit = \"mg/dl\", verbose = FALSE)$value",
    c("sex M/F -> \"male\"/\"female\""),
    "Source egfr_ckd_epi_as_2021(): 142, -0.241/-0.302, -1.200, 0.9938^age, 1.012 F. Unrounded.",
    function(x) first_or_stop(clinPK::calc_egfr(method = "ckd_epi_as_2021", sex = cpk_sex(x), age = num(x$age),
                                 scr = num(x$scr_mgdl), scr_unit = "mg/dl", verbose = FALSE)$value))
add("clinPK", "egfr_mdrd175",
    "clinPK::calc_egfr(method = \"mdrd\", sex = ..., age = <age>, scr = <scr_mgdl>, scr_unit = \"mg/dl\", race = <\"black\"|\"other\">, verbose = FALSE)$value",
    c("sex M/F -> \"male\"/\"female\"", "black -> race \"black\"/\"other\""),
    "method \"mdrd\" -> egfr_mdrd(original_expression = FALSE) -> constant 175, 1.212 black. Unrounded.",
    function(x) first_or_stop(clinPK::calc_egfr(method = "mdrd", sex = cpk_sex(x), age = num(x$age), scr = num(x$scr_mgdl),
                                 scr_unit = "mg/dl", race = if (blk(x)) "black" else "other", verbose = FALSE)$value))
add("clinPK", "egfr_mdrd186",
    "clinPK::calc_egfr(method = \"mdrd_original\", sex = ..., age = <age>, scr = <scr_mgdl>, scr_unit = \"mg/dl\", race = <\"black\"|\"other\">, verbose = FALSE)$value",
    c("sex M/F -> \"male\"/\"female\"", "black -> race \"black\"/\"other\""),
    "method \"mdrd_original\" -> constant 186, 1.212 black. Unrounded.",
    function(x) first_or_stop(clinPK::calc_egfr(method = "mdrd_original", sex = cpk_sex(x), age = num(x$age), scr = num(x$scr_mgdl),
                                 scr_unit = "mg/dl", race = if (blk(x)) "black" else "other", verbose = FALSE)$value))
add("clinPK", "crcl_cg",
    "clinPK::calc_egfr(method = \"cockcroft_gault\", sex = ..., age = <age>, scr = <scr_mgdl>, scr_unit = \"mg/dl\", weight = <weight_kg>, verbose = FALSE)$value",
    c("sex M/F -> \"male\"/\"female\""),
    "Total body weight; relative=NULL -> FALSE for Cockcroft-Gault, so absolute mL/min; unit_out mL/min. Unrounded.",
    function(x) first_or_stop(clinPK::calc_egfr(method = "cockcroft_gault", sex = cpk_sex(x), age = num(x$age), scr = num(x$scr_mgdl),
                                 scr_unit = "mg/dl", weight = num(x$weight_kg), verbose = FALSE)$value))
add("clinPK", "egfr_schwartz_bedside",
    "clinPK::calc_egfr(method = \"bedside_schwartz\", sex = \"male\", age = <age or 10>, scr = <scr_mgdl>, scr_unit = \"mg/dl\", height = <height_cm>, verbose = FALSE)$value",
    c("age and sex are required by clinPK's covariate check but not used by the formula (0.413*height/scr); runner passes age = 10 (or the case's age if present) and sex = \"male\" as placeholders"),
    "Unrounded, per 1.73 m^2.",
    function(x) first_or_stop(clinPK::calc_egfr(method = "bedside_schwartz", sex = "male",
                                 age = if (is.null(x$age)) 10 else num(x$age), scr = num(x$scr_mgdl), scr_unit = "mg/dl",
                                 height = num(x$height_cm), verbose = FALSE)$value))
for (m in list(c("bsa_dubois", "dubois"), c("bsa_mosteller", "mosteller"), c("bsa_haycock", "haycock"),
               c("bsa_gehan_george", "gehan_george"), c("bsa_boyd", "boyd"))) local({
  calc <- m[1]; meth <- m[2]
  add("clinPK", calc, sprintf("clinPK::calc_bsa(weight = <weight_kg>, height = <height_cm>, method = \"%s\")$value", meth),
      character(0), "kg, cm; unrounded m^2.",
      function(x) clinPK::calc_bsa(weight = num(x$weight_kg), height = num(x$height_cm), method = meth)$value)
})
add("clinPK", "bmi", "clinPK::calc_bmi(weight = <weight_kg>, height = <height_cm>)", character(0), "Unrounded.",
    function(x) clinPK::calc_bmi(weight = num(x$weight_kg), height = num(x$height_cm)))
add("clinPK", "ibw_devine",
    "clinPK::calc_ibw(height = <height_cm>, age = 40, sex = <\"male\"|\"female\">, method_adults = \"devine\")",
    c("sex M/F -> \"male\"/\"female\"", "age is required by calc_ibw (selects adult vs child method); runner passes age = 40 so the adult Devine branch is used"),
    "Devine: 50/45.5 + 2.3*(height_in - 60) with height_in = cm2inch(height). Unrounded.",
    function(x) clinPK::calc_ibw(height = num(x$height_cm), age = 40, sex = cpk_sex(x), method_adults = "devine"))

# ---------------------------------------- kidney.epi ------------------------------------------
# Called with the patient duplicated (length-2 vectors); element 1 is reported. See NOTES.md.
ke_sex <- function(x) { chk_sex(x); if (is_m(x)) "Male" else "Female" }
dup <- function(v) c(v, v)
add("kidney.epi", "egfr_ckdepi2009",
    "kidney.epi::egfr.ckdepi.cr.2009(creatinine = <scr_mgdl>, age = <age>, sex = <\"Male\"|\"Female\">, ethnicity = <\"Afroamerican\"|\"none\">, creatinine_units = \"mg/dl\")[1]  (each argument duplicated to length 2)",
    c("sex M/F -> \"Male\"/\"Female\" (default label_sex_* values)", "black -> ethnicity \"Afroamerican\" (default label_afroamerican) else \"none\"",
      "inputs duplicated to length 2 because with length-1 input the function replaces ethnicity by \"none\""),
    "Source uses the published 4-way table constants 144/141 (non-black) and 166/163 (black). Output rounded by the library to 2 decimals. Ages <=18 or >=100 are set to NA by the library's plausibility check.",
    function(x) kidney.epi::egfr.ckdepi.cr.2009(creatinine = dup(num(x$scr_mgdl)), age = dup(num(x$age)), sex = dup(ke_sex(x)),
                                                ethnicity = dup(if (blk(x)) "Afroamerican" else "none"),
                                                creatinine_units = "mg/dl")[1])
add("kidney.epi", "egfr_ckdepi2021",
    "kidney.epi::egfr.ckdepi.cr.2021(creatinine = <scr_mgdl>, age = <age>, sex = <\"Male\"|\"Female\">, creatinine_units = \"mg/dl\")[1]  (duplicated to length 2)",
    c("sex M/F -> \"Male\"/\"Female\""),
    "2021 race-free coefficients. Output rounded to 2 decimals by the library. Ages <=18 or >=100 -> NA.",
    function(x) kidney.epi::egfr.ckdepi.cr.2021(creatinine = dup(num(x$scr_mgdl)), age = dup(num(x$age)), sex = dup(ke_sex(x)),
                                                creatinine_units = "mg/dl")[1])
for (m in list(c("egfr_mdrd175", "IDMS"), c("egfr_mdrd186", "non-IDMS"))) local({
  calc <- m[1]; meth <- m[2]
  add("kidney.epi", calc,
      sprintf("kidney.epi::egfr.mdrd4(creatinine = <scr_mgdl>, age = <age>, sex = <\"Male\"|\"Female\">, ethnicity = <\"Afroamerican\"|\"none\">, creatinine_units = \"mg/dl\", creatinine_method = \"%s\")[1]  (duplicated to length 2)", meth),
      c("sex M/F -> \"Male\"/\"Female\"", "black -> ethnicity \"Afroamerican\" else \"none\"", "inputs duplicated to length 2 (see egfr_ckdepi2009)"),
      sprintf("creatinine_method \"%s\" -> constant %s; 0.742 female, 1.212 black. Rounded to 2 decimals by the library. Ages <=18 or >=100 -> NA.",
              meth, if (meth == "IDMS") "175" else "186"),
      function(x) kidney.epi::egfr.mdrd4(creatinine = dup(num(x$scr_mgdl)), age = dup(num(x$age)), sex = dup(ke_sex(x)),
                                         ethnicity = dup(if (blk(x)) "Afroamerican" else "none"),
                                         creatinine_units = "mg/dl", creatinine_method = meth)[1])
})
add("kidney.epi", "crcl_cg",
    "kidney.epi::egfr.cg.cr(creatinine = <scr_mgdl>, age = <age>, sex = <\"Male\"|\"Female\">, weight = <weight_kg>, creatinine_units = \"mg/dl\")[1]  (duplicated to length 2)",
    c("sex M/F -> \"Male\"/\"Female\""),
    "(140-age)*weight/(72*Scr), x0.85 female, mL/min. Rounded to 2 decimals by the library. Ages <=18 or >=100 -> NA.",
    function(x) kidney.epi::egfr.cg.cr(creatinine = dup(num(x$scr_mgdl)), age = dup(num(x$age)), sex = dup(ke_sex(x)),
                                       weight = dup(num(x$weight_kg)), creatinine_units = "mg/dl")[1])
add("kidney.epi", "egfr_schwartz_bedside",
    "kidney.epi::egfr.schwartz.cr(creatinine = <scr_mgdl>, age = <age or 10>, sex = \"Male\", height_cm = <height_cm>, creatinine_units = \"mg/dl\", equation_type = \"classic\")[1]  (duplicated to length 2)",
    c("age and sex are required arguments but unused by the classic (bedside) formula; runner passes age = 10 (or the case's age) and sex = \"Male\" as placeholders"),
    "classic = 0.413*height_cm/Scr. Rounded to 2 decimals by the library.",
    function(x) kidney.epi::egfr.schwartz.cr(creatinine = dup(num(x$scr_mgdl)), age = dup(if (is.null(x$age)) 10 else num(x$age)),
                                             sex = dup("Male"), height_cm = dup(num(x$height_cm)),
                                             creatinine_units = "mg/dl", equation_type = "classic")[1])

# ---------------------------------------- nephro ----------------------------------------------
np_sex <- function(x) { chk_sex(x); if (is_m(x)) 1 else 0 }
add("nephro", "egfr_ckdepi2009",
    "nephro::CKDEpi.creat(creatinine = <scr_mgdl>, sex = <1 male|0 female>, age = <age>, ethnicity = <1 black|0>)",
    c("sex M/F -> 1/0", "black -> 1/0"), "141, 0.993^age, 1.018 F, 1.159 black (2009). Unrounded.",
    function(x) nephro::CKDEpi.creat(creatinine = num(x$scr_mgdl), sex = np_sex(x), age = num(x$age), ethnicity = as.numeric(blk(x))))
add("nephro", "egfr_ckdepi2021",
    "nephro::CKDEpi2021.creat(creatinine = <scr_mgdl>, sex = <1|0>, age = <age>)",
    c("sex M/F -> 1/0"), "142, 0.9938^age, 1.012 F. Unrounded.",
    function(x) nephro::CKDEpi2021.creat(creatinine = num(x$scr_mgdl), sex = np_sex(x), age = num(x$age)))
add("nephro", "egfr_mdrd175",
    "nephro::MDRD4(creatinine = <scr_mgdl>, sex = <1|0>, age = <age>, ethnicity = <1|0>, method = \"IDMS\")",
    c("sex M/F -> 1/0", "black -> 1/0"), "method \"IDMS\" -> 175. Unrounded.",
    function(x) nephro::MDRD4(creatinine = num(x$scr_mgdl), sex = np_sex(x), age = num(x$age), ethnicity = as.numeric(blk(x)), method = "IDMS"))
add("nephro", "egfr_mdrd186",
    "nephro::MDRD4(creatinine = <scr_mgdl>, sex = <1|0>, age = <age>, ethnicity = <1|0>, method = \"other\")",
    c("sex M/F -> 1/0", "black -> 1/0"), "any method other than \"IDMS\" -> 186 (docs: write 'other' if not IDMS). Unrounded.",
    function(x) nephro::MDRD4(creatinine = num(x$scr_mgdl), sex = np_sex(x), age = num(x$age), ethnicity = as.numeric(blk(x)), method = "other"))
add("nephro", "crcl_cg",
    "nephro::CG(creatinine = <scr_mgdl>, sex = <1|0>, age = <age>, wt = <weight_kg>)",
    c("sex M/F -> 1/0"), "(140-age)*wt/(72*Scr), x0.85 female. Unrounded.",
    function(x) nephro::CG(creatinine = num(x$scr_mgdl), sex = np_sex(x), age = num(x$age), wt = num(x$weight_kg)))
add("nephro", "egfr_schwartz_bedside",
    "nephro::Schwartz.Bedside(creatinine = <scr_mgdl>, ht = <height_cm>, age = <age or 10>)",
    c("age is a required argument used only for a printed range warning; runner passes 10 (or the case's age) as placeholder"),
    "0.413*ht/Scr. Unrounded.",
    function(x) nephro::Schwartz.Bedside(creatinine = num(x$scr_mgdl), ht = num(x$height_cm), age = if (is.null(x$age)) 10 else num(x$age)))

# ---------------------------------------- egfr (CRAN "egfr") ----------------------------------
eg_sex <- function(x) { chk_sex(x); if (is_m(x)) "male" else "female" }
add("egfr", "egfr_ckdepi2009",
    "egfr::egfr_ckdepi_cr_2009(creatinine = <scr_mgdl>, age = <age>, sex = <\"male\"|\"female\">, ethnicity = <\"black\"|\"non-black\">, creatinine_units = \"mg/dl\")",
    c("sex M/F -> \"male\"/\"female\"", "black -> ethnicity \"black\" (default label_afroamerican) else \"non-black\""),
    "141, -1.209, 0.993^age, 1.018 F, 1.159 black. Unrounded.",
    function(x) egfr::egfr_ckdepi_cr_2009(creatinine = num(x$scr_mgdl), age = num(x$age), sex = eg_sex(x),
                                         ethnicity = if (blk(x)) "black" else "non-black", creatinine_units = "mg/dl"))
add("egfr", "egfr_ckdepi2021",
    "egfr::egfr_ckdepi_cr_2021(creatinine = <scr_mgdl>, age = <age>, sex = <\"male\"|\"female\">, creatinine_units = \"mg/dl\")",
    c("sex M/F -> \"male\"/\"female\""), "2021 race-free. Unrounded.",
    function(x) egfr::egfr_ckdepi_cr_2021(creatinine = num(x$scr_mgdl), age = num(x$age), sex = eg_sex(x), creatinine_units = "mg/dl"))
add("egfr", "egfr_mdrd175",
    "egfr::egfr_mdrd(creatinine = <scr_mgdl>, age = <age>, sex = <\"male\"|\"female\">, ethnicity = <\"black\"|\"non-black\">, creatinine_units = \"mg/dl\")",
    c("sex M/F -> \"male\"/\"female\"", "black -> \"black\"/\"non-black\""), "Constant 175 only (no 186 option). Unrounded.",
    function(x) egfr::egfr_mdrd(creatinine = num(x$scr_mgdl), age = num(x$age), sex = eg_sex(x),
                               ethnicity = if (blk(x)) "black" else "non-black", creatinine_units = "mg/dl"))
add("egfr", "crcl_cg",
    "egfr::egfr_cockcroft_gault(creatinine = <scr_mgdl>, age = <age>, sex = <\"male\"|\"female\">, weight = <weight_kg>, creatinine_units = \"mg/dl\")",
    c("sex M/F -> \"male\"/\"female\""), "mL/min, x0.85 female. Unrounded.",
    function(x) egfr::egfr_cockcroft_gault(creatinine = num(x$scr_mgdl), age = num(x$age), sex = eg_sex(x),
                                          weight = num(x$weight_kg), creatinine_units = "mg/dl"))
add("egfr", "egfr_schwartz_bedside",
    "egfr::egfr_schwartz(creatinine = <scr_mgdl>, height = <height_cm>, creatinine_units = \"mg/dl\", height_units = \"cm\")",
    character(0), "41.3*height_m/Scr (== 0.413*height_cm/Scr). Unrounded.",
    function(x) egfr::egfr_schwartz(creatinine = num(x$scr_mgdl), height = num(x$height_cm), creatinine_units = "mg/dl", height_units = "cm"))
for (m in list(c("bsa_dubois", "dubois"), c("bsa_mosteller", "mosteller"), c("bsa_haycock", "haycock"))) local({
  calc <- m[1]; meth <- m[2]
  add("egfr", calc, sprintf("egfr::bsa(weight = <weight_kg>, height = <height_cm>, method = \"%s\")", meth),
      character(0), "kg, cm; unrounded.",
      function(x) egfr::bsa(weight = num(x$weight_kg), height = num(x$height_cm), method = meth))
})

# ---------------------------------------- transplantr -----------------------------------------
tp_sex <- function(x) { chk_sex(x); x$sex }   # transplantr uses "M"/"F" (anything not "M" is female)
add("transplantr", "egfr_ckdepi2009",
    "transplantr::ckd_epi_US(creat = <scr_mgdl>, age = <age>, sex = <\"M\"|\"F\">, ethnicity = <\"black\"|\"non-black\">)",
    c("*_US wrapper used so creatinine stays in mg/dL (no conversion)", "black -> \"black\"/\"non-black\""),
    "Source: 141, -0.411/-0.329, -1.209, 0.993^age, 1.018 F, 1.159 black = CKD-EPI 2009 (no 2021 function in 0.2.0). Unrounded.",
    function(x) transplantr::ckd_epi_US(creat = num(x$scr_mgdl), age = num(x$age), sex = tp_sex(x),
                                       ethnicity = if (blk(x)) "black" else "non-black"))
add("transplantr", "egfr_mdrd186",
    "transplantr::mdrd_US(creat = <scr_mgdl>, age = <age>, sex = <\"M\"|\"F\">, ethnicity = <\"black\"|\"non-black\">)",
    c("*_US wrapper (mg/dL)", "black -> \"black\"/\"non-black\""),
    "Source uses constant 186 (original MDRD) with black factor 1.21 (published: 1.212). Unrounded.",
    function(x) transplantr::mdrd_US(creat = num(x$scr_mgdl), age = num(x$age), sex = tp_sex(x),
                                    ethnicity = if (blk(x)) "black" else "non-black"))
add("transplantr", "crcl_cg",
    "transplantr::cockcroft_US(creat = <scr_mgdl>, age = <age>, sex = <\"M\"|\"F\">, weight = <weight_kg>)",
    c("*_US wrapper (mg/dL)"), "(140-age)*weight/Scr/72, x0.85 female. Unrounded.",
    function(x) transplantr::cockcroft_US(creat = num(x$scr_mgdl), age = num(x$age), sex = tp_sex(x), weight = num(x$weight_kg)))
add("transplantr", "egfr_schwartz_bedside",
    "transplantr::schwartz_US(creat = <scr_mgdl>, height = <height_cm>)",
    c("*_US wrapper (mg/dL) -> k = 0.413"), "0.413*height/Scr. Unrounded.",
    function(x) transplantr::schwartz_US(creat = num(x$scr_mgdl), height = num(x$height_cm)))
add("transplantr", "meld_classic",
    "transplantr::meld_US(INR = <inr>, bili = <bili_mgdl>, creat = <scr_mgdl>, dialysis = <1|0>)",
    c("*_US wrapper (bilirubin, creatinine in mg/dL)", "dialysis TRUE/FALSE -> 1/0"),
    "Floors bili/creat/INR at 1, caps creat at 4, dialysis -> creat 4; returns 10*round(MELD(i), 10), i.e. UNROUNDED score (no 40 cap applied).",
    function(x) transplantr::meld_US(INR = num(x$inr), bili = num(x$bili_mgdl), creat = num(x$scr_mgdl), dialysis = as.numeric(dia(x))))

# ---------------------------------------- epocakir --------------------------------------------
add("epocakir", "egfr_ckdepi2009",
    "epocakir::eGFR_adult_SCr(<scr_mgdl>, <age>, <male: sex == \"M\">, <black>)  (positional; numeric S3 method)",
    c("sex M/F -> male TRUE/FALSE", "black -> logical", "creatinine passed as plain numeric, interpreted as mg/dL by the numeric method"),
    "Source eGFR_adult_SCr.numeric: 141, -0.329/-0.411, -1.209, 0.993^age, 1.018 F, 1.159 black = CKD-EPI 2009 (no 2021 creatinine equation in 1.0.0). Unrounded.",
    function(x) { chk_sex(x); epocakir::eGFR_adult_SCr(num(x$scr_mgdl), num(x$age), is_m(x), blk(x)) })
add("epocakir", "egfr_schwartz_bedside",
    "epocakir::eGFR_child_SCr(<scr_mgdl>, <height_cm> / 100)  (positional; numeric S3 method)",
    c("height converted cm -> m (height_m = height_cm / 100) because the numeric method computes 41.3 * height / SCr with height in metres"),
    "41.3*height_m/Scr. Unrounded.",
    function(x) epocakir::eGFR_child_SCr(num(x$scr_mgdl), num(x$height_cm) / 100))

# ---------------------------------------- cliot -----------------------------------------------
cl_sex <- function(x) { chk_sex(x); if (is_m(x)) "male" else "female" }
add("cliot", "egfr_ckdepi2009",
    "cliot::ckd_epi_gfr(age = <age>, sex = <\"male\"|\"female\">, creatinine = <scr_mgdl>, race_black = <TRUE|FALSE>, creatinine_units = \"mg/dL\")$eGFR_2009_Creatinine",
    c("sex M/F -> \"male\"/\"female\""),
    "Field eGFR_2009_Creatinine: 141, 0.993^age, 1.018 F, 1.159 black. Rounded to 1 decimal by the library.",
    function(x) cliot::ckd_epi_gfr(age = num(x$age), sex = cl_sex(x), creatinine = num(x$scr_mgdl), race_black = blk(x),
                                   creatinine_units = "mg/dL")$eGFR_2009_Creatinine)
add("cliot", "egfr_ckdepi2021",
    "cliot::ckd_epi_gfr(age = <age>, sex = <\"male\"|\"female\">, creatinine = <scr_mgdl>, creatinine_units = \"mg/dL\")$eGFR_2021_Creatinine",
    c("sex M/F -> \"male\"/\"female\""), "Field eGFR_2021_Creatinine. Rounded to 1 decimal by the library.",
    function(x) cliot::ckd_epi_gfr(age = num(x$age), sex = cl_sex(x), creatinine = num(x$scr_mgdl), creatinine_units = "mg/dL")$eGFR_2021_Creatinine)
add("cliot", "egfr_mdrd175",
    "cliot::mdrd_gfr_equation(creatinine = <scr_mgdl>, age = <age>, sex = <\"male\"|\"female\">, race = <\"black\"|\"other\">, creatinine_units = \"mg/dL\")$MDRD_GFR",
    c("sex M/F -> \"male\"/\"female\"", "black -> race \"black\"/\"other\""),
    "Constant 175, 1.212 black. Rounded to 1 decimal by the library.",
    function(x) cliot::mdrd_gfr_equation(creatinine = num(x$scr_mgdl), age = num(x$age), sex = cl_sex(x),
                                         race = if (blk(x)) "black" else "other", creatinine_units = "mg/dL")$MDRD_GFR)
add("cliot", "crcl_cg",
    "cliot::cockcroft_gault_crcl(sex = <\"male\"|\"female\">, age = <age>, creatinine = <scr_mgdl>, weight_kg = <weight_kg>, creatinine_units = \"mg/dL\")$CrCl_mL_min",
    c("sex M/F -> \"male\"/\"female\"", "height_cm deliberately NOT passed: with height the function switches to IBW/adjusted weight"),
    "Actual body weight when height_cm is NULL. Rounded to 1 decimal by the library.",
    function(x) cliot::cockcroft_gault_crcl(sex = cl_sex(x), age = num(x$age), creatinine = num(x$scr_mgdl),
                                            weight_kg = num(x$weight_kg), creatinine_units = "mg/dL")$CrCl_mL_min)
add("cliot", "egfr_schwartz_bedside",
    "cliot::revised_schwartz_gfr(height = <height_cm>, serum_creatinine = <scr_mgdl>, height_units = \"cm\", creatinine_units = \"mg/dL\")$Estimated_GFR",
    character(0), "0.413*height/Scr. Rounded to 1 decimal by the library.",
    function(x) cliot::revised_schwartz_gfr(height = num(x$height_cm), serum_creatinine = num(x$scr_mgdl),
                                            height_units = "cm", creatinine_units = "mg/dL")$Estimated_GFR)
for (m in list(c("bsa_dubois", "BSA_DuBois_m2"), c("bsa_mosteller", "BSA_Mosteller_m2"), c("bsa_haycock", "BSA_Haycock_m2"),
               c("bsa_gehan_george", "BSA_Gehan_George_m2"), c("bsa_boyd", "BSA_Boyd_m2"), c("bmi", "BMI_kg_m2"))) local({
  calc <- m[1]; fld <- m[2]
  add("cliot", calc, sprintf("cliot::body_mass_index_bsa(weight_kg = <weight_kg>, height_cm = <height_cm>)$%s", fld),
      character(0), "Rounded to 2 decimals by the library.",
      function(x) cliot::body_mass_index_bsa(weight_kg = num(x$weight_kg), height_cm = num(x$height_cm))[[fld]])
})
add("cliot", "ibw_devine",
    "cliot::body_weight_calculations(sex = <\"male\"|\"female\">, height = <height_cm>, actual_weight = 70, height_units = \"cm\", weight_units = \"kg\")$Ideal_Body_Weight_kg",
    c("sex M/F -> \"male\"/\"female\"", "actual_weight is a required argument not used for IBW; runner passes 70 as placeholder"),
    "Devine 50/45.5 + 2.3*(in-60), height_in = cm/2.54; IBW < 0 replaced by 1. Rounded to 1 decimal by the library.",
    function(x) cliot::body_weight_calculations(sex = cl_sex(x), height = num(x$height_cm), actual_weight = 70,
                                                height_units = "cm", weight_units = "kg")$Ideal_Body_Weight_kg)
for (m in list(c("qtc_bazett", "QTc_Bazett"), c("qtc_fridericia", "QTc_Fridericia"),
               c("qtc_framingham", "QTc_Framingham"), c("qtc_hodges", "QTc_Hodges"))) local({
  calc <- m[1]; fld <- m[2]
  add("cliot", calc, sprintf("cliot::calculate_qtc(qt_interval_msec = <qt_ms>, heart_rate_bpm = <hr_bpm>)$%s", fld),
      character(0), "RR = 60/HR s computed inside the library. Rounded to integer ms by the library.",
      function(x) cliot::calculate_qtc(qt_interval_msec = num(x$qt_ms), heart_rate_bpm = num(x$hr_bpm))[[fld]])
})
add("cliot", "meld_classic",
    "cliot::meld_score_pre_2016(bilirubin = <bili_mgdl>, inr = <inr>, creatinine = <scr_mgdl>, on_dialysis = <1|0>)$MELD_Score_Original",
    c("dialysis TRUE/FALSE -> 1/0"),
    "Floors at 1, Scr cap 4, dialysis -> 4; rounded to integer and capped at 40 by the library. (meld_score_original is a byte-identical duplicate.)",
    function(x) cliot::meld_score_pre_2016(bilirubin = num(x$bili_mgdl), inr = num(x$inr), creatinine = num(x$scr_mgdl),
                                           on_dialysis = as.numeric(dia(x)))$MELD_Score_Original)
add("cliot", "meld_na",
    "cliot::meld_na_score_liver(bilirubin = <bili_mgdl>, inr = <inr>, creatinine = <scr_mgdl>, sodium = <na_mmol>, on_dialysis = <1|0>)$MELD_Na_Score",
    c("dialysis TRUE/FALSE -> 1/0"),
    "OPTN 2016 form: MELD(i) rounded to 0.1, Na bounded [125,137], Na term only if MELD(i) > 11; final rounded to integer and capped at 40. (calculate_meld_score is an identical duplicate.)",
    function(x) cliot::meld_na_score_liver(bilirubin = num(x$bili_mgdl), inr = num(x$inr), creatinine = num(x$scr_mgdl),
                                           sodium = num(x$na_mmol), on_dialysis = as.numeric(dia(x)))$MELD_Na_Score)
add("cliot", "fib4",
    "cliot::fib4(age = <age>, ast = <ast_ul>, alt = <alt_ul>, plt = <platelets_1e9l>)",
    character(0), "age*AST/(plt*sqrt(ALT)), platelets in 10^9/L. Unrounded.",
    function(x) cliot::fib4(age = num(x$age), ast = num(x$ast_ul), alt = num(x$alt_ul), plt = num(x$platelets_1e9l)))
add("cliot", "corrected_calcium",
    "cliot::calcium_correction_hypoalbuminemia(calcium = <ca_mgdl>, albumin = <albumin_gdl>, calcium_units = \"mg/dL\", albumin_units = \"g/dL\")$Corrected_Calcium_mg_dL",
    character(0), "Ca + 0.8*(4 - albumin). Rounded to 2 decimals by the library.",
    function(x) cliot::calcium_correction_hypoalbuminemia(calcium = num(x$ca_mgdl), albumin = num(x$albumin_gdl),
                                                          calcium_units = "mg/dL", albumin_units = "g/dL")$Corrected_Calcium_mg_dL)
for (m in list(c("corrected_sodium_katz", "1.6"), c("corrected_sodium_hillier", "2.4"))) local({
  calc <- m[1]; cf <- as.numeric(m[2])
  add("cliot", calc,
      sprintf("cliot::sodium_correction_hyperglycemia(measured_sodium = <na_mmol>, glucose = <glucose_mgdl>, glucose_units = \"mg/dL\", correction_factor = %s)$Corrected_Sodium", m[2]),
      character(0),
      "Documented correction_factor argument selects Katz (1.6, the default) or Hillier (2.4). No correction applied when glucose <= 100 mg/dL. Rounded to 1 decimal by the library.",
      function(x) cliot::sodium_correction_hyperglycemia(measured_sodium = num(x$na_mmol), glucose = num(x$glucose_mgdl),
                                                         glucose_units = "mg/dL", correction_factor = cf)$Corrected_Sodium)
})

# ---------------------------------------- amscorer --------------------------------------------
add("amscorer", "meld_classic",
    "amscorer::meld_pre_2016(data.frame(Creatinine = <scr_mgdl>, Bilirubin = <bili_mgdl>, INR = <inr>, Hemodialysis = <1|0>))$MELD_score",
    c("dialysis TRUE/FALSE -> Hemodialysis 1/0"),
    "Dialysis -> 4, floors at 1, Scr cap 4; rounded to integer and capped at 40 by the library.",
    function(x) amscorer::meld_pre_2016(data.frame(Creatinine = num(x$scr_mgdl), Bilirubin = num(x$bili_mgdl), INR = num(x$inr),
                                                   Hemodialysis = as.numeric(dia(x))))$MELD_score)
add("amscorer", "meld_na",
    "amscorer::meld_NA(data.frame(Creatinine = <scr_mgdl>, Bilirubin = <bili_mgdl>, INR = <inr>, Sodium = <na_mmol>, Hemodialysis = <1|0>))$MELD_na_score",
    c("dialysis TRUE/FALSE -> Hemodialysis 1/0"),
    "Uses the ROUNDED integer MELD from meld_pre_2016 as MELD(i) (OPTN uses MELD(i) rounded to 0.1); Na bounded [125,137]; Na term if MELD(i) > 11; rounded, capped at 40.",
    function(x) amscorer::meld_NA(data.frame(Creatinine = num(x$scr_mgdl), Bilirubin = num(x$bili_mgdl), INR = num(x$inr),
                                             Sodium = num(x$na_mmol), Hemodialysis = as.numeric(dia(x))))$MELD_na_score)
add("amscorer", "meld3",
    "amscorer::meld_3(data.frame(Sex = <1 male|0 female>, Creatinine = <scr_mgdl>, Bilirubin = <bili_mgdl>, INR = <inr>, Sodium = <na_mmol>, Albumin = <albumin_gdl>))$MELD_3",
    c("sex M/F -> Sex 1/0 (documented: Male = 1 / Female = 0)", "dialysis=TRUE cases reported as \"NA\": meld_3 has no dialysis input"),
    "Kim 2021 coefficients, Scr floor 1 cap 3, albumin [1.5,3.5], Na [125,137]; rounded to integer, capped at 40 by the library. No dialysis handling.",
    function(x) {
      chk_sex(x)
      if (dia(x)) return(RUNNER_NA)
      amscorer::meld_3(data.frame(Sex = if (is_m(x)) 1 else 0, Creatinine = num(x$scr_mgdl), Bilirubin = num(x$bili_mgdl),
                                  INR = num(x$inr), Sodium = num(x$na_mmol), Albumin = num(x$albumin_gdl)))$MELD_3
    })

# ==============================================================================================
# v2 ids (SPEC.md "v2 additions"): child_pugh, apri, ldl_friedewald, ldl_sampson, anion_gap,
# serum_osmolality, curb65, cha2ds2_vasc, has_bled.
# Strict input helpers: a missing / wrongly typed canonical input is a runner ERR, never a silent
# default (the v1 helpers above are left unchanged).
# ==============================================================================================
req <- function(x, nm) {
  v <- x[[nm]]
  if (is.null(v) || length(v) != 1) stop(sprintf("runner: missing canonical input '%s'", nm))
  v
}
rnum <- function(x, nm) {
  v <- req(x, nm)
  if (!is.numeric(v) || is.na(v)) stop(sprintf("runner: canonical input '%s' must be a number", nm))
  as.numeric(v)
}
b01 <- function(x, nm) {        # canonical boolean (true/false) -> 1/0, the encoding cliot documents
  v <- req(x, nm)
  if (is.logical(v) && !is.na(v)) return(as.numeric(v))
  if (is.numeric(v) && !is.na(v) && v %in% c(0, 1)) return(as.numeric(v))
  stop(sprintf("runner: canonical input '%s' must be boolean", nm))
}
relabel <- function(x, nm, tbl) {
  v <- req(x, nm)
  if (!is.character(v) || !(v %in% names(tbl)))
    stop(sprintf("runner: canonical input '%s' = '%s' not one of %s", nm, as.character(v), paste(names(tbl), collapse = "/")))
  unname(tbl[[v]])
}
CP_ASCITES <- c("none" = "none", "mild" = "slight", "moderate-severe" = "moderate")
CP_ENCEPH  <- c("none" = "none", "grade1-2" = "grade_1_2", "grade3-4" = "grade_3_4")

# ---------------------------------------- cliot (v2) ------------------------------------------
add("cliot", "child_pugh",
    "cliot::child_pugh_score(bilirubin = <bili_mgdl>, albumin = <albumin_gdl>, inr = <inr>, ascites = <\"none\"|\"slight\"|\"moderate\">, encephalopathy = <\"none\"|\"grade_1_2\"|\"grade_3_4\">, pbc_or_psc = 0, bilirubin_units = \"mg/dL\", albumin_units = \"g/dL\")$Child_Pugh_Score",
    c("ascites none/mild/moderate-severe -> \"none\"/\"slight\"/\"moderate\" (documented options; slight = +2, moderate = +3)",
      "encephalopathy none/grade1-2/grade3-4 -> \"none\"/\"grade_1_2\"/\"grade_3_4\"",
      "pbc_or_psc = 0 (standard bilirubin cut-offs 2/3 mg/dL, not the PBC/PSC 4/10 variant)",
      "bilirubin mg/dL and albumin g/dL passed as-is"),
    "Source: bili <2 / 2-3 / >3; albumin >3.5 / 2.8-3.5 / <2.8; INR <1.7 / 1.7-2.3 / >2.3; ascites and encephalopathy 1/2/3. Integer points, no rounding needed.",
    function(x) cliot::child_pugh_score(bilirubin = rnum(x, "bili_mgdl"), albumin = rnum(x, "albumin_gdl"), inr = rnum(x, "inr"),
                                         ascites = relabel(x, "ascites", CP_ASCITES),
                                         encephalopathy = relabel(x, "encephalopathy", CP_ENCEPH),
                                         pbc_or_psc = 0, bilirubin_units = "mg/dL", albumin_units = "g/dL")$Child_Pugh_Score)
add("cliot", "apri",
    "cliot::apri(ast = <ast_ul>, plt = <platelets_1e9l>)   (only when <ast_uln_ul> == 40)",
    c("cliot::apri has no ULN argument: the ULN is hard-coded as 40 U/L; cases with ast_uln_ul != 40 are reported as \"NA\" (library cannot take them)",
      "platelets passed in 10^9/L (documented: 10^3/uL or 10^9/L)"),
    "Source computes (ast / 40) / (plt * 100), i.e. it DIVIDES by 100 instead of multiplying: results are 1e4 times smaller than Wai 2003 APRI ((AST/ULN)*100/plt), which the Rd cites. Candidate finding. Unrounded.",
    function(x) {
      if (rnum(x, "ast_uln_ul") != 40) return(RUNNER_NA)
      cliot::apri(ast = rnum(x, "ast_ul"), plt = rnum(x, "platelets_1e9l"))
    })
add("cliot", "ldl_friedewald",
    "cliot::calculate_ldl(total_cholesterol = <tc_mgdl>, hdl_cholesterol = <hdl_mgdl>, triglycerides = <tg_mgdl>, units = \"mg/dL\")$LDL_Cholesterol",
    c("all lipids in mg/dL (units = \"mg/dL\")"),
    "Friedewald TC - HDL - TG/5. Rounded to 2 decimals by the library. TG > 400 only sets a Validity note; a value is still returned. No Sampson/Martin option exists in cliot.",
    function(x) cliot::calculate_ldl(total_cholesterol = rnum(x, "tc_mgdl"), hdl_cholesterol = rnum(x, "hdl_mgdl"),
                                     triglycerides = rnum(x, "tg_mgdl"), units = "mg/dL")$LDL_Cholesterol)
add("cliot", "anion_gap",
    "cliot::calculate_anion_gap(sodium = <na_mmol>, chloride = <cl_mmol>, bicarbonate = <hco3_mmol>)$Anion_Gap",
    c("albumin not passed (so no albumin-corrected gap is computed; Anion_Gap is the uncorrected Na - (Cl + HCO3))"),
    "Na - (Cl + HCO3), no potassium. Rounded to 1 decimal by the library.",
    function(x) cliot::calculate_anion_gap(sodium = rnum(x, "na_mmol"), chloride = rnum(x, "cl_mmol"),
                                           bicarbonate = rnum(x, "hco3_mmol"))$Anion_Gap)
add("cliot", "serum_osmolality",
    "cliot::calculate_serum_osmolality(sodium = <na_mmol>, glucose = <glucose_mgdl>, bun = <bun_mgdl>, ethanol = 0, glucose_units = \"mg/dL\", bun_units = \"mg/dL\")$Calculated_Osmolality",
    c("glucose and BUN in mg/dL (the library divides by 18 and 2.8)", "ethanol = 0 (default; adds ethanol/4.6 otherwise)"),
    "2*Na + glucose/18 + BUN/2.8 (+ EtOH/4.6). Rounded to 1 decimal by the library.",
    function(x) cliot::calculate_serum_osmolality(sodium = rnum(x, "na_mmol"), glucose = rnum(x, "glucose_mgdl"), bun = rnum(x, "bun_mgdl"),
                                                  ethanol = 0, glucose_units = "mg/dL", bun_units = "mg/dL")$Calculated_Osmolality)
add("cliot", "curb65",
    "cliot::curb65_pneumonia_severity(confusion = <1|0>, bun = <bun_mgdl>, respiratory_rate = <rr>, systolic_bp = <sbp>, diastolic_bp = <dbp>, age = <age>, bun_units = \"mg/dL\")$CURB65_Score",
    c("confusion TRUE/FALSE -> 1/0 (documented numeric 0/1)", "BUN in mg/dL (bun_units = \"mg/dL\"; no conversion)"),
    "Source: confusion == 1; BUN > 19 mg/dL (mmol/L input is multiplied by 2.8 first, not exercised); RR >= 30; SBP < 90 or DBP <= 60; age >= 65. Integer.",
    function(x) cliot::curb65_pneumonia_severity(confusion = b01(x, "confusion"), bun = rnum(x, "bun_mgdl"), respiratory_rate = rnum(x, "rr"),
                                                 systolic_bp = rnum(x, "sbp"), diastolic_bp = rnum(x, "dbp"), age = rnum(x, "age"),
                                                 bun_units = "mg/dL")$CURB65_Score)
add("cliot", "cha2ds2_vasc",
    "cliot::cha2ds2_vasc_score(age = <age>, sex = <\"male\"|\"female\">, chf_history = <1|0>, hypertension_history = <1|0>, stroke_tia_history = <1|0>, vascular_disease_history = <1|0>, diabetes_history = <1|0>)$CHA2DS2_VASc_Score",
    c("sex M/F -> \"male\"/\"female\" (library lower-cases; documented \"Male\"/\"Female\")", "booleans TRUE/FALSE -> 1/0 (documented numeric 0/1)"),
    "Source: CHF 1, HTN 1, age >= 75 -> 2 else >= 65 -> 1, DM 1, stroke/TIA 2, vascular 1, female 1. Integer.",
    function(x) { chk_sex(x)
      cliot::cha2ds2_vasc_score(age = rnum(x, "age"), sex = cl_sex(x), chf_history = b01(x, "chf"), hypertension_history = b01(x, "htn"),
                                stroke_tia_history = b01(x, "stroke_tia"), vascular_disease_history = b01(x, "vascular"),
                                diabetes_history = b01(x, "diabetes"))$CHA2DS2_VASc_Score })
add("cliot", "has_bled",
    "cliot::has_bled_score(hypertension = <htn_uncontrolled 1|0>, abnormal_renal_function = <1|0>, abnormal_liver_function = <1|0>, stroke_history = <1|0>, bleeding_history = <1|0>, labile_inr = <1|0>, elderly_gt_65 = <as.numeric(age > 65)>, drug_usage = <1|0>, alcohol_usage = <1|0>)$HAS_BLED_Score",
    c("booleans TRUE/FALSE -> 1/0 (documented numeric 0/1)",
      "elderly_gt_65 is a boolean argument (the library takes no age): the RUNNER derives it as age > 65, following SPEC and the library's own documentation ('Age > 65 years'). The age threshold itself is therefore not under test for this library."),
    "Each of the nine items adds 1 point. Integer.",
    function(x) cliot::has_bled_score(hypertension = b01(x, "htn_uncontrolled"), abnormal_renal_function = b01(x, "abnormal_renal"),
                                      abnormal_liver_function = b01(x, "abnormal_liver"), stroke_history = b01(x, "stroke"),
                                      bleeding_history = b01(x, "bleeding"), labile_inr = b01(x, "labile_inr"),
                                      elderly_gt_65 = as.numeric(rnum(x, "age") > 65), drug_usage = b01(x, "drugs"),
                                      alcohol_usage = b01(x, "alcohol"))$HAS_BLED_Score)

# ---------------------------------------- transplantr (v2) ------------------------------------
add("transplantr", "apri",
    "transplantr::apri(ast = <ast_ul>, plt = <platelets_1e9l>, ast_uln = <ast_uln_ul>)",
    c("AST in IU/L, platelets in 10^9/L, ULN passed through (no conversion)"),
    "Source: ast / ast_uln / plt * 100 = Wai 2003 APRI (docs cite Lin 2011 meta-analysis). Unrounded.",
    function(x) transplantr::apri(ast = rnum(x, "ast_ul"), plt = rnum(x, "platelets_1e9l"), ast_uln = rnum(x, "ast_uln_ul")))

# Functions deliberately NOT mapped to an id (variant differs from / is ambiguous against SPEC).
# Their outputs go to <outdir>/r_extra/unmapped_*.json for information only (not scored).
UNMAPPED <- list(
  list(lib = "transplantr", calc = "meld_na", name = "transplantr__meld_na_US",
       call = "transplantr::meld_na_US(INR = <inr>, bili = <bili_mgdl>, creat = <scr_mgdl>, Na = <na_mmol>, dialysis = <1|0>)",
       why = "Implements MELD - Na - 0.025*MELD*(140 - Na) + 140 (Kim 2008 form) with no Na bounds and no Scr cap at 4; docs cite Biggins 2006. Neither matches SPEC meld_na (OPTN 2016).",
       fn = function(x) transplantr::meld_na_US(INR = num(x$inr), bili = num(x$bili_mgdl), creat = num(x$scr_mgdl),
                                                Na = num(x$na_mmol), dialysis = as.numeric(dia(x))))
)

# ----------------------------------------------------------------------------------------------
# evaluation
# ----------------------------------------------------------------------------------------------
oneline <- function(s) gsub("[\r\n\t]+", " ", paste(s, collapse = " "))

eval_case <- function(fn, inputs) {
  warns <- character(0)
  res <- NULL
  utils::capture.output({
    res <- tryCatch(
      withCallingHandlers(fn(inputs),
        warning = function(w) { warns <<- c(warns, conditionMessage(w)); invokeRestart("muffleWarning") },
        message = function(m) invokeRestart("muffleMessage")),
      error = function(e) structure(list(msg = conditionMessage(e)), class = "runner_err"))
  }, type = "output")
  wtxt <- if (length(warns)) oneline(unique(warns)) else NULL
  out <- tryCatch({
    if (inherits(res, "runner_err")) {
      paste0("ERR:", oneline(res$msg))
    } else if (inherits(res, "runner_na")) {
      "NA"
    } else if (is.null(res) || length(res) == 0) {
      "ERR:library returned an empty result"
    } else if (length(res) != 1) {
      paste0("ERR:library returned ", length(res), " values for one case")
    } else if (is.character(res) || is.factor(res)) {
      paste0("ERR:library returned non-numeric value: ", oneline(as.character(res)))
    } else {
      v <- suppressWarnings(as.numeric(unclass(res)))
      if (is.na(v) && !is.nan(v)) {
        paste0("ERR:library returned NA", if (!is.null(wtxt)) paste0(" [warnings: ", wtxt, "]") else "")
      } else if (!is.finite(v)) {
        paste0("ERR:non-finite result ", format(v))
      } else v
    }
  }, error = function(e) paste0("ERR:runner could not interpret result: ", oneline(conditionMessage(e))))
  list(value = out, warnings = wtxt)
}

with_defaults <- function(inp) {
  if (is.null(inp$black)) inp$black <- FALSE
  if (is.null(inp$dialysis)) inp$dialysis <- FALSE
  inp
}

write_json_obj <- function(obj, path) {
  if (length(obj) == 0) { writeLines("{}", path); return(invisible()) }
  writeLines(jsonlite::toJSON(obj, auto_unbox = TRUE, digits = NA, null = "null", na = "string"), path)
}

# ----------------------------------------------------------------------------------------------
# smoke: one known call per package (expected values hand-computed from the published formulas)
# ----------------------------------------------------------------------------------------------
smoke <- function() {
  s <- function(label, expr, expected) {
    v <- tryCatch(withCallingHandlers(expr, warning = function(w) invokeRestart("muffleWarning")),
                  error = function(e) paste("ERROR:", conditionMessage(e)))
    cat(sprintf("SMOKE %-58s got=%s expected~%s\n", label, paste(format(unlist(v), digits = 10), collapse = ","), expected))
  }
  cat("=== smoke calls (male 50y Scr 1.0 mg/dL: CKD-EPI 2021 = 91.6915, 2009 = 87.3697, 2009 black = 101.2615) ===\n")
  if (have[["admiral"]]) {
    s("admiral compute_egfr CKD-EPI", admiral::compute_egfr(creat = 1.0, creatu = "CV", age = 50, sex = "M", method = "CKD-EPI"), "91.6915")
    s("admiral compute_bsa DuBois 70kg 175cm", admiral::compute_bsa(height = 175, weight = 70, method = "DuBois-DuBois"), "1.848143")
    s("admiral compute_qtc Sagie QT400 RR800", admiral::compute_qtc(qt = 400, rr = 800, method = "Sagie"), "430.8")
    s("admiral compute_bmi 70kg 175cm", admiral::compute_bmi(height = 175, weight = 70), "22.857143")
  } else cat("SMOKE admiral NOT INSTALLED\n")
  if (have[["clinPK"]]) {
    s("clinPK calc_egfr ckd_epi black", clinPK::calc_egfr(method = "ckd_epi", sex = "male", age = 50, scr = 1.0, scr_unit = "mg/dl", race = "black", verbose = FALSE)$value, "101.2615")
    s("clinPK calc_ibw devine M 180cm", clinPK::calc_ibw(height = 180, age = 40, sex = "male"), "74.992")
    s("clinPK calc_bsa mosteller", clinPK::calc_bsa(weight = 70, height = 175, method = "mosteller")$value, "1.844662")
  } else cat("SMOKE clinPK NOT INSTALLED\n")
  if (have[["kidney.epi"]]) {
    s("kidney.epi ckdepi2009 black, length 2 (runner's call shape)", kidney.epi::egfr.ckdepi.cr.2009(creatinine = c(1, 1), age = c(50, 50), sex = c("Male", "Male"), ethnicity = c("Afroamerican", "Afroamerican"), creatinine_units = "mg/dl"), "~101.26 (library constant 163)")
    s("kidney.epi ckdepi2009 black, length 1 (scalar quirk check)", kidney.epi::egfr.ckdepi.cr.2009(creatinine = 1, age = 50, sex = "Male", ethnicity = "Afroamerican", creatinine_units = "mg/dl"), "if ~87.4 the scalar ethnicity drop is confirmed")
    s("kidney.epi ckdepi2021", kidney.epi::egfr.ckdepi.cr.2021(creatinine = c(1, 1), age = c(50, 50), sex = c("Male", "Male"), creatinine_units = "mg/dl"), "91.69")
    s("kidney.epi ckdepi2021 age 18 (boundary check)", kidney.epi::egfr.ckdepi.cr.2021(creatinine = c(1, 1), age = c(18, 18), sex = c("Male", "Male"), creatinine_units = "mg/dl"), "NA if age 18 rejected")
  } else cat("SMOKE kidney.epi NOT INSTALLED\n")
  if (have[["nephro"]]) {
    s("nephro CKDEpi2021.creat", nephro::CKDEpi2021.creat(1.0, 1, 50), "91.6915")
    s("nephro MDRD4 186 M60 1.2", nephro::MDRD4(1.2, 1, 60, 0, method = "other"), "65.6407")
  } else cat("SMOKE nephro NOT INSTALLED\n")
  if (have[["egfr"]]) {
    s("egfr egfr_ckdepi_cr_2009 black", egfr::egfr_ckdepi_cr_2009(creatinine = 1, age = 50, sex = "male", ethnicity = "black"), "101.2615")
    s("egfr egfr_schwartz 120cm 0.5", egfr::egfr_schwartz(creatinine = 0.5, height = 120), "99.12")
  } else cat("SMOKE egfr NOT INSTALLED\n")
  if (have[["transplantr"]]) {
    s("transplantr meld_US b2 i1.5 c2", transplantr::meld_US(INR = 1.5, bili = 2, creat = 2, dialysis = 0), "20.2247")
    s("transplantr ckd_epi_US", transplantr::ckd_epi_US(creat = 1, age = 50, sex = "M", ethnicity = "non-black"), "87.3697")
    s("transplantr ibw M 180 (NOT Devine; unmapped)", transplantr::ibw(height = 180, sex = "M"), "74.52 (BMI-23 formula), Devine would be 74.99")
    s("transplantr apri AST80 plt100 ULN40", transplantr::apri(ast = 80, plt = 100, ast_uln = 40), "2")
    s("transplantr apri AST20 plt50 ULN35", transplantr::apri(ast = 20, plt = 50, ast_uln = 35), "1.142857")
  } else cat("SMOKE transplantr NOT INSTALLED\n")
  if (have[["epocakir"]]) {
    s("epocakir eGFR_adult_SCr", epocakir::eGFR_adult_SCr(1.0, 50, TRUE, FALSE), "87.3697")
    s("epocakir eGFR_child_SCr 1.2 m 0.5", epocakir::eGFR_child_SCr(0.5, 1.2), "99.12")
  } else cat("SMOKE epocakir NOT INSTALLED\n")
  if (have[["cliot"]]) {
    s("cliot ckd_epi_gfr 2021", cliot::ckd_epi_gfr(age = 50, sex = "male", creatinine = 1.0)$eGFR_2021_Creatinine, "91.7")
    s("cliot calculate_qtc Hodges QT400 HR75", cliot::calculate_qtc(400, 75)$QTc_Hodges, "426 (426.25 rounded)")
    s("cliot meld_na_score_liver", cliot::meld_na_score_liver(bilirubin = 2, inr = 1.5, creatinine = 2, sodium = 130)$MELD_Na_Score, "integer")
    # v2 smoke (expected values hand-computed from the published definitions)
    s("cliot child_pugh_score b2.5 alb3.0 inr1.8 slight none", cliot::child_pugh_score(bilirubin = 2.5, albumin = 3.0, inr = 1.8, ascites = "slight", encephalopathy = "none")$Child_Pugh_Score, "9 (2+2+2+2+1)")
    s("cliot apri AST80 plt100 (ULN fixed 40)", cliot::apri(ast = 80, plt = 100), "2 per Wai 2003; 2e-04 if the /(plt*100) bug is confirmed")
    s("cliot calculate_ldl TC200 HDL50 TG150", cliot::calculate_ldl(200, 50, 150)$LDL_Cholesterol, "120")
    s("cliot calculate_anion_gap 140/105/24", cliot::calculate_anion_gap(140, 105, 24)$Anion_Gap, "11")
    s("cliot calculate_serum_osmolality Na140 glu90 BUN14", cliot::calculate_serum_osmolality(140, 90, 14)$Calculated_Osmolality, "290 (280+5+5)")
    s("cliot curb65 C1 BUN20 RR30 SBP120 DBP61 age65", cliot::curb65_pneumonia_severity(1, 20, 30, 120, 61, 65)$CURB65_Score, "4")
    s("cliot cha2ds2_vasc F75 all items", cliot::cha2ds2_vasc_score(75, "female", 1, 1, 1, 1, 1)$CHA2DS2_VASc_Score, "9")
    s("cliot cha2ds2_vasc M64 no items", cliot::cha2ds2_vasc_score(64, "male", 0, 0, 0, 0, 0)$CHA2DS2_VASc_Score, "0")
    s("cliot has_bled all items", cliot::has_bled_score(1, 1, 1, 1, 1, 1, 1, 1, 1)$HAS_BLED_Score, "9")
  } else cat("SMOKE cliot NOT INSTALLED\n")
  if (have[["amscorer"]]) {
    s("amscorer meld_pre_2016", amscorer::meld_pre_2016(data.frame(Creatinine = 2, Bilirubin = 2, INR = 1.5, Hemodialysis = 0))$MELD_score, "20")
    s("amscorer meld_3 Kim2021 example (M, Cr1.2 bili2.5 INR1 Na131 alb3.8)", amscorer::meld_3(data.frame(Sex = 1, Creatinine = 1.2, Bilirubin = 2.5, INR = 1.0, Sodium = 131, Albumin = 3.8))$MELD_3, "16")
  } else cat("SMOKE amscorer NOT INSTALLED\n")
  # v2: run canonical inputs through the runner's own mapping functions (exercises the label /
  # boolean / ULN handling, not just the library call). Expected values hand-computed from SPEC.
  v2c <- list(
    list("child_pugh", list(bili_mgdl = 2.5, albumin_gdl = 3.0, inr = 1.8, ascites = "mild", encephalopathy = "none"), "9"),
    list("child_pugh", list(bili_mgdl = 3.1, albumin_gdl = 2.7, inr = 2.4, ascites = "moderate-severe", encephalopathy = "grade3-4"), "15"),
    list("child_pugh", list(bili_mgdl = 1.9, albumin_gdl = 3.6, inr = 1.6, ascites = "none", encephalopathy = "grade1-2"), "6"),
    list("apri", list(ast_ul = 80, ast_uln_ul = 40, platelets_1e9l = 100), "2 (cliot: 2e-04 if bug confirmed)"),
    list("apri", list(ast_ul = 20, ast_uln_ul = 35, platelets_1e9l = 50), "1.142857 (cliot: NA, ULN != 40)"),
    list("ldl_friedewald", list(tc_mgdl = 200, hdl_mgdl = 50, tg_mgdl = 150), "120"),
    list("anion_gap", list(na_mmol = 140, cl_mmol = 105, hco3_mmol = 24), "11"),
    list("serum_osmolality", list(na_mmol = 140, glucose_mgdl = 90, bun_mgdl = 14), "290"),
    list("curb65", list(confusion = TRUE, bun_mgdl = 20, rr = 30, sbp = 120, dbp = 61, age = 65), "4"),
    list("curb65", list(confusion = FALSE, bun_mgdl = 19, rr = 29, sbp = 90, dbp = 60, age = 64), "1 (DBP 60 <= 60)"),
    list("cha2ds2_vasc", list(age = 75, sex = "F", chf = TRUE, htn = TRUE, stroke_tia = TRUE, vascular = TRUE, diabetes = TRUE), "9"),
    list("cha2ds2_vasc", list(age = 65, sex = "M", chf = FALSE, htn = FALSE, stroke_tia = FALSE, vascular = FALSE, diabetes = FALSE), "1"),
    list("has_bled", list(htn_uncontrolled = TRUE, abnormal_renal = TRUE, abnormal_liver = FALSE, stroke = TRUE, bleeding = FALSE,
                          labile_inr = TRUE, age = 66, drugs = FALSE, alcohol = TRUE), "6"),
    list("has_bled", list(htn_uncontrolled = FALSE, abnormal_renal = FALSE, abnormal_liver = FALSE, stroke = FALSE, bleeding = FALSE,
                          labile_inr = FALSE, age = 65, drugs = FALSE, alcohol = FALSE), "0 (age 65 is not > 65)"))
  for (m in MAP) {
    if (!isTRUE(have[[m$lib]])) next
    for (t in v2c) if (identical(t[[1]], m$calc)) {
      r <- eval_case(m$fn, with_defaults(t[[2]]))
      cat(sprintf("SMOKE map %-12s %-18s got=%s expected~%s\n", m$lib, m$calc, format(r$value, digits = 10), t[[3]]))
    }
  }
  cat("=== end smoke ===\n")
}

cat("R runner; R", as.character(getRversion()), "\n")
for (p in LIBS) cat(sprintf("  %-12s %s\n", p, if (have[[p]]) lib_version(p) else "NOT INSTALLED"))
smoke()
if (smoke_only) quit(save = "no", status = 0)

cases_path <- argv[1]
outdir <- argv[2]
dir.create(outdir, recursive = TRUE, showWarnings = FALSE)
extradir <- file.path(outdir, "r_extra")
dir.create(extradir, recursive = TRUE, showWarnings = FALSE)

cases <- jsonlite::fromJSON(cases_path, simplifyVector = FALSE)
cat("cases:", length(cases), "\n")

prov_path <- file.path(outdir, "provenance.json")
prov <- if (file.exists(prov_path)) tryCatch(jsonlite::fromJSON(prov_path, simplifyVector = FALSE), error = function(e) list()) else list()
if (!is.list(prov) || is.null(names(prov)) && length(prov) > 0) prov <- list()

for (p in LIBS) {
  maps <- Filter(function(m) m$lib == p, MAP)
  by_calc <- setNames(maps, vapply(maps, function(m) m$calc, ""))
  entry <- list(runner = "runners/r/run.R", language = "R", package = p, version = lib_version(p),
                installed = have[[p]], r_version = as.character(getRversion()), calcs = list())
  for (m in maps) entry$calcs[[m$calc]] <- list(call = m$call, conversions = as.list(m$conv), notes = m$notes)
  um <- Filter(function(u) u$lib == p, UNMAPPED)
  if (length(um)) entry$unmapped <- lapply(um, function(u) list(function_call = u$call, nearest_id = u$calc, reason = u$why))
  prov[[p]] <- entry
  if (!have[[p]]) { cat(sprintf("%-12s not installed: no results file written\n", p)); next }

  res <- list(); warn <- list(); n_err <- 0L
  for (cs in cases) {
    m <- by_calc[[cs$calc]]
    if (is.null(m)) next                       # library does not provide this calculator
    r <- eval_case(m$fn, with_defaults(cs$inputs))
    key <- as.character(cs$id)
    res[[key]] <- r$value
    if (!is.null(r$warnings)) warn[[key]] <- r$warnings
    if (is.character(r$value) && startsWith(r$value, "ERR:")) n_err <- n_err + 1L
  }
  write_json_obj(res, file.path(outdir, paste0(p, ".json")))
  write_json_obj(warn, file.path(extradir, paste0("warnings_", p, ".json")))
  cat(sprintf("%-12s %s: %d results, %d ERR, calcs: %s\n", p, lib_version(p), length(res), n_err,
              paste(names(by_calc), collapse = ",")))

  for (u in um) {
    ures <- list()
    for (cs in cases) if (identical(cs$calc, u$calc)) ures[[as.character(cs$id)]] <- eval_case(u$fn, with_defaults(cs$inputs))$value
    write_json_obj(ures, file.path(extradir, paste0("unmapped_", u$name, ".json")))
  }
}

writeLines(jsonlite::toJSON(prov, auto_unbox = TRUE, pretty = TRUE, null = "null"), prov_path)
cat("wrote", prov_path, "\n")
