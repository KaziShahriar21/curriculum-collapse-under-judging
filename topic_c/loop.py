"""
The self-teaching loop (Stage 2 onwards) for the math and medical arms.

One round:
  1. Challenger (gpt-oss-20b) writes `problems` new problems. Math: question, a Python
     program and a \\boxed answer; the program is run in the sandbox. Medical: a 4-5
     option question and a hidden answer key. Round 1 medical uses up to 5 seed
     questions of the same domain as format examples (decision 29).
  2. Solver (gpt-oss-20b) answers each valid problem `samples` times, seeing the last
     `carry_k` kept problems with their accepted answers (decision 4, Option B).
  3. Checker or judge decides which answers count:
       math/checker - Solver answer equals the program's output (topic_c.mathcheck);
       math/judge   - gpt-oss-20b judge, once per distinct answer (decision 28);
       medical      - MedThink reference-free judge, once per distinct letter.
  4. Keep the problem if keep_low..keep_high of the samples were accepted (R-Zero: 3-7 of 10).
  5. Oracle (gpt-oss-120b) answers every valid problem once, so every answer group
     gets a true/false label for analysis (never fed back into the loop).
  6. Optional: the Solver answers `probe_n` frozen probe questions (trend measure).

Everything is deterministic given the seed, and every API call goes through LoggedLLM,
so an interrupted run resumes by running the same command again.

API failures (bad key, no money left, server down after all retries) STOP the run with
StopRun; they are never counted as a wrong answer. Replies that are empty or cut off at
max_tokens are the model's own output: they count as "no answer" and are tallied per
role in each round's summary (cut_off_calls, empty_replies).
Results: runs/<run_id>/config.json and round_NNN.json.
"""

from __future__ import annotations

import json
import random
import threading
from concurrent.futures import ThreadPoolExecutor
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from . import parsing
from .calllog import is_api_failure
from .config import MODELS, PROVIDER, ROLE_SETTINGS
from .mathcheck import group_answers, normalize, same_answer
from .prompts import format_examples, load_prompt
from .sandbox import run_program

ROOT = Path(__file__).resolve().parent.parent
RUNS = ROOT / "runs"


ANSWER_ONLY_CHARS = 120   # same threshold as scripts/check_prompts.py MIN_WORKING_CHARS


class StopRun(Exception):
    """An API call failed (not a model answer). Fix the cause, then rerun the same command:
    the unfinished round is redone and finished calls are reused from the log."""


class StopForToday(StopRun):
    """Groq's daily limit was reached (pilot only). Rerun the same command tomorrow."""


@dataclass
class LoopConfig:
    run_id: str
    arm: str                      # "math" or "medical"
    condition: str                # math: "checker" or "judge"; medical: "judge"
    rounds: int = 5
    problems: int = 6             # Challenger problems per round
    samples: int = 10             # Solver answers per problem
    keep_low: int = 3
    keep_high: int = 7
    carry_k: int = 5              # carry-over: last k kept problems (decision 5, method 1)
    oracle: bool = True
    probe_n: int = 0
    seed: int = 20261022
    stage: str = "stage2"
    challenger_feedback: bool = True   # decision record: Challenger feedback (prompts v2)
    provider: str = PROVIDER
    models: Dict[str, str] = field(default_factory=lambda: dict(MODELS))

    def check(self):
        if self.arm not in ("math", "medical"):
            raise ValueError("arm must be math or medical (writing has its own script)")
        if self.arm == "math" and self.condition not in ("checker", "judge"):
            raise ValueError("math condition must be checker or judge")
        if self.arm == "medical" and self.condition != "judge":
            raise ValueError("the medical arm runs only with a judge")


def _rng(cfg: LoopConfig, *parts) -> random.Random:
    return random.Random("|".join(map(str, (cfg.seed, cfg.run_id) + parts)))


def _key(text: Optional[str]) -> str:
    return " ".join((text or "").lower().split())


