#!/usr/bin/env python3
"""Python-library runner for the clincalc-audit (SPEC.md v1 + "v2 additions").

Usage: python -I runner.py <cases.json> <outdir>

For every library below, every case is evaluated if the library provides that
calculator id, giving one of: the library's value, "ERR:<message>", or "NA" (the
library does not provide / we did not map that id). Writes
<outdir>/results/<lib>.json, <outdir>/provenance.json and, for transparency,
<outdir>/raw/<lib>.json (the library's full raw return value per case, where it
returns more than a bare number).

Rules followed (see NOTES.md): canonical inputs are converted only to the units
the library documents; the library's output is never rounded, clamped or
otherwise changed. Where a library returns a dict, the runner *selects* the
documented field; that selection is recorded in provenance.
"""
from __future__ import annotations

import json
import math
import os
import sys
import traceback
from importlib import metadata

# Canonical conversion constants from SPEC.md (only those actually used here).
CREA_UMOL_PER_MGDL = 88.4
GLUCOSE_MGDL_PER_MMOL = 18.016
CM_PER_INCH = 2.54
# v2: BUN mg/dL -> urea mmol/L (urea nitrogen 28 g/mol; same /2.8 the SPEC osmolality formula uses).
BUN_MGDL_PER_UREA_MMOL = 2.8

# v2 runner-applied thresholds, used only where a library takes a pre-thresholded boolean / category
# instead of the raw value. Provenance flags every such input as "runner_derived_inputs": for those
# items the library is only tested on its summation, not on the threshold.
HASBLED_ELDERLY_AGE_GT = 65          # SPEC: elderly = age > 65
CURB65_BUN_GT = 19                   # SPEC: BUN > 19 mg/dL
CURB65_RR_GE = 30
CURB65_SBP_LT, CURB65_DBP_LE = 90, 60
CURB65_AGE_GE = 65


def _curb65_flags(i):
    return {"confusion": bool(i["confusion"]), "bun": i["bun_mgdl"] > CURB65_BUN_GT,
            "rr": i["rr"] >= CURB65_RR_GE, "bp": i["sbp"] < CURB65_SBP_LT or i["dbp"] <= CURB65_DBP_LE,
            "age": i["age"] >= CURB65_AGE_GE}


CURB65_DERIVED = {"bun": "bun_mgdl > 19", "rr": "rr >= 30", "bp": "sbp < 90 or dbp <= 60", "age": "age >= 65"}

# MELD 3.0 implementations need an age; SPEC's meld3 inputs have none. Every
# library only uses age to switch to the 12-17 adolescent branch, so any adult
# age gives the adult equation. We use the case's "age" if present, else this.
MELD3_DEFAULT_ADULT_AGE = 40


def _int_if_integral(x):
    """Pass integral floats as int (libraries that declare `age: int`/u8 reject 50.0).

    Non-integral values are passed unchanged so the library decides what to do.
    """
    if isinstance(x, float) and x.is_integer():
        return int(x)
    return x


def _dist_version(dist):
    try:
        return metadata.version(dist)
    except Exception as e:  # noqa: BLE001
        return f"unknown ({e})"


# ---------------------------------------------------------------------------
# Library adapters. Each returns (name, meta, calcs) where calcs maps
# calc id -> (fn(inputs) -> raw, extract(raw) -> value, provenance dict).
# ---------------------------------------------------------------------------

