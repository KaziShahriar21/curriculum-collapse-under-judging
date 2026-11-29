# Token use and cost (A9)

| Run | Provider | Model | Role | Calls | Avg tokens per call | Total tokens | Est. cost | Cut off | Failed calls |
|---|---|---|---|---|---|---|---|---|---|
| stage2-math-checker-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 9 | 2,925 | 26,327 | $0.0043 | 0 | 0 |
| stage2-math-checker-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 12 | 7,408 | 88,892 | $0.0120 | 1 | 0 |
| stage2-math-checker-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 100 | 4,367 | 436,651 | $0.0585 | 19 | 0 |
| stage2-math-judge-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 4 | 2,252 | 9,009 | $0.0015 | 0 | 0 |
| stage2-math-judge-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 6 | 7,451 | 44,708 | $0.0061 | 1 | 0 |
| stage2-math-judge-deepinfra | deepinfra | openai/gpt-oss-20b | judge | 9 | 3,095 | 27,855 | $0.0030 | 3 | 0 |
| stage2-math-judge-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 50 | 4,596 | 229,822 | $0.0311 | 9 | 0 |
| stage2-medical-judge-deepinfra | deepinfra | openai/gpt-oss-120b | oracle | 25 | 795 | 19,870 | $0.0023 | 0 | 0 |
| stage2-medical-judge-deepinfra | deepinfra | openai/gpt-oss-20b | challenger | 26 | 4,265 | 110,896 | $0.0139 | 0 | 0 |
| stage2-medical-judge-deepinfra | deepinfra | openai/gpt-oss-20b | judge | 30 | 1,942 | 58,247 | $0.0051 | 1 | 0 |
| stage2-medical-judge-deepinfra | deepinfra | openai/gpt-oss-20b | solver | 260 | 1,064 | 276,577 | $0.0288 | 0 | 0 |

Estimated total: $0.1667 (Groq rows were free-tier calls; their cost is what they would have cost on Groq's paid plan).

## Per provider, model and day (UTC)

| Day | Provider | Model | Tokens | Est. cost |
|---|---|---|---|---|
| 2026-11-23 | deepinfra | openai/gpt-oss-120b | 55,206 | $0.0081 |
| 2026-11-23 | deepinfra | openai/gpt-oss-20b | 1,273,648 | $0.1586 |
