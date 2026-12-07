"""Minimal repro: edc-egfr 1.0.2 Cockcroft-Gault female constant (1.05) vs CG 1976.

Setup (scratch venv):
  python -m venv /tmp/v && /tmp/v/bin/pip install edc-egfr==1.0.2 edc-constants \
      edc-reportable django edc-utils edc-model-to-dataframe numpy pandas \
      django-crypto-fields django-pandas
  /tmp/v/bin/python repro.py
"""
import django
from django.conf import settings

settings.configure()
django.setup()

from edc_constants.constants import FEMALE, MALE
from edc_egfr import EgfrCockcroftGault
from edc_reportable import MILLIGRAMS_PER_DECILITER


def cg_1976(scr_mgdl, age, sex, wt):
    # Cockcroft & Gault, Nephron 1976;16:31-41: (140-age)*wt/(72*Scr), x0.85 female
    return (140 - age) * wt / (72 * scr_mgdl) * (0.85 if sex == FEMALE else 1.0)


for scr, age, sex, wt in [(0.6, 25, FEMALE, 120), (1.0, 60, FEMALE, 70), (1.0, 60, MALE, 70)]:
    got = EgfrCockcroftGault(gender=sex, age_in_years=age, weight=wt,
                             creatinine_value=scr,
                             creatinine_units=MILLIGRAMS_PER_DECILITER).value
    exp = cg_1976(scr, age, sex, wt)
    print(f"Scr={scr} age={age} sex={sex} wt={wt}: edc-egfr={got:.4f} CG1976={exp:.4f} "
          f"ratio={got/exp:.5f}")