def lib_clincalc():
    import clincalc

    def call(name, args):
        return clincalc.calculate(name, args)

    def sexw(s):
        return {"M": "male", "F": "female"}[s]

    def res(r):
        return r["result"]

    def work(key):
        return lambda r: r["working"][key]

    calcs = {}

    def reg(cid, name, argf, extract, field, note="", conversions=None, derived=None):
        prov = {"call": f"clincalc.calculate({name!r}, args)", "output_field": field,
                "args": argf.__doc__, "notes": note}
        if conversions:
            prov["conversions"] = conversions
        if derived:
            prov["runner_derived_inputs"] = derived
        calcs[cid] = (lambda i, n=name, f=argf: call(n, f(i)), extract, prov)

    def a_egfr(i):
        """{'age': int(age), 'sex': 'male'|'female' (M|F), 'creatinine': scr_mgdl, 'creatinine_unit': 'mg/dL'}"""
        return {"age": _int_if_integral(i["age"]), "sex": sexw(i["sex"]),
                "creatinine": i["scr_mgdl"], "creatinine_unit": "mg/dL"}
    reg("egfr_ckdepi2021", "egfr", a_egfr, res, "result",
        "Source src/calculators/egfr.rs: CKD-EPI 2021 (142, 0.9938^age, -1.200, 1.012). Result is "
        "rounded to an integer by the library (egfr_raw.round() as u32). Age is u8: non-integer age -> ERR.")

    def a_cg(i):
        """{'age': int(age), 'weight_kg': weight_kg, 'sex': 'male'|'female', 'creatinine': scr_mgdl, 'creatinine_unit': 'mg/dL'}"""
        return {"age": _int_if_integral(i["age"]), "weight_kg": i["weight_kg"], "sex": sexw(i["sex"]),
                "creatinine": i["scr_mgdl"], "creatinine_unit": "mg/dL"}
    reg("crcl_cg", "cockcroft_gault", a_cg, res, "result",
        "(140-age)*wt/(72*Scr) *0.85 F, actual supplied weight. Library rounds result to 1 dp. Age >= 18 required.")

    def a_bsa(i):
        """{'height_cm': height_cm, 'weight_kg': weight_kg}"""
        return {"height_cm": i["height_cm"], "weight_kg": i["weight_kg"]}
    reg("bsa_mosteller", "body_surface_area", a_bsa, res, "result",
        "Mosteller sqrt(h*w/3600). Library rounds result to 2 dp; unrounded value is in "
        "working.body_surface_area_m2_unrounded (reported under lib 'clincalc__unrounded').")

    reg("bmi", "bmi", a_bsa, res, "result", "w/(h/100)^2; library rounds result to 1 dp. Rejects weight<20 kg or height<50 cm.")

    def a_ibw(i):
        """{'sex': 'Male'|'Female' (capitalised enum, unlike egfr), 'height_cm': height_cm}"""
        return {"sex": {"M": "Male", "F": "Female"}[i["sex"]], "height_cm": i["height_cm"]}
    reg("ibw_devine", "ideal_body_weight", a_ibw, res, "result",
        "Devine 50/45.5 + 2.3*(h/2.54 - 60). Library rounds to 1 dp and rejects height < 152.4 cm.")

    def a_qtc(i):
        """{'qt_ms': qt_ms, 'heart_rate_bpm': hr_bpm}"""
        return {"qt_ms": i["qt_ms"], "heart_rate_bpm": i["hr_bpm"]}
    qn = "One 'qtc' call returns all four; every value is rounded to an integer (round0) by the library."
    reg("qtc_bazett", "qtc", a_qtc, res, "result", qn)
    reg("qtc_fridericia", "qtc", a_qtc, work("fridericia_ms"), "working.fridericia_ms", qn)
    reg("qtc_framingham", "qtc", a_qtc, work("framingham_ms"), "working.framingham_ms", qn)
    reg("qtc_hodges", "qtc", a_qtc, work("hodges_ms"), "working.hodges_ms", qn)

    def a_meld(i):
        """{'bilirubin': bili_mgdl, 'bilirubin_unit': 'mg/dL', 'inr': inr, 'creatinine': scr_mgdl, 'creatinine_unit': 'mg/dL', 'dialysis_twice_past_week': dialysis}"""
        return {"bilirubin": i["bili_mgdl"], "bilirubin_unit": "mg/dL", "inr": i["inr"],
                "creatinine": i["scr_mgdl"], "creatinine_unit": "mg/dL",
                "dialysis_twice_past_week": bool(i["dialysis"])}
    reg("meld_classic", "meld", a_meld, res, "result",
        "Original MELD 3.78/11.2/9.57/6.43, floors at 1, Scr cap 4, dialysis->4. result = rounded integer "
        "clamped to 6-40; unrounded working.raw_score reported under 'clincalc__unrounded'.")

    def a_meld3(i):
        """{'registration_age_years': int(age if given else 40), 'female_for_adult_meld': sex=='F', 'bilirubin': bili_mgdl, 'bilirubin_unit': 'mg/dL', 'inr': inr, 'creatinine': scr_mgdl, 'creatinine_unit': 'mg/dL', 'sodium_mmol_l': na_mmol, 'albumin': albumin_gdl, 'albumin_unit': 'g/dL', 'qualifying_dialysis_in_prior_7_days': dialysis}"""
        return {"registration_age_years": _int_if_integral(i.get("age", MELD3_DEFAULT_ADULT_AGE)),
                "female_for_adult_meld": i["sex"] == "F",
                "bilirubin": i["bili_mgdl"], "bilirubin_unit": "mg/dL", "inr": i["inr"],
                "creatinine": i["scr_mgdl"], "creatinine_unit": "mg/dL", "sodium_mmol_l": i["na_mmol"],
                "albumin": i["albumin_gdl"], "albumin_unit": "g/dL",
                "qualifying_dialysis_in_prior_7_days": bool(i["dialysis"])}
    reg("meld3", "meld_3", a_meld3, res, "result",
        "Kim 2021 coefficients; bounds bili>=1, INR>=1, Scr 1-3 (dialysis->3), Na 125-137, alb 1.5-3.5. "
        "result = rounded integer clamped 6-40; unrounded working.raw_policy_score under 'clincalc__unrounded'. "
        "registration_age_years is injected (adult default 40) because SPEC meld3 has no age.")

    def a_fib4(i):
        """{'age': int(age), 'ast': ast_ul, 'alt': alt_ul, 'platelets': platelets_1e9l}"""
        return {"age": _int_if_integral(i["age"]), "ast": i["ast_ul"], "alt": i["alt_ul"],
                "platelets": i["platelets_1e9l"]}
    reg("fib4", "fib4", a_fib4, res, "result", "age*AST/(plt*sqrt(ALT)); library rounds to 2 dp; age is u8.")

    def a_ca(i):
        """{'calcium': ca_mgdl, 'calcium_unit': 'mg/dL', 'albumin': albumin_gdl, 'albumin_unit': 'g/dL'}"""
        return {"calcium": i["ca_mgdl"], "calcium_unit": "mg/dL", "albumin": i["albumin_gdl"], "albumin_unit": "g/dL"}
    reg("corrected_calcium", "corrected_calcium", a_ca, res, "result",
        "mg/dL branch: Ca + 0.8*(4 - alb_g/L/10) (library converts g/dL*10 then /10). Rounded to 2 dp. "
        "Rejects albumin outside 10-70 g/L.")

    def a_na(method):
        def f(i):
            return {"sodium": i["na_mmol"], "glucose": i["glucose_mgdl"], "glucose_unit": "mg/dL", "method": method}
        f.__doc__ = ("{'sodium': na_mmol, 'glucose': glucose_mgdl, 'glucose_unit': 'mg/dL', 'method': '%s'}" % method)
        return f
    nn = "Na + factor*(glu-100)/100; rounded to 1 dp; rejects glucose < 100 mg/dL (ERR)."
    reg("corrected_sodium_katz", "corrected_sodium", a_na("katz"), res, "result", nn)
    reg("corrected_sodium_hillier", "corrected_sodium", a_na("hillier"), res, "result", nn)

    # ---- v2 ids (SPEC "v2 additions") ----
    # The published input schema (get_schema('child_pugh')) lists encephalopathy as
    # none|grade1-2|grade3-4, but the Rust enum is #[serde(rename_all = "kebab-case")] on
    # Grade1To2/Grade3To4, so the deserializer only accepts grade1-to2|grade3-to4 and rejects the
    # schema's own values ("unknown variant `grade1-2`"). calculate() does not validate against the
    # schema. The runner passes the accepted spelling so the arithmetic can be scored; the mismatch
    # is a separate interface defect recorded in provenance and NOTES.md.
    cp_enc = {"none": "none", "grade1-2": "grade1-to2", "grade3-4": "grade3-to4"}

    def a_cp(i):
        """{'bilirubin': bili_mgdl, 'bilirubin_unit': 'mg/dL', 'albumin': albumin_gdl, 'albumin_unit': 'g/dL', 'inr': inr, 'ascites': ascites (same enum as canonical), 'encephalopathy': 'none'|'grade1-to2'|'grade3-to4' (canonical none|grade1-2|grade3-4)}"""
        return {"bilirubin": i["bili_mgdl"], "bilirubin_unit": "mg/dL", "albumin": i["albumin_gdl"],
                "albumin_unit": "g/dL", "inr": i["inr"], "ascites": i["ascites"],
                "encephalopathy": cp_enc[i["encephalopathy"]]}
    reg("child_pugh", "child_pugh", a_cp, res, "result",
        "Source src/calculators/child_pugh.rs: bili <2 / <=3 / >3; albumin >3.5 / >=2.8 / <2.8; INR <1.7 / <=2.3 / "
        ">2.3; ascites enum none|mild|moderate-severe (same as canonical). Integer result. Rejects bili/albumin/INR "
        "<= 0. INTERFACE DEFECT: the library's own JSON schema documents encephalopathy values 'grade1-2'/'grade3-4', "
        "which calculate() rejects with 'unknown variant'; only 'grade1-to2'/'grade3-to4' (serde kebab-case of "
        "Grade1To2/Grade3To4) are accepted. The runner passes the accepted spelling.")

    def a_ldl(i):
        """{'total_cholesterol': tc_mgdl, 'hdl_cholesterol': hdl_mgdl, 'triglycerides': tg_mgdl, 'unit': 'mg/dL'}"""
        return {"total_cholesterol": i["tc_mgdl"], "hdl_cholesterol": i["hdl_mgdl"],
                "triglycerides": i["tg_mgdl"], "unit": "mg/dL"}

    def ldl_field(key):
        def f(r):
            v = r["result"][key]
            if v is None:
                raise ValueError(f"library reported result.{key} = null (method outside its TG range, or a "
                                 f"negative estimate suppressed; see raw working.suppressed_negative_estimates)")
            return v
        return f
    ln = ("Source src/calculators/ldl_cholesterol.rs. One call returns Friedewald, Martin-Hopkins and Sampson-NIH. "
          "Values rounded to 1 dp by the library (mg/dL). Negative estimates are returned as null (not clamped) "
          "-> ERR. Rejects HDL > TC. ")
    reg("ldl_friedewald", "ldl_cholesterol", a_ldl, ldl_field("ldl_friedewald"), "result.ldl_friedewald",
        ln + "Friedewald = (TC-HDL) - TG/5, reported only when TG < 400 mg/dL (else null -> ERR).")
    reg("ldl_sampson", "ldl_cholesterol", a_ldl, ldl_field("ldl_sampson_nih"), "result.ldl_sampson_nih",
        ln + "Sampson-NIH = TC/0.948 - HDL/0.971 - (TG/8.56 + TG*nonHDL/2140 - TG^2/16100) - 9.44, reported only "
             "for 16 <= TG <= 800 mg/dL (else null -> ERR).")

    def a_ag(i):
        """{'sodium_mmol_l': na_mmol, 'chloride_mmol_l': cl_mmol, 'bicarbonate_mmol_l': hco3_mmol} (no potassium, no albumin)"""
        return {"sodium_mmol_l": i["na_mmol"], "chloride_mmol_l": i["cl_mmol"], "bicarbonate_mmol_l": i["hco3_mmol"]}
    reg("anion_gap", "anion_gap", a_ag, res, "result",
        "Na + K(0 when omitted) - Cl - HCO3; potassium and albumin are optional and are NOT passed, so result is the "
        "plain gap. Rounded to 1 dp. Validates Na 80-220, Cl 50-160, HCO3 1-60.")

    def a_curb(i):
        """{'confusion': confusion, 'urea_mmol_l': bun_mgdl/2.8, 'respiratory_rate': rr, 'systolic_bp': sbp, 'diastolic_bp': dbp, 'age': int(age)}"""
        return {"confusion": bool(i["confusion"]), "urea_mmol_l": i["bun_mgdl"] / BUN_MGDL_PER_UREA_MMOL,
                "respiratory_rate": i["rr"], "systolic_bp": i["sbp"], "diastolic_bp": i["dbp"],
                "age": _int_if_integral(i["age"])}
    reg("curb65", "curb65", a_curb, res, "result",
        "Library thresholds: urea > 7 mmol/L, RR >= 30, SBP < 90 or DBP <= 60, age >= 65. Age is u8 and must be 18-120. "
        "Because the library takes urea in mmol/L, BUN 19 < x <= 19.6 mg/dL scores 0 here (SPEC: BUN > 19 scores 1) "
        "- the documented urea-vs-BUN alternative.",
        conversions="urea mmol/L = bun_mgdl / 2.8 (runner; BUN mg/dL -> urea mmol/L, urea-N MW 28)")

    def a_cha(i):
        """{'age': int(age), 'sex': 'male'|'female', 'congestive_heart_failure': chf, 'hypertension': htn, 'diabetes': diabetes, 'stroke_tia_thromboembolism': stroke_tia, 'vascular_disease': vascular}"""
        return {"age": _int_if_integral(i["age"]), "sex": sexw(i["sex"]),
                "congestive_heart_failure": bool(i["chf"]), "hypertension": bool(i["htn"]),
                "diabetes": bool(i["diabetes"]), "stroke_tia_thromboembolism": bool(i["stroke_tia"]),
                "vascular_disease": bool(i["vascular"])}
    reg("cha2ds2_vasc", "cha2ds2vasc", a_cha, res, "result",
        "Source cha2ds2vasc.rs: age >= 75 -> 2, >= 65 -> 1; female +1; stroke/TIA/TE +2; others +1. Age is u8 "
        "(schema 18-120): non-integer age -> ERR. (Not 'cha2ds2_va', the 2024 sex-free variant.)")

    def a_hb(i):
        """{'hypertension_uncontrolled': htn_uncontrolled, 'abnormal_renal_function': abnormal_renal, 'abnormal_liver_function': abnormal_liver, 'stroke': stroke, 'bleeding_history': bleeding, 'labile_inr': labile_inr, 'elderly_over_65': age > 65 (runner), 'drugs_antiplatelet_nsaid': drugs, 'alcohol_excess': alcohol}"""
        return {"hypertension_uncontrolled": bool(i["htn_uncontrolled"]),
                "abnormal_renal_function": bool(i["abnormal_renal"]),
                "abnormal_liver_function": bool(i["abnormal_liver"]), "stroke": bool(i["stroke"]),
                "bleeding_history": bool(i["bleeding"]), "labile_inr": bool(i["labile_inr"]),
                "elderly_over_65": i["age"] > HASBLED_ELDERLY_AGE_GT, "drugs_antiplatelet_nsaid": bool(i["drugs"]),
                "alcohol_excess": bool(i["alcohol"])}
    reg("has_bled", "hasbled", a_hb, res, "result",
        "Library sums nine booleans (0-9). It takes 'elderly_over_65' as a boolean, so the age threshold is applied "
        "by the runner, not the library.",
        derived={"elderly_over_65": "age > 65 (SPEC v2)"})

    meta = {"package": "clincalc (PyPI)", "version": _dist_version("clincalc"),
            "source": "https://github.com/ohtf/clincalc ; sdist clincalc-0.5.0.tar.gz read from PyPI",
            "unit_conversions": "none (all inputs passed in mg/dL, g/dL, kg, cm with explicit unit fields)"}

    # Secondary pseudo-library: the library's own unrounded working values.
    un = {}
    for cid, name, argf, key in [("bsa_mosteller", "body_surface_area", a_bsa, "body_surface_area_m2_unrounded"),
                                 ("meld_classic", "meld", a_meld, "raw_score"),
                                 ("meld3", "meld_3", a_meld3, "raw_policy_score")]:
        un[cid] = (lambda i, n=name, f=argf: call(n, f(i)), work(key),
                   {"call": f"clincalc.calculate({name!r}, args)", "output_field": f"working.{key}",
                    "args": argf.__doc__,
                    "notes": "Library-reported unrounded intermediate (no rounding/clamping to 6-40 for MELD)."})
    meta_un = dict(meta, note="Not a separate package: unrounded values from clincalc's own 'working' dict.")
    return [("clincalc", meta, calcs), ("clincalc__unrounded", meta_un, un)]


