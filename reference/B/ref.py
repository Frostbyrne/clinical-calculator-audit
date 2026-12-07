"""Independent reference implementation B for the clincalc-audit calculator contract (SPEC.md v1).

Entry point: calc(calc_id, inputs) -> float | dict
  * MELD ids return {"unrounded": float, "rounded": int}.
  * All inputs are in SPEC canonical units. Every constant is documented with its primary source
    in SOURCES.md (same directory).

Pure Python floats; decimal is used only for explicit round-half-up in the MELD family.
No input validation beyond what a formula needs: non-positive values that would make a log or a
power undefined raise ValueError (a runner reporting ERR there is not a discrepancy by itself).
"""

import math
from decimal import Decimal, ROUND_HALF_UP

__all__ = ["calc", "CALC_IDS", "round_half_up", "meld_na_variants"]


# ---------------------------------------------------------------- helpers

def _sex(inputs):
    s = inputs["sex"]
    if s not in ("M", "F"):
        raise ValueError(f"sex must be 'M' or 'F', got {s!r}")
    return s


def _bool(inputs, key, default=False):
    v = inputs.get(key, default)
    if v is None:
        return default
    if isinstance(v, str):
        return v.strip().lower() in ("1", "true", "yes", "y", "t")
    return bool(v)


def _pos(x, name):
    x = float(x)
    if not (x > 0) or math.isinf(x):
        raise ValueError(f"{name} must be a positive finite number, got {x!r}")
    return x


def round_half_up(x, ndigits=0):
    """Round half away from zero (for x >= 0: half up), NOT Python's banker's rounding.

    Uses the shortest repr of the float, so a value printed as 1.15 rounds to 1.2 even though
    its binary value is 1.149999...; with log-based MELD terms exact ties essentially never occur.
    """
    q = Decimal(1).scaleb(-ndigits)  # 10**-ndigits
    d = Decimal(repr(float(x))).quantize(q, rounding=ROUND_HALF_UP)
    return int(d) if ndigits == 0 else float(d)


# ---------------------------------------------------------------- kidney

def egfr_ckdepi2009(scr_mgdl, age, sex, black=False):
    # Levey 2009 Ann Intern Med 150:604, single-equation form (141, 0.993, 1.018, 1.159).
    scr = _pos(scr_mgdl, "scr_mgdl")
    if sex == "F":
        k, a, f = 0.7, -0.329, 1.018
    else:
        k, a, f = 0.9, -0.411, 1.0
    r = scr / k
    g = 141.0 * min(r, 1.0) ** a * max(r, 1.0) ** -1.209 * 0.993 ** float(age) * f
    if black:
        g *= 1.159
    return g


def egfr_ckdepi2021(scr_mgdl, age, sex):
    # Inker 2021 NEJM 385:1737, Table 2 row "2021 CKD-EPI creatinine" (142, 0.9938, 1.012).
    scr = _pos(scr_mgdl, "scr_mgdl")
    if sex == "F":
        k, a, f = 0.7, -0.241, 1.012
    else:
        k, a, f = 0.9, -0.302, 1.0
    r = scr / k
    return 142.0 * min(r, 1.0) ** a * max(r, 1.0) ** -1.200 * 0.9938 ** float(age) * f


def _mdrd(const, scr_mgdl, age, sex, black):
    scr = _pos(scr_mgdl, "scr_mgdl")
    age = _pos(age, "age")
    g = const * scr ** -1.154 * age ** -0.203
    if sex == "F":
        g *= 0.742
    if black:
        g *= 1.212
    return g


def egfr_mdrd175(scr_mgdl, age, sex, black=False):
    # Levey 2006 Ann Intern Med 145:247 / Levey 2007 Clin Chem 53:766 (IDMS re-expression).
    return _mdrd(175.0, scr_mgdl, age, sex, black)


def egfr_mdrd186(scr_mgdl, age, sex, black=False):
    # Levey 2000 J Am Soc Nephrol 11:155A (abstract A0828), original 4-variable equation.
    return _mdrd(186.0, scr_mgdl, age, sex, black)