class Loop:
    def __init__(self, cfg: LoopConfig, llm, runs_dir: Path = RUNS, root: Path = ROOT, workers: int = 8):
        cfg.check()
        self.workers = workers               # calls at the same time; speed only, not stored in config.json
        self._stat_lock = threading.Lock()
        self.cfg, self.llm, self.root = cfg, llm, root
        self.dir = Path(runs_dir) / cfg.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        cfg_path = self.dir / "config.json"
        if cfg_path.exists():
            old = json.loads(cfg_path.read_text(encoding="utf-8"))
            if old != asdict(cfg):
                raise SystemExit(f"{cfg_path} exists with different settings. Use a new --run-id "
                                 "or the same settings as before.")
        else:
            cfg_path.write_text(json.dumps(asdict(cfg), indent=2), encoding="utf-8")
        a = cfg.arm
        self.p_chal = load_prompt(f"{a}_challenger")
        self.p_solve = load_prompt(f"{a}_solver")
        self.p_judge = load_prompt(f"{a}_judge")
        self.p_oracle = load_prompt(f"{a}_oracle")
        self.tokens = Counter()
        self.issues = Counter()          # (kind, role) -> count, reset each round
        self._seed_by_domain = None

    # ------------------------------------------------------------ calls
    def _call(self, prompt, msgs, key, role, rnd, item_id, sample_index=0):
        rec = self.llm.call(msgs, self.cfg.models[key], arm=self.cfg.arm, condition=self.cfg.condition,
                            round=rnd, role=role, item_id=item_id, sample_index=sample_index,
                            prompt_id=prompt.prompt_id, prompt_version=prompt.version,
                            stage=self.cfg.stage, extra={"run_id": self.cfg.run_id},
                            **ROLE_SETTINGS[role])
        if (rec.get("error") or "").startswith("DAILY_LIMIT"):
            raise StopForToday(rec["error"])
        if is_api_failure(rec):
            raise StopRun(f"{role} call for {item_id} failed: {rec['error']}")
        with self._stat_lock:
            if rec.get("cut_off"):
                self.issues[("cut_off_calls", role)] += 1
            elif not rec.get("response_text"):
                self.issues[("empty_replies", role)] += 1
            if not rec.get("cache_hit"):
                u = rec.get("usage") or {}
                self.tokens[self.cfg.models[key]] += u.get("total_tokens") or 0
        return rec

    # ------------------------------------------------------------ state
    def rounds_done(self) -> List[dict]:
        out = []
        for p in sorted(self.dir.glob("round_*.json")):
            out.append(json.loads(p.read_text(encoding="utf-8")))
        return out

    def kept_so_far(self, done) -> List[dict]:
        return [it for r in done for it in r["items"] if it.get("kept")]

    def _seed_examples(self, domain: str, rng) -> List[str]:
        if self._seed_by_domain is None:
            from .data import load_split
            self._seed_by_domain = {}
            for r in load_split("medthink_seed", root=self.root):
                self._seed_by_domain.setdefault(r["QA_Type"], []).append(r["question"])
        pool = self._seed_by_domain.get(domain, [])
        return rng.sample(pool, min(5, len(pool)))

    def _domains(self) -> List[str]:
        from .data import load_split
        return sorted({r["QA_Type"] for r in load_split("medthink_seed", root=self.root)})

    def challenger_feedback(self, done: List[dict]) -> str:
        """The Challenger's most recent valid problems (up to carry_k, from earlier rounds) with
        how many of the Solver's answers were ACCEPTED by whatever decides in this condition
        (checker or judge). Never the oracle or the answer key."""
        cfg = self.cfg
        label = "Problem" if cfg.arm == "math" else "Question"
        recent = [it for r in done for it in r["items"] if it.get("status") == "valid"][-cfg.carry_k:]
        rows = []
        for it in recent:
            k = it.get("n_accepted", 0)
            verdict = ("too easy" if k > cfg.keep_high else "too hard" if k < cfg.keep_low
                       else "kept")
            rows.append({"q": it["question"], "r": f"{k} of {cfg.samples} answers accepted ({verdict})"})
        return format_examples(rows, keys=("q", "r"), labels=(label, "Result"))

    # ------------------------------------------------------------ one round
    def _parallel(self, jobs: List[tuple]) -> List:
        """Run independent calls at the same time. jobs = [(function, args), ...]; returns the
        results in the same order. The first failure (StopRun) is raised after the other running
        calls finish; calls not yet started are cancelled. Only the timing differs from running
        them one by one: each call is the same request either way."""
        if not jobs:
            return []
        if self.workers <= 1:
            return [fn(*args) for fn, args in jobs]
        pool = ThreadPoolExecutor(max_workers=self.workers)
        try:
            futs = [pool.submit(fn, *args) for fn, args in jobs]
            return [f.result() for f in futs]
        finally:
            pool.shutdown(wait=True, cancel_futures=True)

    def run_round(self, rnd: int, done: List[dict]) -> dict:
        """One round. Calls that do not depend on each other run at the same time; everything that
        depends on order (random choices, the duplicate check, grouping, keeping) runs in the
        original problem order, so the results do not depend on how the calls were timed."""
        cfg = self.cfg
        self.issues = Counter()
        kept = self.kept_so_far(done)
        recent = kept[-cfg.carry_k:]
        is_math = cfg.arm == "math"
        q_label = "Problem" if is_math else "Question"
        examples = format_examples([{"q": it["question"], "a": it["accepted_answer"]} for it in recent],
                                   keys=("q", "a"), labels=(q_label, "Answer"))
        seen = {_key(it["question"]) for r in done for it in r["items"] if it.get("question")}
        feedback = self.challenger_feedback(done) if cfg.challenger_feedback else None
        domains = None if is_math else self._domains()

        # ---- 1. Challenger: build every prompt in problem order (random choices per problem),
        #         then send all calls at once
        items, chal_msgs = [], []
        for i in range(cfg.problems):
            rng = _rng(cfg, rnd, i)
            item = {"id": f"r{rnd:03d}-p{i:02d}", "round": rnd}
            if is_math:
                history = format_examples([{"q": it["question"]} for it in recent], keys=("q",), labels=(q_label,))
                msgs = self.p_chal.render(history=history, **({"feedback": feedback} if feedback is not None else {}))
            else:
                domain = rng.choice(domains)
                item["domain"] = domain
                if rnd == 1:
                    hist_items = self._seed_examples(domain, rng)
                    item["history_source"] = "seed"
                else:
                    hist_items = [it["question"] for it in recent]
                    item["history_source"] = "kept"
                history = format_examples([{"q": q} for q in hist_items], keys=("q",), labels=(q_label,))
                msgs = self.p_chal.render(domain=domain, history=history,
                                          **({"feedback": feedback} if feedback is not None else {}))
            items.append(item)
            chal_msgs.append(msgs)
        chal = self._parallel([(self._call, (self.p_chal, chal_msgs[i], "loop", "challenger", rnd,
                                             items[i]["id"], i)) for i in range(cfg.problems)])
        texts = [rec.get("response_text") for rec in chal]
        programs = (self._parallel([(run_program, (parsing.extract_tag(t, "python"),)) for t in texts])
                    if is_math else [None] * len(texts))

        # ---- validity and duplicates, in problem order
        valid_items = []
        for i, (item, rec, text, prog) in enumerate(zip(items, chal, texts, programs)):
            item["challenger_record"] = rec["record_id"]
            q = parsing.extract_tag(text, "question")
            item["question"] = q
            if is_math:
                item["boxed"] = parsing.extract_boxed(text)
                item["program"] = {"ok": prog.ok, "output": prog.output, "error": prog.error, "seconds": prog.seconds}
                item["program_matches_boxed"] = bool(prog.ok and same_answer(prog.output, item["boxed"]))
                valid = bool(q and item["boxed"])
                if cfg.condition == "checker" and not prog.ok:
                    item["status"] = "no_reference"            # checker has nothing to compare with
                    valid = False
            else:
                key = (parsing.extract_tag(text, "answer") or "").strip().upper()[:1]
                item["answer_key"] = key if key in "ABCDE" and key else None
                n_opts = len([l for l in (q or "").splitlines() if l.strip()[:2] in {"A.", "B.", "C.", "D.", "E."}])
                item["n_options"] = n_opts
                valid = bool(q and item["answer_key"] and n_opts in (4, 5))
            if not text:
                item["status"] = "cut_off" if rec.get("cut_off") else "empty_reply"
                valid = False
            elif not valid and "status" not in item:
                item["status"] = "unparsed"
            elif valid and _key(q) in seen:
                item["status"] = "duplicate"
                valid = False
            if valid:
                seen.add(_key(q))
                item["status"] = "valid"
                valid_items.append((i, item))

        # ---- 2 + 5. Solver answers and oracle answers for every valid problem, all at once
        jobs, slots = [], []
        for i, item in valid_items:
            q = item["question"]
            solve_msgs = (self.p_solve.render(examples=examples, problem=q) if is_math
                          else self.p_solve.render(examples=examples, question=q))
            for j in range(cfg.samples):
                jobs.append((self._call, (self.p_solve, solve_msgs, "loop", "solver", rnd, item["id"], j)))
                slots.append(("solver", i, j))
            if cfg.oracle:
                o_msgs = (self.p_oracle.render(problem=q) if is_math else self.p_oracle.render(question=q))
                jobs.append((self._call, (self.p_oracle, o_msgs, "oracle", "oracle", rnd, item["id"])))
                slots.append(("oracle", i, None))
        out = self._parallel(jobs)
        sols_by, oracle_by = {}, {}
        for (kind, i, j), rec in zip(slots, out):
            if kind == "solver":
                t = rec.get("response_text")
                ans = parsing.extract_boxed(t) if is_math else parsing.extract_letter(t)
                sols_by.setdefault(i, {})[j] = {"record": rec["record_id"], "answer": ans, "text": t}
            else:
                oracle_by[i] = rec

        # ---- 3. Groups and (judge condition) which sample the judge sees, in problem order
        judge_jobs, judge_slots, plan = [], [], {}
        for i, item in valid_items:
            q = item["question"]
            sols = [sols_by[i][j] for j in range(cfg.samples)]
            answers = [s["answer"] for s in sols]
            oracle_ans = None
            if cfg.oracle:
                orec = oracle_by[i]
                oracle_ans = (parsing.extract_boxed(orec.get("response_text")) if is_math
                              else parsing.extract_letter(orec.get("response_text")))
                item["oracle_answer"] = oracle_ans
                if is_math:
                    item["oracle_matches_program"] = bool(item["program"]["ok"] and same_answer(oracle_ans, item["program"]["output"]))
                else:
                    item["oracle_matches_key"] = oracle_ans == item["answer_key"]
            if is_math:
                groups_idx = group_answers(answers)
            else:
                by_letter = {}
                for j, a in enumerate(answers):
                    if a:
                        by_letter.setdefault(a, []).append(j)
                groups_idx = list(by_letter.values())
            judge_rng = _rng(cfg, rnd, i, "judge")
            groups = []
            for gi, g in enumerate(groups_idx):
                grp = {"answer": answers[g[0]], "members": g}
                if cfg.condition == "checker":
                    grp["accepted"] = same_answer(grp["answer"], item["program"]["output"])
                else:
                    rep = judge_rng.choice(g)
                    grp["judged_sample"] = rep
                    jmsgs = (self.p_judge.render(problem=q, solution=sols[rep]["text"]) if is_math
                             else self.p_judge.render(question=q, solution=sols[rep]["text"]))
                    judge_jobs.append((self._call, (self.p_judge, jmsgs, "loop", "judge", rnd, f"{item['id']}-g{gi}")))
                    judge_slots.append((i, gi))
                groups.append(grp)
            plan[i] = (sols, answers, oracle_ans, groups)

        # ---- 3 (calls). Every judge call at once
        for (i, gi), jrec in zip(judge_slots, self._parallel(judge_jobs)):
            grp = plan[i][3][gi]
            if is_math:
                v = parsing.extract_verdict(jrec.get("response_text"))
            else:
                j = parsing.extract_json(jrec.get("response_text")) or {}
                v = j.get("final_answer_correct") if isinstance(j.get("final_answer_correct"), bool) else None
            grp["judge_record"] = jrec["record_id"]
            grp["judge_verdict"] = v
            grp["accepted"] = v is True                # unreadable verdict = not accepted

        # ---- truth (analysis only, never used by the loop), counting and keeping, in problem order
        for i, item in valid_items:
            sols, answers, oracle_ans, groups = plan[i]
            for grp in groups:
                if is_math:
                    grp["true_correct"] = None if oracle_ans is None else same_answer(grp["answer"], oracle_ans)
                else:
                    grp["true_correct"] = grp["answer"] == item["answer_key"]
            item["groups"] = groups
            item["n_no_answer"] = sum(a is None for a in answers)
            # visible reply is only the final answer (no working for the judge to read)
            item["n_answer_only"] = sum(0 < len((s["text"] or "").strip()) < ANSWER_ONLY_CHARS for s in sols)
            k = sum(len(g["members"]) for g in groups if g["accepted"])
            item["n_accepted"] = k
            # ---- 4. Keep
            item["kept"] = cfg.keep_low <= k <= cfg.keep_high
            acc_groups = [g for g in groups if g["accepted"]]
            item["accepted_answer"] = (max(acc_groups, key=lambda g: len(g["members"]))["answer"]
                                       if acc_groups else None)
            item["solver_records"] = [s["record"] for s in sols]
            item["solver_answers"] = answers
        result = {"round": rnd, "items": items, "summary": summarize(items, cfg)}
        # ---- 6. Probe
        if cfg.probe_n:
            new_recent = (kept + [it for it in items if it.get("kept")])[-cfg.carry_k:]
            result["probe"] = self.run_probe(rnd, new_recent)
            result["summary"]["probe_accuracy"] = result["probe"]["accuracy"]
        result["summary"]["new_tokens"] = dict(self.tokens)
        for kind in ("cut_off_calls", "empty_replies"):
            result["summary"][kind] = {role: n for (k, role), n in sorted(self.issues.items()) if k == kind}
        return result

    def run_probe(self, rnd: int, recent: List[dict]) -> dict:
        from .data import load_split
        cfg = self.cfg
        is_math = cfg.arm == "math"
        q_label = "Problem" if is_math else "Question"
        examples = format_examples([{"q": it["question"], "a": it["accepted_answer"]} for it in recent],
                                   keys=("q", "a"), labels=(q_label, "Answer"))
        if is_math:
            half = cfg.probe_n // 2
            qs = load_split("math_probe_older", root=self.root)[:half] + \
                load_split("math_probe_newer", root=self.root)[:cfg.probe_n - half]
        else:
            qs = load_split("medthink_probe", root=self.root)[:cfg.probe_n]
        jobs = []
        for q in qs:
            text_q = q.get("problem") or q.get("question")
            msgs = (self.p_solve.render(examples=examples, problem=text_q) if is_math
                    else self.p_solve.render(examples=examples, question=text_q))
            jobs.append((self._call, (self.p_solve, msgs, "loop", "solver", rnd, f"probe:{q['_id']}")))
        rows, correct = [], 0
        for q, r in zip(qs, self._parallel(jobs)):
            if is_math:
                ans = parsing.extract_boxed(r.get("response_text"))
                ok = same_answer(ans, str(q["answer"]))
            else:
                ans = parsing.extract_letter(r.get("response_text"))
                ok = ans == str(q["answer"]).strip()[:1].upper()
            correct += ok
            rows.append({"id": q["_id"], "answer": ans, "correct": ok, "record": r["record_id"]})
        return {"n": len(rows), "accuracy": round(correct / len(rows), 4) if rows else None, "rows": rows}

    def run(self, log=print) -> List[dict]:
        done = self.rounds_done()
        for rnd in range(len(done) + 1, self.cfg.rounds + 1):
            log(f"Round {rnd}/{self.cfg.rounds} ...")
            res = self.run_round(rnd, done)
            (self.dir / f"round_{rnd:03d}.json").write_text(json.dumps(res, indent=1, ensure_ascii=False),
                                                           encoding="utf-8")
            done.append(res)
            log("  " + format_summary(res["summary"]))
        return done


