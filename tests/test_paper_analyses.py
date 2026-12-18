"""Supplementary analyses for the revision (row 49), on simulated runs; no API calls."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import scripts.paper_analyses as P  # noqa: E402
from test_analysis import make_run  # noqa: E402


def test_paper_analyses(tmp_path):
    runs = tmp_path / "runs"
    ids = [make_run(runs, "mc", "math", "checker", rounds=8, problems=8, seed=1),
           make_run(runs, "mj", "math", "judge", rounds=8, problems=8, judge=(0.6, 0.6), seed=2),
           make_run(runs, "md", "medical", "judge", rounds=8, problems=8, judge=(0.6, 0.6), seed=3)]
    out = P.main(["--runs", *ids, "--n-boot", "200"], runs_dir=runs, analysis_dir=tmp_path / "an",
                 docs_dir=tmp_path / "docs")
    ma = out["multi_accept"]
    assert set(ma) == {"math-judge", "medical-judge"}
    for x in ma.values():
        assert 0 < x["multi"] <= x["split"] and x["known"] > 0
        assert x["keep_changed"] == x["kept_wrongly"] + x["dropped_wrongly"]
        assert x["acc_wrong_on_multi"] <= x["acc_wrong"]
    assert out["checker_keep"]["as recorded"]["valid"] == 64
    fb = out["feedback"]["math-judge"]
    assert len(fb["mean_accepted"]) == 8 and fb["round1_vs_rest"] is not None
    pr = out["precision"]
    assert pr and all(x["mdc_80"] is None or x["mdc_80"] >= 0 for x in pr)
    assert set(out["h5"]) == {"math-checker", "math-judge"}
    assert (tmp_path / "an" / "paper" / "changed_labels.csv").exists()
    text = (tmp_path / "docs" / "PAPER_ANALYSES.md").read_text(encoding="utf-8")
    assert "Multi-accept and keep decisions" in text and "detectable" in text


def test_multi_accept_counts_equivalent_maths_answers_once(tmp_path):
    d = tmp_path / "runs" / "j"
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"run_id": "j", "arm": "math", "condition": "judge"}))
    items = [{"id": "p0", "status": "valid", "oracle_answer": "90", "kept": True, "n_accepted": 9,
              "groups": [{"answer": "90", "members": list(range(6)), "accepted": True},
                         {"answer": "72+18 = 90", "members": [6, 7, 8], "accepted": True},
                         {"answer": "5", "members": [9], "accepted": False}]}]
    (d / "round_001.json").write_text(json.dumps({"round": 1, "items": items}))
    run = P.A.load_run(d)
    x = P.multi_accept([run], {})["math-judge"]
    assert x["split"] == 1 and x["multi"] == 0          # 90 and 72+18=90 are the same value
    assert x["keep_changed"] == 0                      # 9 right answers accepted: not in band either way
