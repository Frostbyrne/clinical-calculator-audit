# medcalc-meld3: independent verification

**Overall verdict: CONFIRMED-BUG.** Claim (c) is the main reason. Claims (a) and (b) are real behaviours with weaker grounds, graded separately below.

## Library
- PyPI `medcalc` 0.4.0 (source: github.com/vitaldb/medcalc). Tested in a Python 3.14 venv at /tmp/clincalc-verify-medcalc-meld3/venv.
- `mcp==1.30.0` had to be pinned. With mcp 2.x the import of `mcp.server.fastmcp` fails.
- Function: `medcalc.calculator.meld_3` (an `@mcp.tool()`; FastMCP returns the undecorated function, so a direct call is the same code the MCP tool runs). There is an identical copy in `medcalc/__main__.py:2228-2303`.
- Upstream `main` (last push 2026-05-02) still has the same code at the same lines (checked raw calculator.py).

## Repro
`repro.py` in this folder. It uses only the library. Output is saved in `repro_output.txt`:

```
(a) adult case returned 45 - OPTN-capped value expected: 40
(c) adolescent albumin 2.0, others normal returned 7 - expected 10
(c) adolescent albumin 1.5, others normal returned 7 - expected 11
(b) adult male Na126 alb2.7 returned 16 - conventional half-up rounding of 16.50: 17
(b) adult female Na125 alb1.7 returned 20 - conventional half-up rounding of 20.50: 21
```

## Primary sources
- Kim WR et al., "MELD 3.0: The Model for End-Stage Liver Disease Updated for the Modern Era", Gastroenterology 2021;161:1887-1895 (PMC8608337). Final equation: `1.33(if female) + 4.56 ln(bili) + 0.82(137-Na) - 0.24(137-Na) ln(bili) + 9.09 ln(INR) + 11.14 ln(Cr) + 1.85(3.5-alb) - 1.83(3.5-alb) ln(Cr) + 6`, "rounded to the nearest integer". Bounds: Cr upper bound 3.0; Na 125-137; albumin 1.5-3.5; bili/INR/Cr below 1.0 set to 1.0. The paper says: "we did not set a maximum score of 40 for MELD 3.0 (and other scores)" (this applies to the derivation analysis).
- Kwong AJ, Zhang K-Y, Ebel N, Mannalithara A, Kim WR, "MELD 3.0 for adolescent liver transplant candidates", Hepatology 2023 (PMC10363200), Table 1. The ages 12-17 equation is identical to the adult one except that the constant is `+7.33` (1.33 is applied regardless of sex) and there is no sex term. It contains exactly **one** `1.85(3.5-alb)` term and **one** `-1.83(3.5-alb) ln(Cr)` term. It also says: "The minimum MELD, MELD-Na and MELD 3.0 is 6 and is rounded to the nearest whole number."
- OPTN cap of 40: OPTN Policy 9 (MELD 3.0 implemented July 2023) caps MELD at 40. I could not retrieve the policy PDF verbatim, because hrsa.gov/optn returned HTTP 403 to automated fetches. The supporting evidence is secondary: HRSA's "Notice of OPTN Policy and Guidance Changes: Improving Liver Allocation (MELD, PELD, Status 1A, 1B)" as indexed by search ("maximum MELD score is 40"), and MDCalc: "OPTN considers a maximum score of 40 when assessing transplant appropriateness." Anyone filing this should quote Policy 9.1.D directly.

## Claim (c): age 12-17 branch duplicates `-1.83*(3.5-albumin)`. CONFIRMED-BUG
Root cause, `medcalc/calculator.py:3326-3335` (same at `__main__.py:2291-2300`):
```python
1.85 * (3.5 - albumin) -
1.83 * (3.5 - albumin) -                      # <- extra term, not in any published formula
1.83 * (3.5 - albumin) * math.log(creatinine) +
7.33
```
- The extra term cancels almost all of the albumin effect for adolescents: the net coefficient becomes 0.02 instead of 1.85.
- Hand derivation for age 15, bili/INR/Cr = 1.0 (logs = 0) and Na 137:
  - albumin 2.0: expected 1.85×1.5 + 7.33 = 10.105, which rounds to **10**. The library returns **7**.
  - albumin 1.5: expected 1.85×2.0 + 7.33 = 11.03, which rounds to **11**. The library returns **7**.