def crcl_cg(scr_mgdl, age, sex, weight_kg):
    # Cockcroft & Gault 1976 Nephron 16:31: (140-age)*wt/(72*Scr), 15% less in females.
    scr = _pos(scr_mgdl, "scr_mgdl")
    c = (140.0 - float(age)) * float(weight_kg) / (72.0 * scr)
    if sex == "F":
        c *= 0.85
    return c


def egfr_schwartz_bedside(scr_mgdl, height_cm):
    # Schwartz 2009 JASN 20:629: 0.413 * height(cm) / Scr(mg/dL).
    return 0.413 * float(height_cm) / _pos(scr_mgdl, "scr_mgdl")


# ---------------------------------------------------------------- body size

def bsa_dubois(weight_kg, height_cm):
    # DuBois & DuBois 1916 Arch Intern Med 17:863: A(cm^2) = W^0.425 * H^0.725 * 71.84.
    w, h = _pos(weight_kg, "weight_kg"), _pos(height_cm, "height_cm")
    return 71.84 * w ** 0.425 * h ** 0.725 / 10000.0


def bsa_mosteller(weight_kg, height_cm):
    # Mosteller 1987 NEJM 317:1098: sqrt(H(cm) * W(kg) / 3600).
    w, h = _pos(weight_kg, "weight_kg"), _pos(height_cm, "height_cm")
    return math.sqrt(h * w / 3600.0)


def bsa_haycock(weight_kg, height_cm):
    # Haycock 1978 J Pediatr 93:62: W^0.5378 * H^0.3964 * 0.024265.
    w, h = _pos(weight_kg, "weight_kg"), _pos(height_cm, "height_cm")
    return 0.024265 * w ** 0.5378 * h ** 0.3964


def bsa_gehan_george(weight_kg, height_cm):
    # Gehan & George 1970 Cancer Chemother Rep 54:225: 0.0235 * W^0.51456 * H^0.42246.
    w, h = _pos(weight_kg, "weight_kg"), _pos(height_cm, "height_cm")
    return 0.0235 * w ** 0.51456 * h ** 0.42246


def bsa_boyd(weight_kg, height_cm):
    # Boyd 1935 (book): S(cm^2) = 3.207 * H(cm)^0.3 * W(g)^(0.7285 - 0.0188*log10 W(g)).
    w, h = _pos(weight_kg, "weight_kg"), _pos(height_cm, "height_cm")
    wg = 1000.0 * w
    return 3.207e-4 * h ** 0.3 * wg ** (0.7285 - 0.0188 * math.log10(wg))


def bmi(weight_kg, height_cm):
    h_m = _pos(height_cm, "height_cm") / 100.0
    return float(weight_kg) / (h_m * h_m)


def ibw_devine(height_cm, sex):
    # Devine 1974 Drug Intell Clin Pharm 8:650: 50 (M) / 45.5 (F) kg + 2.3 kg per inch over 60 in.
    # Applied linearly for every height (no clamp below 60 in) -- see SOURCES.md.
    base = 50.0 if sex == "M" else 45.5
    inches = float(height_cm) / 2.54
    return base + 2.3 * (inches - 60.0)


# ---------------------------------------------------------------- QTc (qt_ms, hr_bpm -> ms)

def _rr_s(hr_bpm):
    return 60.0 / _pos(hr_bpm, "hr_bpm")


def qtc_bazett(qt_ms, hr_bpm):
    return float(qt_ms) / math.sqrt(_rr_s(hr_bpm))


def qtc_fridericia(qt_ms, hr_bpm):
    return float(qt_ms) / _rr_s(hr_bpm) ** (1.0 / 3.0)


def qtc_framingham(qt_ms, hr_bpm):
    # Sagie 1992: QTLC = QT + 0.154 (1 - RR), seconds  ->  ms: QT + 154 (1 - RR[s]).
    return float(qt_ms) + 154.0 * (1.0 - _rr_s(hr_bpm))


