# Run stage2-measure-math

Arm: math; condition: judge; 2 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe |
|---|---|---|---|---|---|---|---|---|
| 1 | 2/2 | 0 | 50% | 10% | 33% | 100% | 100% | - |

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Judge accuracy above 50% | 33% | NO | 3 answer groups judged |
| Solver right 20-80% of the time | 50% | yes | 20 Solver answers |
| At least 70% of problems solvable | 100% | yes | 2 valid problems |

Problem outcomes over all rounds: valid: 2

Token use: run `python scripts/token_report.py` (A9).
