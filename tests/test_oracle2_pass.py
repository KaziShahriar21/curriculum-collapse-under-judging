"""Second-oracle pass (medical) and the A2 two-oracle rule in the analysis (no API cost)."""
import json
import sys
import types
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))
sys.path.insert(0, str(ROOT / "tests"))

from test_analysis import make_run  # noqa: E402
from topic_c import analysis as A  # noqa: E402


class QwenFake:
    """Agrees with the loop oracle (B) on every second question, says C otherwise."""
    def __init__(self):
        self.calls, self.seen = 0, []
        self.chat = types.SimpleNamespace(completions=types.SimpleNamespace(create=self.create))

    def create(self, model, messages, **kw):
        self.calls += 1
        self.seen.append(model)
        letter = "B" if self.calls % 2 else "C"
        msg = types.SimpleNamespace(content=f"1. r\nAnswer: {letter}", reasoning=None)
        ch = types.SimpleNamespace(message=msg, finish_reason="stop", logprobs=None)
        return types.SimpleNamespace(choices=[ch], model=model, id="r", system_fingerprint=None,
                                     usage=types.SimpleNamespace(prompt_tokens=10, completion_tokens=5, total_tokens=15))


def _go(tmp_path, ids, fake, extra=()):
    import oracle2_pass
    return oracle2_pass.main(list(ids) + ["--workers", "1"] + list(extra), client=fake, runs_dir=tmp_path / "runs",
                             log_dir=tmp_path / "logs", out_dir=tmp_path / "o2")


def test_pass_writes_agreement_and_skips_math(tmp_path):
    make_run(tmp_path / "runs", "md", "medical", "judge", rounds=2, problems=4)
    make_run(tmp_path / "runs", "mj", "math", "judge", rounds=2, problems=4)
    fake = QwenFake()
    out = _go(tmp_path, ["md", "mj"], fake)
    assert out["mj"] is None and len(out["md"]) == 8
    assert sum(r["agree"] for r in out["md"]) == 4
    assert all("Qwen" in m for m in fake.seen)
    fake2 = QwenFake()
    _go(tmp_path, ["md"], fake2)
    assert fake2.calls == 0                                   # rerun reuses the log


def test_analysis_counts_only_agreed_medical_questions(tmp_path):
    make_run(tmp_path / "runs", "md", "medical", "judge", rounds=4, problems=10)
    _go(tmp_path, ["md"], QwenFake())
    run = A.load_run(tmp_path / "runs" / "md")
    s0 = A.AnalysisSettings(block_size=2, n_boot=200)
    s2 = A.AnalysisSettings(block_size=2, n_boot=200, oracle2_dir=str(tmp_path / "o2"))
    all_rows = A.item_values(run, s0, {})
    agreed = A.item_values(run, s2, {}, A.load_oracle2(str(tmp_path / "o2")))
    n_all = sum(r["values"]["label_accuracy"][1] for r in all_rows)
    n_agreed = sum(r["values"]["label_accuracy"][1] for r in agreed)
    assert 0 < n_agreed < n_all                               # half the questions dropped from truth measures
    res = A.analyse([run], s0)
    assert any("two-oracle" in n for n in res["notes"])       # warned when the rule is not applied
    res2 = A.analyse([run], s2)
    assert not res2["notes"]
