# periop-meld: periop-calculators 1.3.0 caps bilirubin and INR at 4.0 in classic MELD

**Library:** npm `periop-calculators` 1.3.0. This is the latest published version (versions: 1.0.0, 1.0.1, 1.2.0, 1.2.1, 1.3.0). Source: github.com/rizvimd/periop-calculators, HEAD ee26058 "feat: add MELD Score calculator (v1.3.0)".
**Function:** `calculateMELDScore({ bilirubin, creatinine, inr, dialysis })` returns an object whose `.score` is an integer.

## Repro
`npm i periop-calculators@1.3.0 && node repro.js` (repro.js is in this directory). Run on node v22.23.4:

| bili | INR | Cr | dialysis | library | UNOS (raw) |
|---|---|---|---|---|---|
| 12 | 0.9 | 0.6 | no | **12** | **16** (15.823) |
| 30 | 1.0 | 1.0 | no | 12 | 19 (19.287) |
| 1.0 | 6.0 | 1.0 | no | 22 | 26 (26.498) |
| 20 | 3.0 | 2.0 | no | 31 | 37 (36.692) |
| 1.0 | 2.05 | 1.0 | no | 15 | 14 (14.470) |
| 0.5 | 0.8 | 0.5 | yes | 20 | 20 (19.697) OK |

Headline case: bilirubin 12 is clamped to 4, giving 3.78 ln 4 + 6.43 = 11.67, which the library reports as 12.
The correct value is 10 × (0.957 ln 1 + 0.378 ln 12 + 1.12 ln 1 + 0.643) = 15.82, which rounds to 16.

## Expected value (primary source)
- Kamath PS et al., "A model to predict survival in patients with end-stage liver disease," *Hepatology* 2001;33:464-470. This gives the formula 3.78 ln(bili) + 11.2 ln(INR) + 9.57 ln(Cr) + 6.43.
- UNOS/OPTN MELD policy (pre-2016 classic MELD, OPTN Policy 9 / "MELD Calculator" documentation): "laboratory values less than 1.0 will be set to 1.0". Serum creatinine is capped at 4.0 mg/dL. Dialysis at least twice in the prior week (or 24 h of CVVHD) sets creatinine to 4.0. The score is computed as 10 × (0.957 ln Cr + 0.378 ln bili + 1.120 ln INR + 0.643), rounded, with a maximum of 40.
- The policy has **no upper cap on bilirubin or INR**. The only lab-value upper bound is creatinine 4.0.

## Root cause
Source file is `src/calculators/meld.ts`. The same code is in the bundle at `dist/index.js:531-545`.
```ts
34:  const bilirubin = Math.max(1.0, Math.min(input.bilirubin, 4.0));   // spurious cap at 4
35:  const inr = Math.max(1.0, Math.min(input.inr, 4.0));               // spurious cap at 4
38:  const creatinine = input.dialysis
39:    ? 4.0
40:    : Math.max(1.0, Math.min(input.creatinine, 4.0));               // correct
51:  const score = Math.max(6, Math.min(40, Math.round(rawScore * 10) / 10));
52:  const finalScore = Math.round(score);                               // double rounding
```
The library applies the creatinine-only upper cap of 4.0 to all three labs.

Pattern check against the UNOS rules:
- Floors at 1.0 for bilirubin, INR and Cr: correct.
- Cr cap of 4.0: correct.
- Dialysis sets Cr to 4.0: correct.
- 40 ceiling: present. With the caps in place, 40 is reachable only when all three labs are at or above 4.
- Lower bound of 6: harmless, because the floors already force raw ≥ 6.43.
- **Bilirubin cap of 4: wrong.** Bilirubin contributes at most 5.24 points, so isolated hyperbilirubinemia can never score above 12.
- **INR cap of 4: wrong.** INR contributes at most 15.5 points.
- **Secondary issue, double rounding:** the score is rounded to 0.1 and then rounded again to an integer. For example, raw 14.470 becomes 14.5 and then 15, where UNOS gives 14 (shown in the table). The UNOS "round to tenth then ×10" step on the 1/10-scale formula is a single rounding to an integer. This adds an error of at most +1 point, and only when the raw score's fractional part is in [0.45, 0.5).
- The library returns only the integer. No unrounded score is exposed.

## Does the library document this?
Only partially, and not as a deviation from the standard. The source comment calls the clamps "constraints per MELD scoring guidelines" (meld.ts:33). The unit test `src/calculators/__tests__/meld.test.ts:47-49` annotates bilirubin 10 and INR 6 as "Above maximum, should be capped at 4.0". It asserts only that 6 ≤ score ≤ 40, so the clamping is intended but its value is never checked. Neither README.md, API.md nor the JSDoc mentions the bilirubin/INR caps. The JSDoc claims the "original formula". The JSDoc example in `dist/calculators/meld.d.ts` says the example input scores 18, while README says 21. The library actually returns 21 (raw 20.78). There are no upstream GitHub issues or PRs (checked `gh issue list`/`gh pr list --state all`: none).

No published MELD variant caps bilirubin or INR at 4. UNOS, MELD-Na (2016) and MELD 3.0 all bound only creatinine above, plus Na and albumin in the later versions. So this is not a defensible alternative.

## Clinical impact
Patients with severe cholestasis or coagulopathy are systematically under-scored, by 6 points or more in the examples above. For example, bilirubin 20 / INR 2.5 / Cr 1.5 should score 32 ("very-high", 52.6%), but the library returns 26 with `risk: 'high'` and `mortalityPercentage: 19.6`. That understates perioperative mortality risk by a full category.

## Verdict
**CONFIRMED-BUG.** The spurious upper caps on bilirubin and INR are the primary defect. Double rounding is a minor secondary defect.
