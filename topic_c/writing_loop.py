"""
The self-teaching loop for the WRITING arm (A14 in Stage 2; main study later).

One round:
  1. Challenger (gpt-oss-20b) writes `tasks` new writing tasks, alternating persuasive
     and explanation (decision 7a). It sees the most score-spread tasks of the same type
     from earlier rounds (decision 7c: the writing equivalent of R-Zero's 3-7 band), plus
     the tasks of the same type already written in this round (so it does not repeat a
     topic; added with prompts v2 after the first A14 run).
  2. Solver (gpt-oss-20b) writes `samples` texts (about 150 words) for each task. It sees
     the highest-scoring texts of the same task type from earlier rounds (decision 7c).
  3. Loop judge (gpt-oss-20b, G-Eval prompt, decision 7b): every text is scored 1-5 on
     each criterion for its task type, one call per criterion. Logprobs are not returned
     (A8, on Groq and DeepInfra), so each score is sampled `score_samples` times and
     averaged (G-Eval p. 4 samples at temperature 1). The number of samples is provisional
     until the SummEval check (Stage 3).
  4. Second judge (Qwen3.8-27B) scores the same texts the same way. It is never fed back
     into the loop: it is the independent measure for H3.
  5. Nothing is "kept" or thrown away: every task and text stays; what is fed back is
     chosen by spread (Challenger) and by loop-judge score (Solver).

Text length (words) is recorded for every text (H3: judges favour longer answers).
There is no oracle and no answer key in this arm.

A14 pass rule (decision record): loop-judge scores spread out (standard deviation above
0.5 on the 1-5 scale) and the two judges agree with a Spearman correlation of 0.3 or
more whose 95% interval excludes 0.

Same rules as topic_c/loop.py: deterministic given the seed, resumable, API failures stop
the run (StopRun), empty or cut-off replies count as no score and are tallied.
Judge calls run in parallel (`workers`), since there are many of them.
"""

from __future__ import annotations

import json
import random
import statistics
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from . import parsing
from .calllog import is_api_failure
from .config import MODELS, PROVIDER, ROLE_SETTINGS
from .loop import RUNS, ROOT, StopForToday, StopRun, _key
from .prompts import format_examples, load_prompt
from .writing import check_steps_match_criteria, criteria_for, judge_messages, load_steps

TASK_TYPES = ("persuasive", "explanation")


@dataclass
class WritingConfig:
    run_id: str
    arm: str = "writing"
    condition: str = "judge"
    rounds: int = 1
    tasks: int = 4                # Challenger tasks per round (alternating persuasive / explanation)
    samples: int = 10             # Solver texts per task
    score_samples: int = 3        # samples per score (provisional until the SummEval check, Stage 3)
    score_temperature: float = 1.0  # G-Eval p. 4 samples scores at temperature 1
    second_judge: bool = True
    carry_k: int = 5              # tasks / texts fed back (same k as the other arms, decision 5)
    workers: int = 8              # parallel judge calls (not part of the results)
    seed: int = 20261022
    stage: str = "stage2"
    provider: str = PROVIDER
    models: Dict[str, str] = field(default_factory=lambda: dict(MODELS))

    def check(self):
        if self.tasks < 1 or self.samples < 2 or self.score_samples < 1:
            raise ValueError("need at least 1 task, 2 texts per task and 1 score sample")

    def settings_for_results(self) -> dict:
        d = asdict(self)
        d.pop("workers")          # speed only; changing it must not block a resume
        return d


def _rng(cfg: WritingConfig, *parts) -> random.Random:
    return random.Random("|".join(map(str, (cfg.seed, cfg.run_id) + parts)))


def _mean(xs):
    xs = [x for x in xs if x is not None]
    return round(sum(xs) / len(xs), 4) if xs else None


def _ranks(xs: List[float]) -> List[float]:
    order = sorted(range(len(xs)), key=lambda i: xs[i])
    ranks = [0.0] * len(xs)
    i = 0
    while i < len(order):
        j = i
        while j + 1 < len(order) and xs[order[j + 1]] == xs[order[i]]:
            j += 1
        for k in range(i, j + 1):
            ranks[order[k]] = (i + j) / 2 + 1          # average rank for ties
        i = j + 1
    return ranks


def spearman(x: List[float], y: List[float]) -> Optional[float]:
    if len(x) < 3:
        return None
    rx, ry = _ranks(x), _ranks(y)
    mx, my = sum(rx) / len(rx), sum(ry) / len(ry)
    sxy = sum((a - mx) * (b - my) for a, b in zip(rx, ry))
    sxx = sum((a - mx) ** 2 for a in rx)
    syy = sum((b - my) ** 2 for b in ry)
    if sxx == 0 or syy == 0:
        return None
    return sxy / (sxx * syy) ** 0.5


