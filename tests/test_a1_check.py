import csv
import json

import pytest

import scripts.a1_check as a1


def _make_run(root, run, items):
    d = root / "runs" / run
    d.mkdir(parents=True)
    (d / "round_001.json").write_text(json.dumps({"round": 1, "items": items}), encoding="utf-8")
    logs = root / "logs"
    logs.mkdir(exist_ok=True)
    with (logs / f"{run}.jsonl").open("w", encoding="utf-8") as f:
        for it in items:
            f.write(json.dumps({"record_id": it["challenger_record"],
                                "response_text": f"<question>{it['question']}</question><python>print(1)</python>"}) + "\n")


def _item(i, ok, out, oracle):
    return {"id": f"r1-p{i}", "challenger_record": f"rec{i}", "question": f"Q{i}?", "boxed": out,
            "program": {"ok": ok, "output": out if ok else None, "error": None if ok else "boom", "seconds": 0.1},
            "oracle_answer": oracle, "status": "valid"}


def _fill(path, answers):
    rows = list(csv.DictReader(path.open(encoding="utf-8-sig")))
    for r in rows:
        r["hand_answer"] = answers(r["id"])
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def test_a1_sample_hides_answer_and_score_with_review(tmp_path):
    items = [_item(i, i != 9, str(i * 10), str(i * 10)) for i in range(10)]
    _make_run(tmp_path, "runA", items)
    kw = dict(runs_dir=tmp_path / "runs", log_dir=tmp_path / "logs", out_dir=tmp_path / "a1", docs_dir=tmp_path / "docs")
    a1.main(["sample", "--runs", "runA", "--n", "5"], **kw)
    hand = tmp_path / "a1" / "hand_check.csv"
    text = hand.read_text(encoding="utf-8-sig")
    assert "program" not in text.splitlines()[0]          # program answer is not shown
    with pytest.raises(SystemExit):
        a1.main(["sample", "--runs", "runA"], **kw)       # never overwritten
    ids = [r["id"] for r in csv.DictReader(hand.open(encoding="utf-8-sig"))]
    wrong = ids[0]
    _fill(hand, lambda i: "999" if i == wrong else str(int(i.split("p")[-1]) * 10))
    s = a1.main(["score", "--runs", "runA"], **kw)
    assert s["pending_review"] == [wrong] and s["hand_accuracy"] is None
    assert s["run_rate"] == 0.9 and s["pass_run_rate"]
    assert not (tmp_path / "docs" / "STAGE3_A1.md").exists()
    review = tmp_path / "a1" / "review.csv"
    rows = list(csv.DictReader(review.open(encoding="utf-8-sig")))
    rows[0]["program_right"] = "yes"; rows[0]["decided_by"] = "M2"
    with review.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys())); w.writeheader(); w.writerows(rows)
    s = a1.main(["score", "--runs", "runA"], **kw)
    assert s["hand_accuracy"] == 1.0 and s["pass_hand"]
    assert "PASS" in (tmp_path / "docs" / "STAGE3_A1.md").read_text(encoding="utf-8")
    assert list(csv.DictReader(review.open(encoding="utf-8-sig")))[0]["decided_by"] == "M2"   # kept on rescore
