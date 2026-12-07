# edc-egfr-cg: edc-egfr 1.0.2 Cockcroft-Gault female constant

## Library
- PyPI `edc-egfr` 1.0.2 (2025-06-26), github.com/clinicedc/edc-egfr
- I ran it with: edc-reportable 2.0.2, edc-constants 1.0.1, edc-utils 1.1.1, Django 6.1.4, Python 3.14
  (scratch venv at /tmp/clincalc-verify-edc-egfr-cg/venv)
- Repro: `repro.py` (in this directory)

## Call
```python
EgfrCockcroftGault(gender=FEMALE, age_in_years=25, weight=120,
                   creatinine_value=0.6, creatinine_units=MILLIGRAMS_PER_DECILITER).value
```

## Returned vs expected (output of the run)
| Input | edc-egfr | CG 1976 | ratio |
|---|---|---|---|
| Scr 0.6 mg/dL, 25 y, F, 120 kg | 273.1849 | 271.5278 | 1.00610 |
| Scr 1.0, 60 y, F, 70 kg | 66.5146 | 66.1111 | 1.00610 |
| Scr 1.0, 60 y, M, 70 kg | 77.9171 | 77.7778 | 1.00179 |

The expected value is (140-age) x weight / (72 x Scr[mg/dL]), x 0.85 for females
(Cockcroft DW, Gault MH. Prediction of creatinine clearance from serum creatinine.
Nephron 1976;16:31-41; same form on NKF/KDOQI and MDCalc).

## Root cause
`edc_egfr/calculators/egfr_cockcroft_gault.py:49-53` uses the SI (umol/L) form with
rounded constants instead of the 1976 mg/dL form:
```python
gender_factor = 1.05 if self.gender == FEMALE else 1.23
value = (adjusted_age * self.weight * gender_factor) / float(self.scr.get(MICROMOLES_PER_LITER))
```
The unit conversion is not the cause. `edc_reportable` converts with creatinine MW 113.12
(`edc_reportable/data/molecular_weights.py:6`), so 1 mg/dL = 88.40 umol/L, which is the
standard factor. The exact SI constants are 88.4/72 = 1.2278 for males and
0.85 x 88.4/72 = 1.0436 for females. Comparing the library's constants with those:
- Male 1.23 is +0.18%. This is the standard published SI constant.
- Female 1.05 is +0.61%. This is the whole reported deviation.

## Is it a published variant?
- The SI form with 1.23 (male) and 1.04 (female) is widely published, for example the NHS Highland
  "Prescribing medicines in renal impairment" guideline: "(1.23 for men) OR (1.04 for women) /
  Creatinine (micromol/L)" (rightdecisions.scot.nhs.uk). The same pair appears in many trial protocols.
- I found no guideline that prints **1.05**. However, 1.05 is exactly round-half-up(1.23 x 0.85 = 1.0455).
  That is the MHRA / GPnotebook formulation, which uses 1.23 and then says "for women multiply the result
  by 0.85" (gpnotebook.com, Cockcroft-Gault equation). That formulation gives 1.0455, which is +0.18% vs exact.
  The library rounds the product once more, to 1.05.
- So the library implements the published SI-constant variant of CG. Its female constant
  is a 2-decimal rounding of 1.23 x 0.85 rather than the more commonly printed 1.04.
  Every SI-constant version moves the result by a few tenths of a percent from the mg/dL form:
  1.04 gives -0.35% and 1.0455 gives +0.18%.

## Documented?
Yes. In the class and `value` docstrings (lines 16-18, 38-41):
> "eGFR (mL/min) = { (140 – age (years)) x weight (kg) x constant*} / serum creatinine (μmol/L)
>  *constant = 1.23 for males and 1.05 for females"

The package's own test suite fixes this value in place (`tests/tests/test_calculators.py`, female, 30 y, 65 kg,
50.9 umol/L gives 147.5, which equals 110*65*1.05/50.9; with 1.04 it would be 146.09).
The docstring also shows the mg/dL formula with 0.85, and that formula does not give exactly the same numbers.

## Existing reports
None found (`gh issue list -R clinicedc/edc-egfr --state all` returned no issues).

## Clinical impact
For women the result is about 0.6% high (e.g. 66.5 vs 66.1 mL/min). That is far smaller than
the uncertainty of the CG equation itself and of its empirical 0.85 female factor. It could only flip a
dosing threshold for values within about 0.4 mL/min of a cut-off.

## Verdict
SPEC-VARIANT. The library uses the published SI-constant form of Cockcroft-Gault, and says so in its
docstrings. Its female constant 1.05 is a rounding of 1.23 x 0.85. It is not the commonly printed 1.04,
so an optional low-severity upstream note could suggest 1.04 (or 1.0436) for consistency. It is not a
formula or unit-conversion error.