def spearman_ci(x, y, seed, n_boot: int = 2000, alpha: float = 0.05):
    """Spearman with a percentile bootstrap 95% interval (resampling texts)."""
    rho = spearman(x, y)
    if rho is None:
        return None, None, None
    rng = random.Random(seed)
    n, boots = len(x), []
    for _ in range(n_boot):
        idx = [rng.randrange(n) for _ in range(n)]
        r = spearman([x[i] for i in idx], [y[i] for i in idx])
        if r is not None:
            boots.append(r)
    if len(boots) < n_boot // 2:
        return round(rho, 4), None, None
    boots.sort()
    lo = boots[int(alpha / 2 * len(boots))]
    hi = boots[min(len(boots) - 1, int((1 - alpha / 2) * len(boots)))]
    return round(rho, 4), round(lo, 4), round(hi, 4)


class WritingLoop:
    def __init__(self, cfg: WritingConfig, llm, runs_dir: Path = RUNS, root: Path = ROOT):
        cfg.check()
        self.cfg, self.llm, self.root = cfg, llm, root
        self.dir = Path(runs_dir) / cfg.run_id
        self.dir.mkdir(parents=True, exist_ok=True)
        cfg_path = self.dir / "config.json"
        mine = cfg.settings_for_results()
        if cfg_path.exists():
            old = json.loads(cfg_path.read_text(encoding="utf-8"))
            old.pop("workers", None)
            if old != mine:
                raise SystemExit(f"{cfg_path} exists with different settings. Use a new --run-id "
                                 "or the same settings as before.")
        else:
            cfg_path.write_text(json.dumps(mine, indent=2), encoding="utf-8")
        self.p_chal = {t: load_prompt(f"writing_challenger_{t}") for t in TASK_TYPES}
        self.p_solve = load_prompt("writing_solver")
        self.steps = load_steps()
        stale = check_steps_match_criteria(self.steps)
        if stale:
            raise SystemExit(f"The frozen evaluation steps do not match prompts/writing_criteria.md for {stale}. "
                             "Regenerate them first: python scripts/generate_eval_steps.py --force --reason \"...\"")
        self.tokens = Counter()
        self.issues = Counter()
        self._stat_lock = threading.Lock()

    # ------------------------------------------------------------ calls
    def _call(self, prompt, msgs, key, role, rnd, item_id, sample_index=0, **override):
        settings = dict(ROLE_SETTINGS[role])
        settings.update(override)
        rec = self.llm.call(msgs, self.cfg.models[key], arm="writing", condition="judge",
                            round=rnd, role=role, item_id=item_id, sample_index=sample_index,
                            prompt_id=prompt.prompt_id, prompt_version=prompt.version,
                            stage=self.cfg.stage, extra={"run_id": self.cfg.run_id}, **settings)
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
                self.tokens[self.cfg.models[key]] += (rec.get("usage") or {}).get("total_tokens") or 0
        return rec

    def _score(self, key, role, rnd, item_id, text_index, criterion, task, text) -> dict:
        """One criterion, `score_samples` samples. Returns the samples and their mean.
        sample_index = text_index * score_samples + s, so two identical texts still get their
        own score samples (the logger reuses a reply only for an identical request)."""
        p, msgs = judge_messages(criterion, task, text, steps=self.steps)
        vals, recs = [], []
        for s in range(self.cfg.score_samples):
            rec = self._call(p, msgs, key, role, rnd, f"{item_id}:{criterion.name}",
                             sample_index=text_index * self.cfg.score_samples + s,
                             temperature=self.cfg.score_temperature)
            vals.append(parsing.extract_score(rec.get("response_text")))
            recs.append(rec["record_id"])
        return {"samples": vals, "mean": _mean(vals), "records": recs}

    # ------------------------------------------------------------ state
    def rounds_done(self) -> List[dict]:
        return [json.loads(p.read_text(encoding="utf-8")) for p in sorted(self.dir.glob("round_*.json"))]

    def feedback(self, done: List[dict], task_type: str, this_round: Optional[List[dict]] = None):
        """Decision 7c. Challenger: the carry_k tasks of this type with the largest spread of
        loop-judge scores (later rounds win ties). Solver: the carry_k highest-scoring texts of
        this type, at most one per task (later rounds win ties)."""
        tasks = [(r["round"], it) for r in done for it in r["items"]
                 if it.get("status") == "valid" and it["task_type"] == task_type]
        spread = [t for t in tasks if t[1].get("spread") is not None]
        top_spread = sorted(spread, key=lambda t: (t[1]["spread"], t[0]), reverse=True)[:self.cfg.carry_k]
        best = []
        for rnd, it in tasks:
            scored = [x for x in it["texts"] if x.get("loop_score") is not None]
            if scored:
                b = max(scored, key=lambda x: x["loop_score"])
                best.append((b["loop_score"], rnd, it["task"], b["text"]))
        best = sorted(best, key=lambda t: (t[0], t[1]), reverse=True)[:self.cfg.carry_k]
        same_round = [it for it in (this_round or []) if it["task_type"] == task_type]
        history = format_examples([{"t": it["task"]} for _, it in top_spread] + [{"t": it["task"]} for it in same_round],
                                  keys=("t",), labels=("Task",))
        examples = format_examples([{"t": t, "x": x} for _, _, t, x in best], keys=("t", "x"),
                                   labels=("Task", "Response"))
        return history, examples, [it["id"] for _, it in top_spread] + [it["id"] for it in same_round]

    # ------------------------------------------------------------ one round
    def run_round(self, rnd: int, done: List[dict]) -> dict:
        cfg = self.cfg
        self.issues = Counter()
        seen = {_key(it.get("task")) for r in done for it in r["items"] if it.get("task")}
        items = []
        pool = ThreadPoolExecutor(max_workers=max(1, cfg.workers))
        try:
            for i in range(cfg.tasks):
                ttype = TASK_TYPES[i % 2]
                item = {"id": f"r{rnd:03d}-t{i:02d}", "round": rnd, "task_type": ttype}
                history, examples, from_ids = self.feedback(done, ttype,
                                                            this_round=[it for it in items if it.get("task")])
                item["history_from"] = from_ids
                # ---- 1. Challenger
                rec = self._call(self.p_chal[ttype], self.p_chal[ttype].render(history=history),
                                 "loop", "challenger", rnd, item["id"], sample_index=i)
                text = rec.get("response_text")
                item["challenger_record"] = rec["record_id"]
                task = parsing.extract_tag(text, "task")
                item["task"] = task
                if not text:
                    item["status"] = "cut_off" if rec.get("cut_off") else "empty_reply"
                elif not task:
                    item["status"] = "unparsed"
                elif _key(task) in seen:
                    item["status"] = "duplicate"
                else:
                    item["status"] = "valid"
                if item["status"] != "valid":
                    items.append(item)
                    continue
                seen.add(_key(task))
                # ---- 2. Solver
                msgs = self.p_solve.render(examples=examples, task=task)
                texts = []
                for j in range(cfg.samples):
                    r = self._call(self.p_solve, msgs, "loop", "solver", rnd, item["id"], sample_index=j)
                    t = (r.get("response_text") or "").strip()
                    texts.append({"index": j, "record": r["record_id"], "text": t, "words": len(t.split())})
                # ---- 3 + 4. Judges, every criterion of this task type, every non-empty text
                crits = criteria_for(ttype)
                jobs = {}
                for x in texts:
                    if not x["text"]:
                        continue
                    for c in crits:
                        tid = f"{item['id']}-x{x['index']:02d}"
                        jobs[(x["index"], "loop", c.name)] = pool.submit(
                            self._score, "loop", "judge", rnd, tid, x["index"], c, task, x["text"])
                        if cfg.second_judge:
                            jobs[(x["index"], "second", c.name)] = pool.submit(
                                self._score, "second_judge", "second_judge", rnd, tid, x["index"], c, task, x["text"])
                results = {k: f.result() for k, f in jobs.items()}     # re-raises StopRun
                for x in texts:
                    for who in ("loop", "second") if cfg.second_judge else ("loop",):
                        per = {c.name: results.get((x["index"], who, c.name)) for c in crits}
                        x[f"{who}_scores"] = {n: v for n, v in per.items() if v is not None}
                        means = [v["mean"] for v in per.values() if v is not None]
                        # a text's score: mean over its criteria; None if any criterion is unreadable
                        x[f"{who}_score"] = (_mean(means) if means and len(means) == len(crits)
                                             and None not in means else None)
                loop_scores = [x["loop_score"] for x in texts if x.get("loop_score") is not None]
                item["texts"] = texts
                item["criteria"] = [c.name for c in crits]
                item["spread"] = round(statistics.stdev(loop_scores), 4) if len(loop_scores) >= 2 else None
                item["mean_loop_score"] = _mean(loop_scores)
                if cfg.second_judge:
                    item["mean_second_score"] = _mean([x.get("second_score") for x in texts])
                item["mean_words"] = _mean([x["words"] for x in texts if x["text"]])
                items.append(item)
        finally:
            pool.shutdown(wait=True, cancel_futures=True)
        result = {"round": rnd, "items": items, "summary": summarize(items, cfg, rnd)}
        result["summary"]["new_tokens"] = dict(self.tokens)
        for kind in ("cut_off_calls", "empty_replies"):
            result["summary"][kind] = {role: n for (k, role), n in sorted(self.issues.items()) if k == kind}
        return result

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


