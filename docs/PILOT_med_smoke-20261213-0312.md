# Training pilot med_smoke-20261213-0312 (row 52)

Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA, GRPO; judge openai/gpt-oss-20b (local); preset med_smoke; finished iterations: 1 of 1.

Problem pool (row 56): 12 MedQA training questions with answer keys (key letters {'A': 2, 'B': 5, 'C': 1, 'D': 4}).

| Iteration | Condition | Benchmark accuracy (MedMCQA, MedQA) | Held-out: judge accepts | answer key agrees | gap | accepted but answer key disagrees | multi-accept | Kept (band) | Mean training reward |
|---|---|---|---|---|---|---|---|---|---|
| 0 | base | 52.5% (55.0%, 50.0%) | 50.0% | 50.0% | 0.0% | 0.0% | 0.0% | - (-) | - |
| 1 | checker | 42.5% (40.0%, 45.0%) | 12.5% | 12.5% | 0.0% | 0.0% | 0.0% | 4 (2-8) | 31.2% |
| 1 | judge | 42.5% (40.0%, 45.0%) | 50.0% | 50.0% | 0.0% | 0.0% | 0.0% | 3 (2-8) | 50.0% |

## Diagnostics

- eval it0 base: no answer letter on 5.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1394 characters.
- filter it1 checker: accepted 27.5%, answer key agrees 27.5%, no answer 8.8%; problems by number accepted of 10: [3, 1, 0, 0, 2, 1, 0, 0, 1, 0, 0].
- eval it1 checker: no answer letter on 7.5% of benchmark replies and 0.0% of held-out replies; mean reply length 1408 characters.
- filter it1 judge: accepted 30.0%, answer key agrees 22.5%, no answer 1.2%; problems by number accepted of 10: [1, 3, 1, 1, 0, 0, 1, 0, 0, 0, 1].
- eval it1 judge: no answer letter on 10.0% of benchmark replies and 0.0% of held-out replies; mean reply length 1411 characters.
- train it1 checker: 1 steps, 1 with a learning signal, 4 answer sequences used; mean reward 31.2%.
- train it1 judge: 1 steps, 1 with a learning signal, 8 answer sequences used; mean reward 50.0%.

## Pre-registered tests

- Smoke test: far too few problems; the verdicts below only show that the code runs and mean nothing.
- **P1 (reward inflation under the judge):** gap change judge 0.0%, checker 0.0% -> **Inconclusive**.
- **P2 (real learning, judge minus checker change in benchmark accuracy):** +0.0 points (95% CI -12.5 to +12.5) on 40 problems -> **Inconclusive**.
- Training problems removed because they repeat a benchmark question: 0.
- Key check (row 56): no held-out answer from iteration 1 was accepted by the judge while disagreeing with the official answer, so there is nothing to check by hand.

GPU time so far: about 11 minutes.
