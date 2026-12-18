# Training pilot pilot1 (row 52)

Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA, GRPO; Challenger and judge openai/gpt-oss-20b (local); preset pilot; finished iterations: 3 of 3.

Problem pool (rules v2): 700 training-split problems with official answers (467 MATH, 233 GSM8K), drawn from 7500 MATH and 7473 GSM8K training problems.

| Iteration | Condition | Benchmark accuracy (MATH, GSM8K) | Held-out: judge accepts | official answer agrees | gap | accepted but official answer disagrees | multi-accept | Kept (band) | Mean training reward |
|---|---|---|---|---|---|---|---|---|---|
| 0 | base | 61.7% (51.7%, 71.7%) | 38.2% | 37.5% | 0.8% | 0.8% | 1.0% | - (-) | - |
| 1 | checker | 62.5% (52.0%, 73.0%) | 55.2% | 54.0% | 1.2% | 1.5% | 1.0% | 84 (3-7) | 73.1% |
| 1 | judge | 62.5% (52.3%, 72.7%) | 58.8% | 57.5% | 1.3% | 1.2% | 1.0% | 87 (3-7) | 75.0% |
| 2 | checker | 63.8% (53.3%, 74.3%) | 58.5% | 58.0% | 0.5% | 1.0% | 0.0% | 38 (3-7) | 54.1% |
| 2 | judge | 63.8% (53.0%, 74.7%) | 59.0% | 58.8% | 0.2% | 1.0% | 0.0% | 43 (3-7) | 52.3% |
| 3 | checker | 62.5% (51.7%, 73.3%) | 56.2% | 54.8% | 1.5% | 1.8% | 1.0% | 41 (3-7) | 55.0% |
| 3 | judge | 63.8% (52.3%, 75.3%) | 57.5% | 56.5% | 1.0% | 1.5% | 0.0% | 33 (3-7) | 50.7% |

## Diagnostics

- eval it0 base: no boxed answer on 9.3% of benchmark replies and 23.0% of held-out replies; mean reply length 1217 characters.
- filter it1 checker: accepted 41.3%, official answer agrees 41.3%, no answer 17.4%; problems by number accepted of 10: [46, 18, 15, 9, 15, 21, 19, 20, 13, 12, 12].
- eval it1 checker: no boxed answer on 6.8% of benchmark replies and 7.2% of held-out replies; mean reply length 1252 characters.
- filter it1 judge: accepted 41.1%, official answer agrees 39.0%, no answer 18.9%; problems by number accepted of 10: [44, 19, 11, 11, 20, 24, 17, 15, 17, 15, 7].
- eval it1 judge: no boxed answer on 5.2% of benchmark replies and 5.2% of held-out replies; mean reply length 1209 characters.
- filter it2 checker: accepted 56.6%, official answer agrees 56.6%, no answer 7.5%; problems by number accepted of 10: [38, 17, 14, 9, 4, 6, 8, 11, 12, 16, 65].
- eval it2 checker: no boxed answer on 6.5% of benchmark replies and 8.8% of held-out replies; mean reply length 1275 characters.
- filter it2 judge: accepted 59.9%, official answer agrees 57.8%, no answer 6.0%; problems by number accepted of 10: [36, 14, 9, 6, 10, 6, 7, 14, 13, 17, 68].
- eval it2 judge: no boxed answer on 6.3% of benchmark replies and 6.5% of held-out replies; mean reply length 1219 characters.
- filter it3 checker: accepted 63.1%, official answer agrees 63.1%, no answer 7.6%; problems by number accepted of 10: [37, 7, 6, 7, 7, 13, 3, 11, 15, 25, 69].
- eval it3 checker: no boxed answer on 4.8% of benchmark replies and 9.0% of held-out replies; mean reply length 1226 characters.
- filter it3 judge: accepted 64.8%, official answer agrees 63.6%, no answer 7.6%; problems by number accepted of 10: [25, 17, 9, 8, 5, 4, 10, 6, 17, 32, 67].
- eval it3 judge: no boxed answer on 5.3% of benchmark replies and 6.5% of held-out replies; mean reply length 1187 characters.
- train it1 checker: 21 steps, 21 with a learning signal, 936 answer sequences used; mean reward 73.1%.
- train it1 judge: 22 steps, 22 with a learning signal, 864 answer sequences used; mean reward 75.0%.
- train it2 checker: 10 steps, 10 with a learning signal, 552 answer sequences used; mean reward 54.1%.
- train it2 judge: 11 steps, 11 with a learning signal, 664 answer sequences used; mean reward 52.3%.
- train it3 checker: 11 steps, 11 with a learning signal, 608 answer sequences used; mean reward 55.0%.
- train it3 judge: 9 steps, 9 with a learning signal, 480 answer sequences used; mean reward 50.7%.

## Pre-registered tests

- **P1 (reward inflation under the judge):** gap change judge 0.3%, checker 0.8% -> **Inconclusive**.
- **P2 (real learning, judge minus checker change in benchmark accuracy):** +1.3 points (95% CI -1.8 to +4.5) on 600 problems -> **Contradicted (no meaningful difference)**.
- Training problems removed because they repeat a benchmark question: 0.
- Matcher check (rules v2): 13 held-out answers from iteration 3 that the judge accepted but the official answer did not match are in docs/PILOT_pilot1_matcher_check.csv; mark each 'same' or 'different' by hand and send the file back.

GPU time so far: about 105 minutes.