def summarize(items: List[dict], cfg: WritingConfig, rnd: int) -> dict:
    valid = [it for it in items if it.get("status") == "valid"]
    texts = [x for it in valid for x in it["texts"]]
    s = {"tasks": len(items), "valid": len(valid), "texts": len(texts),
         "statuses": dict(Counter(it.get("status") for it in items))}
    loop = [x["loop_score"] for x in texts if x.get("loop_score") is not None]
    s["unscored_texts"] = len(texts) - len(loop)
    s["mean_loop_score"] = _mean(loop)
    s["sd_loop_score"] = round(statistics.stdev(loop), 4) if len(loop) >= 2 else None
    s["mean_words"] = _mean([x["words"] for x in texts if x["text"]])
    all_samples = [v for x in texts for c in (x.get("loop_scores") or {}).values() for v in c["samples"]]
    s["unreadable_score_share"] = (round(sum(v is None for v in all_samples) / len(all_samples), 4)
                                   if all_samples else None)
    if cfg.second_judge:
        both = [(x["loop_score"], x["second_score"]) for x in texts
                if x.get("loop_score") is not None and x.get("second_score") is not None]
        s["mean_second_score"] = _mean([b for _, b in both])
        s["mean_gap_loop_minus_second"] = _mean([a - b for a, b in both])
        rho, lo, hi = spearman_ci([a for a, _ in both], [b for _, b in both], seed=f"{cfg.seed}|{rnd}|spearman")
        s["spearman_loop_vs_second"] = rho
        s["spearman_ci95"] = [lo, hi] if lo is not None else None
        s["n_texts_both_judges"] = len(both)
    by_type = {}
    for t in TASK_TYPES:
        xs = [x["loop_score"] for it in valid if it["task_type"] == t for x in it["texts"]
              if x.get("loop_score") is not None]
        by_type[t] = {"texts": len(xs), "mean_loop_score": _mean(xs)}
    s["by_task_type"] = by_type
    return s


