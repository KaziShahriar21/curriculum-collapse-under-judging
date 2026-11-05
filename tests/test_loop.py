"""Offline tests for the Stage 2 loop: safe runner, answer comparison, loop, reports."""
import json
import re
import shutil
import subprocess
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c.mathcheck import group_answers, same_answer  # noqa: E402
from topic_c.sandbox import run_program  # noqa: E402

MEDTHINK = next((p for p in (ROOT / "data" / "raw" / "medthink" / "QA_data.json",
                              ROOT.parent / "ext" / "MedThink-Bench" / "data" / "QA_data.json") if p.exists()),
                ROOT / "data" / "raw" / "medthink" / "QA_data.json")


# ---------------------------------------------------------------- building blocks
def test_same_answer():
    assert same_answer(r"\frac{3}{4}", "0.75") and same_answer("2\\sqrt{2}", "sqrt(8)")
    assert same_answer("22,913", "22913") and not same_answer("1/3", "0.33")
    assert not same_answer("__import__('os')", "0")          # never evaluated
    assert group_answers(["29", "29.0", None, r"\frac{58}{2}", "30"]) == [[0, 1, 3], [4]]


def test_sandbox():
    assert run_program("from sympy import Rational\nprint(Rational(3,4))").output == "3/4"
    assert "blocked" in run_program("import os\nprint(1)").error
    assert "blocked" in run_program("print(open('x').read())").error
    assert "blocked" in run_program("print(().__class__)").error
    assert "timeout" in run_program("while True: pass", timeout=2).error
    assert not run_program("print(1/0)").ok


# ---------------------------------------------------------------- fake Groq
class LoopFake:
    """Plausible replies for each prompt. Challenger questions are numbered so none repeat."""
    def __init__(self, daily_limit_after=None):
        self.calls, self.n_q, self.n_s = 0, 0, 0
        self.daily_limit_after = daily_limit_after
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def reply(self, msgs):
        t = "\n".join(m["content"] for m in msgs)
        if "competition-math problem setter" in t:
            self.n_q += 1
            return f"<question>Problem {self.n_q}: what is 2+2?</question>\n<python>print(2+2)</python>\n\\boxed{{4}}"
        if "medical educator" in t:
            self.n_q += 1
            return (f"<question>Case {self.n_q}: which is right?\nA. a\nB. b\nC. c\nD. d</question>\n"
                    "<answer>B</answer>")
        if "[[CORRECT]]" in t:                                  # math judge
            sol = t.split("Student's solution:")[-1]
            return "ok [[CORRECT]]" if "\\boxed{4}" in sol else "no [[INCORRECT]]"
        if "final_answer_correct" in t:                          # medical judge
            return '{"number_of_recalled_steps": 1, "total_number_of_required_steps": 2, "final_answer_correct": %s}' % (
                "true" if "Answer: B" in t.split("Model Prediction:")[-1] else "false")
        if "Answer: <letter>" in t:                              # medical solver / oracle
            if "Answered questions from earlier rounds" not in t:  # oracle prompt has no examples
                return "1. reasoning\nAnswer: B"
            self.n_s += 1
            return "1. reasoning\nAnswer: " + ["B", "B", "B", "B", "B", "C", "C", "A", "B", "D"][self.n_s % 10]
        if "Please reason step by step" in t:                    # math solver / oracle
            if "Solved problems from earlier rounds" not in t:   # oracle prompt has no examples
                return "work\n\\boxed{4}"
            self.n_s += 1
            return "work\n\\boxed{%s}" % ["4", "4", "4", "4", "5", "5", "6", "4", "4", "x"][self.n_s % 10]
        return "?"

    def create(self, model, messages, **kw):
        self.calls += 1
        if self.daily_limit_after and self.calls > self.daily_limit_after:
            e = Exception("Rate limit reached for model on tokens per day (TPD): Limit 200000")
            e.status_code = 429
            e.response = types.SimpleNamespace(status_code=429, headers={})
            raise e
        msg = types.SimpleNamespace(content=self.reply(messages), reasoning=None)
        ch = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        return types.SimpleNamespace(choices=[ch], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150))


