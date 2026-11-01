# Stage 1: short tests (Member A, about 30 minutes, about 20 API calls)

Stage 1 answers three practical questions before we build the main loop:

| Test | Question | Why it matters |
|---|---|---|
| **A9** | How much does Groq's free plan let us use? | Decides whether the whole study fits the free plan, or needs the cheap paid plan or a smaller design |
| **A8** | Does Groq give us the AI's word probabilities? | G-Eval uses them for more precise writing scores. If not, we use the planned fallback (score several times and average) |
| **A18** | Does the official JudgeBench code run with our models? | We use JudgeBench in Stage 3 to measure how reliable our judge is |

All commands are for **Git Bash**, typed one line at a time, in the project folder, with
`(.venv)` showing at the start of the line. If any command shows red error text, stop and
paste it to Claude.

---

## Step 1: Get the new files

Unzip the Stage 1 files Claude sent into `F:\curriculum-collapse-under-judging`
(replace old files), then check everything still works (no API calls):

```bash
python -m pytest -q
```
It should end with `15 passed`.

## Step 2: Tests A9 and A8 (8 API calls, 1-3 minutes)

```bash
python scripts/freeze_data.py verify
python scripts/stage1_smoke.py
```

The first line must say OK (it always comes first from now on). The second prints a line
per call and writes the results to `docs/STAGE1_RESULTS.md`.

**One thing to do by hand:** Groq does not report its *tokens per day* limit automatically.
Open https://console.groq.com/settings/limits in your browser (logged in), find the rows for
`openai/gpt-oss-20b`, `openai/gpt-oss-120b` and `qwen/qwen3.8-27b`, and copy their numbers
(requests per minute, requests per day, tokens per minute, tokens per day) into a new section
at the bottom of `docs/STAGE1_RESULTS.md`. A screenshot sent to Claude also works.

## Step 3: Test A18 - JudgeBench on 5 question pairs (about 10 API calls, 2-10 minutes)

JudgeBench is a separate project, so it goes in its own folder next to ours.

```bash
cd /f
git clone https://github.com/ScalerLab/JudgeBench
cd /f/JudgeBench
git rev-parse HEAD
```
Copy the long code from the last line (the JudgeBench version) into `docs/STAGE1_RESULTS.md`.

Add Groq support to JudgeBench and pick the 5 test pairs:
```bash
python /f/curriculum-collapse-under-judging/scripts/add_groq_to_judgebench.py
python /f/curriculum-collapse-under-judging/scripts/judgebench_smoke_pairs.py
python -m pip install anthropic backoff jinja2 tqdm
```

Load the API key into this window, keep each call inside the free plan's per-minute limit,
and run JudgeBench's own Arena-Hard judge with gpt-oss-20b:
```bash
export GROQ_API_KEY=$(python -c "import sys; sys.path.insert(0, '/f/curriculum-collapse-under-judging'); from topic_c.calllog import _read_env_file; print(_read_env_file('GROQ_API_KEY'))")
export GROQ_MAX_TOKENS=4096
python run_judge.py --judge_name arena_hard --judge_model groq/openai/gpt-oss-20b --pairs data/stage1_smoke5.jsonl
```

It ends with five lines like `mmlu-pro: 50.00%.` and `Overall: 40.00%.`

- **A18 passes if the command finishes and prints the report.** The percentages themselves
  don't matter yet: 5 pairs are far too few to measure anything. That is Stage 3's job.
- If it stops with an error, paste it to Claude.

Keep a record of the run in our project:
```bash
mkdir -p /f/curriculum-collapse-under-judging/logs/stage1-judgebench
cp outputs/*stage1_smoke5* /f/curriculum-collapse-under-judging/logs/stage1-judgebench/
cd /f/curriculum-collapse-under-judging
```

## Step 4: Upload and report

```bash
git add docs/STAGE1_RESULTS.md logs scripts topic_c tests docs
git commit -m "Stage 1 smoke tests: limits, logprobs, JudgeBench"
git push
```

Then paste the contents of `docs/STAGE1_RESULTS.md` and the JudgeBench report to Claude.
From those numbers Claude works out the budget (decision record item 13) and the plan for Stage 2.
