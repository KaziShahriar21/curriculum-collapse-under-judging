# Token use and cost (A9)

| Run | Provider | Model | Role | Calls | Avg tokens per call | Total tokens | Est. cost | Cut off | Failed calls |
|---|---|---|---|---|---|---|---|---|---|
| stage2-measure-math-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 1 | 3,357 | 3,357 | $0.0006 | 0 | 0 |
| stage2-measure-math-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 2 | 3,638 | 7,275 | $0.0009 | 0 | 0 |
| stage2-measure-math-deepinfra | deepinfra | openai/gpt-oss-20b | judge | 1 | 2,161 | 2,161 | $0.0002 | 0 | 0 |
| stage2-measure-math-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 10 | 4,391 | 43,909 | $0.0060 | 0 | 0 |
| stage2-measure-medical-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 2 | 924 | 1,849 | $0.0002 | 0 | 2 |
| stage2-measure-medical-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 2 | 7,406 | 14,812 | $0.0017 | 0 | 0 |
| stage2-measure-medical-deepinfra | deepinfra | openai/gpt-oss-20b | judge | 3 | 1,654 | 4,963 | $0.0004 | 0 | 0 |
| stage2-measure-medical-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 20 | 1,015 | 20,294 | $0.0020 | 0 | 0 |

Estimated total: $0.0120 (Groq rows were free-tier calls; their cost is what they would have cost on Groq's paid plan).

## Per provider, model and day (UTC)

| Day | Provider | Model | Tokens | Est. cost |
|---|---|---|---|---|
| 2026-11-05 | deepinfra | openai/gpt-oss-120b | 3,357 | $0.0006 |
| 2026-11-05 | deepinfra | openai/gpt-oss-20b | 53,345 | $0.0071 |
| 2026-11-17 | deepinfra | openai/gpt-oss-20b | 21,915 | $0.0024 |
| 2026-11-23 | deepinfra | openai/gpt-oss-120b | 1,849 | $0.0002 |
| 2026-11-23 | deepinfra | openai/gpt-oss-20b | 18,154 | $0.0017 |
