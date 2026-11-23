"""
Generate the G-Eval evaluation steps for the writing judge, ONCE, and freeze them.

What it does
  For each criterion in prompts/writing_criteria.md it asks the loop judge model
  (gpt-oss-20b) to write 3-4 numbered evaluation steps, using
  prompts/writing_steps_generator.txt. This is G-Eval's "auto chain-of-thought"
  (Liu et al., 2023, pp. 2-3). Every call is logged in logs/stage0-eval-steps-<provider>.jsonl.
  The steps are saved to prompts/writing_eval_steps.json, which is then made
  read-only. The writing judge reads its steps from that file for the whole study.

Run (from the repository root, with the API key in .env):
    python scripts/generate_eval_steps.py

If a reply is not 3-4 numbered steps, the script asks again (up to 3 tries per
criterion) and reports which criterion failed.

After it finishes, the group READS the steps (they are part of the prompt sign-off).
Do not hand-edit them. If the group rejects them, record why in the decision record
and rerun with:
    python scripts/generate_eval_steps.py --force --reason "<why>"
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import stat
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.calllog import LoggedLLM  # noqa: E402
from topic_c.config import MODELS, ROLE_SETTINGS  # noqa: E402
from topic_c.prompts import load_prompt  # noqa: E402
from topic_c.writing import STEPS_FILE, count_numbered_steps, load_criteria  # noqa: E402

MAX_TRIES = 3


def main(argv=None, client=None, log_dir=ROOT / "logs", out_path: Path = STEPS_FILE):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--force", action="store_true", help="replace an existing frozen file")
    ap.add_argument("--reason", default=None, help="required with --force")
    ap.add_argument("--model", default=MODELS["loop"])
    args = ap.parse_args(argv)

    if out_path.exists() and not args.force:
        raise SystemExit(f"{out_path.name} already exists and is frozen. "
                         "Use --force --reason \"...\" only if the group agreed to regenerate.")
    if args.force and not args.reason:
        raise SystemExit("--force needs --reason \"...\" (also record it in the decision record).")

    prompt = load_prompt("writing_steps_generator")
    from topic_c import providers
    llm = LoggedLLM(run_id=providers.run_name("stage0-eval-steps"), log_dir=log_dir, client=client)
    settings = ROLE_SETTINGS["steps_generator"]

    results, failed = {}, []
    for crit in load_criteria():
        messages = prompt.render(criterion_definition=crit.definition)
        attempts = []
        for i in range(MAX_TRIES):
            rec = llm.call(messages, args.model, arm="writing", condition="none", round=0,
                           role="steps_generator", item_id=f"criterion:{crit.name}",
                           sample_index=i, prompt_id=prompt.prompt_id,
                           prompt_version=prompt.version, stage="stage0", **settings)
            attempts.append(rec["record_id"])
            text = (rec.get("response_text") or "").strip()
            n = count_numbered_steps(text)
            if rec.get("error") is None and 3 <= n <= 4 and rec.get("finish_reason") != "length":
                results[crit.name] = {
                    "applies_to": crit.applies_to,
                    "definition": crit.definition,
                    "steps": text,
                    "record_id": rec["record_id"],
                    "attempt_record_ids": attempts,
                    "model_requested": rec["model_requested"],
                    "model_returned": rec.get("model_returned"),
                    "settings": rec["settings"],
                }
                print(f"OK    {crit.name} ({n} steps, try {i + 1})")
                break
            print(f"retry {crit.name}: try {i + 1} gave {n} numbered steps"
                  f"{'; error: ' + rec['error'] if rec.get('error') else ''}")
        else:
            failed.append(crit.name)

    if failed:
        raise SystemExit(f"Not frozen. No valid steps for: {failed}. "
                         "See logs/stage0-eval-steps.jsonl, then rerun.")

    payload = {
        "generated_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "generator_prompt_id": prompt.prompt_id,
        "generator_prompt_version": prompt.version,
        "generator_prompt_sha256": prompt.sha256,
        "regenerated_reason": args.reason,
        "criteria": results,
    }
    if out_path.exists():
        out_path.chmod(out_path.stat().st_mode | stat.S_IWUSR)
    out_path.write_text(json.dumps(payload, indent=2, ensure_ascii=False), encoding="utf-8")
    out_path.chmod(out_path.stat().st_mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)
    print(f"\nFrozen: {out_path.relative_to(ROOT) if out_path.is_relative_to(ROOT) else out_path}")
    print("Next: read the steps with  python scripts/check_prompts.py  (they appear in the writing_judge preview).")
    return payload


if __name__ == "__main__":
    main()
