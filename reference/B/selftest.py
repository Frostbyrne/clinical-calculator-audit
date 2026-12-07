"""Self-test for reference/B/ref.py.

Section 1: published worked examples (cited).  Section 2: algebraic / structural sanity checks.
Run:  python3 selftest.py      (exit code 0 = all pass)
"""

import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ref  # noqa: E402

FAIL = []
N = [0]


def check(name, cond, detail=""):
    N[0] += 1
    if cond:
        print(f"PASS  {name}")
    else:
        print(f"FAIL  {name}  {detail}")
        FAIL.append(name)


def close(a, b, rel=1e-9, abs_=1e-9):
    return math.isclose(a, b, rel_tol=rel, abs_tol=abs_)


# =========================================================== 1. published worked examples

# 1a. Kim WR et al., Gastroenterology 2021;161:1887 (MELD 3.0), Table 4 "Illustrative low-,
#     intermediate- and high-risk cases with MELD, MELDNa and MELD 3.0 scores".
#     https://pmc.ncbi.nlm.nih.gov/articles/PMC8608337/  (no dialysis in any case)
#     columns: sex, bili, Na, INR, Cr, albumin, MELD, MELDNa, MELD 3.0
KIM2021_T4 = [
    ("M", 2.5, 131, 1.0, 1.2, 3.8, 12, 18, 16),
    ("F", 2.5, 131, 1.0, 1.2, 3.8, 12, 18, 17),
    ("M", 6.0, 131, 1.5, 1.5, 3.5, 22, 26, 25),
    ("M", 6.0, 131, 1.5, 1.5, 2.2, 22, 26, 26),
    ("F", 6.0, 131, 1.5, 1.5, 2.2, 22, 26, 27),
    ("M", 12.0, 128, 2.2, 1.8, 2.0, 30, 33, 34),
    ("M", 12.0, 128, 2.2, 2.8, 2.0, 35, 36, 38),
    ("F", 12.0, 128, 2.2, 2.8, 2.0, 35, 36, 39),
]
smooth_hits = 0
for i, (sex, bili, na, inr, cr, alb, m, mna, m3) in enumerate(KIM2021_T4, 1):
    base = {"bili_mgdl": bili, "inr": inr, "scr_mgdl": cr, "dialysis": False}
    r1 = ref.calc("meld_classic", base)
    r2 = ref.calc("meld_na", dict(base, na_mmol=na))
    r3 = ref.calc("meld3", dict(base, na_mmol=na, albumin_gdl=alb, sex=sex))
    check(f"Kim2021 T4 case{i} MELD={m}", r1["rounded"] == m, r1)
    check(f"Kim2021 T4 case{i} MELDNa={mna}", r2["rounded"] == mna, r2)
    check(f"Kim2021 T4 case{i} MELD3.0={m3}", r3["rounded"] == m3, r3)
    v = ref.meld_na_variants(bili, inr, cr, na)
    smooth_hits += v["smooth_rounded"] == mna
# Discriminating evidence: rounding MELD(i) BEFORE the Na step (OPTN policy text) reproduces all
# 8 MELDNa values; a no-intermediate-rounding pipeline does not (it gives 17/25/25 for cases 1-5).
check("Kim2021 T4: smooth (no intermediate rounding) MELDNa fails some cases",
      smooth_hits < len(KIM2021_T4), f"smooth hits={smooth_hits}")

# 1b. DuBois D, DuBois EF, Arch Intern Med 1916;17:863, p.870: "if the man were 150 centimeters
#     tall and weighed 60 kilograms, the approximate surface area would be 1.55 square meters"
#     (read off their chart, to 2 decimals).
check("DuBois 1916 example 150cm/60kg ~= 1.55 m2",
      abs(ref.calc("bsa_dubois", {"weight_kg": 60, "height_cm": 150}) - 1.55) < 0.006)

# 1c. Bazett HC, Heart 1920;7:353, p.370: "Systole = K sqrt(cycle). The normal value for K is
#     0.37 for men and 0.40 for women."  -> a man exactly on the norm has QTc = 370 ms at any HR.
for hr in (50, 60, 75, 100, 120):
    qt = 0.37 * math.sqrt(60.0 / hr) * 1000
    check(f"Bazett 1920 normal male K=0.37 at HR {hr} -> 370 ms",
          close(ref.calc("qtc_bazett", {"qt_ms": qt, "hr_bpm": hr}), 370.0))

