"""
Hand audit of the maths labels changed by the answer-matcher fix (row 47; paper Section 8.5).

  python scripts/label_audit.py sheet
      -> analysis/paper/label_audit.csv: the flagged rows of changed_labels.csv (or all rows with --all),
         each with its question, so the checker can judge without opening the run files.
         Fill hand_check_ok (yes / no / unsure) and checked_by. "yes" = the Solver's answer, read as a whole,
         really gives the value the question asks for, the same as the oracle's answer. "no" = the match is
         accidental (for example the last "=" picks out an intermediate value or the wrong part).
  python scripts/label_audit.py score
      -> counts, and the list of "no" rows (those labels go back to wrong in the paper's figures).
"""
from __future__ import annotations

import argparse
import csv
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.loop_hand_check import _read_csv, _write_csv  # noqa: E402

COLS = ["run", "round", "item", "question", "answer", "oracle_answer", "flag_possible_false_match",
        "hand_check_ok", "checked_by", "notes"]


def questions(runs_dir: Path, run: str) -> dict:
    out = {}
    for f in sorted((runs_dir / run).glob("round_*.json")):
        for it in json.loads(f.read_text(encoding="utf-8"))["items"]:
            out[it["id"]] = it.get("question")
    return out


def main(argv=None, root: Path = ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("step", choices=["sheet", "score"])
    ap.add_argument("--all", action="store_true", help="include unflagged rows too")
    a = ap.parse_args(argv)
    src, out = root / "analysis/paper/changed_labels.csv", root / "analysis/paper/label_audit.csv"
    if a.step == "sheet":
        if out.exists():
            raise SystemExit(f"{out} already exists; delete it only if nothing was filled in.")
        rows = [r for r in _read_csv(src) if a.all or r.get("flag_possible_false_match") == "yes"]
        cache = {}
        for r in rows:
            q = cache.setdefault(r["run"], questions(root / "runs", r["run"]))
            r["question"] = q.get(r["item"], "")
        _write_csv(out, COLS, rows)
        print(f"Wrote {len(rows)} rows to {out}. Fill hand_check_ok (yes/no/unsure) and checked_by, then run: score")
        return rows
    rows = _read_csv(out)
    vals = [(r.get("hand_check_ok") or "").strip().lower() for r in rows]
    blank = sum(v == "" for v in vals)
    print(f"Label audit: {len(rows)} rows; yes {vals.count('yes')}, no {vals.count('no')}, "
          f"unsure {vals.count('unsure')}, blank {blank}.")
    for r, v in zip(rows, vals):
        if v == "no":
            print(f"  NO: {r['run']} {r['item']}: answer {r['answer']!r} vs oracle {r['oracle_answer']!r}")
    if blank:
        print("Not finished: fill the blank rows.")
    else:
        print("Paste this to Claude.")
    return vals


if __name__ == "__main__":
    main()
