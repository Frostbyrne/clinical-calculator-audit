"""Generate cases.json (see SPEC.md). Deterministic; clinically plausible grids plus edge cases."""
import itertools
import json
import sys

cases = []


def add(calc, **inputs):
    cases.append({"id": len(cases), "calc": calc, "inputs": inputs})


SCR = [0.3, 0.5, 0.69, 0.7, 0.71, 0.89, 0.9, 0.91, 1.0, 1.3, 2.0, 3.5, 6.0, 10.0]  # around both knots
AGES = [18, 30, 50, 70, 90]
for scr, age, sex in itertools.product(SCR, AGES, "MF"):
    add("egfr_ckdepi2021", scr_mgdl=scr, age=age, sex=sex)
    for black in (False, True):
        add("egfr_ckdepi2009", scr_mgdl=scr, age=age, sex=sex, black=black)
        add("egfr_mdrd175", scr_mgdl=scr, age=age, sex=sex, black=black)
        add("egfr_mdrd186", scr_mgdl=scr, age=age, sex=sex, black=black)
for scr, age, sex, wt in itertools.product([0.6, 1.0, 1.8, 4.0], [25, 60, 85], "MF", [50, 70, 120]):
    add("crcl_cg", scr_mgdl=scr, age=age, sex=sex, weight_kg=wt)
for scr, ht in itertools.product([0.2, 0.4, 0.8, 1.5], [60, 100, 140, 175]):
    add("egfr_schwartz_bedside", scr_mgdl=scr, height_cm=ht)

for wt, ht in itertools.product([3.5, 20, 50, 70, 100, 150], [50, 110, 150, 170, 190]):
    for calc in ("bsa_dubois", "bsa_mosteller", "bsa_haycock", "bsa_gehan_george", "bsa_boyd", "bmi"):
        add(calc, weight_kg=wt, height_cm=ht)
for ht, sex in itertools.product([152.4, 160, 170, 180, 195], "MF"):
    add("ibw_devine", height_cm=ht, sex=sex)

for qt, hr in itertools.product([320, 400, 480, 560], [40, 60, 75, 100, 150]):
    for calc in ("qtc_bazett", "qtc_fridericia", "qtc_framingham", "qtc_hodges"):
        add(calc, qt_ms=qt, hr_bpm=hr)

BILI = [0.5, 1.0, 3.0, 12.0]
INR = [0.9, 1.0, 1.7, 3.5]
CR = [0.6, 1.0, 2.5, 4.5]
for b, i, c in itertools.product(BILI, INR, CR):
    for dial in (False, True):
        add("meld_classic", bili_mgdl=b, inr=i, scr_mgdl=c, dialysis=dial)
    for na in (120, 125, 131, 137, 142):
        add("meld_na", bili_mgdl=b, inr=i, scr_mgdl=c, na_mmol=na, dialysis=False)
    for na, alb, sex in itertools.product((122, 133, 140), (1.2, 2.8, 4.0), "MF"):
        add("meld3", bili_mgdl=b, inr=i, scr_mgdl=c, na_mmol=na, albumin_gdl=alb, sex=sex, dialysis=False)
add("meld_na", bili_mgdl=1.0, inr=1.0, scr_mgdl=3.0, na_mmol=130, dialysis=True)
add("meld3", bili_mgdl=2.0, inr=1.5, scr_mgdl=1.0, na_mmol=130, albumin_gdl=3.0, sex="F", dialysis=True)

for age, ast, alt, plt in itertools.product([35, 55, 70], [20, 60, 150], [15, 45, 120], [60, 150, 300]):
    add("fib4", age=age, ast_ul=ast, alt_ul=alt, platelets_1e9l=plt)
for ca, alb in itertools.product([7.0, 8.5, 10.0, 12.0], [1.5, 2.5, 4.0, 5.0]):
    add("corrected_calcium", ca_mgdl=ca, albumin_gdl=alb)
for na, glu in itertools.product([120, 135, 145], [100, 300, 700, 1200]):
    add("corrected_sodium_katz", na_mmol=na, glucose_mgdl=glu)
    add("corrected_sodium_hillier", na_mmol=na, glucose_mgdl=glu)


# ---------------------------------------------------------------- v2: scores at and around every threshold
for b, al, inr, asc, enc in itertools.product([1.9, 2.0, 2.1, 3.0, 3.1], [2.7, 2.8, 3.4, 3.5, 3.6], [1.6, 1.7, 2.3, 2.4],
                                         ["none", "mild", "moderate-severe"], ["none", "grade1-2", "grade3-4"]):
    add("child_pugh", bili_mgdl=b, albumin_gdl=al, inr=inr, ascites=asc, encephalopathy=enc)
for ast, uln, plt in itertools.product([20, 40, 80, 200], [35, 40], [50, 150, 300]):
    add("apri", ast_ul=ast, ast_uln_ul=uln, platelets_1e9l=plt)
for tc, hdl, tg in itertools.product([150, 200, 260], [35, 55, 80], [50, 150, 300, 399, 450, 800]):
    add("ldl_friedewald", tc_mgdl=tc, hdl_mgdl=hdl, tg_mgdl=tg)
    add("ldl_sampson", tc_mgdl=tc, hdl_mgdl=hdl, tg_mgdl=tg)
for na, cl, hco3 in itertools.product([125, 140, 150], [95, 105, 115], [12, 24, 32]):
    add("anion_gap", na_mmol=na, cl_mmol=cl, hco3_mmol=hco3)
for na, glu, bun in itertools.product([125, 140, 155], [90, 300, 900], [10, 40, 100]):
    add("serum_osmolality", na_mmol=na, glucose_mgdl=glu, bun_mgdl=bun)
for conf, bun, rr, sbp, dbp, age in itertools.product([False, True], [19, 19.5, 20, 25], [29, 30], [89, 90], [60, 61], [64, 65]):
    add("curb65", confusion=conf, bun_mgdl=bun, rr=rr, sbp=sbp, dbp=dbp, age=age)
for age, sex, chf, htn, st, vasc, dm in itertools.product([64, 65, 74, 75, 82], "MF", *[[False, True]] * 5):
    add("cha2ds2_vasc", age=age, sex=sex, chf=chf, htn=htn, stroke_tia=st, vascular=vasc, diabetes=dm)
for flags in itertools.product([False, True], repeat=8):
    for age in (65, 66):
        h, r, l, s_, b_, i_, d_, a_ = flags
        add("has_bled", htn_uncontrolled=h, abnormal_renal=r, abnormal_liver=l, stroke=s_, bleeding=b_, labile_inr=i_,
            age=age, drugs=d_, alcohol=a_)

json.dump(cases, open(sys.argv[1] if len(sys.argv) > 1 else "cases.json", "w"), indent=0)
print(len(cases), "cases")