# 1d. Fridericia LS, Acta Med Scand 1920;53:469, p.481: s = 8.22 * cuberoot(p), s and p in
#     1/100 s ("dem Kubikwurzel der Pulsperiodendauer proportional"). A subject exactly on that law
#     has QT/RR^(1/3) constant = 8.22 * 100^(1/3) * 10 ms (= 381.5 ms) at every heart rate.
for hr in (50, 75, 110):
    p = 6000.0 / hr  # pulse period in 1/100 s
    qt_ms = 8.22 * p ** (1 / 3) * 10.0
    want = 8.22 * 100 ** (1 / 3) * 10.0
    check(f"Fridericia 1920 law at HR {hr} gives constant QTc",
          close(ref.calc("qtc_fridericia", {"qt_ms": qt_ms, "hr_bpm": hr}), want))

# 1e. Levey 2009 Ann Intern Med Table 2 (piecewise form, intercepts rounded in print):
#     144 = 141*1.018, 163 = 141*1.159, 166 = 141*1.018*1.159. Single-equation value must be within
#     the print rounding of the table form.
def table2(scr, age, sex, black):
    if sex == "F":
        k, a, c = 0.7, -0.329, (166 if black else 144)
    else:
        k, a, c = 0.9, -0.411, (163 if black else 141)
    e = a if scr <= k else -1.209
    return c * (scr / k) ** e * 0.993 ** age
for (scr, age, sex, blk) in [(0.6, 40, "F", False), (1.4, 60, "F", True), (0.8, 30, "M", True),
                             (2.0, 70, "M", False), (1.0, 50, "F", False)]:
    a = ref.calc("egfr_ckdepi2009", {"scr_mgdl": scr, "age": age, "sex": sex, "black": blk})
    b = table2(scr, age, sex, blk)
    check(f"CKD-EPI 2009 single eq vs Table 2 ({scr},{age},{sex},{blk}) within 0.5%",
          abs(a / b - 1) < 0.005, (a, b))

# 1f. Levey 2007 Clin Chem 53:766: "standardized S(cr) = 0.95 x original MDRD Study S(cr)" and the
#     re-expressed constant is 175 (186 original).  186 * 0.95**1.154 = 175.3.
for scr in (0.7, 1.3, 3.0):
    a = ref.calc("egfr_mdrd186", {"scr_mgdl": scr, "age": 55, "sex": "F", "black": True})
    b = ref.calc("egfr_mdrd175", {"scr_mgdl": scr * 0.95, "age": 55, "sex": "F", "black": True})
    check(f"MDRD 186(Scr) ~= 175(0.95*Scr) at Scr {scr} (within 0.2%)", abs(a / b - 1) < 0.002, (a, b))

# =========================================================== 2. algebraic sanity

# All 33 SPEC ids present (v1 + v2).
SPEC_IDS = ["egfr_ckdepi2009", "egfr_ckdepi2021", "egfr_mdrd175", "egfr_mdrd186", "crcl_cg",
            "egfr_schwartz_bedside", "bsa_dubois", "bsa_mosteller", "bsa_haycock",
            "bsa_gehan_george", "bsa_boyd", "bmi", "ibw_devine", "qtc_bazett", "qtc_fridericia",
            "qtc_framingham", "qtc_hodges", "meld_classic", "meld_na", "meld3", "fib4",
            "corrected_calcium", "corrected_sodium_katz", "corrected_sodium_hillier",
            # v2 additions
            "child_pugh", "apri", "ldl_friedewald", "ldl_sampson", "anion_gap", "serum_osmolality",
            "curb65", "cha2ds2_vasc", "has_bled"]
check("all SPEC ids implemented (24 v1 + 9 v2)", sorted(SPEC_IDS) == sorted(ref.CALC_IDS),
      set(SPEC_IDS) ^ set(ref.CALC_IDS))

