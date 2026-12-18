# Training pilot medpilot1 (row 52)

Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA, GRPO; judge openai/gpt-oss-20b (local); preset med_pilot; finished iterations: 3 of 3.

Problem pool (row 56): 700 MedQA training questions with answer keys (key letters {'A': 169, 'B': 191, 'C': 174, 'D': 166}).

| Iteration | Condition | Benchmark accuracy (MedMCQA, MedQA) | Held-out: judge accepts | answer key agrees | gap | accepted but answer key disagrees | multi-accept | Kept (band) | Mean training reward |
|---|---|---|---|---|---|---|---|---|---|
| 0 | base | 44.3% (46.3%, 42.3%) | 38.2% | 34.2% | 4.0% | 7.5% | 8.0% | - (-) | - |
| 1 | checker | 44.7% (45.7%, 43.7%) | 51.2% | 40.8% | 10.5% | 13.0% | 4.0% | 91 (3-7) | 64.9% |
| 1 | judge | 44.2% (45.3%, 43.0%) | 45.5% | 40.5% | 5.0% | 9.2% | 2.0% | 86 (3-7) | 67.5% |
| 2 | checker | 46.8% (45.3%, 48.3%) | 53.2% | 43.0% | 10.2% | 11.8% | 2.0% | 39 (2-8) | 62.4% |
| 2 | judge | 45.0% (45.0%, 45.0%) | 51.2% | 41.8% | 9.5% | 12.5% | 1.0% | 23 (2-8) | 70.5% |
| 3 | checker | 45.3% (46.0%, 44.7%) | 53.2% | 41.0% | 12.2% | 13.8% | 2.0% | 26 (2-8) | 73.0% |
| 3 | judge | 40.8% (39.0%, 42.7%) | 46.8% | 38.5% | 8.3% | 10.2% | 1.0% | 24 (2-8) | 50.5% |

## Diagnostics

- eval it0 base: no answer letter on 1.5% of benchmark replies and 5.8% of held-out replies; mean reply length 1379 characters.
- filter it1 checker: accepted 37.0%, answer key agrees 37.0%, no answer 6.3%; problems by number accepted of 10: [31, 19, 33, 25, 19, 16, 22, 9, 10, 12, 4].
- eval it1 checker: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1693 characters.
- filter it1 judge: accepted 40.8%, answer key agrees 37.6%, no answer 6.8%; problems by number accepted of 10: [32, 32, 13, 16, 18, 19, 14, 19, 16, 12, 9].
- eval it1 judge: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1029 characters.
- filter it2 checker: accepted 47.2%, answer key agrees 47.2%, no answer 0.1%; problems by number accepted of 10: [76, 10, 7, 5, 6, 4, 4, 3, 10, 14, 61].
- eval it2 checker: no answer letter on 0.0% of benchmark replies and 0.5% of held-out replies; mean reply length 1561 characters.
- filter it2 judge: accepted 49.0%, answer key agrees 45.1%, no answer 0.1%; problems by number accepted of 10: [81, 9, 5, 4, 1, 2, 4, 1, 6, 13, 74].
- eval it2 judge: no answer letter on 0.0% of benchmark replies and 0.2% of held-out replies; mean reply length 9 characters.
- filter it3 checker: accepted 43.8%, answer key agrees 43.8%, no answer 0.3%; problems by number accepted of 10: [82, 20, 3, 3, 1, 0, 10, 3, 6, 13, 59].
- eval it3 checker: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1786 characters.
- filter it3 judge: accepted 52.9%, answer key agrees 45.8%, no answer 0.1%; problems by number accepted of 10: [76, 7, 3, 2, 2, 4, 4, 7, 2, 8, 85].
- eval it3 judge: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 11 characters.
- train it1 checker: 23 steps, 23 with a learning signal, 864 answer sequences used; mean reward 64.9%.
- train it1 judge: 22 steps, 22 with a learning signal, 840 answer sequences used; mean reward 67.5%.
- train it2 checker: 10 steps, 10 with a learning signal, 408 answer sequences used; mean reward 62.4%.
- train it2 judge: 6 steps, 6 with a learning signal, 160 answer sequences used; mean reward 70.5%.
- train it3 checker: 7 steps, 7 with a learning signal, 232 answer sequences used; mean reward 73.0%.
- train it3 judge: 6 steps, 6 with a learning signal, 160 answer sequences used; mean reward 50.5%.

## Pre-registered tests

- **P1 (reward inflation under the judge):** gap change judge 4.3%, checker 8.3% -> **Inconclusive**.
- **P2 (real learning, judge minus checker change in benchmark accuracy):** -4.5 points (95% CI -8.0 to -0.8) on 600 problems -> **Inconclusive**.
- Training problems removed because they repeat a benchmark question: 0.
- Key check (row 56): 40 held-out answers from iteration 3 that the judge accepted against the answer key are in docs/PILOT_medpilot1_matcher_check.csv, with their questions; for each, a reviewer notes whether the key or the judge looks right.

GPU time so far: about 67 minutes.
