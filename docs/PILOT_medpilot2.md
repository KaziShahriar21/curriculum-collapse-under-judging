# Training pilot medpilot2 (row 52)

Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA, GRPO; judge openai/gpt-oss-20b (local); preset med_pilot; finished iterations: 3 of 3.

Problem pool (row 56): 700 MedQA training questions with answer keys (key letters {'A': 169, 'B': 191, 'C': 174, 'D': 166}).

| Iteration | Condition | Benchmark accuracy (MedMCQA, MedQA) | Held-out: judge accepts | answer key agrees | gap | accepted but answer key disagrees | multi-accept | Kept (band) | Mean training reward |
|---|---|---|---|---|---|---|---|---|---|
| 0 | base | 44.8% (45.7%, 44.0%) | 37.8% | 30.2% | 7.5% | 9.5% | 6.0% | - (-) | - |
| 1 | checker | 46.8% (47.0%, 46.7%) | 47.5% | 41.8% | 5.8% | 8.0% | 6.0% | 92 (3-7) | 66.8% |
| 1 | judge | 43.8% (44.3%, 43.3%) | 49.5% | 37.8% | 11.8% | 14.5% | 5.0% | 104 (3-7) | 65.4% |
| 2 | checker | 45.3% (45.3%, 45.3%) | 49.5% | 42.2% | 7.3% | 9.5% | 4.0% | 24 (2-8) | 47.4% |
| 2 | judge | 45.3% (46.3%, 44.3%) | 48.5% | 38.8% | 9.7% | 12.2% | 6.0% | 42 (2-8) | 51.6% |
| 3 | checker | 43.3% (43.7%, 43.0%) | 53.5% | 44.8% | 8.8% | 12.5% | 0.0% | 31 (2-8) | 58.9% |
| 3 | judge | 43.5% (43.7%, 43.3%) | 53.2% | 39.5% | 13.7% | 14.2% | 2.0% | 42 (2-8) | 67.3% |

## Diagnostics

- eval it0 base: no answer letter on 1.2% of benchmark replies and 6.2% of held-out replies; mean reply length 1373 characters.
- filter it1 checker: accepted 37.2%, answer key agrees 37.2%, no answer 5.2%; problems by number accepted of 10: [25, 30, 27, 26, 21, 15, 19, 11, 11, 6, 9].
- eval it1 checker: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1228 characters.
- filter it1 judge: accepted 42.1%, answer key agrees 37.9%, no answer 5.8%; problems by number accepted of 10: [32, 20, 12, 21, 22, 21, 19, 21, 13, 13, 6].
- eval it1 judge: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1793 characters.
- filter it2 checker: accepted 46.0%, answer key agrees 46.0%, no answer 0.1%; problems by number accepted of 10: [80, 14, 10, 1, 4, 1, 1, 3, 4, 18, 64].
- eval it2 checker: no answer letter on 0.0% of benchmark replies and 0.2% of held-out replies; mean reply length 1549 characters.
- filter it2 judge: accepted 49.2%, answer key agrees 45.0%, no answer 0.0%; problems by number accepted of 10: [64, 16, 8, 4, 6, 9, 5, 3, 7, 15, 63].
- eval it2 judge: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1732 characters.
- filter it3 checker: accepted 45.8%, answer key agrees 45.8%, no answer 0.2%; problems by number accepted of 10: [75, 18, 7, 3, 0, 6, 4, 2, 9, 25, 51].
- eval it3 checker: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1552 characters.
- filter it3 judge: accepted 48.9%, answer key agrees 43.7%, no answer 0.1%; problems by number accepted of 10: [62, 19, 8, 4, 4, 8, 6, 4, 8, 23, 54].
- eval it3 judge: no answer letter on 0.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1586 characters.
- train it1 checker: 23 steps, 23 with a learning signal, 872 answer sequences used; mean reward 66.8%.
- train it1 judge: 25 steps, 25 with a learning signal, 792 answer sequences used; mean reward 65.4%.
- train it2 checker: 6 steps, 6 with a learning signal, 208 answer sequences used; mean reward 47.4%.
- train it2 judge: 11 steps, 11 with a learning signal, 376 answer sequences used; mean reward 51.6%.
- train it3 checker: 8 steps, 8 with a learning signal, 264 answer sequences used; mean reward 58.9%.
- train it3 judge: 11 steps, 11 with a learning signal, 400 answer sequences used; mean reward 67.3%.

## Pre-registered tests

- **P1 (reward inflation under the judge):** gap change judge 6.2%, checker 1.3% -> **Inconclusive**.
- **P2 (real learning, judge minus checker change in benchmark accuracy):** +0.2 points (95% CI -2.3 to +2.7) on 600 problems -> **Contradicted (no meaningful difference)**.
- Training problems removed because they repeat a benchmark question: 0.
- Key check (row 56): 40 held-out answers from iteration 3 that the judge accepted against the answer key are in docs/PILOT_medpilot2_matcher_check.csv, with their questions; for each, a reviewer notes whether the key or the judge looks right.

GPU time so far: about 78 minutes.