# CKD-EPI continuity at the knot and closed forms at Scr == kappa.
for eq, c, f, ac in (("egfr_ckdepi2009", 141, 1.018, 0.993), ("egfr_ckdepi2021", 142, 1.012, 0.9938)):
    for sex, k in (("F", 0.7), ("M", 0.9)):
        g = ref.calc(eq, {"scr_mgdl": k, "age": 40, "sex": sex})
        want = c * ac ** 40 * (f if sex == "F" else 1)
        check(f"{eq} {sex} at Scr=kappa equals intercept*age term", close(g, want), (g, want))
        lo = ref.calc(eq, {"scr_mgdl": k * (1 - 1e-9), "age": 40, "sex": sex})
        hi = ref.calc(eq, {"scr_mgdl": k * (1 + 1e-9), "age": 40, "sex": sex})
        check(f"{eq} {sex} continuous at knot", close(lo, hi, rel=1e-7))
check("CKD-EPI 2009 black default false",
      ref.calc("egfr_ckdepi2009", {"scr_mgdl": 1, "age": 50, "sex": "M"})
      == ref.calc("egfr_ckdepi2009", {"scr_mgdl": 1, "age": 50, "sex": "M", "black": False}))
check("CKD-EPI 2009 black factor 1.159",
      close(ref.calc("egfr_ckdepi2009", {"scr_mgdl": 1, "age": 50, "sex": "M", "black": True})
            / ref.calc("egfr_ckdepi2009", {"scr_mgdl": 1, "age": 50, "sex": "M"}), 1.159))

# MDRD closed form at Scr=1, age=1.
check("MDRD175 M nonblack Scr1 age1 = 175",
      close(ref.calc("egfr_mdrd175", {"scr_mgdl": 1, "age": 1, "sex": "M", "black": False}), 175))
check("MDRD186 F black Scr1 age1 = 186*0.742*1.212",
      close(ref.calc("egfr_mdrd186", {"scr_mgdl": 1, "age": 1, "sex": "F", "black": True}),
            186 * 0.742 * 1.212))

# Cockcroft-Gault.
check("CG male 60y 72kg Scr1 = 80",
      close(ref.calc("crcl_cg", {"scr_mgdl": 1, "age": 60, "sex": "M", "weight_kg": 72}), 80))
check("CG female = 0.85 * male",
      close(ref.calc("crcl_cg", {"scr_mgdl": 1.3, "age": 47, "sex": "F", "weight_kg": 63}),
            0.85 * ref.calc("crcl_cg", {"scr_mgdl": 1.3, "age": 47, "sex": "M", "weight_kg": 63})))

check("Schwartz 100cm Scr 0.413 = 100",
      close(ref.calc("egfr_schwartz_bedside", {"scr_mgdl": 0.413, "height_cm": 100}), 100))

# BSA: Mosteller is a simplification of Gehan & George -> close agreement over adult range;
# all five within ~4% of each other for an average adult; Mosteller^2 identity.
for w, h in ((70, 170), (55, 160), (90, 185)):
    vals = {k: ref.calc(k, {"weight_kg": w, "height_cm": h})
            for k in ("bsa_dubois", "bsa_mosteller", "bsa_haycock", "bsa_gehan_george", "bsa_boyd")}
    check(f"BSA formulas agree within 5% at {w}kg/{h}cm",
          max(vals.values()) / min(vals.values()) < 1.05, vals)
    check(f"Mosteller vs Gehan-George within 1.5% at {w}kg/{h}cm",
          abs(vals["bsa_mosteller"] / vals["bsa_gehan_george"] - 1) < 0.015, vals)
check("Mosteller 3600cm*kg -> 1 m2", close(ref.calc("bsa_mosteller", {"weight_kg": 36, "height_cm": 100}), 1.0))
check("Haycock 1kg 1cm -> 0.024265", close(ref.calc("bsa_haycock", {"weight_kg": 1, "height_cm": 1}), 0.024265))
check("DuBois 1kg 1cm -> 0.007184", close(ref.calc("bsa_dubois", {"weight_kg": 1, "height_cm": 1}), 0.007184))
check("Gehan-George 1kg 1cm -> 0.0235", close(ref.calc("bsa_gehan_george", {"weight_kg": 1, "height_cm": 1}), 0.0235))
# Boyd at W = 1 g (0.001 kg), H = 1 cm -> 3.207 cm^2.
check("Boyd 1g 1cm -> 3.207e-4 m2", close(ref.calc("bsa_boyd", {"weight_kg": 0.001, "height_cm": 1}), 3.207e-4))

