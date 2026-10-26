# Finishing Stage 0: a step-by-step guide

Three jobs are left before Stage 1:

| Job | What it means in plain words | Who | Time | API calls |
|---|---|---|---|---|
| **A. Evaluation steps** | The writing judge needs a short checklist ("evaluation steps") for each scoring criterion. G-Eval has the model write that checklist itself, once. We generate it once and lock it, so the judge uses the same checklist in every round. | 1 person with the Groq key | 10 min | 5 |
| **B. Prompt sign-off** | Two people read every prompt, check that a real model's reply can be read by our code, and record that the group approves this exact version. After that, prompts don't change. | 1 person runs the check; 2 people review | 1–2 hours | about 20 |
| **C. Freeze the datasets** | Record exactly which data files we use (with a fingerprint), choose the probe questions once with a fixed random seed, and lock the files, so every run uses identical questions. | 1 person (can run alongside A and B) | 30–45 min | 0 |

Everything below is typed into **Git Bash**, from the repository folder. Lines starting with `#` are comments and are not typed.
All of Stage 0 uses about 25 API calls on **one** Groq account (don't split calls across accounts; Groq's Acceptable Use Policy forbids that).

---

## 0. One-time setup (each person who runs commands)

```bash
# 1. get the repository and go into it
git clone <your repository URL>
cd curriculum-collapse-under-judging

# 2. make a private Python environment and install the packages
python -m venv .venv
source .venv/Scripts/activate        # on Windows Git Bash (on Mac/Linux: source .venv/bin/activate)
pip install -r requirements.txt

# 3. check that everything works (no API key needed)
python -m pytest -q
```

You should see something like `11 passed`. If you do, the code works on your computer.

**Only the person who makes API calls** also does this:

```bash
cp .env.example .env
# open .env in VS Code and paste the key after GROQ_API_KEY=   (never commit this file)
set -a; source .env; set +a          # loads the key into this Git Bash window
```

You need to run the `source .env` line again every time you open a new Git Bash window.

---

## A. Generate and freeze the evaluation steps (writing judge)

**Why:** G-Eval (one of our mother papers) gives the judge a numbered checklist for each criterion. The checklist is written by the model, once. If we regenerated it every round, the judge's standard could change between rounds, and we couldn't tell a real change in the loop from a change in the checklist.

**Do:**

```bash
python scripts/generate_eval_steps.py
```

You will see one line per criterion, e.g. `OK    Coherence (4 steps, try 1)`. The script:
- asks gpt-oss-20b for 3–4 numbered steps for each of the 5 criteria (Coherence, Fluency, Relevance, Argument strength, Clarity for the reader);
- asks again (up to 3 times) if a reply is not 3–4 numbered steps;
- saves them to `prompts/writing_eval_steps.json` and makes that file read-only;
- logs every call in `logs/stage0-eval-steps.jsonl`.

**Then:** the steps are reviewed as part of job B (they appear in the writing_judge review file). Do **not** edit them by hand. If the group rejects them, write the reason in the decision record and run:

```bash
python scripts/generate_eval_steps.py --force --reason "why the group rejected the first set"
```

**If something goes wrong:**
- `Set the GROQ_API_KEY environment variable` → run the `source .env` line from step 0.
- `Not frozen. No valid steps for: [...]` → look at the replies with `python scripts/show_log.py logs/stage0-eval-steps.jsonl` and tell the group; the prompt may need a small fix.

---

## B. Check the prompts and sign them off

**Why:** the prompts are part of the experiment. If someone fixes a typo in the judge prompt halfway through, the results before and after are no longer comparable. Signing off means: two people checked them, a real model's reply can be read by our code, and this exact version (identified by a fingerprint) is the one used.

### B1. Run the checks (person with the key)

```bash
# offline check: placeholders, judge cannot see answers, review pack (free)
python scripts/check_prompts.py

# live check: sends each prompt once to the model that will use it (about 20 calls)
python scripts/check_prompts.py --live
```

The live check prints a table like:

```
prompt                         model asked           model returned        result  detail
math_judge                     openai/gpt-oss-20b    openai/gpt-oss-20b    PASS    verdict=True
medical_solver                 openai/gpt-oss-20b    openai/gpt-oss-20b    PASS    letter=A
...
```

- **PASS** means our code could read the reply (the `\boxed{}` answer, the `Answer: A` line, the verdict, the JSON, the score...).
- **FAIL** means it couldn't. The `detail` column says what was missing. Common fixes:
  - `reply cut off (max_tokens)` → raise `max_tokens` for that role in `topic_c/config.py`.
  - a missing tag or line → make the format instruction in the prompt clearer.
  - `API error: ... model ...` → the model name in `topic_c/config.py` is wrong; check https://console.groq.com/docs/models.
- "model returned" should match "model asked". If not, tell the group.

After any fix, run both checks again until everything passes. Then commit:

```bash
git add prompts topic_c docs/prompt_review logs/stage0-*.jsonl
git commit -m "Prompts pass offline and live checks"
git push
```

### B2. Review (two people, separately)

