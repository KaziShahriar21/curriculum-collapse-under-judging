"""
A9: how many calls and tokens we actually use, from the call logs.

    python scripts/token_report.py                 # all logs in logs/
    python scripts/token_report.py stage2-math-judge stage2-medical-judge

Prints one row per run, model and role (calls, average tokens per call, total tokens),
and the total per model per day, next to the free-tier daily limit of 200,000 tokens.
Cached replays are not counted (they cost nothing). Writes docs/TOKEN_REPORT.md.
"""

from __future__ import annotations

import json
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.calllog import read_log  # noqa: E402

DAILY = 200_000


def main(argv=None, log_dir: Path = ROOT / "logs", out: Path = ROOT / "docs" / "TOKEN_REPORT.md"):
    argv = argv if argv is not None else sys.argv[1:]
    files = [Path(log_dir) / f"{a}.jsonl" for a in argv] if argv else sorted(Path(log_dir).glob("*.jsonl"))
    rows = defaultdict(lambda: {"calls": 0, "prompt": 0, "completion": 0, "errors": 0})
    per_day = defaultdict(int)
    for f in files:
        if not f.exists():
            print(f"(no log {f.name})")
            continue
        for r in read_log(f):
            key = (r.get("run_id"), r.get("model_requested"), r.get("role"))
            row = rows[key]
            if r.get("error"):
                row["errors"] += 1
                continue
            u = r.get("usage") or {}
            row["calls"] += 1
            row["prompt"] += u.get("prompt_tokens") or 0
            row["completion"] += u.get("completion_tokens") or 0
            per_day[((r.get("timestamp_utc") or "")[:10], r.get("model_requested"))] += u.get("total_tokens") or 0
    lines = ["# Token use (A9)", "", "| Run | Model | Role | Calls | Avg tokens per call | Total tokens | Failed calls |",
             "|---|---|---|---|---|---|---|"]
    for (run, model, role), v in sorted(rows.items(), key=lambda x: tuple(str(p) for p in x[0])):
        tot = v["prompt"] + v["completion"]
        avg = round(tot / v["calls"]) if v["calls"] else 0
        lines.append(f"| {run} | {model} | {role} | {v['calls']} | {avg:,} | {tot:,} | {v['errors']} |")
    lines += ["", "## Per model per day (UTC) vs the free-tier limit of 200,000 tokens", "",
              "| Day | Model | Tokens | Share of daily limit |", "|---|---|---|---|"]
    for (day, model), t in sorted(per_day.items()):
        lines.append(f"| {day} | {model} | {t:,} | {t / DAILY:.0%} |")
    text = "\n".join(lines) + "\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    return rows, per_day


if __name__ == "__main__":
    main()
