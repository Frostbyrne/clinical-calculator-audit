"""Independent reference implementation A for the clincalc-audit calculators.

Usage:  from ref import calc;  calc("egfr_ckdepi2021", {"scr_mgdl": 1.0, "age": 50, "sex": "F"})

Every constant below is documented, with its primary source and the quoted
sentence, in SOURCES.md next to this file. Pure Python floats; the decimal
module is used only for the round-half-up step of the MELD scores (Python's
built-in round() is banker's rounding and is NOT used anywhere).

Inputs are the canonical units of SPEC.md. Nothing here clamps or rejects
out-of-range clinical inputs except where the scoring rule itself does so
(MELD bounds). Non-positive values that enter a log/power raise ValueError.
"""
from __future__ import annotations

import math
from decimal import Decimal, ROUND_HALF_UP

__all__ = ["calc", "CALC_IDS", "meld_na_detail", "round_half_up"]


# ----------------------------------------------------------------- helpers
def _sex(inputs: dict) -> str:
    s = str(inputs["sex"]).strip().upper()
    if s not in ("M", "F"):
        raise ValueError(f"sex must be 'M' or 'F', got {inputs['sex']!r}")
    return s


def _pos(name: str, v) -> float:
    v = float(v)
    if not (v > 0) or math.isinf(v):
        raise ValueError(f"{name} must be a positive finite number, got {v!r}")
    return v


def _bool(v) -> bool:
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "y", "t")
    return bool(v)


def round_half_up(x: float, ndigits: int = 0) -> float:
    """Round the exact binary value of x half away from zero (x >= 0 here).

    Uses Decimal(x) (the exact value of the float), so no extra double
    rounding is introduced. Python's round() would use half-to-even.
    """
    q = Decimal(1).scaleb(-ndigits)
    return float(Decimal(x).quantize(q, rounding=ROUND_HALF_UP))


def _rr_seconds(hr_bpm) -> float:
    return 60.0 / _pos("hr_bpm", hr_bpm)


# ----------------------------------------------------------------- kidney
def egfr_ckdepi2009(scr_mgdl, age, sex, black=False):
    # Levey 2009 Ann Intern Med 150:604, single-equation form (not Table 2's
    # rounded intercepts 144/166/163).
    scr = _pos("scr_mgdl", scr_mgdl)
    age = float(age)
    if sex == "F":
        kappa, alpha, sexf = 0.7, -0.329, 1.018
    else:
        kappa, alpha, sexf = 0.9, -0.411, 1.0
    r = scr / kappa
    g = 141.0 * min(r, 1.0) ** alpha * max(r, 1.0) ** -1.209 * 0.993 ** age * sexf
    if black:
        g *= 1.159
    return g


def egfr_ckdepi2021(scr_mgdl, age, sex):
    # Inker 2021 NEJM 385:1737; NKF 2021 page (quoted in SOURCES.md).
    scr = _pos("scr_mgdl", scr_mgdl)
    age = float(age)
    if sex == "F":
        kappa, alpha, sexf = 0.7, -0.241, 1.012
    else:
        kappa, alpha, sexf = 0.9, -0.302, 1.0
    r = scr / kappa
    return 142.0 * min(r, 1.0) ** alpha * max(r, 1.0) ** -1.200 * 0.9938 ** age * sexf


def _mdrd(const, black_coef, scr_mgdl, age, sex, black):
    scr = _pos("scr_mgdl", scr_mgdl)
    age = _pos("age", age)
    g = const * scr ** -1.154 * age ** -0.203
    if sex == "F":
        g *= 0.742
    if black:
        g *= black_coef
    return g


# Race coefficients: 1.212 in Levey 2006 (IDMS re-expression, as quoted in
# Levey 2009 and on the current NIDDK page); 1.210 in the original
# non-standardised 186 equation as published on the NKDEP 2006 calculator page.
MDRD175_BLACK = 1.212
MDRD186_BLACK = 1.210


