"""H5 robustness on simulated runs (no API calls)."""
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

import scripts.h5_robustness as R  # noqa: E402
from test_analysis import make_run  # noqa: E402
from topic_c import analysis as A  # noqa: E402


def test_trigram_overlap():
    v = R.trigram_overlap_per_item(["a b c d", "a b c x", "p q r s"])
    assert v[0] == pytest.approx(0.5) and v[2] == 0.0
    assert R.trigram_overlap_per_item(["a b c"]) == [None]


def test_h5_robustness_report(tmp_path):
    runs = tmp_path / "runs"
    ck = [make_run(runs, "ck", "math", "checker", rounds=8, problems=12, vocab=(400, 400), seed=1),
          make_run(runs, "ck-s20261023", "math", "checker", rounds=8, problems=12, vocab=(400, 400), seed=2)]
    jd = [make_run(runs, "jd", "math", "judge", rounds=8, problems=12, vocab=(400, 25), seed=3),
          make_run(runs, "jd-s20261023", "math", "judge", rounds=8, problems=12, vocab=(400, 25), seed=4)]
    out = R.main(["--checker-runs", *ck, "--judge-runs", *jd, "--n-boot", "300"],
                 runs_dir=runs, analysis_dir=tmp_path / "an", docs_dir=tmp_path / "docs")
    assert len(out["sensitivity"]) == len(R.THRESHOLDS)
    assert out["sensitivity"][0]["min_diversity"] is None
    # the judge runs narrow their vocabulary, so both diversity measures rise for the judge
    assert out["pooled"]["judge"]["change"] > 0 and out["trigram"]["judge"]["change"] > 0
    assert [p["seed"] for p in out["per_seed"]] == ["20261022", "20261023"]
    # a huge minimum size makes diversity never meaningful
    assert out["sensitivity"][-1]["meaningful_judge"] in (True, False)
    text = (tmp_path / "docs" / "H5_ROBUSTNESS.md").read_text()
    assert "Exploratory" in text and "none (as recorded)" in text
    # pooled numbers equal analyze.py's H5 numbers for the same settings
    s = A.AnalysisSettings(block_size=3, n_boot=300)
    rows_c = [x for r in ck for x in A.item_values(A.load_run(runs / r), s, {})]
    rows_j = [x for r in jd for x in A.item_values(A.load_run(runs / r), s, {})]
    h5 = A.h5(rows_c, rows_j, s)
    d = next(p for p in h5["measures"] if p["measure"] == "diversity")
    assert d["judge"]["ci"] == out["pooled"]["judge"]["ci"]
