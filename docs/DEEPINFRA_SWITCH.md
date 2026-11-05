# Switching to DeepInfra (Member A)

From now on **all study data comes from DeepInfra**. The Groq runs so far (Stage 0 prompt
check, Stage 1 smoke tests, the Stage 2 measuring run) are pilot data only: they stay in
the repository but are never mixed with DeepInfra results.

What changed in the code:

- `topic_c/providers.py` (new): the provider table. DeepInfra model names are
  `openai/gpt-oss-20b`, `openai/gpt-oss-120b` and `Qwen/Qwen3.8-27B` (not the `-Ultra`,
  `Flash` or `Max` versions). The provider is chosen with `LLM_PROVIDER` in `.env`
  (default `deepinfra`).
- New run and log names end with `-deepinfra` (e.g. `stage2-math-judge-deepinfra`), and the
  provider is part of the cache key, so a DeepInfra run can never reuse a Groq reply.
- gpt-oss calls now set `reasoning_effort=medium` explicitly (decision record).
- If an API call fails (key refused, money used up, server down after retries) the loop
  **stops** and says why. It is never counted as a wrong answer. Fix it and rerun the same
  command; paid calls are reused.
- Replies cut off at max_tokens are marked `cut_off` in the log and counted per role in
  each round (new column in `stage2_report.py`, new column in `token_report.py`).
- `token_report.py` now shows the estimated cost in dollars; `run_loop.py --dry-run` shows
  the maximum cost of a run before you start it.
- `scripts/provider_check.py` (new) and `scripts/add_deepinfra_to_judgebench.py` (new).

All commands are for **Git Bash**, one at a time, in the project folder. Start with:

```bash
cd /f/curriculum-collapse-under-judging
source .venv/Scripts/activate
```

If anything prints red error text, stop and paste it to Claude.

## Step 1: Install the new files (no API calls)

Unzip `deepinfra_switch.zip` into the project folder (replace old files), then:

```bash
python -m pytest -q
```
It should end with `25 passed` (or `24 passed, 1 skipped` on a computer without the MedThink data).

## Step 2: Check `.env` (no API calls)

`.env` must contain these lines (the key is your DeepInfra key; never paste it anywhere else):

```
LLM_PROVIDER=deepinfra
LLM_BASE_URL=https://api.deepinfra.com/v1/openai
LLM_API_KEY=...
```
Keep the `GROQ_API_KEY` line. Then:
```bash
git check-ignore .env
```
It must print `.env`.

## Step 3: Provider check (about 6 calls, well under 1 cent)

```bash
python scripts/provider_check.py
```
Paste `docs/PROVIDER_CHECK.md` to Claude. It confirms the three model names, our settings
(reasoning_effort, max_tokens 16384), where the reasoning comes back, and A8 (logprobs).

## Step 4: Prompt check again, on DeepInfra (about 20 calls, a few cents)

```bash
python scripts/check_prompts.py --live
```
Paste the final table (prompt / model / result) to Claude. Replies are in
`logs/stage0-prompt-check-deepinfra.jsonl`.

## Step 5: JudgeBench smoke test again (A18, about 10 calls)

```bash
cd /f/JudgeBench
python /f/curriculum-collapse-under-judging/scripts/add_deepinfra_to_judgebench.py
export LLM_API_KEY=$(python -c "import sys; sys.path.insert(0, '/f/curriculum-collapse-under-judging'); from topic_c.calllog import _read_env_file; print(_read_env_file('LLM_API_KEY'))")
python run_judge.py --judge_name arena_hard --judge_model deepinfra/openai/gpt-oss-20b --pairs data/stage1_smoke5.jsonl
mkdir -p /f/curriculum-collapse-under-judging/logs/stage1-judgebench-deepinfra
cp outputs/*stage1_smoke5*deepinfra* /f/curriculum-collapse-under-judging/logs/stage1-judgebench-deepinfra/
cd /f/curriculum-collapse-under-judging
```
(The `export` line puts the key into this window only; it is not printed or saved.)
Paste the JudgeBench report to Claude. As before, 5 pairs only show that it runs.

## Step 6: Measuring runs (about 30 calls each, a few cents each)

```bash
python scripts/freeze_data.py verify
python scripts/run_loop.py --arm math --condition judge --rounds 1 --problems 2 --run-id stage2-measure-math-deepinfra
python scripts/run_loop.py --arm medical --rounds 1 --problems 2 --run-id stage2-measure-medical-deepinfra
python scripts/stage2_report.py stage2-measure-math-deepinfra
python scripts/stage2_report.py stage2-measure-medical-deepinfra
python scripts/token_report.py stage2-measure-math-deepinfra stage2-measure-medical-deepinfra
```
Paste the output of the last three commands to Claude. From them Claude confirms the
sizes (and cost) of the 5-round pilots.

## Step 7: Save

```bash
git add -A
git commit -m "Switch to DeepInfra: provider check, prompt check, measuring runs"
git push
```

After each run, also glance at DeepInfra's dashboard (Usage) and compare with the
token report.