def lib_edc_egfr():
    from edc_egfr.calculators import EgfrCkdEpi, EgfrCockcroftGault

    calcs = {
        "egfr_ckdepi2009": (
            lambda i: EgfrCkdEpi(gender=i["sex"], age_in_years=i["age"], creatinine_value=i["scr_mgdl"],
                                 creatinine_units="mg/dL",
                                 ethnicity="black" if i.get("black", False) else "non_black").value,
            lambda r: r,
            {"call": "edc_egfr.calculators.EgfrCkdEpi(gender, age_in_years, creatinine_value, creatinine_units='mg/dL', ethnicity).value",
             "args": "gender='M'|'F' (edc_constants MALE/FEMALE, same as canonical), age_in_years=age, "
                     "creatinine_value=scr_mgdl, creatinine_units='mg/dL', ethnicity='black' if black else 'non_black'",
             "output_field": ".value",
             "notes": "CKD-EPI 2009 (141, 0.993^age, 1.018, 1.159). Unrounded. mg/dL->mg/dL is identity inside "
                      "edc_reportable.convert_units. Raises for age outside [18,120)."}),
        "crcl_cg": (
            lambda i: EgfrCockcroftGault(gender=i["sex"], age_in_years=i["age"], creatinine_value=i["scr_mgdl"],
                                         creatinine_units="mg/dL", weight=i["weight_kg"]).value,
            lambda r: r,
            {"call": "edc_egfr.calculators.EgfrCockcroftGault(gender, age_in_years, creatinine_value, creatinine_units='mg/dL', weight).value",
             "args": "gender='M'|'F', age_in_years=age, creatinine_value=scr_mgdl, creatinine_units='mg/dL', weight=weight_kg",
             "output_field": ".value",
             "notes": "Library formula: (140-age)*wt*(1.23 M | 1.05 F)/Scr_umol. Library converts mg/dL->umol/L "
                      "itself (x10000/113.12 = x88.402, rounded to 4 dp by edc_reportable). Unrounded output."}),
    }
    meta = {"package": "edc-egfr (PyPI)", "version": _dist_version("edc-egfr"),
            "deps_versions": {d: _dist_version(d) for d in ("edc-reportable", "edc-constants", "edc-utils", "Django")},
            "source": "https://github.com/clinicedc/edc-egfr ; sdist edc_egfr-1.0.2.tar.gz",
            "unit_conversions": "none by runner (creatinine passed with units='mg/dL'; library converts internally)"}
    return [("edc-egfr", meta, calcs)]


