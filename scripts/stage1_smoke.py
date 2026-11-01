"""
Stage 1 smoke tests (about 8 API calls). Answers two pilot questions and writes
docs/STAGE1_RESULTS.md. Every call is logged in logs/stage1-smoke.jsonl.

  A9 (part): what are Groq's limits for each of our three models?
     One tiny call per model; Groq returns its rate-limit counters with every reply
     (requests per day, tokens per minute, how many are left, when they reset).
     Then three calls to gpt-oss-20b with max_tokens 4096 / 8192 / 16384, to see which
     sizes the free tier accepts (Groq counts max_tokens against the per-minute limit).

  A8: does Groq return token probabilities (logprobs)?
     One writing_judge call (Coherence) to gpt-oss-20b and one to the second judge,
     asking for logprobs. G-Eval weights the 1-5 score by these probabilities; if they
     are missing we use the planned fallback (score several times and average).

Run (from the repository root, with GROQ_API_KEY in .env):
    python scripts/stage1_smoke.py
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c.calllog import LoggedLLM  # noqa: E402
from topic_c.config import MODELS  # noqa: E402
from topic_c.writing import judge_messages, load_criteria  # noqa: E402

OUT = ROOT / "docs" / "STAGE1_RESULTS.md"
TINY = [{"role": "user", "content": "Reply with the single word OK."}]


def _lp_entries(logprobs):
    """List of {token, logprob, top_logprobs:[...]} from a logged logprobs object."""
    if not logprobs:
        return []
    if isinstance(logprobs, dict):
        return logprobs.get("content") or []
    return []


def score_token_probs(rec):
    """Find the token that holds the 1-5 score and return the top alternatives."""
    import math
    for e in _lp_entries(rec.get("logprobs")):
        tok = (e.get("token") or "").strip()
        if tok in {"1", "2", "3", "4", "5"}:
            alts = {}
            for a in e.get("top_logprobs") or []:
                t = (a.get("token") or "").strip()
                if t in {"1", "2", "3", "4", "5"}:
                    alts[t] = round(math.exp(a.get("logprob", -99)), 3)
            return tok, alts
    return None, {}


def main(argv=None, client=None, log_dir=ROOT / "logs", out_path: Path = OUT):
    llm = LoggedLLM(run_id="stage1-smoke", log_dir=log_dir, client=client,
                    min_seconds_between_calls=3.0)
    common = dict(arm="calibration", condition="none", round=0, stage="stage1")
    lines = [f"# Stage 1 smoke test results",
             f"",
             f"Run: {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} UTC. "
             f"Calls are in `logs/stage1-smoke.jsonl`.",
             f""]

    # ---------------- A9: limits per model ----------------
    print("A9: rate limits per model", flush=True)
    lines += ["## A9: Groq limits per model (from the rate-limit counters Groq sends back)", "",
              "| Model | Requests per day (limit) | Requests left today | Tokens per minute (limit) "
              "| Tokens left this minute | Call OK? |",
              "|---|---|---|---|---|---|"]
    a9 = {}
    for key in ("loop", "oracle", "second_judge"):
        model = MODELS[key]
        print(f"  calling {model} ...", flush=True)
        rec = llm.call(TINY, model, role="other", item_id=f"limits:{key}",
                       max_tokens=256, temperature=0.0, use_cache=False, **common)
        h = rec.get("rate_limits") or {}
        a9[model] = h
        lines.append(f"| {model} | {h.get('x-ratelimit-limit-requests', '?')} | "
                     f"{h.get('x-ratelimit-remaining-requests', '?')} | "
                     f"{h.get('x-ratelimit-limit-tokens', '?')} | "
                     f"{h.get('x-ratelimit-remaining-tokens', '?')} | "
                     f"{'yes' if rec.get('error') is None else 'NO: ' + str(rec['error'])[:120]} |")
        print(f"    {h if h else 'no rate-limit headers returned'}", flush=True)
    lines += ["", "Groq does not report its tokens-per-DAY limit in these counters; read it on "
              "https://console.groq.com/settings/limits and add it here by hand.", ""]

    # ---------------- A9: which max_tokens sizes are accepted ----------------
    print("A9: max_tokens sizes on gpt-oss-20b", flush=True)
    lines += ["## A9: which max_tokens values the free tier accepts (gpt-oss-20b)", "",
              "| max_tokens | Result | Tokens actually used |", "|---|---|---|"]
    size_results = {}
    for mt in (4096, 8192, 16384):
        print(f"  max_tokens={mt} ...", flush=True)
        rec = llm.call(TINY, MODELS["loop"], role="other", item_id=f"max_tokens:{mt}",
                       max_tokens=mt, temperature=0.0, use_cache=False, **common)
        ok = rec.get("error") is None
        size_results[mt] = ok
        used = (rec.get("usage") or {}).get("total_tokens")
        lines.append(f"| {mt} | {'accepted' if ok else 'REJECTED: ' + str(rec['error'])[:160]} | {used} |")
        print(f"    {'accepted' if ok else 'rejected'}", flush=True)
    lines.append("")

    # ---------------- A8: logprobs ----------------
    print("A8: token probabilities (logprobs)", flush=True)
    lines += ["## A8: are token probabilities (logprobs) returned?", "",
              "| Model | Returned? | Score given | Probabilities of 1-5 at the score position |",
              "|---|---|---|---|"]
    from check_prompts import PERSUASIVE_TASK, PERSUASIVE_TEXT
    crit = load_criteria()[0]
    p, msgs = judge_messages(crit, PERSUASIVE_TASK, PERSUASIVE_TEXT)
    a8 = {}
    for key in ("loop", "second_judge"):
        model = MODELS[key]
        print(f"  calling {model} ...", flush=True)
        rec = llm.call(msgs, model, role="judge" if key == "loop" else "second_judge",
                       item_id="logprobs:coherence", prompt_id=p.prompt_id, prompt_version=p.version,
                       logprobs=True, top_logprobs=5, temperature=0.1, max_tokens=4096,
                       use_cache=False, **common)
        if rec.get("error"):
            a8[model] = "error"
            lines.append(f"| {model} | NO (error: {str(rec['error'])[:140]}) | - | - |")
        else:
            entries = _lp_entries(rec.get("logprobs"))
            tok, alts = score_token_probs(rec)
            a8[model] = bool(entries)
            lines.append(f"| {model} | {'yes' if entries else 'no'} | {tok or '-'} | "
                         f"{json.dumps(alts) if alts else '-'} |")
        print(f"    {a8[model]}", flush=True)
    lines += ["", "If both say **no**, the writing judge uses the planned fallback (A8): sample the "
              "score several times and average, as G-Eval describes (p. 4).", ""]

    # ---------------- summary ----------------
    lines += ["## What this means", ""]
    tpm = a9.get(MODELS["loop"], {}).get("x-ratelimit-limit-tokens")
    rpd = a9.get(MODELS["loop"], {}).get("x-ratelimit-limit-requests")
    if tpm:
        lines.append(f"- gpt-oss-20b: {tpm} tokens per minute and {rpd} requests per day on this key.")
    largest = max([m for m, ok in size_results.items() if ok], default=None)
    lines.append(f"- Largest max_tokens accepted for gpt-oss-20b: {largest}." if largest
                 else "- No max_tokens size was accepted; check the errors above.")
    lines.append("- Use these numbers for the budget decision (decision record item 13).")
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path}. "
          "Paste it to the group (and to Claude).")
    return a9, size_results, a8


if __name__ == "__main__":
    main()
