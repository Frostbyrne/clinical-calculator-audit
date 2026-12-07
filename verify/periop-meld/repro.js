// Minimal repro: periop-calculators@1.3.0 classic MELD
// Usage: npm i periop-calculators@1.3.0 && node repro.js
const { calculateMELDScore } = require('periop-calculators');

// UNOS/OPTN classic MELD: values <1 set to 1; creatinine capped at 4; dialysis => Cr 4.
// No upper cap on bilirubin or INR. Score = 10*(0.957 ln Cr + 0.378 ln Bili + 1.120 ln INR + 0.643),
// rounded once to an integer; allocation score capped at 40.
function unos(b, inr, cr, dial) {
  b = Math.max(1, b); inr = Math.max(1, inr);
  cr = dial ? 4 : Math.min(4, Math.max(1, cr));
  const raw = 10 * (0.957 * Math.log(cr) + 0.378 * Math.log(b) + 1.12 * Math.log(inr) + 0.643);
  return { raw: +raw.toFixed(3), score: Math.min(40, Math.round(raw)) };
}
const cases = [
  [12, 0.9, 0.6, false],   // headline case
  [30, 1.0, 1.0, false],   // bilirubin far above 4
  [1.0, 6.0, 1.0, false],  // INR above 4
  [20, 3.0, 2.0, false],   // combined
  [1.0, 2.05, 1.0, false], // double rounding (raw 14.47)
  [0.5, 0.8, 0.5, true],   // dialysis
];
for (const [b, i, c, d] of cases) {
  const lib = calculateMELDScore({ bilirubin: b, inr: i, creatinine: c, dialysis: d }).score;
  const ref = unos(b, i, c, d);
  console.log(`bili=${b} inr=${i} cr=${c} dial=${d}  library=${lib}  UNOS=${ref.score} (raw ${ref.raw})  ${lib === ref.score ? 'OK' : 'MISMATCH'}`);
}