1. Open `docs/prompt_review/README.md` (VS Code: right-click → *Open Preview*). It lists every prompt with its fingerprint.
2. For each prompt, open its file and go through the checklist in `docs/PROMPT_SIGNOFF.md`.
3. Read the real replies from the live check:
   ```bash
   python scripts/show_log.py logs/stage0-prompt-check.jsonl
   python scripts/show_log.py logs/stage0-prompt-check.jsonl --prompt math_challenger --full
   ```
4. Write your name, the date and any notes in the table in `docs/PROMPT_SIGNOFF.md`.

### B3. Lock them

When both reviewers have signed every row and the group agrees:

```bash
git add docs/PROMPT_SIGNOFF.md
git commit -m "Prompt sign-off v1"
git tag prompts-v1
git push --tags
```

From now on, a prompt change means a new version (`# version: v2` in the file), a new sign-off row, and an entry in the decision record.

---

## C. Freeze the datasets

### C1. Put the files in place

Create these folders inside the repository (VS Code or Git Bash `mkdir -p`) and put each dataset there:

| Folder | What goes in it | How to get it |
|---|---|---|
| `data/raw/medthink/` | `QA_data.json` (500 questions) | `git clone https://github.com/plusnli/MedThink-Bench` somewhere **outside** the repository, then copy `data/QA_data.json` here |
| `data/raw/math_older/` | AIME 2022–2024 | the download script below |
| `data/raw/math_newer/` | AIME 2025 and AIME 2026 | the download script below |
| `data/raw/persuade/` | PERSUADE 2.0 file(s) you downloaded | copy them here unchanged |
| `data/raw/eli5/` | ELI5 file(s) you downloaded | copy them here unchanged |

**Math (proposed choice; confirm in the group):** older half = AIME 2022–2024 (90 problems, before gpt-oss's June 2024 training cutoff), newer half = AIME 2025 + 2026 (60 problems, after it). Same competition, similar difficulty, so a difference between the halves points to memorisation rather than difficulty. The script downloads them at a fixed revision and records where they came from:

```bash
pip install datasets huggingface_hub
python scripts/download_math.py --by "Your Name"
```

If your group already downloaded different math files, tell the group and use those instead; the steps below still work.

### C2. Record where each other dataset came from

Instead of editing `data/sources.json` by hand, use this command once per dataset (fill in the parts in `<...>`):

```bash
# MedThink-Bench: the version is the commit of your clone
git -C <path to your MedThink-Bench clone> rev-parse HEAD

python scripts/freeze_data.py add-source --key medthink --name "MedThink-Bench" \
  --url https://github.com/plusnli/MedThink-Bench \
  --files data/raw/medthink/QA_data.json \
  --version <the commit printed above> \
  --licence "No licence file in the repository (checked 2026-10-22); do not redistribute" \
  --by "Your Name"

python scripts/freeze_data.py add-source --key persuade --name "PERSUADE 2.0" \
  --url <page you downloaded from> --files data/raw/persuade/<file name> \
  --version <release or date shown on the page> --licence "<licence shown on the page>" --by "Your Name"

python scripts/freeze_data.py add-source --key eli5 --name "ELI5" \
  --url <page you downloaded from> --files data/raw/eli5/<file name> \
  --version <release or date shown on the page> --licence "<licence shown on the page>" --by "Your Name"
```

Note on ELI5: as far as I know the original Hugging Face `eli5` dataset was withdrawn, so copies on other pages vary. Record exactly which copy you used and its licence.

### C3. Fingerprint and lock the raw files

```bash
python scripts/freeze_data.py manifest
```

This writes `data/MANIFEST.json` (each file's size and SHA-256 fingerprint plus the sources) and makes the raw files read-only.

### C4. Choose the probe questions, once

```bash
# medical: 300 seed / 200 probe (split evenly across the 10 domains) + 50 contamination-check questions
python scripts/freeze_data.py split-medthink --file data/raw/medthink/QA_data.json \
  --id-field Index --domain-field QA_Type

# math: 50 older + 50 newer probe questions + 50 contamination-check questions (25 + 25)
python scripts/freeze_data.py split-math \
  --older data/raw/math_older/aimo_validation_aime.jsonl \
  --newer data/raw/math_newer/aime_2025.jsonl data/raw/math_newer/aime_2026.jsonl \
  --older-id-field id --newer-id-field problem_idx
```

The random seed (20261022) is fixed in the script and recorded in every split file. The script refuses to redo a split; that's deliberate.

### C5. Check and commit

```bash
python scripts/freeze_data.py verify      # must print OK
git add data/MANIFEST.json data/sources.json data/splits
git commit -m "Freeze datasets and splits"
git push
```

Raw files are committed only if their licence allows it: `.gitignore` already keeps MedThink-Bench out. The manifest's fingerprint still proves which copy you used. For the CC BY-NC-SA AIME files and the writing datasets, the group decides (sharing for non-commercial research with attribution is allowed by CC BY-NC-SA).

**From now on, run `python scripts/freeze_data.py verify` before every run.** If it ever prints `CHANGED`, stop and find out why before running anything.

---

## When all three are done

Tell the group, and record in the decision record:
- the date and commit of the frozen evaluation steps (A);
- the `prompts-v1` tag (B);
- the commit with the frozen data (C), including the math datasets chosen.

Stage 1 can then start.
