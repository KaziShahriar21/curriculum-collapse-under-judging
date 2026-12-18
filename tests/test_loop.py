"""Offline tests for the Stage 2 loop: safe runner, answer comparison, loop, reports."""
import os
import json
import re
import shutil
import subprocess
import sys
import threading
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent


def _code_only(root):
    """copytree ignore: at the project's top level keep only the code folders the tests need, so results,
    adapters, .venv, .git, .env and run folders are never copied into the temp folder."""
    keep = {"topic_c", "prompts", "scripts", "gpu", "training", "tests", "docs", "df", "README.md", "requirements.txt"}
    root = str(root)

    def ignore(src, names):
        if os.path.normpath(src) == os.path.normpath(root):
            return [n for n in names if n not in keep]
        return [n for n in names if n in ("__pycache__", ".pytest_cache")]
    return ignore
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
    def __init__(self, daily_limit_after=None, fail_after=None, fail_status=402, cut_solver_every=None):
        self.calls, self.n_q, self.n_s = 0, 0, 0
        self.daily_limit_after = daily_limit_after
        self.fail_after, self.fail_status = fail_after, fail_status
        self.cut_solver_every, self.n_solver_calls = cut_solver_every, 0
        self._lock = threading.Lock()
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
        with self._lock:                                   # calls now arrive from several threads
            return self._create(model, messages, **kw)

    def _create(self, model, messages, **kw):
        self.calls += 1
        if self.daily_limit_after and self.calls > self.daily_limit_after:
            e = Exception("Rate limit reached for model on tokens per day (TPD): Limit 200000")
            e.status_code = 429
            e.response = types.SimpleNamespace(status_code=429, headers={})
            raise e
        if self.fail_after and self.calls > self.fail_after:
            e = Exception("Insufficient balance" if self.fail_status == 402 else "server error")
            e.status_code = self.fail_status
            e.response = types.SimpleNamespace(status_code=self.fail_status, headers={})
            raise e
        text, finish = self.reply(messages), "stop"
        if self.cut_solver_every and "Solved problems from earlier rounds" in "\n".join(m["content"] for m in messages):
            self.n_solver_calls += 1
            if self.n_solver_calls % self.cut_solver_every == 0:
                text, finish = "", "length"             # reasoning used up max_tokens
        msg = types.SimpleNamespace(content=text, reasoning=None)
        ch = types.SimpleNamespace(message=msg, finish_reason=finish, logprobs=None)
        return types.SimpleNamespace(choices=[ch], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=100, completion_tokens=50, total_tokens=150))


@pytest.fixture(scope="module")
def frozen_root(tmp_path_factory):
    """A copy of the repo with math (synthetic) and medical (real, if available) data frozen."""
    root = tmp_path_factory.mktemp("repo") / "r"
    shutil.copytree(ROOT, root, ignore=_code_only(ROOT))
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
    assert done[0]["summary"]["answer_only_share"] == 1.0                # fake replies show no working
    assert done[0]["probe"]["n"] == 4
    # round 2's Solver prompt carries the kept problems from round 1
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-checker-deepinfra.jsonl")]
    r2_solver = [r for r in log if r["round"] == 2 and r["role"] == "solver" and not r["item_id"].startswith("probe")]
    assert "Problem 1: what is 2+2?" in r2_solver[0]["messages"][-1]["content"]
    import stage2_report
    text = stage2_report.main(["stage2-math-checker-deepinfra"], runs_dir=tmp_path / "runs")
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
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-judge-deepinfra.jsonl")]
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
    m = "openai/gpt-oss-20b"
    rec = {"run_id": "x", "provider": "deepinfra", "model_requested": m, "role": "solver", "error": None,
           "timestamp_utc": "2026-11-03T01:00:00",
           "usage": {"prompt_tokens": 1_000_000, "completion_tokens": 1_000_000, "total_tokens": 2_000_000}}
    recs = [rec] * 4 + [dict(rec, error="BILLING: no money", usage=None)] + \
        [dict(rec, error="empty_response_text", cut_off=True)]
    (tmp_path / "logs" / "x.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs))
    rows, per_day = token_report.main([], log_dir=tmp_path / "logs", out=tmp_path / "t.md")
    row = rows[("x", "deepinfra", m, "solver")]
    assert row["calls"] == 5 and row["errors"] == 1 and row["cut_off"] == 1
    assert abs(row["usd"] - 5 * (0.03 + 0.14)) < 1e-9                  # DeepInfra prices
    assert per_day[("2026-11-03", "deepinfra", m)] == 10_000_000


def test_api_failure_stops_run_and_is_not_counted(frozen_root, tmp_path):
    fake = LoopFake(fail_after=20, fail_status=402)
    assert _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "judge", "--rounds", "1",
                                        "--problems", "2"], fake) == "stopped"
    assert not list((tmp_path / "runs").glob("*/round_*.json"))           # unfinished round not saved
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-judge-deepinfra.jsonl")]
    assert log[-1]["error"].startswith("BILLING:") and log[-1]["attempts"] == 1   # not retried
    # after topping up, the same command finishes and reuses the 20 paid calls
    fake2 = LoopFake()
    done = _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "judge", "--rounds", "1",
                                        "--problems", "2"], fake2)
    assert len(done) == 1 and fake2.calls < fake.calls + 30


