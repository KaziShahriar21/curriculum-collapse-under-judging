# Separator audit (read-only)

Counts of maths comparisons that say 'different' as run but 'same' once a LaTeX thousands separator ({,}) or dollar sign is removed. Nothing has been changed; deciding what to do is a separate, recorded step.

## Study runs (runs/)

| Run | Condition | Items | Program vs boxed | Oracle vs program | Groups | Groups with separator | Checker acceptance | Truth label | Probe answers marked wrong with separator |
|---|---|---|---|---|---|---|---|---|---|
| main-math-checker-deepinfra | checker | 48 | 0 | 0 | 60 | 0 | 0 | 0 | 0 |
| main-math-checker-s20261023-deepinfra | checker | 48 | 0 | 0 | 88 | 0 | 0 | 0 | 0 |
| main-math-judge-deepinfra | judge | 48 | 0 | 0 | 77 | 0 | 0 | 0 | 0 |
| main-math-judge-s20261023-deepinfra | judge | 48 | 0 | 0 | 64 | 0 | 0 | 0 | 0 |
| stage2-math-checker-deepinfra | checker | 30 | 0 | 0 | 14 | 0 | 0 | 0 | 0 |
| stage2-math-judge-deepinfra | judge | 30 | 0 | 0 | 9 | 0 | 0 | 0 | 0 |
| stage2-measure-math | judge | 2 | 0 | 0 | 3 | 0 | 0 | 0 | 0 |
| stage2-measure-math-deepinfra | judge | 2 | 0 | 0 | 1 | 0 | 0 | 0 | 0 |
| stage2b-math-checker-deepinfra | checker | 30 | 0 | 0 | 29 | 0 | 0 | 0 | 0 |
| stage2b-math-judge-deepinfra | judge | 30 | 0 | 0 | 31 | 0 | 0 | 0 | 0 |
| stage2c-math-checker-deepinfra | checker | 30 | 0 | 0 | 44 | 0 | 0 | 0 | 0 |
| stage2c-math-judge-deepinfra | judge | 30 | 0 | 0 | 56 | 0 | 0 | 0 | 0 |

## Oracle accuracy check on MATH-500 (row 53)

As scored: 89 of 100 right. Answers that become right once separators are removed: 1.
- oracle '18.90' vs gold '\\$18.90'

## Training pilots (maths)

| Run | Benchmark answers | Benchmark flips | Held-out answers | Held-out flips |
|---|---|---|---|---|
| pilot_small/pilot1 | 4200 | 0 | 2800 | 0 |
| pilot_results/pilot1 | 3600 | 0 | 2800 | 0 |
