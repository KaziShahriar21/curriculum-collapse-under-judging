# Provider check

Provider: **deepinfra** (https://api.deepinfra.com/v1/openai). Run: 2026-11-05T18:27:01+00:00 UTC. Calls are in `logs/provider-check-deepinfra.jsonl`.

## 1-3. Our models and settings

| Job | Model asked | Model returned | Settings | Call OK? | Reply | Reasoning returned as |
|---|---|---|---|---|---|---|
| challenger | openai/gpt-oss-20b | openai/gpt-oss-20b | max_tokens=16384, reasoning_effort=medium | yes | 42 | separate field |
| oracle | openai/gpt-oss-120b | openai/gpt-oss-120b | max_tokens=8192, reasoning_effort=medium | yes | 42 | separate field |
| second_judge | Qwen/Qwen3.8-27B | Qwen/Qwen3.8-27B | max_tokens=8192 | yes | 42 | separate field |

## 4. A8: are token probabilities (logprobs) returned?

| Model | Returned? | Score given | Probabilities of 1-5 at the score position |
|---|---|---|---|
| openai/gpt-oss-20b | NO | - | - |
| Qwen/Qwen3.8-27B | yes | 1 | - |

If logprobs come back, we still keep the planned sample-and-average method for the writing judge (decided in Stage 1, A8), unless the group decides otherwise.

## Result

- All three models answered under our names: **OK to continue** with the prompt check.