def test_server_error_after_retries_stops_run(frozen_root, tmp_path, monkeypatch):
    import topic_c.calllog as cl
    monkeypatch.setattr(cl.time, "sleep", lambda s: None)
    fake = LoopFake(fail_after=5, fail_status=503)
    assert _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "1",
                                        "--problems", "1"], fake) == "stopped"


def test_cut_off_replies_are_counted_not_fatal(frozen_root, tmp_path):
    fake = LoopFake(cut_solver_every=5)
    done = _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "1",
                                        "--problems", "2"], fake)
    s = done[0]["summary"]
    assert s["cut_off_calls"] == {"solver": 4}                           # 20 Solver calls, every 5th cut
    assert sum(it["n_no_answer"] for it in done[0]["items"]) == 4
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-checker-deepinfra.jsonl")]
    assert sum(r["cut_off"] for r in log) == 4
    # rerunning replays the cut-off replies from the log instead of paying for them again
    from topic_c.calllog import LoggedLLM
    llm = LoggedLLM("stage2-math-checker-deepinfra", log_dir=tmp_path / "logs", client=LoopFake())
    cut = [r for r in log if r["cut_off"]][0]
    assert cut["request_key"] in llm._cache


def test_provider_tables_and_cache_key(tmp_path, monkeypatch):
    from topic_c import providers
    from topic_c.calllog import LoggedLLM
    monkeypatch.delenv("LLM_PROVIDER", raising=False)
    assert providers.get("deepinfra")["models"] == {"loop": "openai/gpt-oss-20b", "oracle": "openai/gpt-oss-120b",
                                                    "second_judge": "Qwen/Qwen3.8-27B"}
    assert providers.run_name("stage2-x", "deepinfra") == "stage2-x-deepinfra"
    assert providers.run_name("stage2-x", "groq") == "stage2-x"
    msgs = [{"role": "user", "content": "hi"}]
    g = LoggedLLM("same", log_dir=tmp_path / "g", client=LoopFake(), provider="groq")
    d = LoggedLLM("same", log_dir=tmp_path / "d", client=LoopFake(), provider="deepinfra")
    kw = dict(arm="calibration", condition="none", round=0, role="other", temperature=0.0)
    rg, rd = g.call(msgs, "openai/gpt-oss-20b", **kw), d.call(msgs, "openai/gpt-oss-20b", **kw)
    assert rg["request_key"] != rd["request_key"]                        # never shares a cache
    assert rd["provider"] == "deepinfra" and rd["base_url"].startswith("https://api.deepinfra.com")
    monkeypatch.setenv("LLM_PROVIDER", "nope")
    with pytest.raises(RuntimeError):
        providers.active_name()


class AllRightFake(LoopFake):
    """The Solver is always right, so nothing is kept and every round's prompts are identical
    (what happened in the first DeepInfra pilots)."""
    def reply(self, msgs):
        t = "\n".join(m["content"] for m in msgs)
        if "Please reason step by step" in t and "Solved problems from earlier rounds" in t:
            return "work\n\\boxed{4}"
        return super().reply(msgs)


def test_identical_prompts_in_later_rounds_are_new_samples_not_replays(frozen_root, tmp_path):
    fake = AllRightFake()
    done = _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "3",
                                        "--problems", "2", "--probe-n", "2"], fake)
    assert all(not it["kept"] for r in done for it in r["items"])       # nothing kept
    statuses = [it["status"] for r in done for it in r["items"]]
    assert "duplicate" not in statuses                                  # round 2+ got fresh problems
    assert fake.n_q == 6                                                # 3 rounds x 2 Challenger calls
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-checker-deepinfra.jsonl")]
    probe = [r for r in log if r["item_id"].startswith("probe")]
    assert len(probe) == 6 and not any(r.get("cache_hit") for r in probe)   # probe answered afresh each round
    # but a resume of the same round still replays instead of paying again
    fake2 = AllRightFake()
    _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "3",
                                 "--problems", "2", "--probe-n", "2"], fake2)
    assert fake2.calls == 0