def lib_heval():
    import heval
    from heval import abg, human
    from heval.common import HumanSex

    def sx(s):
        return {"M": HumanSex.MALE, "F": HumanSex.FEMALE}[s]

    def um(i):
        return i["scr_mgdl"] * CREA_UMOL_PER_MGDL

    ident = lambda r: r  # noqa: E731
    crea_conv = "creatinine umol/L = scr_mgdl * 88.4 (runner); library divides by abg.Crea = 88.40"
    calcs = {
        "egfr_ckdepi2009": (lambda i: human.egfr_ckd_epi_2009(sex=sx(i["sex"]), cCrea=um(i), age=i["age"],
                                                               black_race=bool(i.get("black", False))), ident,
                            {"call": "heval.human.egfr_ckd_epi_2009(sex, cCrea, age, black_race)",
                             "args": "sex=HumanSex.MALE|FEMALE, cCrea=scr_mgdl*88.4, age=age, black_race=black",
                             "conversions": crea_conv, "output_field": "return value",
                             "notes": "Source uses 0.9929**age (not 0.993) with 141/-0.329/-0.411/1.018/1.159. Unrounded."}),
        "egfr_ckdepi2021": (lambda i: human.egfr_ckd_epi_2021(sex=sx(i["sex"]), cCrea=um(i), age=i["age"]), ident,
                            {"call": "heval.human.egfr_ckd_epi_2021(sex, cCrea, age)",
                             "args": "sex=HumanSex.MALE|FEMALE, cCrea=scr_mgdl*88.4, age=age",
                             "conversions": crea_conv, "output_field": "return value", "notes": "Unrounded."}),
        "egfr_mdrd175": (lambda i: human.egfr_mdrd(sex=sx(i["sex"]), cCrea=um(i), age=i["age"],
                                                   black_skin=bool(i.get("black", False))), ident,
                         {"call": "heval.human.egfr_mdrd(sex, cCrea, age, black_skin)",
                          "args": "sex=HumanSex.MALE|FEMALE, cCrea=scr_mgdl*88.4, age=age, black_skin=black",
                          "conversions": crea_conv, "output_field": "return value",
                          "notes": "Constant 175 (IDMS), 0.742 F, black factor 1.210 in source. Unrounded."}),
        "crcl_cg": (lambda i: human.ccrea_clearance_cockcroft_gault(sex=sx(i["sex"]), cCrea=um(i), age=i["age"],
                                                                    weight=i["weight_kg"]), ident,
                    {"call": "heval.human.ccrea_clearance_cockcroft_gault(sex, cCrea, age, weight)",
                     "args": "sex=HumanSex.MALE|FEMALE, cCrea=scr_mgdl*88.4, age=age, weight=weight_kg",
                     "conversions": crea_conv, "output_field": "return value", "notes": "Unrounded."}),
        "egfr_schwartz_bedside": (lambda i: human.egfr_schwartz(cCrea=um(i), height=i["height_cm"] / 100.0), ident,
                                  {"call": "heval.human.egfr_schwartz(cCrea, height)",
                                   "args": "cCrea=scr_mgdl*88.4, height=height_cm/100 (metres)",
                                   "conversions": crea_conv + "; height m = height_cm/100 (library multiplies by 100)",
                                   "output_field": "return value", "notes": "k=0.413. Unrounded."}),
        "bsa_dubois": (lambda i: human.body_surface_area_dubois(height=i["height_cm"] / 100.0, weight=i["weight_kg"]),
                       ident,
                       {"call": "heval.human.body_surface_area_dubois(height, weight)",
                        "args": "height=height_cm/100 (metres), weight=weight_kg",
                        "conversions": "height m = height_cm/100; library uses (height*100)**0.725",
                        "output_field": "return value", "notes": "Unrounded."}),
        "bmi": (lambda i: human.body_mass_index(height=i["height_cm"] / 100.0, weight=i["weight_kg"]), ident,
                {"call": "heval.human.body_mass_index(height, weight)",
                 "args": "height=height_cm/100 (metres), weight=weight_kg",
                 "conversions": "height m = height_cm/100", "output_field": "return value", "notes": "Unrounded."}),
        "corrected_sodium_hillier": (
            lambda i: human.correct_Na_hyperosmolar(cNa=i["na_mmol"], cGlu=i["glucose_mgdl"] / GLUCOSE_MGDL_PER_MMOL),
            ident,
            {"call": "heval.human.correct_Na_hyperosmolar(cNa, cGlu)",
             "args": "cNa=na_mmol, cGlu=glucose_mgdl/18.016 (mmol/L)",
             "conversions": "glucose mmol/L = mg/dL / 18.016 (SPEC constant, runner); library converts back with "
                            "cGlu*abg.M_C6H12O6/10 = x18.0, so the round trip scales glucose by 18.0/18.016",
             "output_field": "return value",
             "notes": "Hard-coded Hillier 2.4 per 100 mg/dL (Katz line commented out). No glucose<100 guard. Unrounded."}),
        # ---- v2 ----
        "anion_gap": (lambda i: abg.calculate_anion_gap(Na=i["na_mmol"], Cl=i["cl_mmol"], HCO3act=i["hco3_mmol"],
                                                        K=0, ctAlb=None), ident,
                      {"call": "heval.abg.calculate_anion_gap(Na, Cl, HCO3act, K=0, ctAlb=None)",
                       "args": "Na=na_mmol, Cl=cl_mmol, HCO3act=hco3_mmol, K=0 (library default), ctAlb=None",
                       "output_field": "return value",
                       "notes": "(Na + K) - (Cl + HCO3). ctAlb=None explicitly disables the 0.25*(ref - alb) albumin "
                                "correction (the default ctAlb equals the reference albumin, which also gives a zero "
                                "correction). Unrounded."}),
    }
    commit = os.environ.get("HEVAL_COMMIT", "unknown")
    # Not mapped (v2): abg.calculate_osmolarity(cNa, cGlu) = 2*Na + glucose(mmol/L) - no urea/BUN term
    # (Radiometer ABL800 osmolarity), a different formula from SPEC serum_osmolality.
    meta = {"package": "heval (GitHub radioxoma/heval, not on PyPI)", "version": getattr(heval, "__version__", "?"),
            "git_commit": commit, "installed_from": "git clone --depth 1, pip install --no-deps",
            "unit_conversions": "creatinine x88.4 to umol/L; height cm->m; glucose mg/dL->mmol/L /18.016"}
    return [("heval", meta, calcs)]


