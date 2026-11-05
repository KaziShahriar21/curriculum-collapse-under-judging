"""
Provider check (about 6 calls, well under one US cent). Run once after switching to a new
provider, before any study run. Writes docs/PROVIDER_CHECK.md; calls are logged in
logs/provider-check-<provider>.jsonl.

  1. Each of our three models answers a tiny request under the exact name we use, and we
     record the name the API says it used.
  2. gpt-oss-20b accepts our settings: reasoning_effort=medium and max_tokens=16384
     (the Challenger's setting, and DeepInfra's maximum).
  3. Where the reasoning comes back (separate field, or <think> text inside the answer).
  4. A8 again: are token probabilities (logprobs) returned? (writing judge, Coherence)

    python scripts/provider_check.py
"""

from __future__ import annotations

import datetime as dt
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c import providers  # noqa: E402
from topic_c.calllog import LoggedLLM  # noqa: E402
from topic_c.config import MODELS, PROVIDER, ROLE_SETTINGS  # noqa: E402
from topic_c.writing import judge_messages, load_criteria  # noqa: E402

TINY = [{"role": "user", "content": "What is 17 + 25? Reply with the number only."}]


def _yes(ok):
    return "yes" if ok else "NO"


def main(argv=None, client=None, log_dir=ROOT / "logs", out_path: Path = ROOT / "docs" / "PROVIDER_CHECK.md"):
    from stage1_smoke import _lp_entries, score_token_probs
    run_id = providers.run_name("provider-check")
    llm = LoggedLLM(run_id=run_id, log_dir=log_dir, client=client)
    common = dict(arm="calibration", condition="none", round=0, stage="provider-check", use_cache=False)
    lines = ["# Provider check", "",
             f"Provider: **{PROVIDER}** ({providers.get(PROVIDER)['base_url']}). "
             f"Run: {dt.datetime.now(dt.timezone.utc).isoformat(timespec='seconds')} UTC. "
             f"Calls are in `logs/{run_id}.jsonl`.", "",
             "## 1-3. Our models and settings", "",
             "| Job | Model asked | Model returned | Settings | Call OK? | Reply | Reasoning returned as |",
             "|---|---|---|---|---|---|---|"]
    ok_all = True
    for key, role in (("loop", "challenger"), ("oracle", "oracle"), ("second_judge", "second_judge")):
        model = MODELS[key]
        settings = dict(ROLE_SETTINGS[role])
        settings["temperature"] = 0.0
        print(f"  calling {model} ({role} settings) ...", flush=True)
        rec = llm.call(TINY, model, role=role if role != "challenger" else "other",
                       item_id=f"provider-check:{key}", **settings, **common)
        ok = rec.get("error") is None and "42" in (rec.get("response_text") or "")
        ok_all &= ok
        text = (rec.get("response_text") or "").strip().replace("\n", " ")
        where = ("separate field" if rec.get("reasoning_text") else
                 "<think> in the reply" if "<think>" in text else "not shown")
        shown = ", ".join(f"{k}={v}" for k, v in settings.items() if k != "temperature")
        err = f"NO: {str(rec.get('error'))[:200]}" if rec.get("error") else _yes(ok)
        lines.append(f"| {role} | {model} | {rec.get('model_returned')} | {shown} | {err} | "
                     f"{text[-40:] or '-'} | {where} |")
        print(f"    {err}  ({rec.get('latency_s')} s)", flush=True)

    lines += ["", "## 4. A8: are token probabilities (logprobs) returned?", "",
              "| Model | Returned? | Score given | Probabilities of 1-5 at the score position |",
              "|---|---|---|---|"]
    from check_prompts import PERSUASIVE_TASK, PERSUASIVE_TEXT
    crit = load_criteria()[0]
    p, msgs = judge_messages(crit, PERSUASIVE_TASK, PERSUASIVE_TEXT)
    a8 = {}
    for key, role in (("loop", "judge"), ("second_judge", "second_judge")):
        model = MODELS[key]
        print(f"  logprobs test {model} ...", flush=True)
        rec = llm.call(msgs, model, role=role, item_id="logprobs:coherence", prompt_id=p.prompt_id,
                       prompt_version=p.version, logprobs=True, top_logprobs=5,
                       **ROLE_SETTINGS[role], **common)
        if rec.get("error"):
            a8[model] = "error"
            lines.append(f"| {model} | NO (error: {str(rec['error'])[:160]}) | - | - |")
        else:
            entries = _lp_entries(rec.get("logprobs"))
            tok, alts = score_token_probs(rec)
            a8[model] = bool(entries)
            lines.append(f"| {model} | {_yes(bool(entries))} | {tok or '-'} | {json.dumps(alts) if alts else '-'} |")
        print(f"    {a8[model]}", flush=True)
    lines += ["", "If logprobs come back, we still keep the planned sample-and-average method for "
              "the writing judge (decided in Stage 1, A8), unless the group decides otherwise.", "",
              "## Result", "",
              ("- All three models answered under our names: **OK to continue** with the prompt check."
               if ok_all else "- **A model call failed or gave a wrong answer: stop and paste this file to Claude.**")]
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(f"\nWrote {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path}. Paste it to Claude.")
    return ok_all, a8


if __name__ == "__main__":
    main()
