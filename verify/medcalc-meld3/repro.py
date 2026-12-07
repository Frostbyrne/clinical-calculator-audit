"""Minimal repro: medcalc 0.4.0 meld_3 (pip install medcalc==0.4.0)."""
from medcalc.calculator import meld_3

# (a) no 40 cap: OPTN policy caps MELD 3.0 at 40
r = meld_3(age=50, female=True, bilirubin=12, inr=3.5, creatinine=4.5,
           albumin=1.2, sodium=122, dialysis=False)
print("(a) adult case returned", r, "- OPTN-capped value expected: 40")

# (c) age 12-17: -1.83*(3.5-albumin) term appears twice
r = meld_3(age=15, female=False, bilirubin=1.0, inr=1.0, creatinine=1.0,
           albumin=2.0, sodium=137, dialysis=False)
# expected (Kwong 2023 Table 1): 1.85*1.5 + 7.33 = 10.105 -> 10
print("(c) adolescent albumin 2.0, others normal returned", r, "- expected 10")
r = meld_3(age=15, female=False, bilirubin=1.0, inr=1.0, creatinine=1.0,
           albumin=1.5, sodium=137, dialysis=False)
# expected 1.85*2 + 7.33 = 11.03 -> 11
print("(c) adolescent albumin 1.5, others normal returned", r, "- expected 11")

# (b) Python round() is half-to-even; exact .5 ties are reachable with normal labs
# male, Na 126, albumin 2.7, other labs at floor: 0.82*11 + 1.85*0.8 + 6 = 16.50 exactly
r = meld_3(age=50, female=False, bilirubin=1.0, inr=1.0, creatinine=1.0,
           albumin=2.7, sodium=126, dialysis=False)
print("(b) adult male Na126 alb2.7 returned", r, "- conventional half-up rounding of 16.50: 17")
# female, Na 125, albumin 1.7: 1.33 + 0.82*12 + 1.85*1.8 + 6 = 20.50 exactly
r = meld_3(age=50, female=True, bilirubin=1.0, inr=1.0, creatinine=1.0,
           albumin=1.7, sodium=125, dialysis=False)
print("(b) adult female Na125 alb1.7 returned", r, "- conventional half-up rounding of 20.50: 21")