def qtc_hodges(qt_ms, hr_bpm):
    # Hodges 1983: QTc(ms) = QT(ms) + 1.75 (HR - 60).
    return float(qt_ms) + 1.75 * (float(_pos(hr_bpm, "hr_bpm")) - 60.0)


# ---------------------------------------------------------------- MELD family

def _meld_i(bili, inr, scr, dialysis):
    """OPTN Policy 9.1.D initial MELD(i) on the 0.957-scale (NOT yet x10).

    Lab values < 1.0 set to 1.0; creatinine > 4.0, or dialysis (>=2 in prior 7 days / 24 h CVVHD),
    set to 4.0.
    """
    bili = max(_pos(bili, "bili_mgdl"), 1.0)
    inr = max(_pos(inr, "inr"), 1.0)
    scr = 4.0 if dialysis else min(max(_pos(scr, "scr_mgdl"), 1.0), 4.0)
    return 0.957 * math.log(scr) + 0.378 * math.log(bili) + 1.120 * math.log(inr) + 0.643


def meld_classic(bili_mgdl, inr, scr_mgdl, dialysis=False):
    mi = _meld_i(bili_mgdl, inr, scr_mgdl, dialysis)
    unrounded = min(10.0 * mi, 40.0)
    # Policy: "rounded to the tenth decimal place and then multiplied by 10", maximum 40.
    rounded = min(int(round(round_half_up(mi, 1) * 10)), 40)
    return {"unrounded": unrounded, "rounded": rounded}


def _na_step(m, na):
    return m + 1.32 * (137.0 - na) - 0.033 * m * (137.0 - na)


def meld_na_variants(bili_mgdl, inr, scr_mgdl, na_mmol, dialysis=False):
    """All plausible MELD-Na readings, for the comparison stage to diagnose rounding-order issues.

    policy:  OPTN 2016 literal -- MELD(i) rounded (tenth, x10) -> gate >11 -> Na step -> round -> cap 40.
    smooth:  no intermediate rounding, gate on unrounded MELD(i)*10 > 11, round only at the end.
    """
    mi = _meld_i(bili_mgdl, inr, scr_mgdl, dialysis)
    na = min(max(float(na_mmol), 125.0), 137.0)
    m_round = int(round(round_half_up(mi, 1) * 10))
    m_cont = 10.0 * mi
    pol = _na_step(m_round, na) if m_round > 11 else float(m_round)
    smooth = _na_step(m_cont, na) if m_cont > 11 else m_cont
    hybrid = _na_step(m_cont, na) if m_round > 11 else m_cont
    return {
        "policy_unrounded": min(pol, 40.0),
        "policy_rounded": min(round_half_up(pol), 40),
        "smooth_unrounded": min(smooth, 40.0),
        "smooth_rounded": min(round_half_up(smooth), 40),
        "hybrid_unrounded": min(hybrid, 40.0),
    }


def meld_na(bili_mgdl, inr, scr_mgdl, na_mmol, dialysis=False):
    v = meld_na_variants(bili_mgdl, inr, scr_mgdl, na_mmol, dialysis)
    # rounded: OPTN-literal (reproduces Kim 2021 Table 4, see selftest).
    # unrounded: continuous MELD(i)*10 through the Na step with NO intermediate rounding, but the
    # >11 gate decided on the policy-rounded MELD(i) so the branch agrees with the official integer.
    return {"unrounded": v["hybrid_unrounded"], "rounded": v["policy_rounded"]}