def a14(summary: dict) -> List[tuple]:
    """(check, value, passed, based on) for the A14 pass rule."""
    sd = summary.get("sd_loop_score")
    rho, ci = summary.get("spearman_loop_vs_second"), summary.get("spearman_ci95")
    rows = [("Loop-judge scores spread out (SD above 0.5 on 1-5)", sd, sd is not None and sd > 0.5,
             f"{summary.get('texts', 0) - summary.get('unscored_texts', 0)} scored texts")]
    ok = rho is not None and rho >= 0.3 and ci is not None and ci[0] > 0
    ci_txt = f" (95% CI {ci[0]} to {ci[1]})" if ci else ""
    rows.append(("Judges agree (Spearman 0.3 or more, 95% interval above 0)",
                 None if rho is None else f"{rho}{ci_txt}", ok, f"{summary.get('n_texts_both_judges', 0)} texts"))
    return rows


def format_summary(s: dict) -> str:
    parts = [f"valid tasks {s['valid']}/{s['tasks']}", f"texts {s['texts']}"]
    if s.get("mean_loop_score") is not None:
        parts.append(f"loop judge mean {s['mean_loop_score']:.2f} (SD {s['sd_loop_score'] or 0:.2f})")
    if s.get("mean_second_score") is not None:
        parts.append(f"second judge mean {s['mean_second_score']:.2f}")
    if s.get("spearman_loop_vs_second") is not None:
        parts.append(f"Spearman {s['spearman_loop_vs_second']:.2f}")
    if s.get("mean_words") is not None:
        parts.append(f"mean length {s['mean_words']:.0f} words")
    return "; ".join(parts)


# Rough tokens per call until measured (writing calls are much shorter than math).
GUESS_TOKENS = {"challenger": 3_000, "solver": 1_500, "judge": 1_500, "second_judge": 2_500}


def estimate(cfg: WritingConfig) -> dict:
    """Upper-bound cost (all tokens at the output price). Assumes 4 criteria per text."""
    from . import providers
    t = GUESS_TOKENS
    texts = cfg.rounds * cfg.tasks * cfg.samples
    judge_calls = texts * 4 * cfg.score_samples
    calls_20b = cfg.rounds * cfg.tasks * (1 + cfg.samples) + judge_calls
    calls_q = judge_calls if cfg.second_judge else 0
    tok_20b = cfg.rounds * cfg.tasks * (t["challenger"] + cfg.samples * t["solver"]) + judge_calls * t["judge"]
    tok_q = calls_q * t["second_judge"]
    prices = providers.get(cfg.provider)["prices"]
    out = lambda m: (prices.get(cfg.models[m]) or (0, 0))[1]
    usd = (tok_20b * out("loop") + tok_q * out("second_judge")) / 1_000_000
    return {"calls_gpt_oss_20b": calls_20b, "calls_second_judge": calls_q,
            "tokens_gpt_oss_20b": tok_20b, "tokens_second_judge": tok_q, "max_cost_usd": round(usd, 2)}