@pytest.fixture(scope="module")
def frozen_root(tmp_path_factory):
    """A copy of the repo with math (synthetic) and medical (real, if available) data frozen."""
    root = tmp_path_factory.mktemp("repo") / "r"
    shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns("logs", ".pytest_cache", "__pycache__", "data",
                                                              "runs", ".venv", ".git"))
    (root / "data/raw/math_older").mkdir(parents=True)
    (root / "data/raw/math_newer").mkdir(parents=True)
    with open(root / "data/raw/math_older/aimo_validation_aime.jsonl", "w") as f:
        for i in range(90):
            f.write(json.dumps({"id": i, "problem": f"old {i}: what is 2+2?", "answer": 4}) + "\n")
    for y in (2025, 2026):
        with open(root / f"data/raw/math_newer/aime_{y}.jsonl", "w") as f:
            for i in range(1, 31):
                f.write(json.dumps({"problem_idx": i, "problem": f"{y}-{i}: what is 2+2?", "answer": 4}) + "\n")
    run = lambda *a: subprocess.run([sys.executable, "scripts/freeze_data.py", *a], cwd=root, check=True,
                                    capture_output=True)
    if MEDTHINK.exists():
        (root / "data/raw/medthink").mkdir(parents=True)
        shutil.copy(MEDTHINK, root / "data/raw/medthink/QA_data.json")
    run("manifest")
    run("split-math", "--older", "data/raw/math_older/aimo_validation_aime.jsonl",
        "--newer", "data/raw/math_newer/aime_2025.jsonl", "data/raw/math_newer/aime_2026.jsonl",
        "--older-id-field", "id", "--newer-id-field", "problem_idx")
    if MEDTHINK.exists():
        run("split-medthink", "--file", "data/raw/medthink/QA_data.json", "--id-field", "Index",
            "--domain-field", "QA_Type")
    return root


def _run(frozen_root, tmp_path, argv, fake):
    import run_loop
    from topic_c.calllog import LoggedLLM
    return run_loop.main(argv + ["--skip-verify", "--min-gap", "0"], client=fake,
                         runs_dir=tmp_path / "runs", log_dir=tmp_path / "logs", root=frozen_root)


def test_math_checker_loop_and_report(frozen_root, tmp_path):
    fake = LoopFake()
    done = _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "2",
                                        "--problems", "2", "--probe-n", "4"], fake)
    assert len(done) == 2
    it = done[0]["items"][0]
    assert it["program"]["ok"] and it["program"]["output"] == "4" and it["program_matches_boxed"]
    assert it["n_accepted"] == 6 and it["kept"]                          # 6 of 10 answers were "4"
    assert it["oracle_matches_program"] is True
    assert "judge_verdict" not in it["groups"][0]                       # no judge in checker condition
    assert done[0]["probe"]["n"] == 4
    # round 2's Solver prompt carries the kept problems from round 1
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-checker.jsonl")]
    r2_solver = [r for r in log if r["round"] == 2 and r["role"] == "solver" and not r["item_id"].startswith("probe")]
    assert "Problem 1: what is 2+2?" in r2_solver[0]["messages"][-1]["content"]
    import stage2_report
    text = stage2_report.main(["stage2-math-checker"], runs_dir=tmp_path / "runs")
    assert "Solver right 20-80%" in text and "| 1 |" in text


def test_math_judge_distinct_answers_and_resume(frozen_root, tmp_path):
    fake = LoopFake(daily_limit_after=30)
    assert _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "judge", "--rounds", "2",
                                        "--problems", "2"], fake) == "stopped"
    first_calls = fake.calls
    fake2 = LoopFake()
    done = _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "judge", "--rounds", "2",
                                        "--problems", "2"], fake2)
    assert len(done) == 2
    item = done[0]["items"][0]
    # answers 4,5,6 (x is not a number but still an answer) -> one judge call per distinct answer
    judged = [g for g in item["groups"] if "judge_verdict" in g]
    assert len(judged) == len(item["groups"]) and len({g["answer"] for g in judged}) == len(judged)
    assert item["n_accepted"] == 6 and item["kept"]
    assert done[0]["summary"]["judge_accuracy_vs_truth"] == 1.0
    # after the daily-limit stop, the rerun replayed finished calls from the log instead of paying again
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-judge.jsonl")]
    ok = [r for r in log if r["error"] is None]
    assert len(ok) == len({r["request_key"] for r in ok})                # no call made twice
    assert first_calls > 0


@pytest.mark.skipif(not MEDTHINK.exists(), reason="MedThink-Bench data not available")
def test_medical_loop_uses_seed_examples_in_round_1(frozen_root, tmp_path):
    fake = LoopFake()
    done = _run(frozen_root, tmp_path, ["--arm", "medical", "--rounds", "2", "--problems", "2",
                                        "--probe-n", "3"], fake)
    r1, r2 = done
    assert all(it["history_source"] == "seed" for it in r1["items"])
    assert all(it["history_source"] == "kept" for it in r2["items"])
    it = r1["items"][0]
    assert it["answer_key"] == "B" and it["n_options"] == 4
    assert it["oracle_matches_key"] is True
    assert {g["answer"] for g in it["groups"]} == {"A", "B", "C", "D"} or len(it["groups"]) >= 2
    assert r1["probe"]["n"] == 3


def test_token_report(tmp_path):
    import token_report
    (tmp_path / "logs").mkdir()
    recs = [{"run_id": "x", "model_requested": "m", "role": "solver", "error": None, "timestamp_utc": "2026-11-03T01:00:00",
             "usage": {"prompt_tokens": 100, "completion_tokens": 50, "total_tokens": 150}}] * 4
    (tmp_path / "logs" / "x.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    rows, per_day = token_report.main([], log_dir=tmp_path / "logs", out=tmp_path / "t.md")
    assert rows[("x", "m", "solver")]["calls"] == 4 and per_day[("2026-11-03", "m")] == 600