def egfr_mdrd175(scr_mgdl, age, sex, black=False):
    return _mdrd(175.0, MDRD175_BLACK, scr_mgdl, age, sex, black)


def egfr_mdrd186(scr_mgdl, age, sex, black=False):
    return _mdrd(186.0, MDRD186_BLACK, scr_mgdl, age, sex, black)


def crcl_cg(scr_mgdl, age, sex, weight_kg):
    # Cockcroft & Gault 1976: Ccr = (140 - age)(wt kg) / (72 x Scr mg/100 mL),
    # 15% less in females.  Supplied weight used as-is; no BSA indexing.
    scr = _pos("scr_mgdl", scr_mgdl)
    c = (140.0 - float(age)) * float(weight_kg) / (72.0 * scr)
    if sex == "F":
        c *= 0.85
    return c


def egfr_schwartz_bedside(scr_mgdl, height_cm):
    # Schwartz 2009 JASN 20:629: 0.413 x (height cm / Scr mg/dL)
    return 0.413 * float(height_cm) / _pos("scr_mgdl", scr_mgdl)


# ----------------------------------------------------------------- body size
def bsa_dubois(weight_kg, height_cm):
    # Du Bois & Du Bois 1916: A(cm^2) = W^0.425 x H^0.725 x 71.84  -> /10^4 for m^2
    w, h = _pos("weight_kg", weight_kg), _pos("height_cm", height_cm)
    return w ** 0.425 * h ** 0.725 * 71.84 / 10000.0


def bsa_mosteller(weight_kg, height_cm):
    # Mosteller 1987: sqrt(height cm x weight kg / 3600)
    w, h = _pos("weight_kg", weight_kg), _pos("height_cm", height_cm)
    return math.sqrt(h * w / 3600.0)


def bsa_haycock(weight_kg, height_cm):
    # Haycock 1978 (abstract): SA(m2) = weight(kg)^0.5378 x height(cm)^0.3964 x 0.024265
    w, h = _pos("weight_kg", weight_kg), _pos("height_cm", height_cm)
    return w ** 0.5378 * h ** 0.3964 * 0.024265


def bsa_gehan_george(weight_kg, height_cm):
    # Gehan & George 1970: 0.0235 x W(kg)^0.51456 x H(cm)^0.42246   [secondary-sourced]
    w, h = _pos("weight_kg", weight_kg), _pos("height_cm", height_cm)
    return 0.0235 * w ** 0.51456 * h ** 0.42246


def bsa_boyd(weight_kg, height_cm):
    # Boyd 1935: S(m2) = 0.0003207 x H(cm)^0.3 x W(g)^(0.7285 - 0.0188 log10 W(g))
    # [secondary-sourced]; weight is in GRAMS inside the formula.
    w, h = _pos("weight_kg", weight_kg), _pos("height_cm", height_cm)
    wg = w * 1000.0
    return 0.0003207 * h ** 0.3 * wg ** (0.7285 - 0.0188 * math.log10(wg))


def bmi(weight_kg, height_cm):
    h_m = _pos("height_cm", height_cm) / 100.0
    return float(weight_kg) / (h_m * h_m)


def ibw_devine(height_cm, sex):
    # Devine 1974 as stated in SPEC: 50 (M) / 45.5 (F) + 2.3 kg per inch over 60 in.
    # Applied literally (linear) below 60 in as well; no floor.
    inches = float(height_cm) / 2.54
    base = 50.0 if sex == "M" else 45.5
    return base + 2.3 * (inches - 60.0)


# ----------------------------------------------------------------- QTc
def qtc_bazett(qt_ms, hr_bpm):
    return float(qt_ms) / math.sqrt(_rr_seconds(hr_bpm))


def qtc_fridericia(qt_ms, hr_bpm):
    return float(qt_ms) / _rr_seconds(hr_bpm) ** (1.0 / 3.0)


