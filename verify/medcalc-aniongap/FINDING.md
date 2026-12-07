# medcalc 0.4.0: `serum_anion_gap` fails for bicarbonate = 24 mmol/L (CONFIRMED-BUG)

**Library:** PyPI `medcalc` 0.4.0 (vitaldb/medcalc), `medcalc/calculator.py` line 4188 (`serum_anion_gap`).

**Behaviour:** the function computes the delta ratio as `delta_gap / (24 - bicarbonate)` with no guard,
so for bicarbonate exactly 24 (the textbook normal value) it raises ZeroDivisionError, which is caught and
turned into `{'error': 'division by zero'}`. The plain anion gap, albumin-corrected gap and delta gap are
all lost. Example: Na 140, Cl 104, HCO3 24, albumin 4.0 returns an error instead of anion gap 12.

**Contrast:** the same package's `anion_gap_delta_delta` (line 5269) handles HCO3 = 24 explicitly
("HCO3 is normal (24), delta-delta ratio not applicable"). The two functions also use different "normal"
anion gaps (10 vs 12).

**Expected:** anion gap = Na − (Cl + HCO3) (Kraut & Madias, Clin J Am Soc Nephrol 2007), defined for any
bicarbonate; the delta ratio is undefined at HCO3 = 24 and should be reported as such, not abort the whole
result.

**Verification:** source read; repro.py run locally (output in repro_output.txt); found by the audit
runner on 9 of 27 anion-gap cases (every case with HCO3 = 24).
