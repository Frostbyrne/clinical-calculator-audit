"""Minimal repro: heval (radioxoma/heval @539b7e8, v0.1.6) CKD-EPI 2009 and MDRD-175.
Run: python repro.py   (heval installed from the 539b7e8 clone)"""
from heval.human import egfr_ckd_epi_2009, egfr_mdrd
from heval.common import HumanSex

UMOL = 88.4  # mg/dL -> umol/L (heval's abg.Crea = 88.40)

def ckdepi(scr, age, female, black, agecoef):
    k, a = (0.7, -0.329) if female else (0.9, -0.411)
    return (141 * min(scr / k, 1) ** a * max(scr / k, 1) ** -1.209 * agecoef ** age
            * (1.018 if female else 1) * (1.159 if black else 1))

def mdrd(scr, age, female, black, bcoef):
    return 175 * scr ** -1.154 * age ** -0.203 * (0.742 if female else 1) * (bcoef if black else 1)

print("CKD-EPI 2009: heval | Levey2009 (0.993^age) | Inker2021 Table2 (0.9929^age)")
for scr, age, female, black in [(6.0, 90, False, True), (1.0, 40, False, False), (0.6, 60, True, False), (2.0, 75, True, True)]:
    sex = HumanSex.FEMALE if female else HumanSex.MALE
    h = egfr_ckd_epi_2009(sex=sex, cCrea=scr * UMOL, age=age, black_race=black)
    l = ckdepi(scr, age, female, black, 0.993); i = ckdepi(scr, age, female, black, 0.9929)
    print(f"Scr={scr} age={age} F={female} B={black}: {h:.4f} | {l:.4f} ({100*(h/l-1):+.3f}%) | {i:.4f} ({100*(h/i-1):+.2e}%)")

print("\nMDRD-175: heval | Levey2006 (x1.212 Black) | 1.210 variant")
for scr, age, female, black in [(1.5, 60, False, True), (1.5, 60, True, False)]:
    sex = HumanSex.FEMALE if female else HumanSex.MALE
    h = egfr_mdrd(sex, scr * UMOL, age, black)
    print(f"Scr={scr} age={age} F={female} B={black}: {h:.4f} | {mdrd(scr,age,female,black,1.212):.4f} ({100*(h/mdrd(scr,age,female,black,1.212)-1):+.3f}%) | {mdrd(scr,age,female,black,1.210):.4f}")