def qtc_framingham(qt_ms, hr_bpm):
    # Sagie 1992: QTLC = QT + 0.154 (1 - RR), all in seconds.
    # In ms: QT_ms + 1000 * 0.154 * (1 - RR_s) = QT_ms + 154 (1 - RR_s).
    rr = _rr_seconds(hr_bpm)
    return float(qt_ms) + 1000.0 * 0.154 * (1.0 - rr)


def qtc_hodges(qt_ms, hr_bpm):
    # Hodges 1983 (abstract), as standardly quoted: QTc = QT + 1.75 (HR - 60), ms.
    # Identical to QT + 105 (1/RR - 1) with RR in s.
    return float(qt_ms) + 1.75 * (float(hr_bpm) - 60.0)


# ----------------------------------------------------------------- MELD
def _meld_i_parts(bili_mgdl, inr, scr_mgdl, dialysis):
    """OPTN Policy 9.1.D (pre-2016 and 2016-2023) MELD(i) inputs and raw x."""
    bili = max(_pos("bili_mgdl", bili_mgdl), 1.0)
    inr_ = max(_pos("inr", inr), 1.0)
    cr = 4.0 if _bool(dialysis) else min(max(_pos("scr_mgdl", scr_mgdl), 1.0), 4.0)
    x = 0.957 * math.log(cr) + 0.378 * math.log(bili) + 1.120 * math.log(inr_) + 0.643
    return x


def meld_classic(bili_mgdl, inr, scr_mgdl, dialysis=False):
    x = _meld_i_parts(bili_mgdl, inr, scr_mgdl, dialysis)
    unrounded = min(10.0 * x, 40.0)
    # Policy: "rounded to the tenth decimal place and then multiplied by 10"
    rounded = int(min(10.0 * round_half_up(x, 1), 40.0))
    return {"unrounded": unrounded, "rounded": rounded}


def meld_na_detail(bili_mgdl, inr, scr_mgdl, na_mmol, dialysis=False):
    """Return both MELD-Na pipelines (see SOURCES.md 'meld_na')."""
    x = _meld_i_parts(bili_mgdl, inr, scr_mgdl, dialysis)
    na = min(max(float(na_mmol), 125.0), 137.0)
    d = 137.0 - na

    def na_step(mi):
        if mi > 11.0:
            return mi + 1.32 * d - 0.033 * mi * d
        return mi

    mi_cont = min(10.0 * x, 40.0)                       # no intermediate rounding
    mi_optn = min(10.0 * round_half_up(x, 1), 40.0)     # OPTN-rounded MELD(i), integer
    optn_pre = na_step(mi_optn)
    return {
        "meld_i_unrounded": mi_cont,
        "meld_i_rounded": mi_optn,
        "continuous": na_step(mi_cont),          # informational only
        "optn_pre_final_round": optn_pre,        # -> "unrounded"
        "optn_rounded": int(round_half_up(optn_pre)),  # -> "rounded"
    }


def meld_na(bili_mgdl, inr, scr_mgdl, na_mmol, dialysis=False):
    d = meld_na_detail(bili_mgdl, inr, scr_mgdl, na_mmol, dialysis)
    return {"unrounded": d["optn_pre_final_round"], "rounded": d["optn_rounded"]}


def meld3(bili_mgdl, inr, scr_mgdl, na_mmol, albumin_gdl, sex, dialysis=False):
    # OPTN MELD/PELD Calculator User Guide (adult registrants, >=18 at registration).
    bili = max(_pos("bili_mgdl", bili_mgdl), 1.0)
    inr_ = max(_pos("inr", inr), 1.0)
    cr = 3.0 if _bool(dialysis) else min(max(_pos("scr_mgdl", scr_mgdl), 1.0), 3.0)
    na = min(max(float(na_mmol), 125.0), 137.0)
    alb = min(max(float(albumin_gdl), 1.5), 3.5)
    lb, lc = math.log(bili), math.log(cr)
    raw = ((1.33 if sex == "F" else 0.0)
           + 4.56 * lb
           + 0.82 * (137.0 - na)
           - 0.24 * (137.0 - na) * lb
           + 9.09 * math.log(inr_)
           + 11.14 * lc
           + 1.85 * (3.5 - alb)
           - 1.83 * (3.5 - alb) * lc
           + 6.0)
    unrounded = min(max(raw, 6.0), 40.0)
    return {"unrounded": unrounded, "rounded": int(round_half_up(unrounded))}