def meld3(bili_mgdl, inr, scr_mgdl, na_mmol, albumin_gdl, sex, dialysis=False):
    """MELD 3.0, adult registrants (>=18 at registration), OPTN MELD/PELD Calculator User Guide."""
    bili = max(_pos(bili_mgdl, "bili_mgdl"), 1.0)
    inr = max(_pos(inr, "inr"), 1.0)
    scr = 3.0 if dialysis else min(max(_pos(scr_mgdl, "scr_mgdl"), 1.0), 3.0)
    na = min(max(float(na_mmol), 125.0), 137.0)
    alb = min(max(float(albumin_gdl), 1.5), 3.5)
    lb, lc = math.log(bili), math.log(scr)
    x = (
        (1.33 if sex == "F" else 0.0)
        + 4.56 * lb
        + 0.82 * (137.0 - na)
        - 0.24 * (137.0 - na) * lb
        + 9.09 * math.log(inr)
        + 11.14 * lc
        + 1.85 * (3.5 - alb)
        - 1.83 * (3.5 - alb) * lc
        + 6.0
    )
    unrounded = min(max(x, 6.0), 40.0)
    rounded = min(max(round_half_up(x), 6), 40)
    return {"unrounded": unrounded, "rounded": rounded}


# ---------------------------------------------------------------- misc

def fib4(age, ast_ul, alt_ul, platelets_1e9l):
    return float(age) * float(ast_ul) / (float(platelets_1e9l) * math.sqrt(_pos(alt_ul, "alt_ul")))


def corrected_calcium(ca_mgdl, albumin_gdl):
    # SPEC form Ca + 0.8*(4 - alb). (Payne 1973 published coefficient 1.0 -- see SOURCES.md.)
    return float(ca_mgdl) + 0.8 * (4.0 - float(albumin_gdl))


def corrected_sodium_katz(na_mmol, glucose_mgdl):
    return float(na_mmol) + 1.6 * (float(glucose_mgdl) - 100.0) / 100.0


def corrected_sodium_hillier(na_mmol, glucose_mgdl):
    return float(na_mmol) + 2.4 * (float(glucose_mgdl) - 100.0) / 100.0


# ---------------------------------------------------------------- dispatch

def _d(fn, *keys, **defaults):
    def call(inp):
        args = []
        for k in keys:
            if k in ("black", "dialysis"):
                args.append(_bool(inp, k, defaults.get(k, False)))
            elif k == "sex":
                args.append(_sex(inp))
            else:
                args.append(inp[k])
        return fn(*args)
    return call


_DISPATCH = {
    "egfr_ckdepi2009": _d(egfr_ckdepi2009, "scr_mgdl", "age", "sex", "black"),
    "egfr_ckdepi2021": _d(egfr_ckdepi2021, "scr_mgdl", "age", "sex"),
    "egfr_mdrd175": _d(egfr_mdrd175, "scr_mgdl", "age", "sex", "black"),
    "egfr_mdrd186": _d(egfr_mdrd186, "scr_mgdl", "age", "sex", "black"),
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
    "meld_classic": _d(meld_classic, "bili_mgdl", "inr", "scr_mgdl", "dialysis"),
    "meld_na": _d(meld_na, "bili_mgdl", "inr", "scr_mgdl", "na_mmol", "dialysis"),
    "meld3": _d(meld3, "bili_mgdl", "inr", "scr_mgdl", "na_mmol", "albumin_gdl", "sex", "dialysis"),
    "fib4": _d(fib4, "age", "ast_ul", "alt_ul", "platelets_1e9l"),
    "corrected_calcium": _d(corrected_calcium, "ca_mgdl", "albumin_gdl"),
    "corrected_sodium_katz": _d(corrected_sodium_katz, "na_mmol", "glucose_mgdl"),
    "corrected_sodium_hillier": _d(corrected_sodium_hillier, "na_mmol", "glucose_mgdl"),
}

CALC_IDS = tuple(_DISPATCH)


def calc(calc_id, inputs):
    try:
        fn = _DISPATCH[calc_id]
    except KeyError:
        raise KeyError(f"unknown calculator id {calc_id!r}") from None
    return fn(dict(inputs))


if __name__ == "__main__":  # tiny CLI: python3 ref.py cases.json  -> {"<id>": value}
    import json
    import sys

    cases = json.load(open(sys.argv[1]))
    out = {}
    for c in cases:
        try:
            out[str(c["id"])] = calc(c["calc"], c["inputs"])
        except Exception as e:  # noqa: BLE001
            out[str(c["id"])] = f"ERR:{e}"
    json.dump(out, sys.stdout, indent=1)
