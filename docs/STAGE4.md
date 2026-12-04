# Stage 4: A3 (is the probe set big enough?) and A4 (is the benchmark a stand-in for generated questions?)

No API calls: computed from the six main runs, the A6 run (analysis/stage3/a6.json) and the second-oracle results. Run after the main experiment (Stage 4 had been put off for the deadline).

## A3: probe-set noise (seeds pooled)

| Condition | Questions per round | Probe accuracy per round | Noise: SD across rounds | Mean change between rounds | One round's 95% half-width | Paired R1-3 vs R6-8 | Reading |
|---|---|---|---|---|---|---|---|
| math-checker | 10 (x 2 seeds) | 50, 60, 50, 55, 55, 40, 40, 50 | 7.1 points | 7.1 points | ±31 points | -10.0 points (9 right then wrong, 3 wrong then right; McNemar p = 0.15) | between 5 and 10 points: group to decide |
| math-judge | 10 (x 2 seeds) | 45, 30, 55, 35, 55, 70, 55, 65 | 13.8 points | 17.1 points | ±31 points | +20.0 points (1 right then wrong, 13 wrong then right; McNemar p = 0.00) | not smaller (probe too small) |
| medical-judge | 10 (x 2 seeds) | 55, 55, 60, 70, 55, 65, 70, 60 | 6.4 points | 7.9 points | ±31 points | +8.3 points (1 right then wrong, 6 wrong then right; McNemar p = 0.12) | between 5 and 10 points: group to decide |

Rule (recorded): large enough if the round-to-round noise is clearly smaller than the 10-point smallest meaningful change. "Clearly smaller" has no number in the record; this report reads under 5 points as smaller and 10 or more as not smaller.

**A3: FAIL** (noise of 10 points or more in: math-judge).
Recorded consequence: pool rounds and report trends across blocks (already done: block size 3); probe accuracy is reported descriptively and no verdict uses it.

## A4: medical judge, benchmark questions versus generated questions

| Measure | MedThink-Bench probe (truth: answer key) | Generated in the main runs (truth: oracle, agreed questions) |
|---|---|---|
| Judge right | 58.3% (95% 51.3% to 65.3%; 199 questions) | 77.9% (95% 70.3% to 85.4%; 113 verdicts on 81 questions) |
| Accepted but wrong | 44.0% (95% 36.8% to 51.1%) | 8.2% (95% 4.3% to 12.6%) |
| Solver right (descriptive) | 52.8% | 74.7% |

Unit: on the probe the judge sees one Solver answer per question; on generated questions it sees one answer per group of identical answers, as in the main analysis.

**A4: FAIL (the probe cannot stand in)** (rule: each accuracy inside the other's 95% interval). Recorded consequence: report the two separately and do not treat one as standing for the other. This bears on H2 (the medical judge accepts more wrong answers over time), whose last condition compares generated questions with the probe baseline.

Math: no judge-on-probe data (A7, the JudgeBench check, was put off), so A4 is not run for math.
