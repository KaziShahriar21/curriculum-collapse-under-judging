"""Row 47: worked answers ("72+18 = 90") match their final value; audit and corrected analysis."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from topic_c.mathcheck import same_answer, group_answers  # noqa: E402
from topic_c import analysis as A  # noqa: E402
import scripts.answer_format_audit as AU  # noqa: E402


@pytest.mark.parametrize("a,b", [("T-S = 7056-2086 = 4970", "4970"), ("72+18 = 90", "90"),
                                 (r"\,10\times 8 = 80\,", "80"), ("1+2+10+50 = 63", "63"),
                                 (r"N_{\text{required}} = N_0- N_{\text{adj}} = 21234-5368 = 15866", "15866"),
                                 ("x=5", "5"), (r"\frac{3}{4}", "0.75")])
def test_worked_answers_match(a, b):
    assert same_answer(a, b)


def test_worked_answers_still_differ_when_values_differ():
    assert not same_answer(r"10 \times 10 = 100", "80")
    assert not same_answer("21234-5568=15666", "15866")
    assert group_answers(["4970", "T-S = 7056-2086 = 4970", "3500"]) == [[0, 1], [2]]


def _run(root, cond):
    d = root / f"r-{cond}"
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"run_id": f"r-{cond}", "arm": "math", "condition": cond,
                                               "keep_low": 3, "keep_high": 7}))
    groups = [{"answer": "90", "members": list(range(6)), "true_correct": False, "accepted": cond == "judge"},
              {"answer": "72+18 = 90", "members": [6, 7, 8], "true_correct": False, "accepted": False},
              {"answer": "5", "members": [9], "true_correct": False, "accepted": cond == "judge"}]
    if cond == "judge":
        for g in groups:
            g["judge_verdict"] = g["accepted"]
    items = [{"id": "p0", "status": "valid", "question": "q", "oracle_answer": "72+18 = 90",
              "solver_answers": ["90"] * 6 + ["72+18 = 90"] * 3 + ["5"], "groups": groups,
              "program": {"ok": True, "output": "90"}}]
    (d / "round_001.json").write_text(json.dumps({"round": 1, "items": items}))
    return A.load_run(d)


def test_audit_and_corrected_truth(tmp_path):
    ck, jd = _run(tmp_path, "checker"), _run(tmp_path, "judge")
    ra = AU.audit_runs([ck, jd])
    x = ra["r-checker"]
    assert x["solver_worked"] == 3 and x["oracle_worked"] == 1
    assert x["truth_flips"] == 2 and x["wrong_to_right"] == 2
    assert x["checker_wrongly_rejected"] == 9 and x["k_changed"] == 1 and x["keep_changed"] == 0
    y = ra["r-judge"]
    assert y["multi_accept_old"] == 1 and y["multi_accept_new"] == 1      # 90 and 5 are different values
    assert y["judge_split_same_value"] == 1                               # "90" accepted, "72+18 = 90" rejected
    # corrected analysis recomputes maths truth; the default keeps the recorded labels
    s_old, s_new = A.AnalysisSettings(block_size=1), A.AnalysisSettings(block_size=1, fix_answer_format=True)
    old = A.item_values(ck, s_old, {})[0]["values"]["solver_accuracy"]
    new = A.item_values(ck, s_new, {})[0]["values"]["solver_accuracy"]
    assert old == (0, 10) and new == (9, 10)


def test_a2_rescore(tmp_path):
    st = tmp_path / "stage3"
    st.mkdir()
    rows = [{"id": "a", "answer": "72+18 = 90", "key": "90", "correct": False},
            {"id": "b", "answer": "5", "key": "5", "correct": True},
            {"id": "c", "answer": None, "key": "7", "correct": False}]
    (st / "a2.json").write_text(json.dumps({"math": rows}))
    out = AU.audit_a2(st)["a2.json"]
    assert out["old_correct"] == 1 and out["new_correct"] == 2 and out["changed"] == ["a"]
