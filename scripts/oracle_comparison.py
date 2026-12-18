"""
Free oracle comparison in medicine from data we already have (decision record row 51; post-hoc,
decided 8 Dec 2026 after the main results; no API calls, no cost).

A2 asked both gpt-oss-120b (the oracle) and Qwen3.8-27B (the second oracle) every one of the 500
MedThink-Bench questions, which have expert answer keys. This compares the two models as oracles on the
same questions: accuracy against the key (no answer counts as wrong, and is also reported), a paired
exact McNemar test (questions are independent here), tokens and listed cost per question and per correct
answer, and speed, from the A2 call log at the settings of the final A2 run.

    python scripts/oracle_comparison.py

Reads analysis/stage3/a2.json and logs/stage3-a2-deepinfra.jsonl. Writes docs/ORACLE_COMPARISON.md and
analysis/stage3/oracle_comparison.json.
"""
from __future__ import annotations

import json
import math
import statistics
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from scripts.loop_hand_check import pct, wilson  # noqa: E402
from topic_c import providers  # noqa: E402
from topic_c.config import MODELS, ROLE_SETTINGS  # noqa: E402


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar p-value from the discordant counts b and c."""
    n = b + c
    if n == 0:
        return 1.0
    k = min(b, c)
    p = sum(math.comb(n, i) for i in range(k + 1)) / 2 ** n
    return min(1.0, 2 * p)


def usage_by_model(log_path: Path) -> dict:
    """Latest logged call per (model, question) at the final A2 settings."""
    want = {"oracle": ROLE_SETTINGS["oracle"]["max_tokens"], "second_judge": ROLE_SETTINGS["second_judge"]["max_tokens"]}
    calls = {}
    if not log_path.exists():
        return {}
    for line in log_path.read_text(encoding="utf-8").splitlines():
        try:
            r = json.loads(line)
        except json.JSONDecodeError:
            continue
        iid = r.get("item_id") or ""
        if not iid.startswith("a2-med:") or r.get("error"):
            continue
        role = iid.split(":")[1]
        if (r.get("settings") or {}).get("max_tokens") != want.get(role):
            continue
        calls[(role, iid)] = r
    out = {}
    for (role, _), r in calls.items():
        u = r.get("usage") or {}
        out.setdefault(role, []).append((u.get("prompt_tokens") or 0, u.get("completion_tokens") or 0,
                                         r.get("latency_s"), bool(r.get("cut_off"))))
    return out


def main(argv=None, root: Path = ROOT):
    a2 = json.loads((root / "analysis/stage3/a2.json").read_text(encoding="utf-8"))
    rows = a2["medical"]
    n = len(rows)
    models = {"oracle": ("oracle_120b", MODELS["oracle"]), "second_judge": ("oracle_qwen", MODELS["second_judge"])}
    res = {}
    for role, (field, model) in models.items():
        right = sum(r[field] is not None and r[field] == r["key"] for r in rows)
        none = sum(r[field] is None for r in rows)
        answered = n - none
        right_answered = right
        res[role] = {"model": model, "right": right, "n": n, "acc": right / n, "ci": wilson(right, n),
                     "no_answer": none, "acc_answered": right_answered / answered if answered else None}
    b = sum(r["oracle_120b"] == r["key"] and r["oracle_qwen"] != r["key"] for r in rows)
    c = sum(r["oracle_120b"] != r["key"] and r["oracle_qwen"] == r["key"] for r in rows)
    p = mcnemar_exact(b, c)
    both = [r for r in rows if r["oracle_120b"] is not None and r["oracle_120b"] == r["oracle_qwen"]]
    both_right = sum(r["oracle_120b"] == r["key"] for r in both)
    use = usage_by_model(root / "logs" / f"{providers.run_name('stage3-a2')}.jsonl")
    for role, (field, model) in models.items():
        u = use.get(role, [])
        x = res[role]
        x["calls_logged"] = len(u)
        if u:
            pt, ct = sum(a for a, *_ in u), sum(b_ for _, b_, *_ in u)
            cost = providers.cost(model, pt, ct)
            lat = [l for *_, l, _ in u if l is not None]
            x.update({"prompt_tokens": pt, "completion_tokens": ct, "out_per_q": ct / len(u),
                      "cost": cost, "cost_per_q": cost / len(u) if cost is not None else None,
                      "cost_per_correct": cost / x["right"] if cost is not None and x["right"] else None,
                      "median_latency_s": statistics.median(lat) if lat else None,
                      "cut_off": sum(co for *_, co in u)})
    o, q = res["oracle"], res["second_judge"]
    f = lambda v, d=4: "-" if v is None else f"{v:.{d}f}"
    L = ["# Oracle comparison in medicine, from existing A2 data (row 51; post-hoc, no new calls)", "",
         f"Both models answered the same {n} MedThink-Bench questions with expert keys in A2 (final run, "
         f"max_tokens {ROLE_SETTINGS['oracle']['max_tokens']}). No answer counts as wrong.", "",
         "| Model | Right | Accuracy (95% Wilson) | No answer | Accuracy when answered | Output tokens per question "
         "| Listed cost per question, US$ | Cost per correct answer, US$ | Median seconds per call |",
         "|---|---|---|---|---|---|---|---|---|"]
    for x in (o, q):
        L.append(f"| {x['model']} | {x['right']} of {x['n']} | {pct(x['acc'])} ({pct(x['ci'][0])} to {pct(x['ci'][1])}) "
                 f"| {x['no_answer']} | {pct(x['acc_answered'])} | {f(x.get('out_per_q'), 0)} | {f(x.get('cost_per_q'), 5)} "
                 f"| {f(x.get('cost_per_correct'), 5)} | {f(x.get('median_latency_s'), 1)} |")
    L += ["", f"Paired comparison: gpt-oss-120b right and Qwen wrong on {b} questions, the reverse on {c}; "
              f"exact McNemar p = {p:.3g}. Difference in accuracy: {100 * (o['acc'] - q['acc']):+.1f} points.",
          f"Where both gave the same letter ({len(both)} questions), that letter was right on {both_right} "
          f"({pct(both_right / len(both) if both else None)}).",
          "", "Costs use the listed DeepInfra prices recorded in topic_c/providers.py (Qwen at its promotional price). "
              "Log lines counted: " + ", ".join(f"{x['model']} {x['calls_logged']}" for x in (o, q)) + "."]
    print("\n".join(L))
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs/ORACLE_COMPARISON.md").write_text("\n".join(L) + "\n", encoding="utf-8")
    out = {"oracle": o, "second_judge": q, "mcnemar": {"b": b, "c": c, "p": p},
           "agree": {"n": len(both), "right": both_right}}
    (root / "analysis/stage3/oracle_comparison.json").write_text(json.dumps(out, indent=1, default=str), encoding="utf-8")
    print("\nWrote docs/ORACLE_COMPARISON.md. Paste the report to Claude.")
    return out


if __name__ == "__main__":
    main()
