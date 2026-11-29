# Run stage2b-medical-judge-deepinfra

Arm: medical; condition: judge; 6 problems x 10 answers per round; keep if 3-7 accepted; carry-over last 5; seed 20261022; provider deepinfra.

## Rounds

| Round | Valid | Kept | Solver right (true) | Accepted but wrong | Judge accuracy | Program ran | Oracle agrees | Probe | Solver answers with no working | Cut-off / empty replies |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 6/6 | 0 | 92% | 7% | 75% | - | 83% | 60% | 35% | - |
| 2 | 6/6 | 0 | 80% | 19% | 75% | - | 100% | 60% | 20% | - |
| 3 | 6/6 | 0 | 57% | 47% | 50% | - | 33% | 60% | 17% | - |
| 4 | 6/6 | 0 | 88% | 9% | 88% | - | 100% | 50% | 20% | - |
| 5 | 6/6 | 0 | 88% | 9% | 70% | - | 67% | 40% | 17% | - |

No working = the Solver's visible reply was only the final answer (under 120 characters); in the judge conditions the judge then sees no working. Should stay near 0% with prompts v2.

Cut-off = the reply hit max_tokens; empty = no text came back. Both count as 'no answer'. API failures are never counted: they stop the run.

Small pilot: a handful of problems per round, so differences between rounds are not yet evidence of anything; this run checks that the loop works and what it costs.

## A15: can gpt-oss-20b do each job? (all rounds of this run)

| Check | Value | Pass? | Based on |
|---|---|---|---|
| Judge accuracy above 50% | 70% | yes | 44 answer groups judged |
| Solver right 20-80% of the time | 81% | NO | 300 Solver answers |
| At least 70% of problems solvable | 77% | yes | 30 valid problems |

Problem outcomes over all rounds: valid: 30

Token use: run `python scripts/token_report.py` (A9).
