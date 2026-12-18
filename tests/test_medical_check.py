"""Medical reference check (row 50) on simulated runs; no API calls."""
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import scripts.medical_check as M  # noqa: E402


def _run(root, rid):
    d = root / rid
    d.mkdir(parents=True)
    items = [{"id": f"r001-p{i:02d}", "status": "valid", "question": f"{rid} Q{i}\nA. x\nB. y\nC. z\nD. w",
              "oracle_answer": "A" if i % 5 else "B", "answer_key": "A",
              "groups": [{"answer": "A", "members": list(range(7)), "accepted": True},
                         {"answer": "C", "members": [7, 8, 9], "accepted": i % 2 == 0}]} for i in range(30)]
    (d / "round_001.json").write_text(json.dumps({"round": 1, "items": items}))
    (root.parent / "o2").mkdir(exist_ok=True)
    (root.parent / "o2" / f"{rid}.jsonl").write_text("".join(
        json.dumps({"run_id": rid, "item_id": it["id"], "oracle2": "A", "oracle": it["oracle_answer"],
                    "agree": it["oracle_answer"] == "A"}) + "\n" for it in items))


def _edit(path, fn):
    rows = list(csv.DictReader(path.read_text(encoding="utf-8-sig").splitlines()))
    cols = list(rows[0].keys())
    for r in rows:
        fn(r)
        cols += [k for k in r if k not in cols]
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=cols)
        w.writeheader()
        w.writerows(rows)


def test_medical_check(tmp_path):
    runs, out, docs = tmp_path / "runs", tmp_path / "out", tmp_path / "docs"
    for rid in M.MED_RUNS:
        _run(runs, rid)
    kw = dict(runs_dir=runs, out_dir=out, docs_dir=docs)
    o2 = ["--oracle2-dir", str(tmp_path / "o2")]
    M.main(["sample", *o2], **kw)
    q = (out / "questions.csv").read_text(encoding="utf-8-sig")
    assert len(list(csv.DictReader(q.splitlines()))) == 40 and "oracle" not in q.lower()
    ref = out / "reference.csv"
    ref.write_text(q, encoding="utf-8-sig")
    first = {}

    def fill(r):
        first.setdefault("u", r["id"])
        r["reference_answer"] = "uncertain" if r["id"] == first["u"] else "A"
        r["source"], r["reason"] = "PMID 1", "because"
    _edit(ref, fill)
    s = M.main(["score", *o2], **kw)
    assert s["unchecked"]                                          # citations not yet checked
    _edit(ref, lambda r: r.update(citation_ok="yes", checked_by="m2"))
    s = M.main(["score", *o2], **kw)
    assert s["used"] == 39 and len(s["left_out"]) == 1
    assert s["n_disagree"] == s["vs_reference"]["oracle_answer"]["n"] - s["vs_reference"]["oracle_answer"]["right"]
    assert s["vs_reference"]["oracle2_answer"]["share"] == 1.0
    assert s["vs_truth"] is None and s["pending_review"]
    rev = (out / "review.csv").read_text(encoding="utf-8-sig")
    assert "PMID" not in rev and "oracle" not in rev.lower()       # reviewer sees the question only
    k = {}

    def answer(r):
        k["n"] = k.get("n", 0) + 1
        r["reviewer_answer"] = "unsure" if k["n"] == 1 else "B"
        r["reviewer"], r["qualification"] = "X", "final-year MBBS student"
    _edit(out / "review.csv", answer)
    s = M.main(["score", *o2], **kw)
    assert s["all_reviewed"] and len(s["unsure"]) == 1
    assert s["vs_truth"]["oracle_answer"]["share"] == 1.0          # reviewer sided with the oracle here
    assert "After the medical reviewer" in (docs / "MEDICAL_CHECK.md").read_text(encoding="utf-8")
