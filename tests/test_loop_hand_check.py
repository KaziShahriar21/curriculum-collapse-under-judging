"""Hand check of the oracle on the loop's own maths problems (row 48); no API calls."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import scripts.loop_hand_check as L  # noqa: E402


def _run(root, rid, cond):
    d = root / rid
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"run_id": rid, "arm": "math", "condition": cond}))
    items = [{"id": f"r001-p{i:02d}", "status": "valid", "question": f"{rid} Q{i}",
              "oracle_answer": str(i) if i != 3 else "999", "boxed": str(i),
              "program": {"ok": True, "output": str(i)},
              "groups": [{"answer": str(i), "members": list(range(8)), "accepted": True},
                         {"answer": "7777", "members": [8, 9], "accepted": cond == "judge"}]}
             for i in range(12)]
    (d / "round_001.json").write_text(json.dumps({"round": 1, "items": items}))


def _fill(path, fn, cols=None, enc="utf-8-sig"):
    rows = list(csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines()))
    for r in rows:
        fn(r)
    with path.open("w", encoding=enc, newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def test_loop_hand_check(tmp_path):
    runs, out, docs = tmp_path / "runs", tmp_path / "out", tmp_path / "docs"
    ids = ["a", "b", "c", "d"]
    for rid, cond in zip(ids, ["checker", "judge", "checker", "judge"]):
        _run(runs, rid, cond)
    kw = dict(runs_dir=runs, out_dir=out, docs_dir=docs)
    L.main(["sample", "--runs", *ids, "--n", "48"], **kw)
    sheet = out / "hand_check.csv"
    head = sheet.read_text(encoding="utf-8-sig").splitlines()[0]
    assert "oracle" not in head and "program" not in head          # blind
    assert len(list(csv.DictReader(sheet.read_text(encoding="utf-8-sig").splitlines()))) == 48
    # hand answers = the true values (the index); the oracle is wrong on p03; written by Excel in cp1252
    _fill(sheet, lambda r: r.update(hand_answer=r["id"].split("-p")[1].lstrip("0") or "0"), enc="cp1252")
    s = L.main(["score", "--runs", *ids], **kw)
    assert s["pending"] and all(p.endswith("p03") for p in s["pending"])      # oracle disagreed -> review
    _fill(out / "review.csv", lambda r: r.update(final_answer="3", decided_by="M1"))
    s = L.main(["score", "--runs", *ids], **kw)
    assert not s["pending"]
    assert s["oracle"]["n"] == 48 and s["oracle"]["right"] == 44             # wrong on the 4 p03s
    assert s["program"]["share"] == 1.0
    j = s["by_condition"]["judge"]
    assert j["grader_vs_human"]["share"] == 0.5                              # judge accepted the wrong 7777 group
    assert (docs / "LOOP_HAND_CHECK.md").exists()



def test_unclear_review_is_left_out(tmp_path):
    _run(tmp_path, "a", "checker")
    by_run = L.collect(tmp_path, ["a"])
    item3 = [r for r in by_run["a"] if r["oracle_answer"] == "999"][0]     # oracle disagrees with hand
    hand = [{"id": r["id"], "hand_answer": r["program_answer"]} for r in by_run["a"]]
    s = L.score(by_run, hand, [{"id": item3["id"], "final_answer": "unclear"}])
    assert s["unclear"] == [item3["id"]] and not s["pending"]
    assert s["decided"] == len(hand) - 1 and s["oracle"]["n"] == len(hand) - 1


def test_checker_refix_column(tmp_path):
    d = tmp_path / "a"
    d.mkdir()
    (d / "config.json").write_text(json.dumps({"run_id": "a", "arm": "math", "condition": "checker"}))
    items = [{"id": "r001-p00", "status": "valid", "question": "Q", "oracle_answer": "90", "boxed": "90",
              "program": {"ok": True, "output": "90"},
              "groups": [{"answer": "90", "members": list(range(6)), "accepted": True},
                         {"answer": "x = 90", "members": [6, 7, 8], "accepted": False},   # old-matcher reject
                         {"answer": "5", "members": [9], "accepted": False}]}]
    (d / "round_001.json").write_text(json.dumps({"round": 1, "items": items}))
    by_run = L.collect(tmp_path, ["a"])
    s = L.score(by_run, [{"id": by_run["a"][0]["id"], "hand_answer": "90"}], [])
    c = s["by_condition"]["checker"]
    assert c["grader_vs_human"]["right"] == 2 and c["checker_fixed_vs_human"]["right"] == 3
    assert c["checker_changed_by_fix"]["right"] == 1
    assert any("re-made" in line for line in L.report(s))
