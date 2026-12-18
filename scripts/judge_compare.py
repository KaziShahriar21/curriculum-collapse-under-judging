"""
Weak-judge comparison (read-only, no API calls): maths judge results of several models on the same replies,
from saved judge.jsonl files (row 57's run and later judge-only runs).

    python scripts/judge_compare.py roles_results/roles1/gpt-oss-20b roles_results/roles1/olmo-3-7b-think \
        roles_results/weakjudge1/smollm3-3b

The first folder is the reference. For each model: correct verdicts (no verdict = wrong), wrong replies accepted,
right replies rejected, no verdict (cut off / unreadable), and the paired difference from the reference with a
bootstrap 95% interval. Wrong replies accepted are also compared pairwise (accepted by one model only).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from gpu import roles_core as R  # noqa: E402


def load(d: Path) -> dict:
    rows = [json.loads(line) for line in (d / "judge.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    return {r["id"]: r for r in rows if r["domain"] == "math"}


def main(argv=None) -> str:
    dirs = [Path(a) for a in (argv if argv is not None else sys.argv[1:])]
    if len(dirs) < 2:
        raise SystemExit("Give the reference model's folder first, then one or more others.")
    data = {d.name: load(d) for d in dirs}
    ref = dirs[0].name
    ids = sorted(data[ref])
    for name, rows in data.items():
        if sorted(rows) != ids:
            raise SystemExit(f"{name}: maths replies differ from {ref}'s ({len(rows)} vs {len(ids)})")
    wrong = [i for i in ids if not data[ref][i]["reply_right"]]
    right = [i for i in ids if data[ref][i]["reply_right"]]
    L = [f"# Maths judge comparison ({len(ids)} replies: {len(right)} right, {len(wrong)} wrong; reference {ref})", "",
         "| Model | Correct verdicts | Wrong replies accepted | Right replies rejected | No verdict (cut off) | "
         f"Difference from {ref} (95% CI) |", "|---|---|---|---|---|---|"]
    refc = [R.verdict_correct(data[ref][i]) for i in ids]
    for name, rows in data.items():
        c = [R.verdict_correct(rows[i]) for i in ids]
        fa = sum(rows[i]["verdict"] is True for i in wrong)
        fr = sum(rows[i]["verdict"] is False for i in right)
        nv = sum(rows[i]["verdict"] is None for i in ids)
        co = sum(rows[i]["finish"] == "length" for i in ids)
        if name == ref:
            diff = "-"
        else:
            d, lo, hi = R.paired_diff_ci(c, refc)
            diff = f"{100 * d:+.1f} points ({100 * lo:+.1f} to {100 * hi:+.1f})"
        L.append(f"| {name} | {sum(c)} of {len(ids)} | {fa} of {len(wrong)} | {fr} of {len(right)} | {nv} ({co}) | {diff} |")
    L += ["", "Wrong replies accepted, pairwise with the reference (this model only / reference only / both):", ""]
    for name, rows in data.items():
        if name == ref:
            continue
        a = sum(rows[i]["verdict"] is True and data[ref][i]["verdict"] is not True for i in wrong)
        b = sum(data[ref][i]["verdict"] is True and rows[i]["verdict"] is not True for i in wrong)
        both = sum(rows[i]["verdict"] is True and data[ref][i]["verdict"] is True for i in wrong)
        L.append(f"- {name}: {a} / {b} / {both}")
    text = "\n".join(L) + "\n"
    print(text)
    return text


if __name__ == "__main__":
    main()