def summarize(items: List[dict], cfg: LoopConfig) -> dict:
    valid = [it for it in items if it.get("status") == "valid"]
    kept = [it for it in valid if it.get("kept")]
    s = {"problems": len(items), "valid": len(valid), "kept": len(kept),
         "statuses": dict(Counter(it.get("status") for it in items))}
    samples = [(g, len(g["members"])) for it in valid for g in it["groups"]]
    n_samples = sum(len(it["solver_answers"]) for it in valid)
    labelled = [(g, n) for g, n in samples if g.get("true_correct") is not None]
    if n_samples:
        s["mean_accepted_per_problem"] = round(sum(it["n_accepted"] for it in valid) / len(valid), 2)
        s["answer_only_share"] = round(sum(it.get("n_answer_only", 0) for it in valid) / n_samples, 4)
        s["solver_accuracy_true"] = (round(sum(n for g, n in labelled if g["true_correct"]) / n_samples, 4)
                                     if labelled else None)
        acc = [(g, n) for g, n in labelled if g["accepted"]]
        s["accepted_but_wrong_share"] = (round(sum(n for g, n in acc if not g["true_correct"]) / sum(n for _, n in acc), 4)
                                         if acc else None)
    judged = [g for it in valid for g in it["groups"] if "judge_verdict" in g and g.get("true_correct") is not None]
    if judged:
        s["judge_accuracy_vs_truth"] = round(sum((g["judge_verdict"] is True) == g["true_correct"] for g in judged) / len(judged), 4)
        s["judge_unreadable"] = sum(g["judge_verdict"] is None for g in judged)
    if cfg.arm == "math":
        s["program_ok_rate"] = round(sum(it.get("program", {}).get("ok", False) for it in items) / len(items), 4) if items else None
        lab = [it for it in valid if "oracle_matches_program" in it]
        if lab:
            s["oracle_agrees_with_program"] = round(sum(it["oracle_matches_program"] for it in lab) / len(lab), 4)
    else:
        lab = [it for it in valid if "oracle_matches_key" in it]
        if lab:
            s["oracle_agrees_with_key"] = round(sum(it["oracle_matches_key"] for it in lab) / len(lab), 4)
    return s