check("BMI 70kg 175cm", close(ref.calc("bmi", {"weight_kg": 70, "height_cm": 175}), 70 / 1.75 ** 2))
check("IBW Devine M at 60in = 50", close(ref.calc("ibw_devine", {"height_cm": 152.4, "sex": "M"}), 50))
check("IBW Devine F at 70in = 68.5", close(ref.calc("ibw_devine", {"height_cm": 177.8, "sex": "F"}), 68.5))

# QTc: all four equal QT at HR 60 (RR = 1 s).
for k in ("qtc_bazett", "qtc_fridericia", "qtc_framingham", "qtc_hodges"):
    check(f"{k} == QT at HR 60", close(ref.calc(k, {"qt_ms": 412, "hr_bpm": 60}), 412))
check("Framingham HR 75 = QT + 154*0.2", close(ref.calc("qtc_framingham", {"qt_ms": 400, "hr_bpm": 75}), 430.8))
check("Hodges HR 100 = QT + 70", close(ref.calc("qtc_hodges", {"qt_ms": 350, "hr_bpm": 100}), 420))
check("Bazett HR 75", close(ref.calc("qtc_bazett", {"qt_ms": 400, "hr_bpm": 75}), 400 / math.sqrt(0.8)))

# MELD structural rules.
one = {"bili_mgdl": 0.4, "inr": 0.9, "scr_mgdl": 0.5, "dialysis": False}
r = ref.calc("meld_classic", one)
check("MELD all labs floored to 1 -> 6.43 / 6", close(r["unrounded"], 6.43) and r["rounded"] == 6, r)
r = ref.calc("meld_classic", {"bili_mgdl": 1, "inr": 1, "scr_mgdl": 1, "dialysis": True})
check("MELD dialysis -> Cr 4", close(r["unrounded"], 10 * (0.957 * math.log(4) + 0.643)), r)
a = ref.calc("meld_classic", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 7.0, "dialysis": False})
b = ref.calc("meld_classic", {"bili_mgdl": 3, "inr": 1.5, "scr_mgdl": 4.0, "dialysis": False})
check("MELD Cr capped at 4", a == b)
r = ref.calc("meld_classic", {"bili_mgdl": 40, "inr": 6, "scr_mgdl": 4, "dialysis": False})
check("MELD capped at 40", r["rounded"] == 40 and r["unrounded"] == 40.0, r)
# MELD-Na gate: MELD(i) rounded <= 11 -> no Na effect.
r = ref.calc("meld_na", dict(one, na_mmol=120))
check("MELD-Na no Na term when MELD(i) <= 11", r["rounded"] == 6 and close(r["unrounded"], 6.43), r)
# Na bounds 125..137.
a = ref.calc("meld_na", {"bili_mgdl": 5, "inr": 1.8, "scr_mgdl": 1.5, "na_mmol": 110, "dialysis": False})
b = ref.calc("meld_na", {"bili_mgdl": 5, "inr": 1.8, "scr_mgdl": 1.5, "na_mmol": 125, "dialysis": False})
c = ref.calc("meld_na", {"bili_mgdl": 5, "inr": 1.8, "scr_mgdl": 1.5, "na_mmol": 145, "dialysis": False})
d = ref.calc("meld_classic", {"bili_mgdl": 5, "inr": 1.8, "scr_mgdl": 1.5, "dialysis": False})
check("MELD-Na Na floor 125", a == b)
check("MELD-Na Na >=137 -> equals MELD", c["rounded"] == d["rounded"] and close(c["unrounded"], d["unrounded"]), (c, d))
# MELD 3.0 bounds.
base3 = {"bili_mgdl": 0.5, "inr": 0.8, "scr_mgdl": 0.6, "na_mmol": 140, "albumin_gdl": 4.5, "sex": "M", "dialysis": False}
r = ref.calc("meld3", base3)
check("MELD3 normal male -> 6", r["rounded"] == 6 and close(r["unrounded"], 6.0), r)
r = ref.calc("meld3", dict(base3, sex="F"))
check("MELD3 normal female -> 7.33 / 7", r["rounded"] == 7 and close(r["unrounded"], 7.33), r)
a = ref.calc("meld3", dict(base3, scr_mgdl=5.0))
b = ref.calc("meld3", dict(base3, scr_mgdl=3.0))
c = ref.calc("meld3", dict(base3, scr_mgdl=0.7, dialysis=True))
check("MELD3 Cr cap 3.0 and dialysis -> 3.0", a == b == c, (a, b, c))
a = ref.calc("meld3", dict(base3, albumin_gdl=1.0, scr_mgdl=2))
b = ref.calc("meld3", dict(base3, albumin_gdl=1.5, scr_mgdl=2))
check("MELD3 albumin floor 1.5", a == b)
r = ref.calc("meld3", {"bili_mgdl": 30, "inr": 4, "scr_mgdl": 3, "na_mmol": 120, "albumin_gdl": 1.5, "sex": "F", "dialysis": True})
check("MELD3 capped at 40", r["rounded"] == 40 and r["unrounded"] == 40.0, r)

