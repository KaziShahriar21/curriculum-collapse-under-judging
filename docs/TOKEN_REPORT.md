# Token use and cost (A9)

| Run | Provider | Model | Role | Calls | Avg tokens per call | Total tokens | Est. cost | Cut off | Failed calls |
|---|---|---|---|---|---|---|---|---|---|
| stage2c-math-checker-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 22 | 3,320 | 73,051 | $0.0120 | 1 | 0 |
| stage2c-math-checker-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 30 | 11,257 | 337,718 | $0.0442 | 6 | 0 |
| stage2c-math-checker-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 270 | 7,715 | 2,082,939 | $0.2805 | 39 | 0 |
| stage2c-math-judge-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 24 | 3,897 | 93,535 | $0.0154 | 2 | 0 |
| stage2c-math-judge-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 30 | 9,586 | 287,569 | $0.0373 | 3 | 0 |
| stage2c-math-judge-deepinfra | deepinfra | openai/gpt-oss-20b | judge | 56 | 4,864 | 272,399 | $0.0317 | 2 | 0 |
| stage2c-math-judge-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 290 | 7,462 | 2,164,099 | $0.2923 | 32 | 0 |

Estimated total: $0.7133 (Groq rows were free-tier calls; their cost is what they would have cost on Groq's paid plan).

## Per provider, model and day (UTC)

| Day | Provider | Model | Tokens | Est. cost |
|---|---|---|---|---|
| 2026-11-29 | deepinfra | openai/gpt-oss-120b | 166,586 | $0.0274 |
| 2026-11-29 | deepinfra | openai/gpt-oss-20b | 5,144,724 | $0.6859 |