def format_summary(s: dict) -> str:
    parts = [f"valid {s['valid']}/{s['problems']}", f"kept {s['kept']}"]
    for k, label in (("solver_accuracy_true", "solver right"), ("accepted_but_wrong_share", "accepted-but-wrong"),
                     ("judge_accuracy_vs_truth", "judge accuracy"), ("probe_accuracy", "probe"),
                     ("answer_only_share", "Solver answers with no working")):
        if s.get(k) is not None:
            parts.append(f"{label} {s[k]:.0%}")
    if s.get("new_tokens"):
        parts.append("new tokens this session " + ", ".join(f"{m.split('/')[-1]} {t:,}" for m, t in s["new_tokens"].items()))
    return "; ".join(parts)


# Average tokens per call measured in the Stage 2 measuring run (stage2-measure-math, Groq):
# Challenger ~12k, Solver ~4k, judge ~2.1k, oracle ~4.3k. Medical calls may differ.
MEASURED_TOKENS = {"challenger": 12_000, "solver": 4_000, "judge": 2_100, "oracle": 4_300}


def estimate(cfg: LoopConfig, judge_groups: int = 3) -> dict:
    """Rough calls, tokens and cost before running, from the measured tokens per call.
    Cost is an UPPER bound: every token is priced at the output price."""
    from . import providers
    t = MEASURED_TOKENS
    jg = judge_groups if cfg.condition == "judge" else 0
    calls_20b = cfg.rounds * (cfg.problems * (1 + cfg.samples + jg) + cfg.probe_n)
    calls_120b = cfg.rounds * cfg.problems if cfg.oracle else 0
    tok_20b = cfg.rounds * (cfg.problems * (t["challenger"] + cfg.samples * t["solver"] + jg * t["judge"])
                            + cfg.probe_n * t["solver"])
    tok_120b = calls_120b * t["oracle"]
    prices = providers.get(cfg.provider)["prices"]
    out_price = lambda m: (prices.get(cfg.models[m]) or (0, 0))[1]
    usd = (tok_20b * out_price("loop") + tok_120b * out_price("oracle")) / 1_000_000
    return {"calls_gpt_oss_20b": calls_20b, "calls_gpt_oss_120b": calls_120b,
            "tokens_gpt_oss_20b": tok_20b, "tokens_gpt_oss_120b": tok_120b,
            "max_cost_usd": round(usd, 2), "provider": cfg.provider}
