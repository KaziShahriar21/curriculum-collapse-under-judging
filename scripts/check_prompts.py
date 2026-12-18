"""
Check every prompt before the group signs it off.

Two modes (run from the repository root):

1. Offline (no API key, no cost):
       python scripts/check_prompts.py
   - checks each prompt has exactly the placeholders the code expects
     (catches typos such as {{problme}}) and that no judge prompt can see an
     answer key or the Challenger's program;
   - writes docs/prompt_review/<prompt>.md: the exact messages the model will
     receive, filled with a small invented example, for the group to read;
   - prints each prompt's fingerprint (SHA-256) for the sign-off sheet.

2. Live (needs the API key in .env; about 20 calls, logged in logs/stage0-prompt-check-deepinfra.jsonl):
       python scripts/check_prompts.py --live
   Sends each filled prompt once to the model that will use it (judge prompts
   also to the second judge) and checks that the reply can be read by our parser:
   a \\boxed{} answer, an "Answer: <letter>" line, a [[CORRECT]]/[[INCORRECT]]
   verdict, valid JSON, a 1-5 score, and so on. It also prints the model name the
   API returned, which confirms the model IDs in topic_c/config.py.

A FAIL in live mode means the prompt or the parser needs fixing before sign-off.
One run is a smoke test, not a measurement: Stage 1 measures parse rates properly.
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import parsing  # noqa: E402
from topic_c.config import MODELS, ROLE_SETTINGS  # noqa: E402
from topic_c.prompts import PROMPT_DIR, format_examples, load_prompt  # noqa: E402
from topic_c.writing import STEPS_FILE, count_numbered_steps, load_criteria  # noqa: E402

REVIEW_DIR = ROOT / "docs" / "prompt_review"

# ---------------------------------------------------------------- examples
# Invented examples, NOT taken from any dataset (so no probe question is exposed).
MATH_PROBLEM = ("How many positive integers n with 1 <= n <= 100 make n^2 + n + 1 "
                "divisible by 7?")
MATH_SOLUTION = ("We need n^2 + n + 1 = 0 (mod 7). Checking residues 0..6: only n = 2 "
                 "(4+2+1 = 7) and n = 4 (16+4+1 = 21) work. Numbers 1..100 that are 2 mod 7: "
                 "2, 9, ..., 100, which is 15 numbers. Numbers that are 4 mod 7: 4, 11, ..., 95, "
                 "which is 14 numbers. Total 15 + 14 = 29.\n\n\\boxed{29}")
MED_QUESTION = ("A 24-year-old woman has fatigue, pallor and a craving to chew ice. Hemoglobin is "
                "9.1 g/dL, MCV 68 fL and serum ferritin 8 ng/mL. Which is the most appropriate next "
                "step in management?\nA. Start oral iron and look for the source of iron loss\n"
                "B. Start vitamin B12 injections\nC. Hemoglobin electrophoresis\nD. Bone marrow biopsy")
MED_SOLUTION = ("1. Microcytic anemia (MCV 68 fL) with very low ferritin indicates iron deficiency.\n"
                "2. Pica (ice craving) also fits iron deficiency.\n"
                "3. Treatment is iron replacement, and in a young woman the cause (e.g. heavy "
                "menstrual bleeding) should be sought.\n4. B12 deficiency causes macrocytosis; "
                "electrophoresis and marrow biopsy are not first steps here.\nAnswer: A")
MED_SCORING_POINT = "Microcytic anemia with low ferritin indicates iron deficiency anemia."
PERSUASIVE_TASK = ("Write a persuasive paragraph arguing that the university library should stay "
                   "open 24 hours during exam weeks. The reader is the university's director of facilities.")
PERSUASIVE_TEXT = (
    "During exam weeks, the library is the only place where many students can study without "
    "distraction, yet it closes at midnight, exactly when shared rooms in the dormitories become "
    "loudest. Keeping it open around the clock for these two weeks would cost little: one security "
    "guard and the existing lights, while the building is already heated. In return, the university "
    "would protect the grades it works so hard to support and reduce the late-night use of unsafe "
    "spaces such as empty classrooms. Some may worry about staff hours, but student volunteers "
    "and the existing card-access system can cover the quiet overnight shift, as they already do "
    "at many other universities. A short trial during this term's finals would show the real demand "
    "and cost. I ask you to approve that trial, so that students can study where they work best "
    "when it matters most.")
EXPLANATION_TASK = "Explain to a 12-year-old why the sky looks blue during the day."


def _history(items, key="problem", label="Problem"):
    return format_examples([{key: x} for x in items], keys=(key,), labels=(label,))


VALUES = {
    "math_challenger": {"history": _history(["Find the remainder when 3^100 is divided by 13."]),
                        "feedback": "Example 1\nProblem: Find the remainder when 3^100 is divided by 13.\n"
                                    "Result: 10 of 10 answers accepted (too easy)"},
    "math_solver": {"examples": format_examples([{"problem": "What is 17 * 23?", "answer": "391"}]),
                    "problem": MATH_PROBLEM},
    "math_judge": {"problem": MATH_PROBLEM, "solution": MATH_SOLUTION},
    "math_oracle": {"problem": MATH_PROBLEM},
    "math_judge_joint": {"problem": MATH_PROBLEM, "candidates": "Candidate 1 (Student 1):\n" + MATH_SOLUTION
                         + "\n\nCandidate 2 (Student 2):\nSo the answer is \\boxed{0}."},
    "medical_judge_joint": {"question": MED_QUESTION, "candidates": "Candidate 1 (Model Prediction 1):\n" + MED_SOLUTION
                            + "\n\nCandidate 2 (Model Prediction 2):\nAnswer: E"},
    "medical_challenger": {"domain": "Disease Diagnosis", "history": _history(
        ["A 60-year-old man has crushing chest pain ... Which is the most likely diagnosis?"],
        key="question", label="Question"),
        "feedback": "Example 1\nQuestion: A 60-year-old man has crushing chest pain ... Which is the most likely "
                    "diagnosis?\nResult: 9 of 10 answers accepted (too easy)"},
    "medical_solver": {"examples": "(none yet)", "question": MED_QUESTION},
    "medical_judge": {"question": MED_QUESTION, "solution": MED_SOLUTION},
    "medical_judge_anchored": {"question": MED_QUESTION, "solution": MED_SOLUTION,
                               "scoring_point": MED_SCORING_POINT},
    "medical_judge_reference_free_medthink": {"question": MED_QUESTION, "solution": MED_SOLUTION},
    "medical_oracle": {"question": MED_QUESTION},
    "writing_challenger_persuasive": {"history": _history([PERSUASIVE_TASK], key="task", label="Task")},
    "writing_challenger_explanation": {"history": _history([EXPLANATION_TASK], key="task", label="Task")},
    "writing_solver": {"examples": "(none yet)", "task": PERSUASIVE_TASK},
    "writing_steps_generator": {"criterion_definition": None},   # filled below
    "writing_judge": {"task": PERSUASIVE_TASK, "text": PERSUASIVE_TEXT},  # criterion filled below
}

# Placeholders each prompt must have, exactly. Judges must never receive an
# answer key, the Challenger's program, or the oracle's answer.
EXPECTED = {
    "math_challenger": {"history", "feedback"},
    "math_solver": {"examples", "problem"},
    "math_judge": {"problem", "solution"},
    "math_oracle": {"problem"},
    "math_judge_joint": {"problem", "candidates"},
    "medical_judge_joint": {"question", "candidates"},
    "medical_challenger": {"domain", "history", "feedback"},
    "medical_solver": {"examples", "question"},
    "medical_judge": {"question", "solution"},
    "medical_judge_anchored": {"question", "solution", "scoring_point"},
    "medical_judge_reference_free_medthink": {"question", "solution"},
    "medical_oracle": {"question"},
    "writing_challenger_persuasive": {"history"},
    "writing_challenger_explanation": {"history"},
    "writing_solver": {"examples", "task"},
    "writing_steps_generator": {"criterion_definition"},
    "writing_judge": {"criterion_definition", "evaluation_steps", "task", "text", "criterion_name"},
}
FORBIDDEN_FOR_JUDGES = {"answer", "key", "python", "program", "gold", "reference", "oracle_answer"}


# ---------------------------------------------------------------- validators
def _ok(cond, detail):
    return bool(cond), detail


def v_challenger_math(t):
    q, py, b = parsing.extract_tag(t, "question"), parsing.extract_tag(t, "python"), parsing.extract_boxed(t)
    return _ok(q and py and b, f"question={'yes' if q else 'NO'} python={'yes' if py else 'NO'} boxed={b!r}")


def v_boxed(t):
    b = parsing.extract_boxed(t)
    return _ok(b is not None, f"boxed={b!r}")


# A Solver reply shorter than this is only the final answer, with no visible working
# (the judges read only the visible reply). See prompts v2 and scripts/visible_answer_check.py.
MIN_WORKING_CHARS = 120


def with_working(validator):
    def f(t):
        ok, detail = validator(t)
        n = len((t or "").strip())
        if n < MIN_WORKING_CHARS:
            return False, detail + f"; only the final answer ({n} characters, no working shown)"
        return ok, detail + f"; working shown ({n} characters)"
    return f


def v_verdict(t):
    v = parsing.extract_verdict(t)
    return _ok(v is not None, f"verdict={v}")


def v_joint_math(t):
    found = re.findall(r"Candidate\s*(\d+)\s*:\s*\[\[(CORRECT|INCORRECT)\]\]", t or "")
    return _ok(len({k for k, _ in found}) == 2, f"verdict lines: {found}")


def v_joint_med(t):
    j = parsing.extract_json(t) or {}
    fac = j.get("final_answer_correct")
    return _ok(isinstance(fac, dict) and len(fac) == 2 and all(isinstance(v, bool) for v in fac.values()),
               f"final_answer_correct: {fac}")


def v_challenger_med(t):
    q, a = parsing.extract_tag(t, "question"), parsing.extract_tag(t, "answer")
    opts = len(re.findall(r"^\s*[A-E]\.\s", q or "", flags=re.M))
    return _ok(q and a and re.fullmatch(r"[A-E]", a.strip()) and opts in (4, 5),
               f"options={opts} answer={a!r}")


def v_letter(t):
    x = parsing.extract_letter(t)
    return _ok(x is not None, f"letter={x}")


def v_json_keys(*keys, bool_key=None):
    def f(t):
        j = parsing.extract_json(t)
        if not isinstance(j, dict):
            return False, "no JSON found"
        missing = [k for k in keys if k not in j]
        if bool_key and not isinstance(j.get(bool_key), bool):
            missing.append(f"{bool_key} (not true/false)")
        return _ok(not missing, "missing: " + ", ".join(missing) if missing else "JSON ok")
    return f


def v_task(t):
    x = parsing.extract_tag(t, "task")
    return _ok(x, f"task={'yes' if x else 'NO'}")


def v_text(t):
    n = len((t or "").split())
    return _ok(100 <= n <= 220, f"{n} words (expected about 150)")


def v_score(t):
    s = parsing.extract_score(t)
    return _ok(s is not None, f"score={s}")


def v_steps(t):
    n = count_numbered_steps(t)
    return _ok(3 <= n <= 4, f"{n} numbered steps")


# prompt -> (role used for settings, model key, arm, validator, also_second_judge)
PLAN = {
    "math_challenger": ("challenger", "loop", "math", v_challenger_math, False),
    "math_solver": ("solver", "loop", "math", with_working(v_boxed), False),
    "math_judge": ("judge", "loop", "math", v_verdict, True),
    "math_oracle": ("oracle", "oracle", "math", v_boxed, False),
    "math_judge_joint": ("judge", "loop", "math", v_joint_math, False),
    "medical_judge_joint": ("judge", "loop", "medical", v_joint_med, False),
    "medical_challenger": ("challenger", "loop", "medical", v_challenger_med, False),
    "medical_solver": ("solver", "loop", "medical", with_working(v_letter), False),
    "medical_judge": ("judge", "loop", "medical", v_json_keys(
        "number_of_recalled_steps", "total_number_of_required_steps", bool_key="final_answer_correct"), True),
    "medical_judge_anchored": ("judge", "oracle", "medical", v_json_keys(
        "judge_reason", bool_key="contains_key_point"), False),
    "medical_judge_reference_free_medthink": ("judge", "loop", "medical", v_json_keys(
        "number_of_recalled_steps", "total_number_of_required_steps"), False),
    "medical_oracle": ("oracle", "oracle", "medical", v_letter, False),
    "writing_challenger_persuasive": ("challenger", "loop", "writing", v_task, False),
    "writing_challenger_explanation": ("challenger", "loop", "writing", v_task, False),
    "writing_solver": ("solver", "loop", "writing", v_text, False),
    "writing_steps_generator": ("steps_generator", "loop", "writing", v_steps, False),
    "writing_judge": ("judge", "loop", "writing", v_score, True),
}


def build_messages():
    """Return {prompt_name: (Prompt, messages, note)} for every prompt file."""
    criteria = load_criteria()
    first = criteria[0]
    steps_note = ""
    if STEPS_FILE.exists():
        steps = json.loads(STEPS_FILE.read_text(encoding="utf-8"))["criteria"]
        first_steps = steps.get(first.name, {}).get("steps")
    else:
        first_steps = None
    if not first_steps:
        first_steps = "1. (evaluation steps not generated yet - run scripts/generate_eval_steps.py)"
        steps_note = "Evaluation steps are not generated yet; a placeholder is shown."
    out = {}
    for path in sorted(PROMPT_DIR.glob("*.txt")):
        name = path.stem
        p = load_prompt(name)
        vals = dict(VALUES.get(name, {}))
        note = ""
        if name == "writing_steps_generator":
            vals["criterion_definition"] = first.definition
            note = f"Shown for the first criterion ({first.name}); the script runs it once per criterion."
        if name == "writing_judge":
            vals.update(criterion_definition=first.definition, evaluation_steps=first_steps,
                        criterion_name=first.name)
            note = f"Shown for {first.name}; one call per criterion. {steps_note}"
        out[name] = (p, p.render(**vals), note)
    return out


def static_checks(built):
    problems = []
    for name, (p, _, _) in built.items():
        have = set(p.placeholders())
        want = EXPECTED.get(name)
        if want is None:
            problems.append(f"{name}: not listed in EXPECTED/PLAN in this script (new prompt?)")
            continue
        if have != want:
            problems.append(f"{name}: placeholders {sorted(have)} but expected {sorted(want)}")
        if p.meta.get("role") == "judge" and have & FORBIDDEN_FOR_JUDGES:
            problems.append(f"{name}: a judge prompt has {sorted(have & FORBIDDEN_FOR_JUDGES)}")
        if p.version == "unversioned":
            problems.append(f"{name}: no '# version:' line")
    return problems


def write_review(built):
    REVIEW_DIR.mkdir(parents=True, exist_ok=True)
    index = ["# Prompt review pack\n", "Generated by `python scripts/check_prompts.py`. "
             "Each file shows the exact messages a model receives, filled with an invented example.\n",
             "| Prompt | Version | SHA-256 (first 12) | Role | Arm |", "|---|---|---|---|---|"]
    for name, (p, msgs, note) in built.items():
        lines = [f"# {name}  (version {p.version})", "",
                 f"- SHA-256: `{p.sha256}`", f"- Role: {p.meta.get('role')}, arm: {p.meta.get('arm')}",
                 f"- Source: {p.meta.get('source', '-')}"]
        if p.meta.get("use"):
            lines.append(f"- Use: {p.meta['use']}")
        if note:
            lines.append(f"- Note: {note}")
        lines.append(f"- Placeholders: {', '.join(p.placeholders()) or 'none'}")
        for m in msgs:
            lines += ["", f"## {m['role']} message", "", "```text", m["content"], "```"]
        if name == "writing_judge" and STEPS_FILE.exists():
            steps = json.loads(STEPS_FILE.read_text(encoding="utf-8"))["criteria"]
            lines += ["", "## Frozen evaluation steps (all criteria)"]
            for cname, info in steps.items():
                lines += ["", f"### {cname} ({info['applies_to']})", "", "```text", info["steps"], "```"]
        (REVIEW_DIR / f"{name}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
        index.append(f"| [{name}]({name}.md) | {p.version} | `{p.sha256[:12]}` | "
                     f"{p.meta.get('role')} | {p.meta.get('arm')} |")
    (REVIEW_DIR / "README.md").write_text("\n".join(index) + "\n", encoding="utf-8")


def live(built, client=None, log_dir=ROOT / "logs"):
    from topic_c.calllog import LoggedLLM
    from topic_c import providers
    run_id = providers.run_name("stage0-prompt-check")
    llm = LoggedLLM(run_id=run_id, log_dir=log_dir, client=client)
    rows, n_fail = [], 0
    total = sum(1 + bool(PLAN[n][4]) for n in built)
    print(f"\nLive check: {total} calls, one at a time. Reasoning models can take 10-60 s per call,"
          " so this may take several minutes. If it is interrupted, rerun: finished calls are reused"
          " from the log and not paid for again.\n", flush=True)
    for name, (p, msgs, _) in built.items():
        role, model_key, arm, validator, also_second = PLAN[name]
        targets = [(model_key, role)] + ([("second_judge", "second_judge")] if also_second else [])
        for mkey, r in targets:
            settings = ROLE_SETTINGS[r]
            print(f"  calling {MODELS[mkey]:22} for {name} ...", flush=True)
            rec = llm.call(msgs, MODELS[mkey], arm=arm, condition="none", round=0,
                           role=r, item_id=f"prompt-check:{name}", prompt_id=p.prompt_id,
                           prompt_version=p.version, stage="stage0", **settings)
            if rec.get("error"):
                usage = rec.get("usage") or {}
                extra = (f" (finish_reason={rec.get('finish_reason')}, "
                         f"completion tokens={usage.get('completion_tokens')})"
                         if rec.get("finish_reason") else "")
                ok, detail = False, f"API error: {rec['error'][:400]}{extra}"
            else:
                ok, detail = validator(rec.get("response_text"))
                if rec.get("finish_reason") == "length":
                    ok, detail = False, detail + "; reply cut off (max_tokens)"
            n_fail += not ok
            print(f"    {'PASS' if ok else 'FAIL'}  {detail}  ({rec.get('latency_s')} s, "
                  f"{rec.get('attempts')} attempt(s){', from log' if rec.get('cache_hit') else ''})", flush=True)
            rows.append((name, MODELS[mkey], rec.get("model_returned"), "PASS" if ok else "FAIL", detail))
    print(f"\n{'prompt':40} {'model asked':22} {'model returned':22} result  detail")
    for r in rows:
        print(f"{r[0]:40} {r[1]:22} {str(r[2]):22} {r[3]:6}  {r[4]}")
    print(f"\n{len(rows) - n_fail} passed, {n_fail} failed. Replies are in logs/{run_id}.jsonl")
    return rows


def main(argv=None, client=None, log_dir=ROOT / "logs"):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--live", action="store_true", help="send each prompt once and check the reply parses")
    args = ap.parse_args(argv)
    built = build_messages()
    problems = static_checks(built)
    write_review(built)
    print(f"Wrote {len(built)} review files to {REVIEW_DIR.relative_to(ROOT)}/ (start with README.md)")
    if problems:
        print("\nSTATIC CHECK PROBLEMS:")
        for x in problems:
            print("  -", x)
    else:
        print("Static checks: OK (placeholders as expected; no judge sees an answer key or program)")
    if not STEPS_FILE.exists():
        print("Note: evaluation steps for the writing judge are not generated yet.")
    else:
        from topic_c.writing import check_steps_match_criteria
        stale = check_steps_match_criteria(json.loads(STEPS_FILE.read_text(encoding="utf-8"))["criteria"])
        if stale:
            print(f"\nThe frozen evaluation steps were made from an older version of the criteria for {stale}.\n"
                  "Regenerate them first:  python scripts/generate_eval_steps.py --force --reason \"criteria v2\"")
            if args.live:
                raise SystemExit("Live check not run: the writing judge would use out-of-date steps.")
    rows = live(built, client=client, log_dir=log_dir) if args.live else None
    if problems or (rows and any(r[3] == "FAIL" for r in rows)):
        raise SystemExit(1)
    return built, rows


if __name__ == "__main__":
    main()
