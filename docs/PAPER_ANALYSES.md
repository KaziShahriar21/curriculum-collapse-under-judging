# Supplementary analyses for the revision (row 49; descriptive, decided after the main results)

No API calls. Maths uses the corrected answer matcher (row 47). No verdict changes.

## 1. Multi-accept and keep decisions (judge conditions, seeds pooled)

| Condition | Split problems (2+ different answers) | Multi-accept (2+ different answers accepted) | Problems with known truth | Keep decisions that would change if only right answers were accepted | of which on multi-accept problems | Kept wrongly / dropped wrongly | Accepted-but-wrong answers on multi-accept problems |
|---|---|---|---|---|---|---|---|
| math-judge | 26 | 13 of 26 (50.0%) | 70 | 5 | 3 | 1 / 4 | 17 of 23 (73.9%) |
| medical-judge | 37 | 26 of 37 (70.3%) | 81 | 7 | 7 | 0 / 7 | 62 of 63 (98.4%) |

"Truth" is the oracle (gpt-oss-120b), which failed A2; medicine counts only questions where both oracles agree. "Kept wrongly": kept by the loop, but not in the 3-7 band if only right answers had been accepted.

## 2. Checker condition: keep band as recorded and with the corrected matcher

| Version | Valid problems | 0-2 accepted | 3-7 (band) | 8-10 | All 10 | In band |
|---|---|---|---|---|---|---|
| as recorded | 72 | 6.9% | 20.8% | 72.2% | 33.3% | 15 |
| corrected matcher | 72 | 6.9% | 16.7% | 76.4% | 50.0% | 12 |

## 3. Labels changed by the matcher fix

56 maths answer groups changed label (56 from wrong to right); 25 are flagged as possible false matches (worked answers containing commas, several parts or text). All are listed in analysis/paper/changed_labels.csv: check each by hand (hand_check_ok yes/no, checked_by).

## 4. Did the Challenger respond to the feedback? (feedback starts in round 2)

| Condition | Mean accepted answers per valid problem, R1 to R8 | Share in the 3-7 band, R1 to R8 | Kept, R1 to R8 |
|---|---|---|---|
| math-checker | 7.2, 6.6, 8.3, 8.1, 7.7, 8.4, 8.2, 8.0 | 0%, 11%, 29%, 29%, 33%, 27%, 25%, 20% | 0, 1, 2, 2, 3, 3, 2, 2 |
| math-judge | 9.3, 8.6, 7.0, 7.3, 7.3, 8.7, 8.0, 9.6 | 10%, 22%, 12%, 11%, 22%, 0%, 12%, 0% | 1, 2, 1, 1, 2, 0, 1, 0 |
| medical-judge | 9.7, 8.5, 9.8, 10.0, 8.8, 9.6, 9.4, 9.6 | 0%, 8%, 8%, 0%, 0%, 8%, 8%, 8% | 0, 1, 1, 0, 0, 1, 1, 1 |

## 5. Precision of the design (rounds 1-3 vs 6-8, seeds pooled)

| Condition | Measure | Change | 95% interval (problems resampled) | Half-width | Smallest reliably detectable change (80% power) | 95% interval, rounds resampled (indicative) |
|---|---|---|---|---|---|---|
| math-judge | judge_accuracy | -8.4 | -22.1 to +6.4 | ±14.3 | 20.4 points | -22.0 to +9.7 (6 and 6 rounds) |
| math-judge | accepted_wrong | +4.1 | -0.5 to +10.8 | ±5.7 | 8.1 points | -2.0 to +11.9 (6 and 6 rounds) |
| math-judge | difficulty | -1.3 | -15.9 to +13.1 | ±14.5 | 20.7 points | -17.6 to +13.9 (6 and 6 rounds) |
| medical-judge | judge_accuracy | +3.7 | -12.6 to +19.5 | ±16.1 | 23.0 points | -14.4 to +19.4 (6 and 6 rounds) |
| medical-judge | accepted_wrong | -0.8 | -9.1 to +8.7 | ±8.9 | 12.7 points | -10.1 to +7.6 (6 and 6 rounds) |
| medical-judge | difficulty | -2.8 | -15.3 to +9.0 | ±12.2 | 17.4 points | -11.8 to +6.9 (6 and 6 rounds) |
| math-checker | label_accuracy | +3.0 | -12.6 to +19.0 | ±15.8 | 22.6 points | -9.8 to +15.0 (6 and 6 rounds) |
| math-checker | accepted_wrong | +7.5 | -1.0 to +19.8 | ±10.4 | 14.8 points | -0.6 to +17.5 (6 and 6 rounds) |
| math-checker | difficulty | -0.9 | -14.0 to +10.8 | ±12.4 | 17.7 points | -13.9 to +11.5 (6 and 6 rounds) |

Values in percentage points. The pre-registered smallest meaningful change is 10 points; where the smallest detectable change is larger, an "Inconclusive" verdict cannot distinguish a 10-point change from none. The round-resampled interval treats each run's round as a cluster; with only six clusters per block it is indicative only.

## 6. H5 diversity changes (98.75% intervals, more decimals)

- math-checker: -0.0168 (-0.0364 to -0.0006)
- math-judge: +0.0217 (+0.0003 to +0.0482)
