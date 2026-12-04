"""Stage 4 (A3 probe noise, A4 probe vs generated judge accuracy) on simulated runs; no API calls."""
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import scripts.stage4_checks as S4  # noqa: E402
from test_analysis import make_run  # noqa: E402


def _add_probe(run_dir, p_right, seed=1):
    rng = random.Random(seed)
    for f in sorted(Path(run_dir).glob("round_*.json")):
        d = json.loads(f.read_text())
        d["probe"] = {"rows": [{"id": f"q{i}", "correct": rng.random() < p_right} for i in range(10)]}
        f.write_text(json.dumps(d))


def test_mcnemar_exact():
    assert S4.mcnemar_exact(0, 0) is None
    assert S4.mcnemar_exact(5, 5) == pytest.approx(1.0)
    assert S4.mcnemar_exact(0, 8) == pytest.approx(2 / 256)


def test_stage4_report(tmp_path):
    runs, ana, docs = tmp_path / "runs", tmp_path / "analysis", tmp_path / "docs"
    ids = [make_run(runs, "mc", "math", "checker", rounds=8, problems=10),
           make_run(runs, "md", "medical", "judge", rounds=8, problems=10, judge=(0.9, 0.9))]
    for i in ids:
        _add_probe(runs / i, 0.5)
    # probe: the judge is right on 60 of 100 questions; generated: about 90%
    rows = [{"id": f"p{i}", "solver_letter": "B" if i % 2 else "C", "key": "B",
             "loop_accepts": (i % 2 == 1) if i < 60 else (i % 2 == 0)} for i in range(100)]
    (ana / "stage3").mkdir(parents=True)
    (ana / "stage3" / "a6.json").write_text(json.dumps({"rows": rows}))
    (ana / "oracle2").mkdir()
    res = S4.main(["--runs", *ids], runs_dir=runs, analysis_dir=ana, docs_dir=docs)
    a3 = res["a3"]["math-checker"]
    assert a3["questions_per_round"] == 10 and len(a3["per_round"]) == 8
    assert a3["single_round_halfwidth_points"] == pytest.approx(31, abs=1)
    assert a3["paired_pairs"] == 30            # 3 round pairs x 10 questions
    a4 = res["a4"]
    assert a4["probe_judge_accuracy"] == pytest.approx(0.6)
    assert a4["generated_judge_accuracy"] > 0.8 and a4["stand_in"] is False
    text = (docs / "STAGE4.md").read_text()
    assert "A4: FAIL" in text and "A3" in text
    assert (ana / "stage4" / "stage4.json").exists()
