"""Supplementary diagnostics on simulated runs (no API calls)."""
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import scripts.diagnostics as D  # noqa: E402
from test_analysis import make_run  # noqa: E402


def test_wilson():
    lo, hi = D.wilson(18, 20)
    assert lo == pytest.approx(0.699, abs=0.01) and hi == pytest.approx(0.972, abs=0.01)


def test_diagnostics(tmp_path):
    runs, an = tmp_path / "runs", tmp_path / "analysis"
    ids = [make_run(runs, "mc", "math", "checker", rounds=8, problems=6, solver=(0.9, 0.9)),
           make_run(runs, "mj", "math", "judge", rounds=8, problems=6, judge=(0.6, 0.6)),
           make_run(runs, "md", "medical", "judge", rounds=8, problems=6, judge=(0.6, 0.6))]
    # an A1-style pilot run with programs and oracle answers
    a1 = runs / "pilot"
    a1.mkdir()
    (a1 / "config.json").write_text(json.dumps({"run_id": "pilot", "arm": "math", "condition": "checker"}))
    items = [{"id": f"p{i}", "status": "valid", "question": f"Q{i}", "program": {"ok": True, "output": str(i)},
              "oracle_answer": str(i) if i < 8 else "999", "groups": []} for i in range(10)]
    (a1 / "round_001.json").write_text(json.dumps({"round": 1, "items": items}))
    (an / "a1").mkdir(parents=True)
    with (an / "a1" / "hand_check.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "question", "hand_answer"])
        w.writeheader()
        for i in range(10):
            w.writerow({"id": f"pilot:p{i}", "question": f"Q{i}", "hand_answer": str(i) if i != 9 else "77"})
    with (an / "a1" / "review.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["id", "program_right"])
        w.writeheader()
        w.writerow({"id": "pilot:p9", "program_right": "no"})
    out = D.main(["--runs", *ids, "--a1-runs", "pilot"], runs_dir=runs, analysis_dir=an, docs_dir=tmp_path / "d")
    kr = out["keep_rates"]["math-checker"]
    assert sum(kr["hist"]) == kr["valid"] == 48 and len(kr["kept_per_round"]) == 8
    assert kr["too_easy"] > 0.5
    ovh = out["oracle_vs_hand"]
    assert ovh["n"] == 10 and ovh["oracle_right"] == 8 and ovh["program_right"] == 9
    ex = out["examples"]
    assert ex["multi_accept_total"] > 0 and len(ex["multi_accept"]) <= D.N_EXAMPLES
    assert all(e["condition"] == "judge" for e in ex["multi_accept"])
    text = (tmp_path / "d" / "DIAGNOSTICS.md").read_text(encoding="utf-8")
    assert "Why problems were not kept" in text and "Wilson" in text
