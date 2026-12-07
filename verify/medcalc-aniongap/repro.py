"""medcalc 0.4.0: serum_anion_gap errors out for bicarbonate = 24 (the normal value)."""
from medcalc.calculator import serum_anion_gap, anion_gap_delta_delta
import importlib.metadata as md
print("medcalc", md.version("medcalc"))
print("serum_anion_gap(140, 104, 24, 4.0) ->", serum_anion_gap(140, 104, 24, 4.0), "| expected anion gap 12")
print("serum_anion_gap(125, 95, 24, 4.0)  ->", serum_anion_gap(125, 95, 24, 4.0), "| expected anion gap 6")
print("anion_gap_delta_delta(140, 104, 24) ->", anion_gap_delta_delta(140, 104, 24), "(this one handles HCO3 = 24)")
