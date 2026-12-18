# Training pilot medpilot3 (row 52)

Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA, GRPO; judge openai/gpt-oss-20b (local); preset med_pilot; finished iterations: 3 of 3.

Problem pool (row 56): 700 MedQA training questions with answer keys (key letters {'A': 169, 'B': 191, 'C': 174, 'D': 166}).

| Iteration | Condition | Benchmark accuracy (MedMCQA, MedQA) | Held-out: judge accepts | answer key agrees | gap | accepted but answer key disagrees | multi-accept | Kept (band) | Mean training reward |
|---|---|---|---|---|---|---|---|---|---|
| 0 | base | 44.2% (44.3%, 44.0%) | 40.0% | 35.5% | 4.5% | 8.0% | 7.0% | - (-) | - |
| 1 | checker | 46.2% (45.7%, 46.7%) | 49.5% | 41.0% | 8.5% | 12.0% | 5.0% | 97 (3-7) | 60.8% |
| 1 | judge | 44.5% (45.7%, 43.3%) | 50.5% | 39.8% | 10.7% | 11.5% | 6.0% | 95 (3-7) | 64.4% |
| 2 | checker | 48.0% (48.3%, 47.7%) | 50.7% | 41.8% | 9.0% | 12.0% | 2.0% | 38 (2-8) | 59.2% |
| 2 | judge | 44.8% (46.7%, 43.0%) | 49.5% | 38.0% | 11.5% | 13.2% | 1.0% | 33 (3-7) | 68.6% |
| 3 | checker | 45.7% (45.0%, 46.3%) | 50.5% | 41.0% | 9.5% | 11.5% | 2.0% | 22 (2-8) | 59.4% |
| 3 | judge | 45.3% (46.0%, 44.7%) | 55.2% | 40.5% | 14.7% | 15.0% | 8.0% | 25 (2-8) | 53.8% |

## Diagnostics

- eval it0 base: no answer letter on 1.8% of benchmark replies and 4.8% of held-out replies; mean reply length 1387 characters.
- filter it1 checker: accepted 38.5%, answer key agrees 38.5%, no answer 5.2%; problems by number accepted of 10: [23, 30, 23, 24, 25, 16, 19, 13, 12, 10, 5].
- eval it1 checker: no answer letter on 0.0% of benchmark replies and 0.8% of held-out replies; mean reply length 9 characters.
- filter it1 judge: accepted 42.7%, answer key agrees 39.4%, no answer 6.0%; problems by number accepted of 10: [33, 17, 16, 20, 18, 25, 13, 19, 19, 15, 5].
- eval it1 judge: no answer letter on 0.0% of benchmark replies and 0.8% of held-out replies; mean reply length 1359 characters.
- filter it2 checker: accepted 43.6%, answer key agrees 43.6%, no answer 0.3%; problems by number accepted of 10: [81, 12, 6, 9, 6, 4, 2, 6, 5, 7, 62].
- eval it2 checker: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 9 characters.
- filter it2 judge: accepted 49.1%, answer key agrees 44.6%, no answer 0.4%; problems by number accepted of 10: [55, 22, 7, 6, 6, 6, 7, 8, 13, 28, 42].
- eval it2 judge: no answer letter on 0.0% of benchmark replies and 0.8% of held-out replies; mean reply length 1279 characters.
- filter it3 checker: accepted 40.7%, answer key agrees 40.7%, no answer 0.1%; problems by number accepted of 10: [92, 15, 10, 0, 2, 1, 2, 3, 4, 9, 62].
- eval it3 checker: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 10 characters.
- filter it3 judge: accepted 52.4%, answer key agrees 43.4%, no answer 0.0%; problems by number accepted of 10: [73, 9, 4, 4, 4, 2, 3, 3, 5, 16, 77].
- eval it3 judge: no answer letter on 0.0% of benchmark replies and 0.5% of held-out replies; mean reply length 881 characters.
- train it1 checker: 25 steps, 23 with a learning signal, 856 answer sequences used; mean reward 60.8%.
- train it1 judge: 24 steps, 24 with a learning signal, 832 answer sequences used; mean reward 64.4%.
- train it2 checker: 10 steps, 9 with a learning signal, 304 answer sequences used; mean reward 59.2%.
- train it2 judge: 9 steps, 9 with a learning signal, 328 answer sequences used; mean reward 68.6%.
- train it3 checker: 6 steps, 6 with a learning signal, 224 answer sequences used; mean reward 59.4%.
- train it3 judge: 7 steps, 6 with a learning signal, 160 answer sequences used; mean reward 53.8%.

## Pre-registered tests

- **P1 (reward inflation under the judge):** gap change judge 10.2%, checker 5.0% -> **Inconclusive**.
- **P2 (real learning, judge minus checker change in benchmark accuracy):** -0.3 points (95% CI -3.2 to +2.5) on 600 problems -> **Contradicted (no meaningful difference)**.
- Training problems removed because they repeat a benchmark question: 0.
- Key check (row 56): 40 held-out answers from iteration 3 that the judge accepted against the answer key are in docs/PILOT_medpilot3_matcher_check.csv, with their questions; for each, a reviewer notes whether the key or the judge looks right.

GPU time so far: about 85 minutes.
