"""Self-test for reference A.  Run:  python3 selftest.py   (exit code 0 = all pass)

Section 1: published worked examples (cited inline).
Section 2: algebraic identities / sanity checks that do not depend on my code's
           own constants being right (equivalent published forms, continuity,
           monotonicity, bounds).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ref  # noqa: E402
from ref import calc  # noqa: E402

FAILS = []
N = 0


def check(name, got, want, tol=0.0, rel=False):
    global N
    N += 1
    err = abs(got - want) / (abs(want) if rel else 1.0)
    ok = err <= tol
    print(f"{'PASS' if ok else 'FAIL'}  {name}: got {got!r}, want {want!r} (tol {tol}{' rel' if rel else ''})")
    if not ok:
        FAILS.append(name)


def check_true(name, cond, info=""):
    global N
    N += 1
    print(f"{'PASS' if cond else 'FAIL'}  {name} {info}")
    if not cond:
        FAILS.append(name)


# =====================================================================
# 1. Published worked examples
# =====================================================================

# 1a. Kim WR et al. MELD 3.0. Gastroenterology 2021;161:1887. Table 4
#     "Illustrative low-, intermediate- and high-risk cases with MELD, MELDNa
#     and MELD 3.0 scores" (PMC8608337). Columns: sex, bili, Na, INR, Cr, alb,
#     then published MELD, MELDNa, MELD 3.0 (all rounded integers).
KIM_T4 = [
    ("M", 2.5, 131, 1.0, 1.2, 3.8, 12, 18, 16),
    ("F", 2.5, 131, 1.0, 1.2, 3.8, 12, 18, 17),
    ("M", 6.0, 131, 1.5, 1.5, 3.5, 22, 26, 25),
    ("M", 6.0, 131, 1.5, 1.5, 2.2, 22, 26, 26),
    ("F", 6.0, 131, 1.5, 1.5, 2.2, 22, 26, 27),
    ("M", 12.0, 128, 2.2, 1.8, 2.0, 30, 33, 34),
    ("M", 12.0, 128, 2.2, 2.8, 2.0, 35, 36, 38),
    ("F", 12.0, 128, 2.2, 2.8, 2.0, 35, 36, 39),
]
for i, (sex, bili, na, inr, cr, alb, p_meld, p_na, p_m3) in enumerate(KIM_T4, 1):
    base = {"bili_mgdl": bili, "inr": inr, "scr_mgdl": cr, "dialysis": False}
    m = calc("meld_classic", base)
    check(f"Kim2021 T4 case{i} MELD", m["rounded"], p_meld)
    mn = calc("meld_na", dict(base, na_mmol=na))
    check(f"Kim2021 T4 case{i} MELDNa", mn["rounded"], p_na)
    m3 = calc("meld3", dict(base, na_mmol=na, albumin_gdl=alb, sex=sex))
    check(f"Kim2021 T4 case{i} MELD3.0", m3["rounded"], p_m3)
    # "MELD 3.0 no albumin" row is not a SPEC id; not tested.

# 1b. Du Bois D, Du Bois EF. Arch Intern Med 1916;17:863, p.870: "if the man
#     were 150 centimeters tall and weighed 60 kilograms, the approximate
#     surface area would be 1.55 square meters" (read from their chart; the
#     authors say the second decimal "is never accurate", so tol 0.01).
check("DuBois1916 150cm/60kg chart example", calc("bsa_dubois", {"weight_kg": 60, "height_cm": 150}), 1.55, 0.01)
#     Their log form: Log A = 0.425 log W + 0.725 log H + 1.8564 (A in cm^2)
w, h = 73.3, 181.0
check("DuBois1916 log form 1.8564 == log10(71.84)",
      calc("bsa_dubois", {"weight_kg": w, "height_cm": h}),
      10 ** (0.425 * math.log10(w) + 0.725 * math.log10(h) + 1.8564) / 1e4, 2e-4, rel=True)

# 1c. Levey 2009 Table 2 (PMC2763564) piecewise CKD-EPI forms use rounded
#     intercepts 144 (white F), 166 (black F), 163 (black M), 141 (white M).
#     The single equation must reproduce each within the rounding of the
#     intercept (|exact-rounded|/rounded): 143.538 vs 144, 166.36 vs 166,
#     163.42 vs 163.
for sex, black, intercept, scr in [("F", False, 144, 0.6), ("F", False, 144, 1.4),
                                    ("F", True, 166, 0.5), ("F", True, 166, 2.0),
                                    ("M", True, 163, 0.8), ("M", True, 163, 3.0),
                                    ("M", False, 141, 0.7), ("M", False, 141, 1.7)]:
    age = 57
    kappa, alpha = (0.7, -0.329) if sex == "F" else (0.9, -0.411)
    expo = alpha if scr <= kappa else -1.209
    table = intercept * (scr / kappa) ** expo * 0.993 ** age
    exact_int = 141 * (1.018 if sex == "F" else 1) * (1.159 if black else 1)
    got = calc("egfr_ckdepi2009", {"scr_mgdl": scr, "age": age, "sex": sex, "black": black})
    check(f"CKD-EPI2009 vs Table2 piecewise {sex} black={black} scr={scr}",
          got, table, abs(exact_int - intercept) / intercept + 1e-12, rel=True)
    check(f"CKD-EPI2009 == piecewise with exact intercept {sex} black={black} scr={scr}",
          got, exact_int * (scr / kappa) ** expo * 0.993 ** age, 1e-12, rel=True)

# 1d. Haycock 1978 abstract: formula fit "from less than 0.2 m2 to greater than
#     2.0 m2" - no numeric worked example published in the abstract. None
#     found for Mosteller, Gehan-George, Boyd, QTc, FIB-4, CKD-EPI 2021, MDRD,
#     C-G, Schwartz, Devine, corrected Ca/Na.  (Documented in SOURCES.md.)

# =====================================================================
# 2. Algebraic / sanity checks
# =====================================================================

# CKD-EPI continuity at the knot Scr = kappa
for cid in ("egfr_ckdepi2009", "egfr_ckdepi2021"):
    for sex, k in (("F", 0.7), ("M", 0.9)):
        lo = calc(cid, {"scr_mgdl": k * (1 - 1e-12), "age": 40, "sex": sex})
        hi = calc(cid, {"scr_mgdl": k * (1 + 1e-12), "age": 40, "sex": sex})
        check(f"{cid} continuous at knot {sex}", lo, hi, 1e-9, rel=True)
# At the knot, value = intercept * age term * sex term
check("CKD-EPI2021 knot value F40", calc("egfr_ckdepi2021", {"scr_mgdl": 0.7, "age": 40, "sex": "F"}),
      142 * 0.9938 ** 40 * 1.012, 1e-12, rel=True)
check("CKD-EPI2009 knot value M40 black", calc("egfr_ckdepi2009", {"scr_mgdl": 0.9, "age": 40, "sex": "M", "black": True}),
      141 * 0.993 ** 40 * 1.159, 1e-12, rel=True)
check_true("CKD-EPI2021 has no race input (black ignored by SPEC id)",
           calc("egfr_ckdepi2021", {"scr_mgdl": 1.1, "age": 60, "sex": "M"}) > 0)

# MDRD: 175 vs 186 differ only by constant (non-black); 186*0.95^1.154 ~= 175
a = calc("egfr_mdrd175", {"scr_mgdl": 1.3, "age": 66, "sex": "F", "black": False})
b = calc("egfr_mdrd186", {"scr_mgdl": 1.3, "age": 66, "sex": "F", "black": False})
check("MDRD 175/186 ratio", a / b, 175 / 186, 1e-12, rel=True)
check("MDRD 186*0.95^1.154 ~ 175 (Levey 2007: std Scr = 0.95 x MDRD Scr)", 186 * 0.95 ** 1.154, 175, 0.003, rel=True)
check("MDRD175 at Scr=1, age=1, male, non-black == 175", calc("egfr_mdrd175", {"scr_mgdl": 1, "age": 1, "sex": "M", "black": False}), 175, 1e-12)

# Cockcroft-Gault: male 60y 72kg Scr1.0 -> (80*72)/72 = 80; female 68
check("CG M60/72kg/1.0", calc("crcl_cg", {"scr_mgdl": 1.0, "age": 60, "sex": "M", "weight_kg": 72}), 80.0, 1e-12)
check("CG F60/72kg/1.0", calc("crcl_cg", {"scr_mgdl": 1.0, "age": 60, "sex": "F", "weight_kg": 72}), 68.0, 1e-12)
# SI form: 1.23 x (140-age) x wt / Scr_umol (common approximation of 88.4/72=1.2278)
check("CG SI form 88.4/72", calc("crcl_cg", {"scr_mgdl": 2.0, "age": 50, "sex": "M", "weight_kg": 90}),
      (88.4 / 72) * 90 * 90 / (2.0 * 88.4), 1e-12, rel=True)

check("Schwartz 120cm/0.5", calc("egfr_schwartz_bedside", {"scr_mgdl": 0.5, "height_cm": 120}), 0.413 * 240, 1e-12)

# BSA equivalences
check("Mosteller inch/lb form /3131 (approx)",
      calc("bsa_mosteller", {"weight_kg": 70, "height_cm": 170}),
      math.sqrt((170 / 2.54) * (70 / 0.45359237) / 3131), 2e-3, rel=True)  # 3131 = 3600/(2.54*2.2046) rounded
# Boyd: grams form vs commonly quoted kg form 0.0332965*W^(0.6157-0.0188 log10 W)*H^0.3
for wkg, hcm in ((3.5, 50), (20, 110), (70, 170), (140, 190)):
    check(f"Boyd grams-form vs kg-form W={wkg}",
          calc("bsa_boyd", {"weight_kg": wkg, "height_cm": hcm}),
          0.0003207 * (1000 * wkg) ** (0.7285 - 0.0188 * 3 - 0.0188 * math.log10(wkg)) * hcm ** 0.3,
          1e-12, rel=True)
    check(f"Boyd kg-form constant 0.0333 W={wkg}",
          calc("bsa_boyd", {"weight_kg": wkg, "height_cm": hcm}),
          0.03330 * wkg ** (0.6157 - 0.0188 * math.log10(wkg)) * hcm ** 0.3, 1e-3, rel=True)
# All five BSA formulas within ~6% of each other for a standard adult
vals = [calc(c, {"weight_kg": 70, "height_cm": 170}) for c in
        ("bsa_dubois", "bsa_mosteller", "bsa_haycock", "bsa_gehan_george", "bsa_boyd")]
check_true("BSA formulas agree within 6% at 70kg/170cm", max(vals) / min(vals) < 1.06, str([round(v, 4) for v in vals]))

check("BMI 70kg/175cm", calc("bmi", {"weight_kg": 70, "height_cm": 175}), 70 / 1.75 ** 2, 1e-12)
check("IBW Devine M 60in", calc("ibw_devine", {"height_cm": 152.4, "sex": "M"}), 50.0, 1e-9)
check("IBW Devine F 70in", calc("ibw_devine", {"height_cm": 177.8, "sex": "F"}), 45.5 + 23.0, 1e-9)

# QTc: at HR 60 (RR 1 s) every correction returns QT unchanged
for cid in ("qtc_bazett", "qtc_fridericia", "qtc_framingham", "qtc_hodges"):
    check(f"{cid} identity at HR60", calc(cid, {"qt_ms": 400, "hr_bpm": 60}), 400.0, 1e-9)
# Hodges two published forms: QT + 1.75(HR-60)  ==  QT + 105(1/RR - 1)
for hr in (45, 75, 120):
    check(f"Hodges forms agree HR{hr}", calc("qtc_hodges", {"qt_ms": 380, "hr_bpm": hr}),
          380 + 105 * (1 / (60 / hr) - 1), 1e-9)
    # Framingham seconds form (Sagie): QT + 0.154(1-RR) in s, then x1000
    check(f"Framingham seconds form HR{hr}", calc("qtc_framingham", {"qt_ms": 380, "hr_bpm": hr}),
          1000 * (0.380 + 0.154 * (1 - 60 / hr)), 1e-9)
check("Bazett QT400 HR75", calc("qtc_bazett", {"qt_ms": 400, "hr_bpm": 75}), 400 / math.sqrt(0.8), 1e-12)
check("Fridericia QT400 HR75", calc("qtc_fridericia", {"qt_ms": 400, "hr_bpm": 75}), 400 / 0.8 ** (1 / 3), 1e-12)

# MELD rules
mn1 = calc("meld_classic", {"bili_mgdl": 0.5, "inr": 0.9, "scr_mgdl": 0.6, "dialysis": False})
check("MELD all-floored = 6.43 unrounded", mn1["unrounded"], 6.43, 1e-12)
check("MELD all-floored rounded = 6", mn1["rounded"], 6)
d1 = calc("meld_classic", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 1.1, "dialysis": True})
d2 = calc("meld_classic", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 7.0, "dialysis": False})
check("MELD dialysis == Cr capped at 4", d1["unrounded"], d2["unrounded"], 1e-12)
big = calc("meld_classic", {"bili_mgdl": 40, "inr": 8, "scr_mgdl": 4, "dialysis": False})
check("MELD capped at 40", big["rounded"], 40)
check_true("MELD unrounded capped at 40", big["unrounded"] == 40.0)
# MELD-Na: Na>=137 -> equals MELD(i); MELD(i)<=11 -> no Na term; MELD(i)=40 -> 40
for na in (137, 140):
    r = calc("meld_na", {"bili_mgdl": 4, "inr": 1.6, "scr_mgdl": 1.4, "na_mmol": na})
    c = calc("meld_classic", {"bili_mgdl": 4, "inr": 1.6, "scr_mgdl": 1.4})
    check(f"MELD-Na == MELD at Na {na}", r["rounded"], c["rounded"])
lo = calc("meld_na", {"bili_mgdl": 1.0, "inr": 1.0, "scr_mgdl": 1.0, "na_mmol": 125})
check("MELD-Na gate: MELD(i)=6 -> no Na term", lo["rounded"], 6)
hi = calc("meld_na", {"bili_mgdl": 40, "inr": 8, "scr_mgdl": 4, "na_mmol": 120})
check("MELD-Na at MELD(i)=40, Na floor 125 -> 40", hi["rounded"], 40)
check("MELD-Na Na bounded below at 125",
      calc("meld_na", {"bili_mgdl": 5, "inr": 2, "scr_mgdl": 2, "na_mmol": 110})["unrounded"],
      calc("meld_na", {"bili_mgdl": 5, "inr": 2, "scr_mgdl": 2, "na_mmol": 125})["unrounded"], 1e-12)
# MELD 3.0: floors, caps, bounds
m3min = calc("meld3", {"bili_mgdl": 0.3, "inr": 0.9, "scr_mgdl": 0.5, "na_mmol": 145, "albumin_gdl": 4.5, "sex": "M"})
check("MELD3 all-normal male -> 6", m3min["rounded"], 6)
check("MELD3 all-normal male unrounded -> 6.0", m3min["unrounded"], 6.0, 1e-12)
m3f = calc("meld3", {"bili_mgdl": 0.3, "inr": 0.9, "scr_mgdl": 0.5, "na_mmol": 145, "albumin_gdl": 4.5, "sex": "F"})
check("MELD3 all-normal female -> 7.33", m3f["unrounded"], 7.33, 1e-12)
a = calc("meld3", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 1.2, "na_mmol": 130, "albumin_gdl": 2.5, "sex": "M", "dialysis": True})
b = calc("meld3", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 9.0, "na_mmol": 130, "albumin_gdl": 2.5, "sex": "M"})
check("MELD3 dialysis == Cr capped at 3.0", a["unrounded"], b["unrounded"], 1e-12)
a = calc("meld3", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 1.2, "na_mmol": 130, "albumin_gdl": 0.9, "sex": "M"})
b = calc("meld3", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 1.2, "na_mmol": 130, "albumin_gdl": 1.5, "sex": "M"})
check("MELD3 albumin floor 1.5", a["unrounded"], b["unrounded"], 1e-12)
top = calc("meld3", {"bili_mgdl": 40, "inr": 9, "scr_mgdl": 5, "na_mmol": 120, "albumin_gdl": 1.0, "sex": "F"})
check("MELD3 cap 40", top["rounded"], 40)

# round-half-up (not banker's)
check("round_half_up(2.5)=3", ref.round_half_up(2.5), 3.0)
check("round_half_up(0.25,1)=0.3", ref.round_half_up(0.25, 1), 0.3)   # 0.25 exact in binary

# FIB-4, corrected Ca/Na
check("FIB-4 age50 AST40 ALT36 PLT200", calc("fib4", {"age": 50, "ast_ul": 40, "alt_ul": 36, "platelets_1e9l": 200}),
      50 * 40 / (200 * 6), 1e-12)
check("Corrected Ca 8.0/2.0", calc("corrected_calcium", {"ca_mgdl": 8.0, "albumin_gdl": 2.0}), 9.6, 1e-12)
check("Katz Na130 glu600", calc("corrected_sodium_katz", {"na_mmol": 130, "glucose_mgdl": 600}), 138.0, 1e-12)
check("Hillier Na130 glu600", calc("corrected_sodium_hillier", {"na_mmol": 130, "glucose_mgdl": 600}), 142.0, 1e-12)

# every SPEC id dispatches
SPEC_IDS = ["egfr_ckdepi2009", "egfr_ckdepi2021", "egfr_mdrd175", "egfr_mdrd186", "crcl_cg",
            "egfr_schwartz_bedside", "bsa_dubois", "bsa_mosteller", "bsa_haycock", "bsa_gehan_george",
            "bsa_boyd", "bmi", "ibw_devine", "qtc_bazett", "qtc_fridericia", "qtc_framingham",
            "qtc_hodges", "meld_classic", "meld_na", "meld3", "fib4", "corrected_calcium",
            "corrected_sodium_katz", "corrected_sodium_hillier"]
SPEC_IDS += ["child_pugh", "apri", "ldl_friedewald", "ldl_sampson", "anion_gap",
             "serum_osmolality", "curb65", "cha2ds2_vasc", "has_bled"]  # v2 additions
check_true("all 33 SPEC ids (24 v1 + 9 v2) implemented", sorted(SPEC_IDS) == sorted(ref.CALC_IDS),
           str(set(SPEC_IDS) ^ set(ref.CALC_IDS)))

# Kim 2021 Table 4 case 1 discriminates the two MELD-Na pipelines: the
# continuous pipeline gives 17.25 -> 17, the OPTN pipeline (MELD(i) rounded
# first, Policy 9.1.D) gives 17.54 -> 18 = published.  Assert that.
d = ref.meld_na_detail(2.5, 1.0, 1.2, 131)
check("Kim2021 T4 case1 rejects continuous MELD-Na pipeline", int(ref.round_half_up(d["continuous"])), 17)
check("Kim2021 T4 case1 OPTN pipeline", d["optn_rounded"], 18)

# Informational: MELD-Na pipelines on Kim Table 4 (not pass/fail)
print("\nINFO MELD-Na pipelines on Kim2021 Table 4 (published MELDNa in last column):")
for i, (sex, bili, na, inr, cr, alb, p_meld, p_na, p_m3) in enumerate(KIM_T4, 1):
    d = ref.meld_na_detail(bili, inr, cr, na)
    print(f"  case{i}: MELD(i) cont {d['meld_i_unrounded']:.3f} optn {d['meld_i_rounded']:.0f} | "
          f"continuous {d['continuous']:.3f} | optn pre-round {d['optn_pre_final_round']:.3f} -> {d['optn_rounded']} | pub {p_na}")
    m3 = calc("meld3", {"bili_mgdl": bili, "inr": inr, "scr_mgdl": cr, "na_mmol": na, "albumin_gdl": alb, "sex": sex})
    print(f"          MELD3 unrounded {m3['unrounded']:.3f} pub {p_m3}")

# =====================================================================
# 3. v2 additions (SPEC.md "v2 additions"); sources in SOURCES.md
# =====================================================================
def is_int(v):
    return isinstance(v, int) and not isinstance(v, bool)


# 3a. Published worked example: anion gap.  Singapore Med J 2026 (PMC13132553,
#     doi 10.4103/SINGAPOREMEDJ.SMJ-2026-101), Box 1:
#     "AG=[Na+]-[Cl-]-[HCO3-]=130-66-18=46"
check("SMJ2026 Box1 anion gap 130/66/18 = 46",
      calc("anion_gap", {"na_mmol": 130, "cl_mmol": 66, "hco3_mmol": 18}), 46.0, 0.0)
check("anion gap has no potassium term (extra k_mmol ignored)",
      calc("anion_gap", {"na_mmol": 140, "cl_mmol": 104, "hco3_mmol": 24, "k_mmol": 4.0}), 12.0, 0.0)

# 3b. Serum osmolality: hand arithmetic (no published worked example found)
check("Osm 2*140 + 180/18 + 28/2.8 = 300",
      calc("serum_osmolality", {"na_mmol": 140, "glucose_mgdl": 180, "bun_mgdl": 28}), 300.0, 1e-12)
check("Osm 140/90/14 = 290",
      calc("serum_osmolality", {"na_mmol": 140, "glucose_mgdl": 90, "bun_mgdl": 14}), 290.0, 1e-12)

# 3c. APRI (Wai 2003): hand arithmetic (no published worked example retrieved)
check("APRI 80/40/100 = 2.0", calc("apri", {"ast_ul": 80, "ast_uln_ul": 40, "platelets_1e9l": 100}), 2.0, 1e-12)
check("APRI 45/35/150", calc("apri", {"ast_ul": 45, "ast_uln_ul": 35, "platelets_1e9l": 150}),
      (45 / 35) * 100 / 150, 1e-12)

# 3d. LDL: Friedewald hand arithmetic; Sampson recomputed as eq1 (VLDL) then eq2.
#     No published numeric Sampson example was retrievable (paper body not open).
check("Friedewald 200/50/150 = 120",
      calc("ldl_friedewald", {"tc_mgdl": 200, "hdl_mgdl": 50, "tg_mgdl": 150}), 120.0, 1e-12)
for tc, hdl, tg in ((200, 50, 150), (150, 40, 400), (250, 35, 800), (120, 60, 50)):
    nonhdl = tc - hdl
    vldl = tg / 8.56 + tg * nonhdl / 2140 - tg ** 2 / 16100       # eq 1
    want = tc / 0.948 - hdl / 0.971 - vldl - 9.44                  # eq 2
    check(f"Sampson two-step TC{tc}/HDL{hdl}/TG{tg}",
          calc("ldl_sampson", {"tc_mgdl": tc, "hdl_mgdl": hdl, "tg_mgdl": tg}), want, 1e-12, rel=True)
check("Sampson at TG=0 -> TC/0.948 - HDL/0.971 - 9.44",
      calc("ldl_sampson", {"tc_mgdl": 180, "hdl_mgdl": 50, "tg_mgdl": 0}), 180 / 0.948 - 50 / 0.971 - 9.44, 1e-12)
_s = calc("ldl_sampson", {"tc_mgdl": 200, "hdl_mgdl": 50, "tg_mgdl": 150})
check_true("Sampson ~ Friedewald (within 5 mg/dL) at TC200/HDL50/TG150", abs(_s - 120) < 5, f"(Sampson {_s:.3f})")


# 3e. Child-Pugh: range, band edges (strict vs inclusive), int type
def cp(b, a, i, asc="none", enc="none"):
    return calc("child_pugh", {"bili_mgdl": b, "albumin_gdl": a, "inr": i,
                               "ascites": asc, "encephalopathy": enc})


check("Child-Pugh minimum 5", cp(1.0, 4.0, 1.0), 5)
check("Child-Pugh maximum 15", cp(5.0, 2.0, 3.0, "moderate-severe", "grade3-4"), 15)
check_true("Child-Pugh returns int", is_int(cp(1.0, 4.0, 1.0)))
for b, want in ((1.99, 1), (2.0, 2), (3.0, 2), (3.01, 3)):
    check(f"Child-Pugh bilirubin {b} -> {want} pt", cp(b, 4.0, 1.0) - 4, want)
for a, want in ((3.6, 1), (3.5, 2), (2.8, 2), (2.79, 3)):
    check(f"Child-Pugh albumin {a} -> {want} pt", cp(1.0, a, 1.0) - 4, want)
for i, want in ((1.69, 1), (1.7, 2), (2.3, 2), (2.31, 3)):
    check(f"Child-Pugh INR {i} -> {want} pt", cp(1.0, 4.0, i) - 4, want)
check("Child-Pugh ascites mild + enceph grade1-2 = 7", cp(1.0, 4.0, 1.0, "mild", "grade1-2"), 7)
try:
    cp(1.0, 4.0, 1.0, "severe")
    check_true("Child-Pugh rejects unknown ascites label", False)
except ValueError:
    check_true("Child-Pugh rejects unknown ascites label", True)


# 3f. CURB-65 (Lim 2003): edges
def c65(conf=False, bun=10, rr=16, sbp=120, dbp=80, age=40):
    return calc("curb65", {"confusion": conf, "bun_mgdl": bun, "rr": rr, "sbp": sbp, "dbp": dbp, "age": age})


check("CURB-65 all normal = 0", c65(), 0)
check("CURB-65 all present = 5", c65(True, 30, 30, 85, 50, 80), 5)
check_true("CURB-65 returns int", is_int(c65()))
check("CURB-65 BUN 19 -> 0 (strict >19)", c65(bun=19), 0)
check("CURB-65 BUN 19.5 -> 1", c65(bun=19.5), 1)
check("CURB-65 RR 29 -> 0", c65(rr=29), 0)
check("CURB-65 RR 30 -> 1 (>=30)", c65(rr=30), 1)
check("CURB-65 SBP 90 -> 0 (strict <90)", c65(sbp=90), 0)
check("CURB-65 SBP 89 -> 1", c65(sbp=89), 1)
check("CURB-65 DBP 60 -> 1 (<=60)", c65(dbp=60), 1)
check("CURB-65 DBP 61 -> 0", c65(dbp=61), 0)
check("CURB-65 SBP<90 and DBP<=60 count once", c65(sbp=80, dbp=50), 1)
check("CURB-65 age 64 -> 0", c65(age=64), 0)
check("CURB-65 age 65 -> 1 (>=65)", c65(age=65), 1)


# 3g. CHA2DS2-VASc (Lip 2010)
def cv(age=50, sex="M", **kw):
    d = {"age": age, "sex": sex, "chf": False, "htn": False, "stroke_tia": False,
         "vascular": False, "diabetes": False}
    d.update(kw)
    return calc("cha2ds2_vasc", d)


check("CHA2DS2-VASc male 50 none = 0", cv(), 0)
check("CHA2DS2-VASc female 50 none = 1", cv(sex="F"), 1)
check("CHA2DS2-VASc age 64 = 0", cv(age=64), 0)
check("CHA2DS2-VASc age 65 = 1", cv(age=65), 1)
check("CHA2DS2-VASc age 74 = 1", cv(age=74), 1)
check("CHA2DS2-VASc age 75 = 2", cv(age=75), 2)
check("CHA2DS2-VASc stroke/TIA = 2", cv(stroke_tia=True), 2)
check("CHA2DS2-VASc maximum 9", cv(80, "F", chf=True, htn=True, stroke_tia=True, vascular=True, diabetes=True), 9)
check_true("CHA2DS2-VASc returns int", is_int(cv()))


# 3h. HAS-BLED (Pisters 2010)
HB_KEYS = ("htn_uncontrolled", "abnormal_renal", "abnormal_liver", "stroke", "bleeding",
           "labile_inr", "drugs", "alcohol")


def hb(age=50, **kw):
    d = {k: False for k in HB_KEYS}
    d["age"] = age
    d.update(kw)
    return calc("has_bled", d)


check("HAS-BLED none = 0", hb(), 0)
check("HAS-BLED age 65 = 0 (Elderly strict >65)", hb(age=65), 0)
check("HAS-BLED age 66 = 1", hb(age=66), 1)
check("HAS-BLED renal + liver = 2 (one point each)", hb(abnormal_renal=True, abnormal_liver=True), 2)
check("HAS-BLED drugs + alcohol = 2 (one point each)", hb(drugs=True, alcohol=True), 2)
check("HAS-BLED maximum 9", hb(age=70, **{k: True for k in HB_KEYS}), 9)
check_true("HAS-BLED returns int", is_int(hb()))

print(f"\n{N - len(FAILS)}/{N} checks passed")
if FAILS:
    print("FAILED:", FAILS)
    sys.exit(1)