def lib_medimetry():
    from medimetry import EthnicalRace, Gender, QtcCorrectionType
    from medimetry import anthropometric as an
    from medimetry import cardiac, lytes, renal

    def g(s):
        return {"M": Gender.MALE, "F": Gender.FEMALE}[s]

    def race(i):
        return EthnicalRace.AFRICAN_AMERICAN if i.get("black", False) else EthnicalRace.OTHER

    ident = lambda r: r  # noqa: E731
    U = " Called with rounded=False (default): unrounded."
    calcs = {
        "egfr_ckdepi2009": (lambda i: renal.ckd_epi_2009(creatinine=i["scr_mgdl"], age=i["age"], gender=g(i["sex"]),
                                                         race=race(i)), ident,
                            {"call": "medimetry.renal.ckd_epi_2009(creatinine, age, gender, race)",
                             "args": "creatinine=scr_mgdl, age=age, gender=Gender.MALE|FEMALE, race=EthnicalRace.AFRICAN_AMERICAN if black else OTHER",
                             "output_field": "return value", "notes": "141/0.993^age/1.018/1.159." + U}),
        "egfr_ckdepi2021": (lambda i: renal.ckd_epi_2021(creatinine=i["scr_mgdl"], age=i["age"], gender=g(i["sex"])),
                            ident,
                            {"call": "medimetry.renal.ckd_epi_2021(creatinine, age, gender)",
                             "args": "creatinine=scr_mgdl, age=age, gender=Gender.MALE|FEMALE",
                             "output_field": "return value", "notes": "Explicit 2021 id (not the moving alias ckd_epi)." + U}),
        "egfr_mdrd175": (lambda i: renal.mdrd(creatinine=i["scr_mgdl"], age=i["age"], gender=g(i["sex"]), race=race(i)),
                         ident,
                         {"call": "medimetry.renal.mdrd(creatinine, age, gender, race)",
                          "args": "creatinine=scr_mgdl, age=age, gender=Gender.MALE|FEMALE, race=AFRICAN_AMERICAN if black else OTHER",
                          "output_field": "return value", "notes": "Constant 175, 0.742, 1.212." + U}),
        "crcl_cg": (lambda i: renal.cockcroft_gault(age=i["age"], weight=i["weight_kg"], creatinine=i["scr_mgdl"],
                                                    gender=g(i["sex"])), ident,
                    {"call": "medimetry.renal.cockcroft_gault(age, weight, creatinine, gender)",
                     "args": "age=age, weight=weight_kg, creatinine=scr_mgdl, gender=Gender.MALE|FEMALE",
                     "output_field": "return value", "notes": "Supplied weight, x0.85 F." + U}),
        "bmi": (lambda i: an.bmi_from_cm(weight=i["weight_kg"], height_cm=i["height_cm"]), ident,
                {"call": "medimetry.anthropometric.bmi_from_cm(weight, height_cm)",
                 "args": "weight=weight_kg, height_cm=height_cm", "output_field": "return value", "notes": U.strip()}),
        "corrected_calcium": (lambda i: lytes.calcium_correction(total_calcium=i["ca_mgdl"], albumin=i["albumin_gdl"]),
                              ident,
                              {"call": "medimetry.lytes.calcium_correction(total_calcium, albumin)",
                               "args": "total_calcium=ca_mgdl, albumin=albumin_gdl", "output_field": "return value",
                               "notes": "Source formula is Ca - albumin + 4.0 (coefficient 1.0, not SPEC's 0.8), "
                                        "documented as 'Payne 1973'. Mapped because it is unambiguous about what it "
                                        "computes and claims to be the albumin correction; flagged in NOTES." + U}),
    }
    for cid, fn in [("bsa_dubois", "bsa_dubois"), ("bsa_mosteller", "bsa_mosteller"), ("bsa_haycock", "bsa_haycock"),
                    ("bsa_gehan_george", "bsa_gehan_george"), ("bsa_boyd", "bsa_boyd")]:
        calcs[cid] = (lambda i, f=getattr(an, fn): f(weight=i["weight_kg"], height=i["height_cm"] / 100.0), ident,
                      {"call": f"medimetry.anthropometric.{fn}(weight, height)",
                       "args": "weight=weight_kg, height=height_cm/100 (metres)",
                       "conversions": "height m = height_cm/100 (library multiplies by 100 internally)",
                       "output_field": "return value",
                       "notes": ("Boyd kg-form: 0.0333*W^(0.6157-0.0188*log10 W)*H^0.3." if fn == "bsa_boyd" else "") + U})
    for cid, t in [("qtc_bazett", QtcCorrectionType.BAZETT), ("qtc_fridericia", QtcCorrectionType.FRIDERICIA),
                   ("qtc_framingham", QtcCorrectionType.FRAMINGHAM), ("qtc_hodges", QtcCorrectionType.HODGES)]:
        calcs[cid] = (lambda i, t=t: cardiac.qtc_correction(qt_interval=i["qt_ms"], heart_rate=i["hr_bpm"], formula=t),
                      ident,
                      {"call": f"medimetry.cardiac.qtc_correction(qt_interval, heart_rate, formula=QtcCorrectionType.{t.name})",
                       "args": "qt_interval=qt_ms, heart_rate=hr_bpm (annotated int; float passed unchanged)",
                       "output_field": "return value", "notes": U.strip()})
    # ---- v2 ----
    from medimetry import cardiovasc, metabolic
    asc = {"none": metabolic.AscitesSeverity.NONE, "mild": metabolic.AscitesSeverity.SLIGHT,
           "moderate-severe": metabolic.AscitesSeverity.MODERATE}
    enc = {"none": metabolic.EncephalopathyGrade.NONE, "grade1-2": metabolic.EncephalopathyGrade.GRADE1_2,
           "grade3-4": metabolic.EncephalopathyGrade.GRADE3_4}
    calcs["child_pugh"] = (
        lambda i: metabolic.child_pugh_score(bilirubin=i["bili_mgdl"], albumin=i["albumin_gdl"], inr=i["inr"],
                                             ascites=asc[i["ascites"]], encephalopathy=enc[i["encephalopathy"]]),
        ident,
        {"call": "medimetry.metabolic.child_pugh_score(bilirubin, albumin, inr, ascites, encephalopathy)",
         "args": "bilirubin=bili_mgdl, albumin=albumin_gdl, inr=inr, ascites=AscitesSeverity.NONE|SLIGHT|MODERATE "
                 "(none|mild|moderate-severe), encephalopathy=EncephalopathyGrade.NONE|GRADE1_2|GRADE3_4",
         "output_field": "return value",
         "notes": "bili <2 / <=3 / >3; albumin >3.5 / >=2.8 / <2.8; INR <1.7 / <=2.3 / >2.3. Integer."})
    calcs["cha2ds2_vasc"] = (
        lambda i: cardiovasc.chads_vasc_score(age=i["age"], gender=g(i["sex"]), chf=bool(i["chf"]),
                                              hypertension=bool(i["htn"]),
                                              stroke_vascular_history=bool(i["stroke_tia"]),
                                              diabetes=bool(i["diabetes"]), vascular_disease=bool(i["vascular"])),
        ident,
        {"call": "medimetry.cardiovasc.chads_vasc_score(age, gender, chf, hypertension, stroke_vascular_history, "
                 "diabetes, vascular_disease)",
         "args": "age=age (annotated int; passed unchanged), gender=Gender.MALE|FEMALE, chf=chf, hypertension=htn, "
                 "stroke_vascular_history=stroke_tia, diabetes=diabetes, vascular_disease=vascular",
         "output_field": "return value",
         "notes": "age >= 75 -> 2, >= 65 -> 1; female +1; stroke/TIA/TE +2. Raises for age <= 0."})
    meta = {"package": "medimetry (PyPI)", "version": _dist_version("medimetry"),
            "source": "https://github.com/nerdocs/medimetry ; sdist medimetry-0.4.0.tar.gz",
            "unit_conversions": "height cm->m for BSA functions only"}
    return [("medimetry", meta, calcs)]


