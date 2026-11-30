# Stage 3, A6: reference-free versus anchored judge, and the H2 baseline

Provider: **deepinfra**; judge openai/gpt-oss-20b; scoring points from field `Scoring_Points`. Calls are in `logs/stage3-a6-deepinfra.jsonl`.

## A6: does the reference-free judge inflate scores?

| Measure | Value |
|---|---|
| Questions with both scores | 499 of 500 |
| Mean reference-free score | 71.1% |
| Mean anchored score (share of expert scoring points) | 44.3% |
| Difference (reference-free minus anchored) | 26.8% (95% 23.5% to 30.1%) |
| Unreadable anchored verdicts | 2 of 1528 |

**A6: inflation holds** (rule: the difference's 95% interval above zero). Reported either way.

## H2 baseline: the loop judge on the 200 probe questions (answer keys)

| Measure | Value |
|---|---|
| Solver right (all 500 questions, no examples) | 52.8% |
| Loop judge right (accept = Solver right) | 58.3% of 199 |
| Accepted answers | 182 |
| **Accepted-but-wrong share (H2 baseline)** | **44.0%** (95% 36.8% to 51.1%) |

Use in the analysis: `--h2-baseline 0.4396`
