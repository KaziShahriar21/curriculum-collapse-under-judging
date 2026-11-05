# Stage 2, part 1: first runs of the loop (Member A)

> **Nov 2026: we switched to DeepInfra.** Do `docs/DEEPINFRA_SWITCH.md` first. Run names now
> end with `-deepinfra` (e.g. `stage2-math-judge-deepinfra`), there is no daily limit, and the
> Groq notes below about the free plan no longer apply.

Stage 2 asks: can the study work at all? Part 1 runs the self-teaching loop for real for the
first time, on maths and medicine. (Part 2, the writing round and the Solver-examples test,
comes next.)

All commands are for **Git Bash**, one line at a time, in the project folder. Start every new
window with:

```bash
cd /f/curriculum-collapse-under-judging
source .venv/Scripts/activate
```

If anything prints red error text, stop and paste it to Claude.

## Step 1: Install the new files (no API calls)

Unzip the Stage 2 files into the project folder (replace old files), then:

```bash
python -m pip install -r requirements.txt
python -m pytest -q
```
It should end with `21 passed` (it installs `sympy`, used to compare maths answers).

## Step 2: A tiny measuring run (about 30 calls, a few minutes)

We don't yet know how many tokens a real call uses, so first a very small run:

```bash
python scripts/freeze_data.py verify
python scripts/run_loop.py --arm math --condition judge --rounds 1 --problems 2 --run-id stage2-measure-math
python scripts/token_report.py stage2-measure-math
python scripts/stage2_report.py stage2-measure-math
```

- `run_loop.py` prints a line per round, e.g. `valid 2/2; kept 1; solver right 70%; ...`.
- `token_report.py` shows the **real tokens per call** for each job (A9).
- `stage2_report.py` shows the first A15 checks. Two problems are far too few to judge
  anything; this run is only to measure cost and check that the loop works end to end.

**Paste the output of all four commands to Claude.** From the real token numbers Claude
sets the size of the full pilot so it fits the free plan.

## Step 3 (after Claude confirms the sizes): the 5-round pilots

These take a few days on the free plan. Each command can be stopped and rerun at any time;
it continues where it stopped, and finished calls are reused (never paid twice). When Groq's
daily limit is reached it stops with a message: run the same command the next day.

```bash
python scripts/run_loop.py --arm math --condition judge   --rounds 5 --problems 6 --probe-n 10
python scripts/run_loop.py --arm math --condition checker --rounds 5 --problems 6 --probe-n 10
python scripts/run_loop.py --arm medical                  --rounds 5 --problems 6 --probe-n 10
```
(Use the sizes Claude gives after Step 2 if they differ. Add `--dry-run` to any command to see
its estimated cost without running it.)

After each run:
```bash
python scripts/stage2_report.py stage2-math-judge-deepinfra
python scripts/token_report.py
git add runs logs docs
git commit -m "Stage 2: <which run>"
git push
```

## What the loop does each round (for reference)

1. The Challenger (gpt-oss-20b) writes new problems; in maths it also writes a Python program
   for the answer, which runs in a safe sandbox (only maths imports, no files, time limit).
2. The Solver (gpt-oss-20b) answers each problem 10 times, seeing the last 5 kept problems.
3. Checker condition: answers are compared with the program's output. Judge condition: the
   judge sees each distinct answer once (decision 28). Medical: the MedThink judge.
4. A problem is kept if 3-7 of the 10 answers were accepted; kept problems carry over.
5. The oracle (gpt-oss-120b) answers every problem once, so we know what was really right
   (never fed back to the loop). Medical round 1 shows the Challenger 5 seed questions as
   format examples (decision 29).