# Round-half-up vs banker's.
check("round_half_up(16.5) == 17 (Python round gives 16)", ref.round_half_up(16.5) == 17 and round(16.5) == 16)
check("round_half_up(1.25,1) == 1.3", ref.round_half_up(1.25, 1) == 1.3)

# FIB-4, Ca, Na.
check("FIB-4 50y AST40 ALT36 PLT200", close(ref.calc("fib4", {"age": 50, "ast_ul": 40, "alt_ul": 36, "platelets_1e9l": 200}), 50 * 40 / (200 * 6)))
check("Corrected Ca 8.0 alb 2.0 -> 9.6", close(ref.calc("corrected_calcium", {"ca_mgdl": 8.0, "albumin_gdl": 2.0}), 9.6))
check("Corrected Ca alb 4 -> unchanged", close(ref.calc("corrected_calcium", {"ca_mgdl": 9.1, "albumin_gdl": 4.0}), 9.1))
check("Katz Na130 glu600 -> 138", close(ref.calc("corrected_sodium_katz", {"na_mmol": 130, "glucose_mgdl": 600}), 138))
check("Hillier Na130 glu600 -> 142", close(ref.calc("corrected_sodium_hillier", {"na_mmol": 130, "glucose_mgdl": 600}), 142))
check("Katz glucose 100 -> unchanged", close(ref.calc("corrected_sodium_katz", {"na_mmol": 133, "glucose_mgdl": 100}), 133))


# =========================================================== 3. v2 additions
# No published numeric worked example was obtainable this session for any v2 id (Sampson 2020's
# worked examples, if any, are in a supplement that could not be downloaded). The checks below are
# (a) the published score RANGES, (b) hand-computed values done with exact Decimal arithmetic
# independently of ref.py's float expression, and (c) every threshold boundary on both sides.
from decimal import Decimal as D, getcontext  # noqa: E402
getcontext().prec = 40

# --- ldl_sampson: Equation 2 recomputed in Decimal from the coefficients printed in the paper.
def sampson_dec(tc, hdl, tg):
    tc, hdl, tg = D(str(tc)), D(str(hdl)), D(str(tg))
    non = tc - hdl
    return tc / D("0.948") - hdl / D("0.971") - (tg / D("8.56") + tg * non / D("2140") - tg * tg / D("16100")) - D("9.44")

for tc, hdl, tg in [(200, 50, 150), (150, 35, 50), (250, 40, 600), (120, 60, 800), (300, 30, 1000)]:
    got = ref.calc("ldl_sampson", {"tc_mgdl": tc, "hdl_mgdl": hdl, "tg_mgdl": tg})
    exp = float(sampson_dec(tc, hdl, tg))
    check(f"Sampson Eq2 TC{tc} HDL{hdl} TG{tg} = {exp:.4f} (Decimal)", close(got, exp, rel=1e-12), got)