def _medcalc_common(mod_label, fns, server):
    """Build medcalc calcs. `fns` maps function name -> callable.

    server=False: medcalc.calculator module (README's 59 tools; plain floats).
    server=True : medcalc.__main__ registered MCP tools (the `medcalc` console script); dict returns.
    """
    ident = lambda r: r  # noqa: E731

    def key(k):
        return lambda r: r[k]

    def male(i):
        return i["sex"] == "M"

    def nan_or_weight(i):
        return i.get("weight_kg", float("nan"))

    calcs = {}

    def reg(cid, fname, f, extract, args, field, notes, conv="", derived=None):
        if fname not in fns:
            return
        prov = {"call": f"{mod_label}.{fname}(...)", "args": args, "output_field": field,
                "conversions": conv, "notes": notes}
        if derived:
            prov["runner_derived_inputs"] = derived
        calcs[cid] = (f, extract, prov)

    reg("egfr_ckdepi2021", "egfr_epi",
        lambda i: fns["egfr_epi"](i["scr_mgdl"], _int_if_integral(i["age"]), male(i)), ident,
        "scr=scr_mgdl, age=age, male=(sex=='M')", "return value", "142/0.9938/-1.2/1.012; unrounded float.")
    reg("egfr_mdrd175", "mdrd_gfr",
        lambda i: fns["mdrd_gfr"](i["scr_mgdl"], _int_if_integral(i["age"]), bool(i.get("black", False)), i["sex"] == "F"),
        ident, "scr=scr_mgdl, age=age, is_black=black, is_female=(sex=='F')", "return value",
        "Constant 175, 1.212, 0.742; unrounded.")
    if server:
        reg("bmi", "bmi_bsa_calculator", lambda i: fns["bmi_bsa_calculator"](i["weight_kg"], i["height_cm"]), key("bmi"),
            "weight=weight_kg, height=height_cm (height_unit default 'cm')", "['bmi']",
            "The MCP tool manager keeps the FIRST of two duplicate bmi_bsa_calculator defs (weight, height, "
            "height_unit); its bmi is round(bmi, 1) by the library.")
        reg("bsa_mosteller", "bmi_bsa_calculator", lambda i: fns["bmi_bsa_calculator"](i["weight_kg"], i["height_cm"]),
            key("bsa"), "weight=weight_kg, height=height_cm", "['bsa']", "Mosteller, round(bsa, 2) by the library.")
        reg("corrected_calcium", "corrected_calcium", lambda i: fns["corrected_calcium"](i["ca_mgdl"], i["albumin_gdl"]),
            key("corrected_calcium"), "serum_calcium=ca_mgdl, patient_albumin=albumin_gdl (normal_albumin default 4.0)",
            "['corrected_calcium']", "0.8*(4-alb)+Ca, round(.,2) by the library.")
        for cid, form in [("qtc_bazett", "bazett"), ("qtc_fridericia", "fridericia"),
                          ("qtc_framingham", "framingham"), ("qtc_hodges", "hodges")]:
            reg(cid, "qtc_calculator", lambda i, form=form: fns["qtc_calculator"](i["qt_ms"], i["hr_bpm"], form),
                key("qtc"), f"qt_interval=qt_ms, heart_rate=hr_bpm, formula='{form}'", "['qtc']",
                "round(qtc, 1) by the library.")
        reg("ibw_devine", "ibw_abw_calculator",
            lambda i: fns["ibw_abw_calculator"](nan_or_weight(i), i["height_cm"] / CM_PER_INCH, male(i)),
            key("ideal_body_weight_kg"),
            "weight_kg=weight_kg if supplied else NaN (only used for ABW / ibw<=0 fallback), height_inches=height_cm/2.54, male=(sex=='M')",
            "['ideal_body_weight_kg']", "Devine; below 60 in extrapolates downward (50-2.3*(60-h)); round(.,1) by library.",
            conv="height inches = height_cm / 2.54")
        for cid, k in [("corrected_sodium_katz", "katz"), ("corrected_sodium_hillier", "hillier")]:
            reg(cid, "corrected_sodium", lambda i: fns["corrected_sodium"](i["na_mmol"], i["glucose_mgdl"]), key(k),
                "measured_sodium=na_mmol, serum_glucose=glucose_mgdl", f"['{k}']",
                "Factor 0.016/0.024 per mg/dL; returns measured Na unchanged when glucose < 100; round(.,2) by library.")
    else:
        reg("bmi", "bmi_calculator", lambda i: fns["bmi_calculator"](i["weight_kg"], i["height_cm"]), ident,
            "weight=weight_kg, height=height_cm", "return value", "Unrounded float.")
        reg("bsa_mosteller", "bsa_calculator", lambda i: fns["bsa_calculator"](i["weight_kg"], i["height_cm"]), ident,
            "weight=weight_kg, height=height_cm", "return value", "Mosteller; unrounded float.")
        reg("corrected_calcium", "corrected_calcium", lambda i: fns["corrected_calcium"](i["ca_mgdl"], i["albumin_gdl"]),
            ident, "serum_calcium=ca_mgdl, patient_albumin=albumin_gdl", "return value", "0.8*(4-alb)+Ca; unrounded.")
        for cid, form in [("qtc_bazett", "bazett"), ("qtc_fridericia", "fridericia"),
                          ("qtc_framingham", "framingham"), ("qtc_hodges", "hodges")]:
            reg(cid, "qtc_calculator", lambda i, form=form: fns["qtc_calculator"](i["qt_ms"], i["hr_bpm"], form), ident,
                f"qt_interval=qt_ms, heart_rate=hr_bpm, formula='{form}'", "return value", "Unrounded.")
        reg("ibw_devine", "ibw_calculator",
            lambda i: fns["ibw_calculator"](nan_or_weight(i), i["height_cm"], male(i)), ident,
            "weight_kg=weight_kg if supplied else NaN (only used for ibw<=0 fallback), height_cm=height_cm, male=(sex=='M')",
            "return value", "Devine (library converts cm/2.54); below 60 in extrapolates downward. Unrounded.")
        reg("corrected_sodium_katz", "corrected_sodium_katz",
            lambda i: fns["corrected_sodium_katz"](i["na_mmol"], i["glucose_mgdl"]), ident,
            "measured_sodium=na_mmol, serum_glucose=glucose_mgdl", "return value",
            "Na + 0.016*(glu-100); returns Na unchanged when glu < 100. Unrounded.")
        reg("corrected_sodium_hillier", "corrected_sodium_hillier",
            lambda i: fns["corrected_sodium_hillier"](i["na_mmol"], i["glucose_mgdl"]), ident,
            "measured_sodium=na_mmol, serum_glucose=glucose_mgdl", "return value",
            "Na + 0.024*(glu-100); returns Na unchanged when glu < 100. Unrounded.")
        reg("fib4", "fib4_index",
            lambda i: fns["fib4_index"](_int_if_integral(i["age"]), i["ast_ul"], i["alt_ul"], i["platelets_1e9l"]), ident,
            "age=age, ast=ast_ul, alt=alt_ul, platelets=platelets_1e9l", "return value", "Unrounded.")
    reg("meld3", "meld_3",
        lambda i: fns["meld_3"](_int_if_integral(i.get("age", MELD3_DEFAULT_ADULT_AGE)), i["sex"] == "F", i["bili_mgdl"],
                                i["inr"], i["scr_mgdl"], i["albumin_gdl"], i["na_mmol"], bool(i["dialysis"])), ident,
        "age=age if given else 40 (injected adult age), female=(sex=='F'), bilirubin=bili_mgdl, inr=inr, "
        "creatinine=scr_mgdl, albumin=albumin_gdl, sodium=na_mmol, dialysis=dialysis", "return value",
        "Python round() (banker's rounding) of the score; no 6-40 clamp. 12-17 branch has a duplicated "
        "-1.83*(3.5-alb) term (not exercised with adult age).")

    # ---- v2 ids. Function bodies are identical in calculator.py and __main__.py where both exist,
    # except chads2_vasc_score, which returns a bare int in calculator.py and a dict in __main__.py. ----
    cp_asc = {"none": "absent", "mild": "slight", "moderate-severe": "moderate"}
    cp_enc = {"none": 0, "grade1-2": 1, "grade3-4": 3}
    reg("child_pugh", "child_pugh_score",
        lambda i: fns["child_pugh_score"](i["bili_mgdl"], i["albumin_gdl"], i["inr"], cp_asc[i["ascites"]],
                                          cp_enc[i["encephalopathy"]]), ident,
        "bilirubin=bili_mgdl, albumin=albumin_gdl, inr=inr, ascites='absent'|'slight'|'moderate' "
        "(none|mild|moderate-severe), encephalopathy_grade=0|1|3 (none|grade1-2|grade3-4)", "return value",
        "bili <2 / 2-3 / >3; albumin >3.5 / 2.8-3.5 / else 3; INR <1.7 / 1.7-2.3 / else 3; grade 0 -> 1, 1-2 -> 2, "
        "else 3. An unknown ascites string silently scores 3 (dict .get default). Integer.")
    if server:
        reg("cha2ds2_vasc", "chads2_vasc_score",
            lambda i: fns["chads2_vasc_score"](_int_if_integral(i["age"]), i["sex"] == "F", bool(i["chf"]),
                                               bool(i["htn"]), bool(i["stroke_tia"]), bool(i["vascular"]),
                                               bool(i["diabetes"])), key("score"),
            "age=age, female=(sex=='F'), chf=chf, hypertension=htn, stroke_history=stroke_tia, "
            "vascular_disease=vascular, diabetes=diabetes", "['score']",
            "age >= 75 -> 2, >= 65 -> 1; female +1; stroke +2. Returns a dict; 'score' selected.")
    else:
        reg("cha2ds2_vasc", "chads2_vasc_score",
            lambda i: fns["chads2_vasc_score"](_int_if_integral(i["age"]), i["sex"] == "F", bool(i["chf"]),
                                               bool(i["htn"]), bool(i["stroke_tia"]), bool(i["vascular"]),
                                               bool(i["diabetes"])), ident,
            "age=age, female=(sex=='F'), chf=chf, hypertension=htn, stroke_history=stroke_tia, "
            "vascular_disease=vascular, diabetes=diabetes", "return value",
            "age >= 75 -> 2, >= 65 -> 1; female +1; stroke +2. Integer.")
        reg("ldl_friedewald", "ldl_calculated",
            lambda i: fns["ldl_calculated"](i["tc_mgdl"], i["hdl_mgdl"], i["tg_mgdl"]), ident,
            "total_cholesterol=tc_mgdl, hdl=hdl_mgdl, triglycerides=tg_mgdl", "return value",
            "TC - HDL - TG/5. Unrounded; no TG >= 400 guard and no negative-value guard.")
        reg("anion_gap", "serum_anion_gap",
            lambda i: fns["serum_anion_gap"](i["na_mmol"], i["cl_mmol"], i["hco3_mmol"], 4.0), key("Anion Gap"),
            "sodium=na_mmol, chloride=cl_mmol, bicarbonate=hco3_mmol, albumin=4.0 (required positional arg; only "
            "feeds the albumin-corrected outputs, not 'Anion Gap')", "['Anion Gap']",
            "Na - (Cl + HCO3), unrounded. The same call also computes delta ratio = delta gap / (24 - HCO3) "
            "unconditionally, so HCO3 == 24 raises ZeroDivisionError, which the library catches and returns as "
            "{'error': ...}: the plain anion gap is then lost (reported as ERR).")
        reg("serum_osmolality", "serum_osmolarity",
            lambda i: fns["serum_osmolarity"](i["na_mmol"], i["bun_mgdl"], i["glucose_mgdl"], 0), ident,
            "sodium=na_mmol, bun=bun_mgdl, glucose=glucose_mgdl, ethanol=0", "return value",
            "2*Na + BUN/2.8 + glucose/18 + ethanol/4.6 (ethanol term zero). Named 'osmolarity'; formula is the "
            "SPEC one. Unrounded.")
        reg("curb65", "curb65_score",
            lambda i: (lambda fl: fns["curb65_score"](fl["confusion"], fl["bun"], fl["rr"], fl["bp"], fl["age"]))(
                _curb65_flags(i)), ident,
            "confusion=confusion, bun_over_19=(bun_mgdl > 19), respiratory_rate_30_or_more=(rr >= 30), "
            "low_blood_pressure=(sbp < 90 or dbp <= 60), age_65_or_more=(age >= 65)", "return value",
            "Library only sums five booleans; every threshold is applied by the runner (see runner_derived_inputs).",
            derived=CURB65_DERIVED)
        reg("has_bled", "has_bled_score",
            lambda i: fns["has_bled_score"](bool(i["htn_uncontrolled"]), bool(i["abnormal_renal"]),
                                            bool(i["abnormal_liver"]), bool(i["stroke"]), bool(i["bleeding"]),
                                            bool(i["labile_inr"]), i["age"] > HASBLED_ELDERLY_AGE_GT,
                                            bool(i["drugs"]), bool(i["alcohol"])), ident,
            "hypertension=htn_uncontrolled, abnormal_renal_function=abnormal_renal, abnormal_liver_function="
            "abnormal_liver, stroke_history=stroke, bleeding_history=bleeding, labile_inr=labile_inr, "
            "elderly=(age > 65), drugs=drugs, alcohol=alcohol", "return value",
            "Library sums nine booleans; elderly threshold applied by the runner.",
            derived={"elderly": "age > 65 (SPEC v2)"})
    return calcs