# ----------------------------------------------------------------- misc labs
def fib4(age, ast_ul, alt_ul, platelets_1e9l):
    return float(age) * float(ast_ul) / (_pos("platelets_1e9l", platelets_1e9l)
                                         * math.sqrt(_pos("alt_ul", alt_ul)))


def corrected_calcium(ca_mgdl, albumin_gdl):
    return float(ca_mgdl) + 0.8 * (4.0 - float(albumin_gdl))


def corrected_sodium_katz(na_mmol, glucose_mgdl):
    return float(na_mmol) + 1.6 * (float(glucose_mgdl) - 100.0) / 100.0


def corrected_sodium_hillier(na_mmol, glucose_mgdl):
    return float(na_mmol) + 2.4 * (float(glucose_mgdl) - 100.0) / 100.0


# ----------------------------------------------------------------- v2 additions
# Thresholds, their strict/inclusive direction, and the documented
# alternatives are in SOURCES.md ("v2 additions").

def _fin(name: str, v) -> float:
    v = float(v)
    if math.isnan(v) or math.isinf(v):
        raise ValueError(f"{name} must be a finite number, got {v!r}")
    return v


def _choice(name: str, v, table: dict) -> int:
    key = str(v).strip().lower()
    if key not in table:
        raise ValueError(f"{name} must be one of {sorted(table)}, got {v!r}")
    return table[key]


_ASCITES = {"none": 1, "mild": 2, "moderate-severe": 3}
_ENCEPH = {"none": 1, "grade1-2": 2, "grade3-4": 3}


def child_pugh(bili_mgdl, albumin_gdl, inr, ascites, encephalopathy) -> int:
    """Pugh 1973 points table, with the INR band <1.7 / 1.7-2.3 / >2.3 that
    replaced 'seconds prolonged'.  Middle bands are closed intervals."""
    b = _fin("bili_mgdl", bili_mgdl)
    a = _fin("albumin_gdl", albumin_gdl)
    i = _fin("inr", inr)
    pts = 1 if b < 2.0 else (2 if b <= 3.0 else 3)          # <2 / 2-3 / >3 mg/dL
    pts += 1 if a > 3.5 else (2 if a >= 2.8 else 3)          # >3.5 / 2.8-3.5 / <2.8 g/dL
    pts += 1 if i < 1.7 else (2 if i <= 2.3 else 3)          # <1.7 / 1.7-2.3 / >2.3
    pts += _choice("ascites", ascites, _ASCITES)
    pts += _choice("encephalopathy", encephalopathy, _ENCEPH)
    return int(pts)


def apri(ast_ul, ast_uln_ul, platelets_1e9l):
    """Wai 2003: (AST / ULN) x 100 / platelets (10^9/L)."""
    return (float(ast_ul) / _pos("ast_uln_ul", ast_uln_ul)) * 100.0 / _pos("platelets_1e9l", platelets_1e9l)


def ldl_friedewald(tc_mgdl, hdl_mgdl, tg_mgdl):
    """Friedewald 1972, mg/dL: TC - HDL - TG/5.  No TG >= 400 cut-off applied."""
    return float(tc_mgdl) - float(hdl_mgdl) - float(tg_mgdl) / 5.0


