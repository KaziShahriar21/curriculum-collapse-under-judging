"""
A9: how many calls, tokens and dollars we actually use, from the call logs.

    python scripts/token_report.py                 # all logs in logs/
    python scripts/token_report.py stage2-math-judge-deepinfra

Prints one row per run, model and role (calls, average tokens per call, total tokens,
estimated cost, cut-off replies), and the total per provider, model and day.
Cost uses the prices in topic_c/providers.py (provider's list price on 6 Nov 2026);
the provider's own dashboard is what you are actually billed.
Cached replays are not counted (they cost nothing). Writes docs/TOKEN_REPORT.md.
"""

from __future__ import annotations

import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c import providers  # noqa: E402
from topic_c.calllog import is_api_failure, read_log  # noqa: E402


def _cost(provider, model, p, c):
    try:
        return providers.cost(model, p, c, provider)
    except RuntimeError:
        return None


def _usd(x):
    return "-" if x is None else f"${x:,.4f}" if x < 1 else f"${x:,.2f}"


def main(argv=None, log_dir: Path = ROOT / "logs", out: Path = ROOT / "docs" / "TOKEN_REPORT.md"):
    argv = argv if argv is not None else sys.argv[1:]
    files = [Path(log_dir) / f"{a}.jsonl" for a in argv] if argv else sorted(Path(log_dir).glob("*.jsonl"))
    rows = defaultdict(lambda: {"calls": 0, "prompt": 0, "completion": 0, "errors": 0, "cut_off": 0, "usd": 0.0})
    per_day = defaultdict(int)
    usd_day = defaultdict(float)
    for f in files:
        if not f.exists():
            print(f"(no log {f.name})")
            continue
        for r in read_log(f):
            prov = r.get("provider") or "groq"
            key = (r.get("run_id"), prov, r.get("model_requested"), r.get("role"))
            row = rows[key]
            if is_api_failure(r):
                row["errors"] += 1
                continue
            u = r.get("usage") or {}
            p, c = u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0
            row["calls"] += 1
            row["prompt"] += p
            row["completion"] += c
            row["cut_off"] += bool(r.get("cut_off") or r.get("finish_reason") == "length")
            usd = _cost(prov, r.get("model_requested"), p, c) or 0.0
            row["usd"] += usd
            day = ((r.get("timestamp_utc") or "")[:10], prov, r.get("model_requested"))
            per_day[day] += u.get("total_tokens") or (p + c)
            usd_day[day] += usd
    lines = ["# Token use and cost (A9)", "",
             "| Run | Provider | Model | Role | Calls | Avg tokens per call | Total tokens | Est. cost | Cut off | Failed calls |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    total = 0.0
    for (run, prov, model, role), v in sorted(rows.items(), key=lambda x: tuple(str(p) for p in x[0])):
        tot = v["prompt"] + v["completion"]
        avg = round(tot / v["calls"]) if v["calls"] else 0
        total += v["usd"]
        lines.append(f"| {run} | {prov} | {model} | {role} | {v['calls']} | {avg:,} | {tot:,} | {_usd(v['usd'])} | "
                     f"{v['cut_off']} | {v['errors']} |")
    lines += ["", f"Estimated total: {_usd(total)} (Groq rows were free-tier calls; their cost is what "
              "they would have cost on Groq's paid plan).", "",
              "## Per provider, model and day (UTC)", "",
              "| Day | Provider | Model | Tokens | Est. cost |", "|---|---|---|---|---|"]
    for (day, prov, model), t in sorted(per_day.items(), key=lambda x: tuple(str(p) for p in x[0])):
        lines.append(f"| {day} | {prov} | {model} | {t:,} | {_usd(usd_day[(day, prov, model)])} |")
    text = "\n".join(lines) + "\n"
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(text, encoding="utf-8")
    print(text)
    return rows, per_day


if __name__ == "__main__":
    main()