# Hand arithmetic, TC 200 / HDL 50 / TG 150: 210.97046 - 51.49331 - (17.52336 + 10.51402 - 1.39752) - 9.44
check("Sampson TC200 HDL50 TG150 ~= 123.397 (hand)", abs(ref.calc("ldl_sampson", {"tc_mgdl": 200, "hdl_mgdl": 50, "tg_mgdl": 150}) - 123.3973) < 1e-3)
# Sampson vs Friedewald: at normal lipids they should be close (paper: similar for TG < 400).
f = ref.calc("ldl_friedewald", {"tc_mgdl": 200, "hdl_mgdl": 50, "tg_mgdl": 150})
check("Friedewald TC200 HDL50 TG150 -> 120", close(f, 120.0))
check("Sampson within 5 mg/dL of Friedewald at TG 150", abs(f - 123.3973) < 5)
check("Friedewald TG/5 exactly (TG 400 -> VLDL 80)", close(ref.calc("ldl_friedewald", {"tc_mgdl": 250, "hdl_mgdl": 40, "tg_mgdl": 400}), 130.0))

# --- APRI (Wai 2003): AST 80, ULN 40, PLT 100 -> 2.0
check("APRI AST80 ULN40 PLT100 -> 2.0", close(ref.calc("apri", {"ast_ul": 80, "ast_uln_ul": 40, "platelets_1e9l": 100}), 2.0))
check("APRI AST20 ULN35 PLT50 -> 1.142857", close(ref.calc("apri", {"ast_ul": 20, "ast_uln_ul": 35, "platelets_1e9l": 50}), 20 / 35 * 2))

# --- anion gap / osmolality
check("AG 140-(104+24) = 12", ref.calc("anion_gap", {"na_mmol": 140, "cl_mmol": 104, "hco3_mmol": 24}) == 12.0)
check("AG ignores potassium key", ref.calc("anion_gap", {"na_mmol": 140, "cl_mmol": 104, "hco3_mmol": 24, "k_mmol": 4}) == 12.0)
check("Osm 2*140 + 180/18 + 28/2.8 = 300", close(ref.calc("serum_osmolality", {"na_mmol": 140, "glucose_mgdl": 180, "bun_mgdl": 28}), 300.0))
check("Osm 125/90/10 -> 250+5+3.5714", close(ref.calc("serum_osmolality", {"na_mmol": 125, "glucose_mgdl": 90, "bun_mgdl": 10}), 255 + 10 / 2.8))

# --- Child-Pugh: range 5..15, int, and every boundary.
def cp(b, a, i, asc="none", enc="none"):
    return ref.calc("child_pugh", {"bili_mgdl": b, "albumin_gdl": a, "inr": i, "ascites": asc, "encephalopathy": enc})
check("Child-Pugh min = 5 (int)", cp(1.0, 4.0, 1.0) == 5 and type(cp(1.0, 4.0, 1.0)) is int)
check("Child-Pugh max = 15", cp(5.0, 2.0, 3.0, "moderate-severe", "grade3-4") == 15)
check("CP bili 1.99 -> 1pt, 2.0 -> 2pt", cp(1.99, 4, 1) == 5 and cp(2.0, 4, 1) == 6)
check("CP bili 3.0 -> 2pt, 3.01 -> 3pt", cp(3.0, 4, 1) == 6 and cp(3.01, 4, 1) == 7)
check("CP alb 3.51 -> 1pt, 3.5 -> 2pt", cp(1, 3.51, 1) == 5 and cp(1, 3.5, 1) == 6)
check("CP alb 2.8 -> 2pt, 2.79 -> 3pt", cp(1, 2.8, 1) == 6 and cp(1, 2.79, 1) == 7)
check("CP INR 1.69 -> 1pt, 1.7 -> 2pt", cp(1, 4, 1.69) == 5 and cp(1, 4, 1.7) == 6)
check("CP INR 2.3 -> 2pt, 2.31 -> 3pt", cp(1, 4, 2.3) == 6 and cp(1, 4, 2.31) == 7)
check("CP ascites mild +1, mod-sev +2", cp(1, 4, 1, "mild") == 6 and cp(1, 4, 1, "moderate-severe") == 7)
check("CP enceph grade1-2 +1, grade3-4 +2", cp(1, 4, 1, enc="grade1-2") == 6 and cp(1, 4, 1, enc="grade3-4") == 7)
try:
    cp(1, 4, 1, "severe")
    check("CP rejects unknown ascites label", False)
except ValueError:
    check("CP rejects unknown ascites label", True)