- Whenever albumin is below 3.5, the adolescent score is too low by up to 1.83×2.0 = 3.66 points (up to 4 after rounding).
- The sex handling (no sex term, +7.33 constant) is correct per Kwong 2023 and OPTN.
- Docs: the docstring only says "MELD 3.0 Score". There is no age-specific note and no mention of this behaviour.

## Claim (a): no upper bound of 40. CONFIRMED as behaviour; on its own it leans SPEC-VARIANT
- Hand derivation for female, age 50, bili 12, INR 3.5, Cr 4.5 (clamped to 3.0), Na 122 (clamped to 125), alb 1.2 (clamped to 1.5), no dialysis:
  - 1.33 + 11.331 + 9.840 - 7.157 + 11.388 + 12.238 + 3.700 - 4.021 + 6 = 44.65, which rounds to 45.
  - The library returns **45**. OPTN allocation would report **40**.
- Root cause: `calculator.py:3337` `return round(meld)`. The score is never clamped (no `min(..., 40)`). The lab bounds at 3299-3308 are implemented correctly.
- Why this is a weaker claim: Kim 2021 explicitly reports uncapped MELD 3.0, so an uncapped value is a published research form. However, the docstring presents the tool as "MELD 3.0 Score for liver disease transplant planning", and in that setting the OPTN policy (cap 40) governs. The library does not document that it is uncapped.

## Claim (b): Python `round()` (half-to-even). CONFIRMED as behaviour; moderate confidence it is a defect
- `calculator.py:3337` uses the built-in `round()`, which rounds ties to even. Exact .5 ties are reachable with ordinary inputs whenever bilirubin, INR and creatinine are at or below 1.0 (all log terms are 0). In that case the score is linear in 0.82/1.85/1.33 steps. I confirmed the floats are exactly 16.5 and 20.5 (Decimal of the float):
  - Male, Na 126, alb 2.7: exactly 16.50. The library returns 16; half-up gives 17.
  - Female, Na 120-125, alb 1.7: exactly 20.50. The library returns 20; half-up gives 21.
- An exhaustive grid at floor labs found 7 such disagreements. A random search of 300k realistic adult inputs (with log terms) found 1.
- Caveat: Kim 2021 and Kwong 2023 say only "nearest integer / nearest whole number". I could not quote OPTN policy text that specifies how ties are broken, so the evidence that OPTN rounds half up is indirect (it is the conventional reading). Impact: a one-point difference in rare boundary cases.

## Clinical impact
For adolescents (12-17) with low albumin, the tool understates MELD 3.0 by up to about 4 points. For very sick adults it reports scores above the OPTN maximum of 40, and in rare exact-tie cases it is one point low. This matters wherever the tool is used for transplant prioritisation or by LLM agents.

## Downstream / vendored copies (verified with gh + raw fetch)
The same duplicated adolescent term (calculator.py lines 3332-3333) and the same `return round(meld)` appear in:
- Accenture/mcp-bench @7a8eaeae: `mcp_servers/medcalc/medcalc/calculator.py` (and `__main__.py`)
- cxcscmu/General-AgentBench @35f5c027: `benchmarks/mcp-bench/mcp_servers/medcalc/medcalc/calculator.py` (and `__main__.py`)

## Existing reports
None found. vitaldb/medcalc has no issues. Its 3 PRs are unrelated (deployment, badge, entry point). A gh issue search for "MELD" in vitaldb/medcalc, Accenture/mcp-bench and cxcscmu/General-AgentBench returned nothing.
