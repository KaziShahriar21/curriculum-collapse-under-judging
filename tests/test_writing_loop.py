"""Offline tests for the writing arm (A14): fake API, no money spent."""
import json
import random
import sys
import threading
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from topic_c.writing_loop import spearman, spearman_ci  # noqa: E402


class WritingFake:
    """Tasks are numbered; texts get longer with the sample index; both judges score
    roughly by length (so they agree), with a little noise from the sample index."""
    def __init__(self, fail_after=None):
        self.calls, self.n_task, self.n_text = 0, 0, 0
        self.fail_after = fail_after
        self.lock = threading.Lock()
        self.seen = []
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def reply(self, model, msgs):
        t = "\n".join(m["content"] for m in msgs)
        if "You design writing tasks" in t:
            with self.lock:
                self.n_task += 1
                n = self.n_task
            kind = "persuasive" if "persuasive" in t else "explanation"
            return f"<task>Task {n} ({kind}): write about topic {n} for a first-year student.</task>"
        if "You are a skilled writer" in t:
            k = t.count("Example ")                 # how many examples were fed back
            with self.lock:
                self.n_text += 1
                n = self.n_text
            words = 40 + 17 * (n % 7) + 5 * k        # texts differ in length
            return " ".join(["word"] * words)
        if "Evaluation Form (scores ONLY)" in t:
            text = t.split("Writing:")[-1]
            n = text.count("word")
            base = min(5, max(1, n // 30))
            if "Qwen" in model and n % 2:
                base = max(1, base - 1)
            return f"{base}"
        return "?"

    def create(self, model, messages, **kw):
        with self.lock:
            self.calls += 1
            calls = self.calls
            self.seen.append((model, messages, kw))
        if self.fail_after and calls > self.fail_after:
            e = Exception("server error")
            e.status_code = 503
            e.response = types.SimpleNamespace(status_code=503, headers={})
            raise e
        msg = types.SimpleNamespace(content=self.reply(model, messages), reasoning=None)
        ch = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        return types.SimpleNamespace(choices=[ch], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=100, completion_tokens=20,
                                                                 total_tokens=120))


def _run(tmp_path, argv, fake):
    import run_loop
    return run_loop.main(argv + ["--skip-verify", "--min-gap", "0"], client=fake,
                         runs_dir=tmp_path / "runs", log_dir=tmp_path / "logs", root=ROOT)


ARGS = ["--arm", "writing", "--tasks", "2", "--samples", "4", "--score-samples", "2", "--workers", "4"]


def test_spearman():
    assert spearman([1, 2, 3, 4], [10, 20, 30, 40]) == pytest.approx(1.0)
    assert spearman([1, 2, 3, 4], [4, 3, 2, 1]) == pytest.approx(-1.0)
    assert spearman([1, 2, 3, 4], [1, 3, 2, 4]) == pytest.approx(0.8)
    assert spearman([1, 1, 2, 2], [1, 2, 3, 4]) == pytest.approx(0.8944, abs=1e-4)   # ties: average ranks
    assert spearman([1, 1, 1], [1, 2, 3]) is None
    rho, lo, hi = spearman_ci(list(range(30)), [x + (x % 3) for x in range(30)], seed=1)
    assert lo is not None and lo <= rho <= hi and lo > 0.8


def test_writing_round_scores_every_text_with_both_judges(tmp_path):
    fake = WritingFake()
    done = _run(tmp_path, ARGS + ["--rounds", "2"], fake)
    assert len(done) == 2
    r1 = done[0]
    p, e = r1["items"]
    assert p["task_type"] == "persuasive" and e["task_type"] == "explanation"
    assert p["criteria"] == ["Coherence", "Fluency", "Relevance", "Argument strength"]
    assert e["criteria"] == ["Coherence", "Fluency", "Relevance", "Clarity for the reader"]
    for it in (p, e):
        assert len(it["texts"]) == 4
        for x in it["texts"]:
            assert set(x["loop_scores"]) == set(it["criteria"]) == set(x["second_scores"])
            assert all(len(v["samples"]) == 2 for v in x["loop_scores"].values())
            assert x["loop_score"] is not None and x["words"] > 0
    s = r1["summary"]
    assert s["texts"] == 8 and s["unscored_texts"] == 0 and s["unreadable_score_share"] == 0
    assert s["spearman_loop_vs_second"] is not None and s["sd_loop_score"] is not None
    # calls per task: 1 Challenger + 4 texts + 4 texts x 4 criteria x 2 samples x 2 judges = 69
    models = [m for m, _, _ in fake.seen]
    assert len(models) == 2 * 2 * 69          # 2 rounds x 2 tasks
    assert sum("Qwen" in m for m in models) == 2 * 2 * 4 * 4 * 2
    # score samples use temperature 1 (G-Eval p. 4), other calls keep their role settings
    judge_kw = [kw for m, msgs, kw in fake.seen if "Evaluation Form" in msgs[-1]["content"]]
    assert {kw["temperature"] for kw in judge_kw} == {1.0}
    assert all("reasoning_effort" in kw for m, msgs, kw in fake.seen
               if "Evaluation Form" in msgs[-1]["content"] and "gpt-oss" in m)


def test_feedback_follows_decision_7c(tmp_path):
    fake = WritingFake()
    done = _run(tmp_path, ARGS + ["--rounds", "2"], fake)
    r1, r2 = done
    assert r2["items"][0]["history_from"] == ["r001-t00"]           # same task type only
    assert r2["items"][1]["history_from"] == ["r001-t01"]
    chal = [msgs for m, msgs, kw in fake.seen if "You design writing tasks" in msgs[0]["content"]]
    assert "(none yet)" in chal[0][-1]["content"]                    # round 1: nothing to feed back
    assert r1["items"][0]["task"] in chal[2][-1]["content"]          # round 2 persuasive sees round-1 persuasive task
    best = max(r1["items"][0]["texts"], key=lambda x: x["loop_score"])["text"]
    solver_r2 = [msgs for m, msgs, kw in fake.seen
                 if "You are a skilled writer" in msgs[0]["content"] and r2["items"][0]["task"] in msgs[-1]["content"]]
    assert solver_r2 and best in solver_r2[0][-1]["content"]


def test_api_failure_in_parallel_judges_stops_run(tmp_path, monkeypatch):
    import topic_c.calllog as cl
    monkeypatch.setattr(cl.time, "sleep", lambda s: None)
    fake = WritingFake(fail_after=30)
    assert _run(tmp_path, ARGS + ["--rounds", "1"], fake) == "stopped"
    assert not list((tmp_path / "runs").glob("*/round_*.json"))
    # rerun with a working API finishes and reuses what was paid for
    fake2 = WritingFake()
    done = _run(tmp_path, ARGS + ["--rounds", "1"], fake2)
    assert len(done) == 1 and fake2.calls < 2 * 69


def test_writing_report_and_a14(tmp_path):
    fake = WritingFake()
    _run(tmp_path, ARGS + ["--rounds", "1"], fake)
    import stage2_report
    text = stage2_report.main(["stage2-writing-deepinfra"], runs_dir=tmp_path / "runs")
    assert "A14" in text and "Spearman" in text and "Judges agree" in text
    cfg = json.loads((tmp_path / "runs" / "stage2-writing-deepinfra" / "config.json").read_text())
    assert "workers" not in cfg and cfg["score_samples"] == 2


def test_resume_with_other_worker_count_is_allowed(tmp_path):
    _run(tmp_path, ARGS + ["--rounds", "1"], WritingFake())
    args = [a if a != "4" or i != ARGS.index("--workers") + 1 else "2" for i, a in enumerate(ARGS)]
    done = _run(tmp_path, args + ["--rounds", "1"], WritingFake())
    assert len(done) == 1


def test_challenger_sees_tasks_already_written_this_round(tmp_path):
    fake = WritingFake()
    done = _run(tmp_path, ["--arm", "writing", "--tasks", "4", "--samples", "2", "--score-samples", "1",
                           "--workers", "2", "--rounds", "1"], fake)
    items = done[0]["items"]
    assert items[2]["history_from"] == ["r001-t00"] and items[3]["history_from"] == ["r001-t01"]
    chal = [msgs for m, msgs, kw in fake.seen if "You design writing tasks" in msgs[0]["content"]]
    assert items[0]["task"] in chal[2][-1]["content"]                 # 3rd task (persuasive) sees the 1st
    assert items[1]["task"] not in chal[2][-1]["content"]             # but not the explanation task


def test_stale_steps_are_refused(tmp_path, monkeypatch, fresh_eval_steps):
    from topic_c.writing import check_steps_match_criteria
    import topic_c.writing_loop as wl
    assert check_steps_match_criteria(fresh_eval_steps) == []
    old = {k: dict(v, definition=v["definition"].split("\n")[0]) for k, v in fresh_eval_steps.items()}
    assert set(check_steps_match_criteria(old)) == set(fresh_eval_steps)       # steps from criteria v1
    monkeypatch.setattr(wl, "load_steps", lambda: old)
    with pytest.raises(SystemExit, match="Regenerate"):
        _run(tmp_path, ARGS + ["--rounds", "1"], WritingFake())


def test_criteria_v2_have_score_guides():
    from topic_c.writing import load_criteria
    for c in load_criteria():
        first, guide = c.definition.split("\n")
        assert first.startswith(f"{c.name} (1-5) -") and guide.startswith("Score guide: 5 = ")
        assert "Give 5 only when there is no weakness at all" in guide