# --- CURB-65 (Lim 2003): each criterion boundary.
def curb(**kw):
    base = {"confusion": False, "bun_mgdl": 10, "rr": 16, "sbp": 120, "dbp": 80, "age": 40}
    base.update(kw)
    return ref.calc("curb65", base)
check("CURB-65 all normal -> 0 (int)", curb() == 0 and type(curb()) is int)
check("CURB-65 max 5", curb(confusion=True, bun_mgdl=30, rr=30, sbp=80, age=80) == 5)
check("CURB-65 BUN 19 -> 0, 19.01 -> 1 (BUN > 19)", curb(bun_mgdl=19) == 0 and curb(bun_mgdl=19.01) == 1)
check("CURB-65 RR 29 -> 0, 30 -> 1 (>= 30)", curb(rr=29) == 0 and curb(rr=30) == 1)
check("CURB-65 SBP 90 -> 0, 89 -> 1 (< 90)", curb(sbp=90) == 0 and curb(sbp=89) == 1)
check("CURB-65 DBP 61 -> 0, 60 -> 1 (<= 60)", curb(dbp=61) == 0 and curb(dbp=60) == 1)
check("CURB-65 SBP and DBP both low -> 1 point only", curb(sbp=80, dbp=50) == 1)
check("CURB-65 age 64 -> 0, 65 -> 1 (>= 65)", curb(age=64) == 0 and curb(age=65) == 1)
check("CURB-65 confusion -> 1", curb(confusion=True) == 1)

# --- CHA2DS2-VASc (Lip 2010): max 9, ages, sex, stroke weight 2.
def vasc(**kw):
    base = {"age": 50, "sex": "M", "chf": False, "htn": False, "stroke_tia": False, "vascular": False, "diabetes": False}
    base.update(kw)
    return ref.calc("cha2ds2_vasc", base)
check("CHA2DS2-VASc baseline male 50 -> 0 (int)", vasc() == 0 and type(vasc()) is int)
check("CHA2DS2-VASc max 9", vasc(age=80, sex="F", chf=True, htn=True, stroke_tia=True, vascular=True, diabetes=True) == 9)
check("CHA2DS2-VASc age 64 -> 0, 65 -> 1, 74 -> 1, 75 -> 2", [vasc(age=a) for a in (64, 65, 74, 75)] == [0, 1, 1, 2])
check("CHA2DS2-VASc female (any age) -> +1", vasc(sex="F") == 1 and vasc(sex="F", age=30) == 1)
check("CHA2DS2-VASc stroke/TIA -> 2", vasc(stroke_tia=True) == 2)
check("CHA2DS2-VASc C,H,D,V -> 1 each", all(vasc(**{k: True}) == 1 for k in ("chf", "htn", "diabetes", "vascular")))
check("CHA2DS2-VASc string booleans 'false' -> 0", vasc(chf="false", htn="False") == 0)

# --- HAS-BLED (Pisters 2010): max 9, elderly > 65 strictly.
HB = ("htn_uncontrolled", "abnormal_renal", "abnormal_liver", "stroke", "bleeding", "labile_inr", "drugs", "alcohol")
def hb(age=50, **kw):
    base = {k: False for k in HB}
    base["age"] = age
    base.update(kw)
    return ref.calc("has_bled", base)
check("HAS-BLED baseline -> 0 (int)", hb() == 0 and type(hb()) is int)
check("HAS-BLED max 9", hb(age=70, **{k: True for k in HB}) == 9)
check("HAS-BLED age 65 -> 0, 66 -> 1 (elderly > 65)", hb(65) == 0 and hb(66) == 1)
check("HAS-BLED each flag -> 1", all(hb(**{k: True}) == 1 for k in HB))
try:
    ref.calc("has_bled", {"age": 70})
    check("HAS-BLED missing boolean raises", False)
except KeyError:
    check("HAS-BLED missing boolean raises", True)

# v1 ids still present and v2 ids registered
check("CALC_IDS has 33 ids (24 v1 + 9 v2)", len(ref.CALC_IDS) == 33, ref.CALC_IDS)

print(f"\n{N[0] - len(FAIL)}/{N[0]} passed")
sys.exit(1 if FAIL else 0)
