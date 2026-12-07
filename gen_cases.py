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

json.dump(cases, open(sys.argv[1] if len(sys.argv) > 1 else "cases.json", "w"), indent=0)
print(len(cases), "cases")
