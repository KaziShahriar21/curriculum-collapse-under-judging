import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scripts.label_audit as LA  # noqa: E402


def test_label_audit(tmp_path):
    (tmp_path / "runs/r").mkdir(parents=True)
    (tmp_path / "runs/r/round_001.json").write_text(json.dumps(
        {"round": 1, "items": [{"id": "r001-p00", "question": "Find x."}]}))
    (tmp_path / "analysis/paper").mkdir(parents=True)
    with (tmp_path / "analysis/paper/changed_labels.csv").open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=["run", "round", "item", "answer", "oracle_answer", "old_label",
                                          "new_label", "flag_possible_false_match", "hand_check_ok", "checked_by"])
        w.writeheader()
        w.writerow({"run": "r", "round": 1, "item": "r001-p00", "answer": "x=2, y = 3", "oracle_answer": "3",
                    "flag_possible_false_match": "yes"})
        w.writerow({"run": "r", "round": 1, "item": "r001-p00", "answer": "1+2=3", "oracle_answer": "3",
                    "flag_possible_false_match": ""})
    rows = LA.main(["sheet"], root=tmp_path)
    assert len(rows) == 1 and rows[0]["question"] == "Find x."
    p = tmp_path / "analysis/paper/label_audit.csv"
    text = p.read_text(encoding="utf-8-sig").replace("Find x.,x=2, y = 3,3,yes,,,", "Find x.,\"x=2, y = 3\",3,yes,no,m2,")
    rows = list(csv.DictReader(p.read_text(encoding="utf-8-sig").splitlines()))
    rows[0]["hand_check_ok"], rows[0]["checked_by"] = "no", "m2"
    with p.open("w", encoding="utf-8-sig", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    assert LA.main(["score"], root=tmp_path) == ["no"]
