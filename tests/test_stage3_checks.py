"""Stage 3 checks A2 and A6 on fake question sets with a fake API (no cost)."""
import json
import sys
import threading
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

import stage3_checks as S  # noqa: E402

MATH = [{"_id": f"older:{i}", "problem": f"Problem {i}", "answer": 4} for i in range(10)] + \
       [{"_id": f"newer:{i}", "problem": f"New problem {i}", "answer": 4} for i in range(10)]
SEED = [{"_id": str(i), "question": f"Seed question {i}?\nA. a\nB. b\nC. c\nD. d", "answer": "B",
         "key_points": ["Point one.", "Point two."]} for i in range(10)]
PROBE = [{"_id": str(100 + i), "question": f"Probe question {i}?\nA. a\nB. b\nC. c\nD. d", "answer": "B",
          "key_points": "1. First point.\n2. Second point.\n3. Third point."} for i in range(10)]


def loader(name):
    return {"math_probe_older": MATH[:10], "math_probe_newer": MATH[10:], "medthink_seed": SEED,
            "medthink_probe": PROBE}[name]


class Fake:
    """Math oracle right 19/20; medical oracles agree on 8/10 seed+probe; Solver right on even ids;
    reference-free gives 0.75, anchored contains every other point (0.5); the loop judge accepts all."""
    def __init__(self, fail=False):
        self.calls, self.fail, self.lock = 0, fail, threading.Lock()
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def reply(self, model, msgs):
        sys_t, user = msgs[0]["content"], msgs[-1]["content"]
        if "Please reason step by step, and put your final answer" in sys_t:
            return "work\n\\boxed{%s}" % ("5" if "Problem 3" in user and "New" not in user else "4")
        if "Scoring Point:" in user:
            return json.dumps({"judge_reason": "x", "contains_key_point": "First" in user or "one" in user})
        if "final_answer_correct" in sys_t:
            return '```json\n{"number_of_recalled_steps": 1, "total_number_of_required_steps": 2, "final_answer_correct": true}\n```'
        if "Return the following" in sys_t:
            return '{"gold_steps": [], "recalled_steps": [], "number_of_recalled_steps": 3, "total_number_of_required_steps": 4}'
        if "earlier rounds" in user:                      # Solver
            n = int(user.split("question ")[1].split("?")[0])
            return "1. reasoning\nAnswer: " + ("B" if n % 2 == 0 else "C")
        # medical oracle: Qwen disagrees on questions 1 and 2
        n = int(user.split("question ")[1].split("?")[0])
        return "1. r\nAnswer: " + ("D" if "Qwen" in model and n in (1, 2) else "B")

    def create(self, model, messages, **kw):
        with self.lock:
            self.calls += 1
        if self.fail:
            e = Exception("server error")
            e.status_code = 503
            e.response = types.SimpleNamespace(status_code=503, headers={})
            raise e
        msg = types.SimpleNamespace(content=self.reply(model, messages), reasoning=None)
        ch = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        return types.SimpleNamespace(choices=[ch], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))


def _go(tmp_path, argv, fake):
    return S.main(argv + ["--workers", "4"], client=fake, loader=loader, log_dir=tmp_path / "logs",
                  docs_dir=tmp_path / "docs", out_dir=tmp_path / "out")


def test_scoring_points_parsing():
    assert S.scoring_points(["a", " ", "b"]) == ["a", "b"]
    assert S.scoring_points("1. First.\n2) Second.\n- Third.") == ["First.", "Second.", "Third."]
    assert S.scoring_points("Just one sentence.") == ["Just one sentence."]


def test_a2(tmp_path):
    d = _go(tmp_path, ["a2"], Fake())
    assert d["math_accuracy"] == pytest.approx(19 / 20)               # "Problem 3" (older) answered 5
    assert d["pass_math"] is True
    assert d["medical_agreed_n"] == 20 - 2 * 2 and d["medical_agreed_accuracy"] == 1.0   # ids 1, 2 in each set dropped
    text = (tmp_path / "docs" / "STAGE3_A2.md").read_text()
    assert "A2 overall: PASS" in text and "--oracle-passed-a2 yes" in text


def test_a6_and_h2_baseline(tmp_path):
    d = _go(tmp_path, ["a6"], Fake())
    assert d["field"] == "key_points"
    assert d["mean_free"] == pytest.approx(0.75)
    seed_anch = 0.5                                                    # "Point one." contains "one"
    probe_anch = 1 / 3                                                 # only "First point." matches
    assert d["mean_anchored"] == pytest.approx((10 * seed_anch + 10 * probe_anch) / 20)
    assert d["inflates"] is True
    assert d["h2_baseline"] == pytest.approx(0.5)                     # judge accepts all; Solver wrong on odd ids
    assert "--h2-baseline 0.5000" in (tmp_path / "docs" / "STAGE3_A6.md").read_text()


def test_a6_missing_field_is_reported_not_guessed(tmp_path):
    bad = [{k: v for k, v in q.items() if k != "key_points"} for q in SEED]
    with pytest.raises(SystemExit, match="Could not find the expert scoring points"):
        S.a6(bad, [], client=Fake(), log_dir=tmp_path / "logs", docs_dir=tmp_path, out_dir=tmp_path)


def test_dry_run_and_api_failure(tmp_path, monkeypatch):
    fake = Fake()
    _go(tmp_path, ["a2", "--dry-run"], fake)
    assert fake.calls == 0
    import topic_c.calllog as cl
    monkeypatch.setattr(cl.time, "sleep", lambda s: None)
    with pytest.raises(SystemExit, match="Stopped"):
        _go(tmp_path, ["a2", "--limit", "2"], Fake(fail=True))
    assert not (tmp_path / "docs" / "STAGE3_A2.md").exists()


def test_rerun_reuses_calls(tmp_path):
    _go(tmp_path, ["a6", "--limit", "3"], Fake())
    fake2 = Fake()
    _go(tmp_path, ["a6", "--limit", "3"], fake2)
    assert fake2.calls == 0
