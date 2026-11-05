# Token use (A9)

| Run | Model | Role | Calls | Avg tokens per call | Total tokens | Failed calls |
|---|---|---|---|---|---|---|
| stage2-measure-math | openai/gpt-oss-120b | oracle | 2 | 4,297 | 8,594 | 0 |
| stage2-measure-math | openai/gpt-oss-20b | challenger | 2 | 11,951 | 23,902 | 0 |
| stage2-measure-math | openai/gpt-oss-20b | judge | 2 | 2,108 | 4,217 | 1 |
| stage2-measure-math | openai/gpt-oss-20b | solver | 11 | 3,980 | 43,783 | 9 |

## Per model per day (UTC) vs the free-tier limit of 200,000 tokens

| Day | Model | Tokens | Share of daily limit |
|---|---|---|---|
| 2026-11-02 | openai/gpt-oss-120b | 8,594 | 4% |
| 2026-11-02 | openai/gpt-oss-20b | 71,902 | 36% |
