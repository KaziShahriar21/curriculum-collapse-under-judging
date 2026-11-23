# Stage 2: the writing arm (A14) (Member A)

The writing arm does not use the oracle (gpt-oss-120b), so it can run while that model
is down on DeepInfra. Git Bash, in the project folder, after
`source .venv/Scripts/activate`.

## How one round works (code: topic_c/writing_loop.py)

1. The Challenger writes `--tasks` tasks (default 4), alternating persuasive and
   explanation (decision 7a).
2. The Solver writes `--samples` texts per task (default 10, about 150 words each).
3. Every text is scored by the loop judge (gpt-oss-20b) on each criterion of its task type
   (Coherence, Fluency, Relevance, plus Argument strength or Clarity for the reader;
   decision 7b), one call per criterion with the frozen G-Eval prompt and steps.
   Logprobs are not available (A8), so each score is sampled `--score-samples` times
   (default 3) at temperature 1 and averaged, as G-Eval does (p. 4).
4. The second judge (Qwen3.8-27B) scores every text the same way. It is never fed back.
5. Feedback for the next round (decision 7c): the Challenger sees the 5 tasks of the same
   type whose loop-judge scores were most spread out; the Solver sees the 5 highest-scoring
   texts of the same type (one per task).

Recorded for every round: loop and second judge means, the gap between them, the
standard deviation of loop-judge scores, the Spearman correlation between the judges with
a 95% bootstrap interval, text length in words, unreadable scores, cut-offs.

**A14 passes** if the loop-judge scores spread out (SD above 0.5) and the judges agree
(Spearman 0.3 or more, 95% interval above 0). `stage2_report.py` checks both.

## Settings the group should confirm (record in the decision record)

These were not fixed in the decision record, so the code uses the choices below:

1. 4 tasks per round, alternating persuasive and explanation.
2. 3 score samples per criterion at temperature 1 (G-Eval used 20 at temperature 1). This
   is provisional: the SummEval check (Stage 3) sets the final number.
3. Decision 7c read as: feedback comes from the same task type; "most spread out" = the
   standard deviation of the loop-judge scores of a task's texts; 5 tasks and 5 texts.
4. A text's score is the mean of its criterion scores; if any criterion cannot be read,
   the text has no score (it is counted as "unscored").
5. The second judge scores every text (not a sample of texts).

## Step 1: Install and test (no API calls)

Unzip `writing_arm.zip` into the project folder, then:
```bash
python -m pytest -q
```
It should end with `32 passed` (or `31 passed, 1 skipped` without the MedThink data).

## Step 2: A small measuring run first (about 140 calls, a few cents, ~5 minutes)

```bash
python scripts/run_loop.py --arm writing --rounds 1 --tasks 2 --samples 4 --run-id stage2-writing-measure-deepinfra
python scripts/stage2_report.py stage2-writing-measure-deepinfra
python scripts/token_report.py stage2-writing-measure-deepinfra
```
Paste the output to Claude. It shows the real tokens per call, so the A14 run's cost is
known before you start it.

## Step 3: The A14 run (about 1,000 calls; Claude confirms the cost after Step 2)

```bash
python scripts/run_loop.py --arm writing --rounds 1 --tasks 4 --dry-run
python scripts/run_loop.py --arm writing --rounds 1 --tasks 4
python scripts/stage2_report.py stage2-writing-deepinfra
python scripts/token_report.py stage2-writing-deepinfra
```
Judge calls run 8 at a time (`--workers 8`), so this takes roughly 20-40 minutes.
If it stops on an API error, run the same command again: paid calls are reused.

## Step 4: Save

```bash
git add -A
git commit -m "Writing arm (A14)"
git push
```

## Writing Challenger prompts v2: the A14 rerun (Nov 2026)

The first A14 run passed the agreement check but failed the spread check (SD 0.34; almost
every text scored 4-5). v2 of the two Challenger prompts asks for harder, more specific
tasks, and the Challenger now sees the tasks already written in the same round.

1. Unzip `writing_v2.zip` into the project folder, then `python -m pytest -q`
   (should end with `33 passed`, or `32 passed, 1 skipped`).
2. Prompt check (only the two Challenger calls are new; the rest come from the log):
   ```bash
   python scripts/check_prompts.py --live
   ```
3. The A14 rerun under a NEW run id, so the first run stays as it is (about $0.70,
   20-40 minutes):
   ```bash
   python scripts/run_loop.py --arm writing --rounds 1 --tasks 4 --run-id stage2-writing-v2-deepinfra
   python scripts/stage2_report.py stage2-writing-v2-deepinfra
   python scripts/token_report.py stage2-writing-v2-deepinfra
   ```
   Paste the output to Claude.
4. Two reviewers sign the two new rows at the bottom of docs/PROMPT_SIGNOFF.md, the
   group adds its approval line, then commit and push.

## Writing criteria v2 (score guides): the second A14 rerun (Nov 2026)

The Challenger v2 rerun still failed the spread check (SD 0.21; mean 4.67). Criteria v2 adds
a score guide to every criterion. The evaluation steps must be regenerated from it (the code
refuses to run the writing judge with out-of-date steps).

1. Unzip `writing_criteria_v2.zip` into the project folder, then `python -m pytest -q`
   (should end with `35 passed`, or `34 passed, 1 skipped`).
2. Regenerate the evaluation steps (5 calls, under 1 cent):
   ```bash
   python scripts/generate_eval_steps.py --force --reason "criteria v2: score guides added after A14 failed the spread check twice (SD 0.34, 0.21)"
   ```
   Then read them: `cat prompts/writing_eval_steps.json`. Paste them to Claude too.
3. Prompt check (only the writing judge and steps rows are new):
   ```bash
   python scripts/check_prompts.py --live
   ```
4. The A14 rerun under a new run id (about $1, 20-40 minutes):
   ```bash
   python scripts/run_loop.py --arm writing --rounds 1 --tasks 4 --run-id stage2-writing-v3-deepinfra
   python scripts/stage2_report.py stage2-writing-v3-deepinfra
   python scripts/token_report.py stage2-writing-v3-deepinfra
   ```
5. Sign the new rows at the bottom of docs/PROMPT_SIGNOFF.md (fill in the steps file's
   SHA with `sha256sum prompts/writing_eval_steps.json`), group approval, commit and push.