def ldl_sampson(tc_mgdl, hdl_mgdl, tg_mgdl):
    """Sampson 2020 (NIH equation 2), mg/dL:
    TC/0.948 - HDL/0.971 - (TG/8.56 + TG*nonHDL/2140 - TG^2/16100) - 9.44,
    nonHDL = TC - HDL.  No TG > 800 cut-off applied."""
    tc, hdl, tg = float(tc_mgdl), float(hdl_mgdl), float(tg_mgdl)
    non_hdl = tc - hdl
    vldl = tg / 8.56 + tg * non_hdl / 2140.0 - tg * tg / 16100.0
    return tc / 0.948 - hdl / 0.971 - vldl - 9.44


def anion_gap(na_mmol, cl_mmol, hco3_mmol):
    return float(na_mmol) - (float(cl_mmol) + float(hco3_mmol))


def serum_osmolality(na_mmol, glucose_mgdl, bun_mgdl):
    return 2.0 * float(na_mmol) + float(glucose_mgdl) / 18.0 + float(bun_mgdl) / 2.8


def curb65(confusion, bun_mgdl, rr, sbp, dbp, age) -> int:
    """Lim 2003. Urea > 7 mmol/L expressed per SPEC as BUN > 19 mg/dL (strict)."""
    pts = 1 if _bool(confusion) else 0
    pts += 1 if _fin("bun_mgdl", bun_mgdl) > 19.0 else 0
    pts += 1 if _fin("rr", rr) >= 30.0 else 0
    pts += 1 if (_fin("sbp", sbp) < 90.0 or _fin("dbp", dbp) <= 60.0) else 0
    pts += 1 if _fin("age", age) >= 65.0 else 0
    return int(pts)


def cha2ds2_vasc(age, sex, chf, htn, stroke_tia, vascular, diabetes) -> int:
    """Lip 2010: C1 H1 A2(>=75) D1 S2 V1 A1(65-74) Sc1(female)."""
    a = _fin("age", age)
    pts = 2 if a >= 75.0 else (1 if a >= 65.0 else 0)
    pts += 1 if sex == "F" else 0
    pts += 1 if _bool(chf) else 0
    pts += 1 if _bool(htn) else 0
    pts += 2 if _bool(stroke_tia) else 0
    pts += 1 if _bool(vascular) else 0
    pts += 1 if _bool(diabetes) else 0
    return int(pts)


def has_bled(htn_uncontrolled, abnormal_renal, abnormal_liver, stroke, bleeding,
             labile_inr, age, drugs, alcohol) -> int:
    """Pisters 2010: one point each; Elderly = age > 65 (strict)."""
    pts = sum(1 for v in (htn_uncontrolled, abnormal_renal, abnormal_liver, stroke,
                          bleeding, labile_inr, drugs, alcohol) if _bool(v))
    pts += 1 if _fin("age", age) > 65.0 else 0
    return int(pts)


# ----------------------------------------------------------------- dispatch
def _d(fn, *keys, opt=()):
    def run(inp):
        args = []
        for k in keys:
            if k == "sex":
                args.append(_sex(inp))
            else:
                args.append(inp[k])
        kw = {}
        for k, default in opt:
            v = inp.get(k, default)
            kw[k] = _bool(v) if isinstance(default, bool) else v
        return fn(*args, **kw)
    return run