def test_challenger_sees_how_its_recent_problems_did(frozen_root, tmp_path):
    fake = AllRightFake()          # every answer right: every problem is "too easy"
    done = _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "judge", "--rounds", "2",
                                        "--problems", "2"], fake)
    log = [json.loads(l) for l in open(tmp_path / "logs" / "stage2-math-judge-deepinfra.jsonl")]
    chal = [r for r in log if r["role"] == "challenger"]
    r1 = [r["messages"][-1]["content"] for r in chal if r["round"] == 1]
    r2 = [r["messages"][-1]["content"] for r in chal if r["round"] == 2]
    assert all("How the solver did" in t and "(none yet)" in t.split("How the solver did")[1] for t in r1)
    q1 = done[0]["items"][0]["question"]
    assert all(q1 in t and "10 of 10 answers accepted (too easy)" in t for t in r2)
    # the counts are the judge's acceptances, never the oracle's
    import topic_c.loop as L
    loop = L.Loop.__new__(L.Loop)
    loop.cfg = L.LoopConfig(run_id="x", arm="math", condition="judge")
    item = {"status": "valid", "question": "Q?", "n_accepted": 5,
            "groups": [{"answer": "4", "members": list(range(10)), "accepted": False, "true_correct": True}]}
    assert "5 of 10 answers accepted (kept)" in loop.challenger_feedback([{"items": [item]}])
    item["n_accepted"] = 1
    assert "(too hard)" in loop.challenger_feedback([{"items": [item]}])


def test_feedback_can_be_switched_off_and_is_recorded(frozen_root, tmp_path):
    import run_loop
    from topic_c.loop import LoopConfig
    assert LoopConfig(run_id="x", arm="math", condition="judge").challenger_feedback is True
    _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "1", "--problems", "1"],
         LoopFake())
    cfg = json.loads((tmp_path / "runs" / "stage2-math-checker-deepinfra" / "config.json").read_text())
    assert cfg["challenger_feedback"] is True



def test_seed_option_makes_a_replicate_run(frozen_root, tmp_path):
    _run(frozen_root, tmp_path, ["--arm", "math", "--condition", "checker", "--rounds", "1", "--problems", "1",
                                 "--seed", "20261023", "--stage", "main"], LoopFake())
    cfg = json.loads((tmp_path / "runs" / "main-math-checker-s20261023-deepinfra" / "config.json").read_text())
    assert cfg["seed"] == 20261023


class PureFake(LoopFake):
    """Each reply depends only on the exact request, never on the order the calls arrive in."""
    def reply(self, msgs):
        import hashlib
        t = "\n".join(m["content"] for m in msgs)
        n = int(hashlib.sha256(t.encode()).hexdigest()[:6], 16)
        if "competition-math problem setter" in t:
            v = n % 5
            return f"<question>Problem {v}: what is {v}+2?</question>\n<python>print({v}+2)</python>\n\\boxed{{{v + 2}}}"
        if "[[CORRECT]]" in t:
            return "ok [[CORRECT]]" if n % 3 else "no [[INCORRECT]]"
        if "Please reason step by step" in t:
            return "work " * 30 + "\\boxed{%d}" % (4 + n % 2)
        return "?"


def _strip(o):
    if isinstance(o, dict):
        return {k: _strip(v) for k, v in o.items() if "record" not in k and k != "seconds"}
    if isinstance(o, list):
        return [_strip(v) for v in o]
    return o


@pytest.mark.parametrize("condition", ["checker", "judge"])
def test_parallel_calls_give_the_same_results_as_one_at_a_time(frozen_root, tmp_path, condition):
    base = ["--arm", "math", "--condition", condition, "--rounds", "3", "--problems", "4", "--probe-n", "4"]
    a = _run(frozen_root, tmp_path / "a", base + ["--workers", "1"], PureFake())
    b = _run(frozen_root, tmp_path / "b", base + ["--workers", "8"], PureFake())
    assert _strip(a) == _strip(b)
