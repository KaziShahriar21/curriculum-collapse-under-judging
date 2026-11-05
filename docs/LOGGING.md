# Call log format (decided at Stage 0)

Every model call in the study goes through `topic_c.calllog.LoggedLLM.call()`.
Each call appends **one JSON line** to `logs/<run_id>.jsonl`. Lines are written and
flushed to disk immediately, so a crash loses at most the call in progress.
Nothing is ever edited or deleted in a log file.

## Fields

| Field | Meaning |
|---|---|
| `record_id` | Unique ID of this call (UUID) |
| `run_id` | Name of the run, e.g. `stage1-math-judge`; also the log file name |
| `stage` | Pilot stage, e.g. `stage0`, `stage1`, `main` |
| `timestamp_utc` | When the request was sent (UTC, ISO 8601, ms) |
| `arm` | `math`, `medical`, `writing`, or `calibration` |
| `condition` | `checker`, `judge`, or `none` (e.g. oracle labelling, probe runs) |
| `round` | Loop round number (0 for things outside the loop) |
| `role` | `challenger`, `solver`, `judge`, `oracle`, `second_judge`, `summariser`, `steps_generator`, `other` |
| `item_id` | ID of the problem/task/text this call is about |
| `sample_index` | Which of the repeated samples this is (e.g. 0–9 for the 10 Solver answers) |
| `prompt_id`, `prompt_version` | Which prompt file (in `prompts/`) and version was used |
| `provider`, `base_url` | API provider and endpoint (`groq`, `https://api.groq.com/openai/v1`) |
| `model_requested` | Model name we asked for |
| `model_returned` | Model name the API says it used (should match; check in analysis) |
| `settings` | Generation settings as sent: temperature, top_p, max_tokens, seed, reasoning_effort, … |
| `messages` | The full prompt (system + user messages) exactly as sent |
| `messages_sha256` | Fingerprint of `messages` |
| `request_key` | Fingerprint of model + messages + settings + sample_index, plus the provider for any provider other than Groq (used for the cache; a DeepInfra run never reuses a Groq reply) |
| `response_text` | The model's answer |
| `reasoning_text` | The model's separate reasoning, if the API returns it |
| `finish_reason` | `stop`, `length` (cut off by max_tokens — count these!), … |
| `cut_off` | `true` when `finish_reason` is `length`. Counted per role in each round's summary and in the token report |
| `logprobs` | Token log-probabilities, if requested |
| `usage` | prompt / completion / total tokens |
| `response_id`, `system_fingerprint` | Provider identifiers, for audit |
| `rate_limits` | The provider's rate-limit headers if it sends any (Groq's counters returned with the reply (`x-ratelimit-*`: requests per day, tokens per minute, remaining, reset times); used for A9 |
| `latency_s` | Seconds the successful request took |
| `attempts` | How many tries were needed (retries after rate limits) |
| `error` | `null` if the call succeeded; `empty_response_text` if the model replied with no text (a model output, cached, counts as no answer); otherwise the API error text, starting with `BILLING:` (money or spending limit used up) or `AUTH:` (key refused) when it is one of those. An API error stops a loop run; it is never counted as a wrong answer |
| `cache_hit` | Always `false` in the file (cached answers are returned, not re-logged) |
| `code_version` | Git commit of the code; ends in `-dirty` if there were uncommitted changes |
| `extra` | Anything else worth keeping (e.g. `{"block": 2, "carryover": "last_k"}`) |

The API key is **never** written to the log.

## Rules for the group
1. Never call the API except through `LoggedLLM`.
2. Commit your code before a real run, so `code_version` does not end in `-dirty`.
3. One `run_id` per run; never reuse a `run_id` for a different design.
4. Failed calls are logged with `error` set. Report the failure count per run.
5. If you restart a crashed run with the same `run_id`, finished calls are taken from the log
   (`cache_hit` = true in the returned record) and are not paid for again.
6. Reading logs: `from topic_c.calllog import read_log; recs = read_log("logs/<run_id>.jsonl")`.

## Minimal example
```python
from topic_c.calllog import LoggedLLM
from topic_c.prompts import load_prompt, format_examples

llm = LoggedLLM(run_id="stage1-math-judge", log_dir="logs", min_seconds_between_calls=2.0)
p = load_prompt("math_solver")
msgs = p.render(examples=format_examples([]), problem="What is 17*23?")
rec = llm.call(msgs, "openai/gpt-oss-20b", arm="math", condition="judge", round=1,
               role="solver", item_id="r1-q001", sample_index=0,
               prompt_id=p.prompt_id, prompt_version=p.version, stage="stage1",
               temperature=1.0, max_tokens=4096)
```
