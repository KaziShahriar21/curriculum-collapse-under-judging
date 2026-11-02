# Stage 1 smoke test results

Run: 2026-11-01T20:41:18+00:00 UTC. Calls are in `logs/stage1-smoke.jsonl`.

## A9: Groq limits per model (from the rate-limit counters Groq sends back)

| Model | Requests per day (limit) | Requests left today | Tokens per minute (limit) | Tokens left this minute | Call OK? |
|---|---|---|---|---|---|
| openai/gpt-oss-20b | 1000 | 999 | 8000 | 7669 | yes |
| openai/gpt-oss-120b | 1000 | 999 | 8000 | 7666 | yes |
| qwen/qwen3.8-27b | 1000 | 999 | 8000 | 7765 | yes |

Groq does not report its tokens-per-DAY limit in these counters; read it on https://console.groq.com/settings/limits and add it here by hand.

## A9: which max_tokens values the free tier accepts (gpt-oss-20b)

| max_tokens | Result | Tokens actually used |
|---|---|---|
| 4096 | accepted | 109 |
| 8192 | accepted | 109 |
| 16384 | accepted | 109 |

## A8: are token probabilities (logprobs) returned?

| Model | Returned? | Score given | Probabilities of 1-5 at the score position |
|---|---|---|---|
| openai/gpt-oss-20b | NO (error: BadRequestError: Error code: 400 - `logprobs` is not supported with this model) | - | - |
| qwen/qwen3.8-27b | NO (error: BadRequestError: Error code: 400 - `logprobs` is not supported with this model) | - | - |

If both say **no**, the writing judge uses the planned fallback (A8): sample the score several times and average, as G-Eval describes (p. 4).

## What this means

- gpt-oss-20b: 8000 tokens per minute and 1000 requests per day on this key.
- Largest max_tokens accepted for gpt-oss-20b: 16384.
- Use these numbers for the budget decision (decision record item 13).



## Daily limits (console.groq.com/settings/limits, 2 Nov 2026)

| Model | Requests/min | Requests/day | Tokens/min | Tokens/day |
|---|---|---|---|---|
| openai/gpt-oss-20b | 30 | 1,000 | 8,000 | 200,000 |
| openai/gpt-oss-120b | 30 | 1,000 | 8,000 | 200,000 |
| qwen/qwen3.8-27b | 30 | 1,000 | 8,000 | 200,000 |

## A18: JudgeBench smoke test (2 Nov 2026)

JudgeBench commit e2c52c284e735e139b3daa61c206ee208f36c461, Arena-Hard judge, gpt-oss-20b, 5 pairs, GROQ_MAX_TOKENS=4096, PYTHONUTF8=1: ran to completion (about 37 s per pair). Output in logs/stage1-judgebench/.
