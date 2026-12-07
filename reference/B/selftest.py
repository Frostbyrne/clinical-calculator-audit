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

# All 24 SPEC ids present.
SPEC_IDS = ["egfr_ckdepi2009", "egfr_ckdepi2021", "egfr_mdrd175", "egfr_mdrd186", "crcl_cg",
            "egfr_schwartz_bedside", "bsa_dubois", "bsa_mosteller", "bsa_haycock",
            "bsa_gehan_george", "bsa_boyd", "bmi", "ibw_devine", "qtc_bazett", "qtc_fridericia",
            "qtc_framingham", "qtc_hodges", "meld_classic", "meld_na", "meld3", "fib4",
            "corrected_calcium", "corrected_sodium_katz", "corrected_sodium_hillier"]
check("all SPEC ids implemented", sorted(SPEC_IDS) == sorted(ref.CALC_IDS),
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

print(f"\n{N[0] - len(FAIL)}/{N[0]} passed")
sys.exit(1 if FAIL else 0)
