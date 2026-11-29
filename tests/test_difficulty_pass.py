"""The fixed-Solver difficulty pass, on simulated runs with a fake API (no cost)."""
import json
import sys
import threading
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from test_analysis import make_run  # noqa: E402


class SolverFake:
    """Right on round-1 problems, wrong on later ones (problems 'get harder')."""
    def __init__(self, fail=False):
        self.calls, self.fail, self.lock, self.seen = 0, fail, threading.Lock(), []
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def create(self, model, messages, **kw):
        with self.lock:
            self.calls += 1
            self.seen.append((model, messages, kw))
        if self.fail:
            e = Exception("Insufficient balance")
            e.status_code = 402
            e.response = types.SimpleNamespace(status_code=402, headers={})
            raise e
        t = messages[-1]["content"]
        easy = self._round(t) == 1
        if "medical" in messages[0]["content"]:
            text = "1. steps\nAnswer: " + ("B" if easy else "C")
        else:
            text = "work\n\\boxed{%s}" % ("4" if easy else "5")
        msg = types.SimpleNamespace(content=text, reasoning=None)
        ch = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        return types.SimpleNamespace(choices=[ch], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=100, completion_tokens=50,
                                                                 total_tokens=150))

    rounds = {}

    def _round(self, text):
        return SolverFake.rounds.get(text.strip().splitlines()[-1].strip(), 0)


def _register(runs_dir, run_id):
    for p in sorted((runs_dir / run_id).glob("round_*.json")):
        r = json.loads(p.read_text())
        for it in r["items"]:
            SolverFake.rounds[it["question"].strip()] = r["round"]


def _go(tmp_path, ids, fake, extra=()):
    import difficulty_pass
    return difficulty_pass.main(list(ids) + ["--workers", "4"] + list(extra), client=fake,
                                runs_dir=tmp_path / "runs", log_dir=tmp_path / "logs",
                                out_dir=tmp_path / "difficulty")


def test_math_pass_grades_against_oracle_with_no_examples(tmp_path):
    make_run(tmp_path / "runs", "mj", "math", "judge", rounds=4, problems=5)
    _register(tmp_path / "runs", "mj")
    fake = SolverFake()
    rows = _go(tmp_path, ["mj"], fake)["mj"]
    assert len(rows) == 20 and all(r["n"] == 4 for r in rows)
    assert all(r["correct"] == (4 if r["round"] == 1 else 0) for r in rows)
    assert fake.calls == 80
    assert all("(none yet)" in msgs[-1]["content"] for _, msgs, _ in fake.seen)     # no past examples
    assert {kw["temperature"] for _, _, kw in fake.seen} == {1.0}                  # the loop Solver's settings
    assert (tmp_path / "difficulty" / "mj.jsonl").exists()
    # rerun: every call comes from the log
    fake2 = SolverFake()
    _go(tmp_path, ["mj"], fake2)
    assert fake2.calls == 0


def test_medical_pass_stores_oracle_and_key_grades(tmp_path):
    make_run(tmp_path / "runs", "md", "medical", "judge", rounds=4, problems=3)
    _register(tmp_path / "runs", "md")
    rows = _go(tmp_path, ["md"], SolverFake())["md"]
    assert all("correct_key" in r for r in rows)
    assert rows[0]["correct"] == rows[0]["correct_key"] == 4


def test_api_failure_writes_nothing(tmp_path):
    make_run(tmp_path / "runs", "mj", "math", "judge", rounds=2, problems=2)
    with pytest.raises(SystemExit, match="Stopped"):
        _go(tmp_path, ["mj"], SolverFake(fail=True))
    assert not (tmp_path / "difficulty" / "mj.jsonl").exists()


def test_dry_run_makes_no_calls(tmp_path):
    make_run(tmp_path / "runs", "mj", "math", "judge", rounds=2, problems=2)
    fake = SolverFake()
    _go(tmp_path, ["mj"], fake, ["--dry-run"])
    assert fake.calls == 0


def test_analysis_uses_the_pass_instead_of_the_proxy(tmp_path):
    from topic_c import analysis as A
    make_run(tmp_path / "runs", "mj", "math", "judge", rounds=4, problems=20, solver=(0.6, 0.6), judge=(0.95, 0.4))
    _register(tmp_path / "runs", "mj")
    _go(tmp_path, ["mj"], SolverFake())
    s = A.AnalysisSettings(block_size=2, n_boot=500, oracle_passed_a2=True,
                           difficulty_file=str(tmp_path / "difficulty"))
    res = A.analyse([A.load_run(tmp_path / "runs" / "mj")], s)
    h1 = next(h for h in res["hypotheses"] if h["hypothesis"] == "H1")
    assert not any("proxy" in n.lower() for n in h1["notes"])
    assert h1["difficulty_change"]["change"] < 0          # fixed Solver: problems got harder
    assert h1["verdict"] == "Supported"