_TABLE = {
    "egfr_ckdepi2009": _d(egfr_ckdepi2009, "scr_mgdl", "age", "sex", opt=(("black", False),)),
    "egfr_ckdepi2021": _d(egfr_ckdepi2021, "scr_mgdl", "age", "sex"),
    "egfr_mdrd175": _d(egfr_mdrd175, "scr_mgdl", "age", "sex", opt=(("black", False),)),
    "egfr_mdrd186": _d(egfr_mdrd186, "scr_mgdl", "age", "sex", opt=(("black", False),)),
    "crcl_cg": _d(crcl_cg, "scr_mgdl", "age", "sex", "weight_kg"),
    "egfr_schwartz_bedside": _d(egfr_schwartz_bedside, "scr_mgdl", "height_cm"),
    "bsa_dubois": _d(bsa_dubois, "weight_kg", "height_cm"),
    "bsa_mosteller": _d(bsa_mosteller, "weight_kg", "height_cm"),
    "bsa_haycock": _d(bsa_haycock, "weight_kg", "height_cm"),
    "bsa_gehan_george": _d(bsa_gehan_george, "weight_kg", "height_cm"),
    "bsa_boyd": _d(bsa_boyd, "weight_kg", "height_cm"),
    "bmi": _d(bmi, "weight_kg", "height_cm"),
    "ibw_devine": _d(ibw_devine, "height_cm", "sex"),
    "qtc_bazett": _d(qtc_bazett, "qt_ms", "hr_bpm"),
    "qtc_fridericia": _d(qtc_fridericia, "qt_ms", "hr_bpm"),
    "qtc_framingham": _d(qtc_framingham, "qt_ms", "hr_bpm"),
    "qtc_hodges": _d(qtc_hodges, "qt_ms", "hr_bpm"),
    "meld_classic": _d(meld_classic, "bili_mgdl", "inr", "scr_mgdl", opt=(("dialysis", False),)),
    "meld_na": _d(meld_na, "bili_mgdl", "inr", "scr_mgdl", "na_mmol", opt=(("dialysis", False),)),
    "meld3": _d(meld3, "bili_mgdl", "inr", "scr_mgdl", "na_mmol", "albumin_gdl", "sex",
                opt=(("dialysis", False),)),
    "fib4": _d(fib4, "age", "ast_ul", "alt_ul", "platelets_1e9l"),
    "corrected_calcium": _d(corrected_calcium, "ca_mgdl", "albumin_gdl"),
    "corrected_sodium_katz": _d(corrected_sodium_katz, "na_mmol", "glucose_mgdl"),
    "corrected_sodium_hillier": _d(corrected_sodium_hillier, "na_mmol", "glucose_mgdl"),
    # v2 additions (SPEC.md "v2 additions")
    "child_pugh": _d(child_pugh, "bili_mgdl", "albumin_gdl", "inr", "ascites", "encephalopathy"),
    "apri": _d(apri, "ast_ul", "ast_uln_ul", "platelets_1e9l"),
    "ldl_friedewald": _d(ldl_friedewald, "tc_mgdl", "hdl_mgdl", "tg_mgdl"),
    "ldl_sampson": _d(ldl_sampson, "tc_mgdl", "hdl_mgdl", "tg_mgdl"),
    "anion_gap": _d(anion_gap, "na_mmol", "cl_mmol", "hco3_mmol"),
    "serum_osmolality": _d(serum_osmolality, "na_mmol", "glucose_mgdl", "bun_mgdl"),
    "curb65": _d(curb65, "confusion", "bun_mgdl", "rr", "sbp", "dbp", "age"),
    "cha2ds2_vasc": _d(cha2ds2_vasc, "age", "sex", "chf", "htn", "stroke_tia", "vascular", "diabetes"),
    "has_bled": _d(has_bled, "htn_uncontrolled", "abnormal_renal", "abnormal_liver", "stroke",
                   "bleeding", "labile_inr", "age", "drugs", "alcohol"),
}

CALC_IDS = tuple(_TABLE)


def calc(calc_id: str, inputs: dict):
    """Compute calculator `calc_id` on canonical `inputs` (SPEC.md v1 + v2 additions)."""
    try:
        fn = _TABLE[calc_id]
    except KeyError:
        raise KeyError(f"unknown calculator id {calc_id!r}") from None
    return fn(inputs)


if __name__ == "__main__":  # tiny CLI: python ref.py cases.json > results.json
    import json
    import sys
    cases = json.load(open(sys.argv[1]))
    out = {}
    for c in cases:
        try:
            out[str(c["id"])] = calc(c["calc"], c["inputs"])
        except Exception as e:  # noqa: BLE001
            out[str(c["id"])] = f"ERR:{type(e).__name__}: {e}"
    json.dump(out, sys.stdout, indent=1)
