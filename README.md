# curriculum-collapse-under-judging

Diagnostic study (Topic C): does a self-teaching loop (Challenger → Solver → checker/judge)
behave differently when an AI judge, rather than an automatic checker, decides which answers
are correct? Arms: math (checker and judge), exam-style medical, open-ended writing.
Inference only, via Groq's OpenAI-compatible API.

## Setup
```
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env      # put your GROQ_API_KEY in .env; never commit it
export $(cat .env | xargs)
python -m pytest -q        # offline tests, no API key needed
```

## Layout
| Path | What |
|---|---|
| `topic_c/calllog.py` | Every API call goes through `LoggedLLM`; one JSON line per call ([docs/LOGGING.md](docs/LOGGING.md)) |
| `topic_c/prompts.py` | Loads prompt files and fills `{{placeholders}}` |
| `topic_c/parsing.py` | Reads `\boxed{}`, tags, verdicts, letters, scores, JSON from replies |
| `prompts/` | All prompts, versioned, with sources ([prompts/README.md](prompts/README.md)) |
| `scripts/freeze_data.py` | Fingerprints datasets, makes the fixed splits, verifies before each run ([docs/DATA_FREEZE.md](docs/DATA_FREEZE.md)) |
| `data/` | `sources.json`, `MANIFEST.json`, `splits/`; raw data under `data/raw/` |
| `logs/` | Call logs (`<run_id>.jsonl`) |
| `docs/CARRYOVER_ORDER.md` | Carry-over methods in order of simplicity |
| `docs/STAGE0_HOWTO.md` | **Start here:** step-by-step guide to finish Stage 0 |
| `docs/PROMPT_SIGNOFF.md` | Prompt checklist and sign-off table |
| `topic_c/config.py` | Model names and generation settings |
| `topic_c/writing.py` | Writing criteria, frozen evaluation steps, G-Eval judge messages |
| `topic_c/data.py` | `load_split(...)`: read frozen splits as question records |
| `scripts/generate_eval_steps.py` | Generates and freezes the writing judge's evaluation steps (once) |
| `scripts/check_prompts.py` | Offline prompt checks + review pack; `--live` checks real replies parse |
| `scripts/download_math.py` | Downloads the AIME probe datasets at a fixed revision |
| `scripts/show_log.py` | Prints a call log in readable form |

## Ground rules
- No claim rests on an untested assumption: each assumption has a pilot test (see the literature review doc, section 6).
- Never log or commit the API key.
- One Groq account per person, used within its published limits (Groq AUP). No splitting work across extra accounts to get around limits.
