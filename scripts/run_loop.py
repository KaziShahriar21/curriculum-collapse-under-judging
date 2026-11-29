"""
Run the self-teaching loop for the math or medical arm.

    # see how many calls and tokens a run would take, without any API call:
    python scripts/run_loop.py --arm math --condition judge --rounds 5 --dry-run

    # run it (resumable: run the same command again to continue)
    python scripts/run_loop.py --arm math --condition judge --rounds 5

    # writing arm (A14: one round; 4 tasks x 10 texts, every text scored by both judges)
    python scripts/run_loop.py --arm writing --rounds 1 --tasks 4 --dry-run

Results go to runs/<run id>/ (one JSON file per round); every API call is logged in
logs/<run id>.jsonl. The run id ends with the provider (e.g. stage2-math-judge-deepinfra),
so study runs never share a log with the Groq pilot runs.

If an API call fails (bad key, money used up, server down) the script stops cleanly and
says why; fix it and run the same command again: it continues where it stopped
(finished calls are reused from the log, so nothing is paid for twice).
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c import providers  # noqa: E402
from topic_c.config import PROVIDER  # noqa: E402
from topic_c.loop import Loop, LoopConfig, StopForToday, StopRun, estimate  # noqa: E402

DEFAULT_SEED = 20261022


def build_config(args):
    if args.arm == "writing":
        from topic_c.writing_loop import WritingConfig
        run_id = args.run_id or providers.run_name(f"{args.stage}-writing", PROVIDER)
        return WritingConfig(run_id=run_id, rounds=args.rounds, tasks=args.tasks, samples=args.samples,
                             score_samples=args.score_samples, second_judge=not args.no_second_judge,
                             workers=args.workers, stage=args.stage)
    seed_tag = "" if args.seed == DEFAULT_SEED else f"-s{args.seed}"
    run_id = args.run_id or providers.run_name(f"{args.stage}-{args.arm}-{args.condition}{seed_tag}", PROVIDER)
    return LoopConfig(run_id=run_id, arm=args.arm, condition=args.condition, rounds=args.rounds,
                      problems=args.problems, samples=args.samples, probe_n=args.probe_n,
                      oracle=not args.no_oracle, stage=args.stage, seed=args.seed)


def main(argv=None, client=None, runs_dir=None, log_dir=None, root=ROOT):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--arm", choices=["math", "medical", "writing"], required=True)
    ap.add_argument("--condition", choices=["checker", "judge"], default="judge")
    ap.add_argument("--rounds", type=int, default=5)
    ap.add_argument("--problems", type=int, default=6, help="Challenger problems per round")
    ap.add_argument("--samples", type=int, default=10, help="Solver answers per problem")
    ap.add_argument("--probe-n", type=int, default=0, help="probe questions answered each round")
    ap.add_argument("--no-oracle", action="store_true")
    ap.add_argument("--tasks", type=int, default=4, help="writing: Challenger tasks per round")
    ap.add_argument("--score-samples", type=int, default=3,
                    help="writing: samples per score, averaged (provisional until the SummEval check)")
    ap.add_argument("--no-second-judge", action="store_true", help="writing: skip the Qwen second judge")
    ap.add_argument("--workers", type=int, default=8,
                    help="API calls at the same time (speed only; results do not depend on it)")
    ap.add_argument("--stage", default="stage2")
    ap.add_argument("--seed", type=int, default=DEFAULT_SEED,
                    help="seed for the loop's own random choices; a run with another seed is a replicate "
                         "(its run id gets -s<seed>)")
    ap.add_argument("--run-id", default=None)
    ap.add_argument("--dry-run", action="store_true", help="only print the estimated calls and tokens")
    ap.add_argument("--min-gap", type=float, default=None,
                    help="seconds between calls (default: 0 on DeepInfra, 2 on Groq)")
    ap.add_argument("--skip-verify", action="store_true", help=argparse.SUPPRESS)
    args = ap.parse_args(argv)
    cfg = build_config(args)
    cfg.check()

    print(f"Run id: {cfg.run_id}")
    if args.arm == "writing":
        from topic_c.writing_loop import estimate as w_estimate
        est = w_estimate(cfg)
        print(f"Provider: {PROVIDER}. Estimate (tokens per call are a guess until measured): "
              f"gpt-oss-20b {est['calls_gpt_oss_20b']} calls ~{est['tokens_gpt_oss_20b']:,} tokens; "
              f"second judge {est['calls_second_judge']} calls ~{est['tokens_second_judge']:,} tokens; "
              f"at most about ${est['max_cost_usd']}.")
    else:
        est = estimate(cfg)
        print(f"Provider: {PROVIDER}. Estimate (from measured tokens per call): "
              f"gpt-oss-20b {est['calls_gpt_oss_20b']} calls ~{est['tokens_gpt_oss_20b']:,} tokens; "
              f"gpt-oss-120b {est['calls_gpt_oss_120b']} calls ~{est['tokens_gpt_oss_120b']:,} tokens; "
              f"at most about ${est['max_cost_usd']}.")
    if args.dry_run:
        return None

    if not args.skip_verify:
        import freeze_data
        freeze_data.cmd_verify(None)          # stops with an error if the data changed

    from topic_c.calllog import LoggedLLM
    llm = LoggedLLM(run_id=cfg.run_id, log_dir=log_dir or (root / "logs"), client=client,
                    min_seconds_between_calls=args.min_gap)
    if args.arm == "writing":
        from topic_c.writing_loop import WritingLoop
        loop = WritingLoop(cfg, llm, **({"runs_dir": runs_dir} if runs_dir else {}), root=root)
    else:
        loop = Loop(cfg, llm, **({"runs_dir": runs_dir} if runs_dir else {}), root=root, workers=args.workers)
    try:
        done = loop.run()
    except StopForToday as e:
        print(f"\nStopped: Groq's daily limit was reached ({str(e)[:160]}).\n"
              "Run the same command tomorrow to continue; finished calls are reused.")
        return "stopped"
    except StopRun as e:
        msg = str(e)
        hint = ("Your DeepInfra balance or spending limit is used up: top up / raise the limit on the "
                "Billing page, then rerun." if "BILLING:" in msg else
                "The API key was refused: check LLM_API_KEY in .env." if "AUTH:" in msg else
                "Check the error, then run the same command again.")
        print(f"\nStopped: an API call failed, so the run was paused (nothing was counted as a wrong "
              f"answer).\n  {msg[:400]}\n{hint}\nFinished calls are reused when you rerun.")
        return "stopped"
    print(f"\nDone: {len(done)} rounds in {loop.dir.relative_to(root) if loop.dir.is_relative_to(root) else loop.dir}")
    print("Next: python scripts/stage2_report.py " + cfg.run_id)
    return done


if __name__ == "__main__":
    main()