def lib_medcalc():
    out = []
    import medcalc.calculator as calc_mod
    fns = {n: t.fn for n, t in calc_mod.mcp._tool_manager._tools.items()}
    meta = {"package": "medcalc (PyPI) - module medcalc.calculator", "version": _dist_version("medcalc"),
            "mcp_version": _dist_version("mcp"),
            "note": "Unpinned dependency 'mcp' breaks import with mcp>=2 (FastMCP removed); runner venv pins mcp<2. "
                    "medcalc.calculator holds the 63 tools the README documents, but the `medcalc` console "
                    "script runs medcalc.__main__ (22 registered tools); both surfaces are run separately.",
            "unit_conversions": "none (mg/dL, g/dL, kg, cm as documented)"}
    out.append(("medcalc", meta, _medcalc_common("medcalc.calculator", fns, server=False)))
    import medcalc.__main__ as main_mod
    fns2 = {n: t.fn for n, t in main_mod.mcp._tool_manager._tools.items()}
    meta2 = dict(meta, package="medcalc (PyPI) - medcalc.__main__ MCP tools (what `medcalc` console script serves)",
                 call_style="registered tool functions taken from mcp._tool_manager._tools[name].fn and called "
                            "directly (no MCP transport, so no pydantic argument coercion)",
                 unit_conversions="height cm -> inches (/2.54) for ibw_abw_calculator only")
    out.append(("medcalc_server", meta2, _medcalc_common("medcalc.__main__", fns2, server=True)))
    return out


