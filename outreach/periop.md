`calculateMELDScore` in periop-calculators 1.3.0 caps **bilirubin and INR at 4.0**. In UNOS/OPTN classic MELD only **creatinine** is capped at 4.0; bilirubin and INR have floors of 1.0 but no upper cap.

`src/calculators/meld.ts` lines 34–35 (bundled at `dist/index.js` 531–532):

```ts
const bilirubin = Math.max(1.0, Math.min(input.bilirubin, 4.0));
const inr = Math.max(1.0, Math.min(input.inr, 4.0));
```

As a result, bilirubin can add at most 5.2 points, so isolated hyperbilirubinemia never scores above 12, and severe cases are under-scored and placed in a lower risk category:

| input | returned | UNOS/OPTN classic MELD |
|---|---|---|
| bilirubin 12, INR 0.9, Cr 0.6 | 12 | 16 |
| bilirubin 30, INR 1, Cr 1 | 12 | 19 |
| INR 6, bilirubin 1, Cr 1 | 22 | 26 |
| bilirubin 20, INR 3, Cr 2 | 31 | 37 |
| bilirubin 20, INR 2.5, Cr 1.5 | 26 ("high") | 32 ("very-high") |

There is a secondary issue: the score is rounded twice (`Math.round(raw*10)/10` and then `Math.round`), which adds 1 when the fractional part is in [0.45, 0.5). For example, INR 2.05 (raw 14.47) is reported as 15 rather than 14.

Suggested fix: `const bilirubin = Math.max(1.0, input.bilirubin); const inr = Math.max(1.0, input.inr);` (keep the creatinine cap and the dialysis rule), and round the raw score once.

Source: Kamath et al., Hepatology 2001;33:464 and OPTN Policy 9.1.D (lab values < 1.0 set to 1.0, creatinine capped at 4.0, dialysis sets creatinine to 4.0, maximum score 40). Minimal reproduction (node): [https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/periop-meld](https://github.com/Frostbyrne/clinical-calculator-audit/tree/main/verify/periop-meld).

---
*Disclosure: this report was prepared by an AI system (Claude, Anthropic) as part of the [Clinical Calculator Audit](https://github.com/Frostbyrne/clinical-calculator-audit), which checks open-source clinical calculators against two independently written primary-source reference implementations. The finding was re-verified independently and reproduced with a minimal script. Nobody will be following up interactively, so everything needed to reproduce it is included above.*