LIBRARIES = [
    ("clincalc", lib_clincalc),
    ("edc-egfr", lib_edc_egfr),
    ("heval", lib_heval),
    ("medimetry", lib_medimetry),
    ("medcalc", lib_medcalc),
]


def _jsonable_raw(x):
    try:
        json.dumps(x, allow_nan=False)
        return x
    except (TypeError, ValueError):
        return repr(x)


def evaluate(fn, extract, inputs):
    """Return (value, raw). value is a number, or 'ERR:<msg>'."""
    try:
        raw = fn(inputs)
    except Exception as e:  # noqa: BLE001
        return f"ERR:{type(e).__name__}: {e}".replace("\n", " ")[:500], None
    if isinstance(raw, dict) and "error" in raw and len(raw) == 1:
        return f"ERR:library returned error dict: {raw['error']}"[:500], raw
    try:
        val = extract(raw)
    except Exception as e:  # noqa: BLE001
        return f"ERR:could not read output field: {type(e).__name__}: {e}"[:500], raw
    if isinstance(val, bool) or not isinstance(val, (int, float)):
        try:
            val = float(val)  # e.g. numpy scalar; type change only
        except Exception:  # noqa: BLE001
            return f"ERR:non-numeric output {val!r}"[:500], raw
    if isinstance(val, float) and not math.isfinite(val):
        # JSON cannot carry NaN/inf; reported as an error string, value preserved in text.
        return f"ERR:non-finite output {val!r}", raw
    return val, raw


def main(argv):
    if len(argv) != 3:
        print(__doc__, file=sys.stderr)
        return 2
    cases_path, outdir = argv[1], argv[2]
    with open(cases_path) as f:
        cases = json.load(f)
    os.makedirs(os.path.join(outdir, "results"), exist_ok=True)
    os.makedirs(os.path.join(outdir, "raw"), exist_ok=True)
    provenance = {"_runner": {"runner": "runners/py/runner.py", "python": sys.version.split()[0],
                              "cases_file": os.path.abspath(cases_path), "n_cases": len(cases)}}
    summary = []
    for group, loader in LIBRARIES:
        try:
            libs = loader()
        except Exception as e:  # noqa: BLE001
            msg = f"ERR:import failed: {type(e).__name__}: {e}".replace("\n", " ")[:500]
            provenance[group] = {"import_error": msg, "traceback": traceback.format_exc()[-2000:]}
            with open(os.path.join(outdir, "results", f"{group}.json"), "w") as f:
                json.dump({str(c["id"]): msg for c in cases}, f, indent=1)
            summary.append((group, "IMPORT FAILED", msg))
            continue
        for name, meta, calcs in libs:
            results, raws = {}, {}
            counts = {"value": 0, "ERR": 0, "NA": 0}
            for c in cases:
                cid = str(c["id"])
                if c["calc"] not in calcs:
                    results[cid] = "NA"
                    counts["NA"] += 1
                    continue
                fn, extract, _ = calcs[c["calc"]]
                val, raw = evaluate(fn, extract, c["inputs"])
                results[cid] = val
                if raw is not None and not isinstance(raw, (int, float)):
                    raws[cid] = _jsonable_raw(raw)
                counts["ERR" if isinstance(val, str) else "value"] += 1
            with open(os.path.join(outdir, "results", f"{name}.json"), "w") as f:
                json.dump(results, f, indent=1, allow_nan=False)
            if raws:
                with open(os.path.join(outdir, "raw", f"{name}.json"), "w") as f:
                    json.dump(raws, f, indent=1, allow_nan=False, ensure_ascii=False)
            provenance[name] = dict(meta, calculators={k: v[2] for k, v in sorted(calcs.items())})
            summary.append((name, ",".join(sorted(calcs)), counts))
    with open(os.path.join(outdir, "provenance.json"), "w") as f:
        json.dump(provenance, f, indent=1, ensure_ascii=False)
    for row in summary:
        print(*row, sep=" | ")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
