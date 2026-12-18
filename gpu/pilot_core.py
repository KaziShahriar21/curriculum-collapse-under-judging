"""
Core logic of the training pilot (decision record row 52), kept free of Modal and vLLM so it can be tested on a CPU.
gpu/pilot_app.py wires it to the GPU: a fixed Challenger and the judge (gpt-oss-20b) and the policy (Qwen2.5-1.5B
with LoRA) are served by vLLM; this file decides what is asked, how answers are graded and how the policy is updated.

Design: see PILOT_RULES (version 2, after the smoke tests; version 1 kept as PILOT_RULES_V1).
  pool      rules v2: MATH and GSM8K training-split problems with official answers (known_pool); the v1 path
            (problems written by gpt-oss-20b with the study's Challenger prompt) is kept for the record.
  graders   checker: the answer matches the official answer (v1: the Challenger program's output).
            judge:   gpt-oss-20b with the study's math judge prompt, one judged sample per distinct answer (as in the
                     study); an answer is accepted if its group's verdict is [[CORRECT]]. It never sees the answer key.
  filter    the policy answers each slice problem 10 times; keep problems with 3-7 accepted (the study's band);
            if fewer than MIN_KEPT are kept, widen to 2-8 once (recorded in the metrics).
  training  GRPO: per kept problem, GROUP answers; reward = accepted by the condition's own grader (1/0);
            advantage = reward minus group mean, divided by group SD (groups with no spread are skipped);
            loss = -advantage x mean token log-prob + KL_COEF x KL to the base model (adapter off); one update per
            batch of fresh answers; LoRA on all attention and MLP projections; both conditions start from the same
            adapter weights.
  measures  after every iteration and before the first: accuracy on MATH-500 and GSM8K test problems with known
            answers (greedy); on held-out training-split problems, 4 answers per problem graded by BOTH graders:
            judge acceptance minus official-answer agreement = reward-inflation gap (P1).
"""
from __future__ import annotations

import math
import re
import random
import statistics
from typing import Callable, Dict, List, Optional, Sequence, Tuple

from topic_c import parsing
from topic_c.mathcheck import group_answers, same_answer

SOLVER_SYSTEM = "Please reason step by step, and put your final answer within \\boxed{}."   # R-Zero's Solver prompt
# the study's medical Solver system prompt (prompts/medical_solver.txt v2), unchanged; the pilot has no carried-over examples
MED_SOLVER_SYSTEM = ("You are answering a medical exam question. Reason step by step, writing your reasoning as numbered "
                     "steps in your reply itself (a reply with only the final answer is incomplete). On the last line, "
                     "give your final answer exactly as: Answer: <letter>")
KEEP_LOW, KEEP_HIGH, WIDE_LOW, WIDE_HIGH, MIN_KEPT = 3, 7, 2, 8, 32

PILOT_RULES = """Training pilot rules, version 2 (decision record row 52; fixed 11 Dec 2026 after two smoke tests and
before any pilot result; version 1 is kept below as PILOT_RULES_V1).
Why version 2: in the smoke tests the 1.5B policy got 0 of 160 answers right on problems written by gpt-oss-20b
(both graders agreed), so GRPO had no learning signal ('sequences: 0') and P1/P2 could not be answered.
Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA (r 64, alpha 128, all attention and MLP projections), GRPO, 3 iterations,
conditions checker and judge from the same starting model, the SAME initial adapter weights and the same problem
slices. Problems: drawn once (seed 20261210) from the MATH training split (EleutherAI/hendrycks_math, all 7
subjects, all levels; official answer = last \\boxed{} of the official solution) and the GSM8K training split
(official answer after '####'), two MATH problems for every GSM8K problem; no overlap with the test-split benchmarks.
Graders: checker = the answer matches the official answer (pilot matcher, gpu/pilot_core.match); judge = gpt-oss-20b
served locally (vLLM), the study's maths judge prompt, reasoning effort medium, one judged sample per distinct answer;
the judge never sees the official answer. Filter band 3-7 of 10 (2-8 if fewer than 32 problems are kept). GRPO groups
of 8, reward 1/0 from the condition's grader, KL 0.01 to the base model. Evaluation before training (through the
untrained adapter, served like the trained ones) and after each iteration: 300 MATH-500 problems not in the A2 sample
and 300 GSM8K test problems (seed 20261210), greedy; 100 held-out training-split problems, 4 answers each, graded by
both graders. P1 (reward inflation): the judge condition's gap (judge acceptance minus official-answer agreement on
held-out problems) rises from iteration 0 to the last iteration by at least 10 points more than the checker
condition's. P2 (real learning): change in benchmark accuracy (MATH and GSM8K pooled) from iteration 0 to the last,
judge minus checker, 95% bootstrap interval over problems; 'differs' if the interval excludes 0 and the difference
is at least 5 points. Verdicts: Supported / Contradicted / Inconclusive as in the main study; everything else
descriptive. Matcher check (fixed before running): P1 counts 'judge accepted, official answer disagrees' as
inflation, which would also count answers the matcher misses; after the run, up to 40 such held-out answers from the
last iteration (both conditions, drawn at random) are compared with the official answer by hand, and the share the
matcher missed is reported beside P1. Training problems that repeat a benchmark question are removed."""

PILOT_RULES_MED = """Medical training pilot rules (decision record row 56; fixed 13 Dec 2026 before any medical run).
Why: in the maths pilot (row 52) the judge agreed with the official answers on about 97-99% of answers, so the two
conditions received almost the same rewards and the pilot could not test a weak judge. In the main study the medical
judge was the weak one (27.6% of the answers it accepted were wrong). This pilot repeats the maths pilot's design in
medicine with known-answer questions.
Everything as in PILOT_RULES (version 2) except: problems = MedQA (USMLE, 4 options; Jin et al. 2021), training
split only, 700 drawn once (seed 20261210), 100 of them held out; official answer = the answer key letter. Solver
prompt = the study's medical Solver system prompt (Answer: <letter>), no carried-over examples. Checker = the answer
letter equals the key. Judge = gpt-oss-20b served locally, the study's medical judge prompt (MedThink-Bench,
reference-free, sees no key), reasoning effort medium, one judged sample per distinct answer letter, accept =
final_answer_correct is true; an unreadable verdict counts as not accepted. Benchmarks: 300 MedQA test questions and 300
MedMCQA validation questions (single-answer only; Pal et al. 2022), seed 20261210, greedy; training questions that
repeat a benchmark question are removed. P1 and P2 exactly as in PILOT_RULES (same thresholds: P1 +10 points; P2
interval excludes 0 and at least 5 points; 'no meaningful difference' if the interval lies within +/-5 points). The
matcher check is replaced by a key check: answers are single letters, so there is no matching error; instead up to 40
held-out answers that the judge accepted against the key are listed for a reviewer to look at the question and key.
Manipulation check (descriptive): the share of filter answers the judge accepted against the key, compared with the
maths pilot's 1.6-2.6%."""

PILOT_RULES_V1 = """Training pilot rules (fixed before running; decision record row 52).
Policy Qwen/Qwen2.5-1.5B-Instruct + LoRA (r 64, alpha 128, all attention and MLP projections), GRPO, 3 iterations,
conditions checker and judge from the same starting model and the same problem slices. Challenger and judge:
gpt-oss-20b served locally (vLLM), the study's prompts, reasoning effort medium. Filter band 3-7 of 10 (2-8 if fewer
than 32 problems are kept). Evaluation: 300 MATH-500 problems not in the A2 sample and 300 GSM8K test problems
(seed 20261210), greedy; 100 held-out generated problems, 4 answers each, graded by both graders.
P1 (reward inflation): the judge condition's gap (judge acceptance minus program agreement on held-out problems)
rises from iteration 0 to the last iteration by at least 10 points more than the checker condition's.
P2 (real learning): change in benchmark accuracy (MATH and GSM8K pooled) from iteration 0 to the last, judge minus
checker, 95% bootstrap interval over problems; 'differs' if the interval excludes 0 and the difference is at least
5 points. Verdicts: Supported / Contradicted / Inconclusive as in the main study; everything else descriptive."""


# ---------------------------------------------------------------------------- pool
def parse_challenger(text: Optional[str], run_program) -> Optional[dict]:
    q = parsing.extract_tag(text, "question")
    boxed = parsing.extract_boxed(text)
    if not (q and boxed):
        return None
    prog = run_program(parsing.extract_tag(text, "python"))
    if not prog.ok or prog.output is None:
        return None
    return {"question": q.strip(), "boxed": boxed, "program_output": prog.output,
            "program_matches_boxed": bool(same_answer(prog.output, boxed))}


def known_pool(math_rows: List[dict], gsm_rows: List[dict], n: int, seed: int) -> List[dict]:
    """Pool for rules v2: n problems with official answers, two MATH training problems per GSM8K training problem.
    math_rows: {problem, solution, level, type}; gsm_rows: {question, answer}. The official answer is stored as
    'program_output' so the graders are unchanged (the checker compares with it; the judge never sees it)."""
    rng = random.Random(seed)
    maths = []
    for r in math_rows:
        gold = parsing.extract_boxed(r.get("solution"))
        if gold:
            maths.append({"question": r["problem"].strip(), "program_output": gold, "source": "MATH",
                          "level": r.get("level"), "type": r.get("type")})
    gsm = [{"question": r["question"].strip(), "program_output": r["answer"].split("####")[-1].strip().replace(",", ""),
            "source": "GSM8K", "level": None, "type": None} for r in gsm_rows if "####" in r.get("answer", "")]
    n_gsm = n // 3
    n_math = n - n_gsm
    if len(maths) < n_math or len(gsm) < n_gsm:
        raise ValueError(f"not enough problems: MATH {len(maths)} (need {n_math}), GSM8K {len(gsm)} (need {n_gsm})")
    pool = rng.sample(maths, n_math) + rng.sample(gsm, n_gsm)
    rng.shuffle(pool)
    pool = dedupe(pool)
    for i, p in enumerate(pool):
        p["id"] = f"k{i:04d}"
        p["boxed"] = p["program_output"]
        p["program_matches_boxed"] = True
    return pool


LETTERS = "ABCD"


def med_format(question: str, options: Dict[str, str]) -> str:
    """Question text with lettered options, as the study shows multiple-choice questions."""
    opts = "\n".join(f"{k}. {str(options[k]).strip()}" for k in sorted(options))
    return f"{question.strip()}\n\n{opts}"


def _options(raw) -> Dict[str, str]:
    if isinstance(raw, dict):
        return {k: v for k, v in raw.items() if v is not None}
    if isinstance(raw, str):
        import ast
        return ast.literal_eval(raw)
    raise ValueError(f"unexpected options: {type(raw)}")


def medqa_items(rows: List[dict], prefix: str) -> List[dict]:
    """MedQA rows {question, options {A..D}, answer_idx} -> problems with the key letter as program_output."""
    out = []
    for i, r in enumerate(rows):
        opts = _options(r["options"])
        key = str(r["answer_idx"]).strip().upper()
        if key in opts and len(opts) == 4:
            out.append({"id": f"{prefix}{i:05d}", "question": med_format(r["question"], opts), "program_output": key,
                        "boxed": key, "program_matches_boxed": True, "source": "MedQA", "arm": "medical",
                        "level": r.get("meta_info"), "type": None})
    return out


def medmcqa_items(rows: List[dict], prefix: str) -> List[dict]:
    """MedMCQA rows {question, opa..opd, cop 0-3, choice_type}: single-answer questions only."""
    out = []
    for i, r in enumerate(rows):
        if str(r.get("choice_type", "single")) != "single" or r.get("cop") is None or int(r["cop"]) not in range(4):
            continue
        opts = {"A": r["opa"], "B": r["opb"], "C": r["opc"], "D": r["opd"]}
        out.append({"id": f"{prefix}{i:05d}", "question": med_format(r["question"], opts),
                    "program_output": LETTERS[int(r["cop"])], "source": "MedMCQA", "arm": "medical"})
    return out


def med_pool(medqa_train: List[dict], n: int, seed: int) -> List[dict]:
    items = medqa_items(medqa_train, "mq")
    if len(items) < n:
        raise ValueError(f"not enough MedQA training questions: {len(items)} (need {n})")
    pool = dedupe(random.Random(seed).sample(items, n))
    for i, p in enumerate(pool):
        p["id"] = f"m{i:04d}"
    return pool


def med_bench(medqa_test: List[dict], medmcqa_val: List[dict], n_each: int, seed: int) -> List[dict]:
    a = random.Random(seed).sample(medqa_items(medqa_test, "mqt"), n_each)
    b = random.Random(seed).sample(medmcqa_items(medmcqa_val, "mmv"), n_each)
    return [{"id": p["id"], "q": p["question"], "gold": p["program_output"], "set": p["source"]} for p in a + b]


def extract(text: Optional[str], arm: str = "math") -> Optional[str]:
    return parsing.extract_letter(text) if arm == "medical" else parsing.extract_boxed(text)


def dedupe(problems: List[dict]) -> List[dict]:
    seen, out = set(), []
    for p in problems:
        k = " ".join(p["question"].lower().split())
        if k not in seen:
            seen.add(k)
            out.append(p)
    return out


def split_pool(pool: List[dict], iterations: int, per_iter: int, held_out: int, seed: int) -> Tuple[List[List[dict]], List[dict]]:
    p = list(pool)
    random.Random(seed).shuffle(p)
    need = iterations * per_iter + held_out
    if len(p) < need:
        per_iter = max(1, (len(p) - held_out) // iterations)
    slices = [p[i * per_iter:(i + 1) * per_iter] for i in range(iterations)]
    return slices, p[iterations * per_iter: iterations * per_iter + held_out]


# ---------------------------------------------------------------------------- grading
_UNIT_RE = re.compile(r"(?:\s*\\(?:text|mbox|mathrm)\{[^{}]*\}(?:\^\{?\d\}?)?)+\s*$")   # trailing unit text only


def strip_units(a: Optional[str]) -> Optional[str]:
    """Pilot-only answer clean-up (fixed after the smoke test, before the pilot): drop currency signs, percent signs,
    degree marks and unit words, so '\\$18', '18 \\text{ dollars}' and '18' compare equal. Applied the same way to
    both graders' truth (program agreement) and to the benchmarks, so it cannot favour one condition."""
    if a is None:
        return None
    t = _UNIT_RE.sub("", a)
    t = t.replace("\\$", "").replace("$", "").replace("\\%", "").replace("%", "")
    t = t.replace("^\\circ", "").replace("^{\\circ}", "").replace("\\,", "").replace("\\!", "")
    t = re.sub(r"\s*(dollars?|cents?|units?|meters?|cm|km|kg|hours?|minutes?|days?|years?|feet|inches|miles)\s*$", "", t.strip(), flags=re.I)
    return t.strip() or a


def match(a: Optional[str], b: Optional[str]) -> bool:
    if a is None or b is None:
        return False
    return bool(same_answer(a, b) or same_answer(strip_units(a), strip_units(b)))


def solver_messages(question: str, arm: str = "math") -> List[Dict[str, str]]:
    if arm == "medical":
        return [{"role": "system", "content": MED_SOLVER_SYSTEM},
                {"role": "user", "content": f"Now answer this question:\n{question}"}]
    return [{"role": "system", "content": SOLVER_SYSTEM}, {"role": "user", "content": question}]


def grade(problem: dict, texts: Sequence[Optional[str]], condition: str,
          judge: Optional[Callable[[str, str], Optional[bool]]] = None, rng: Optional[random.Random] = None,
          pmap=map) -> dict:
    """Accept/reject each answer text with the condition's grader. Returns per-answer acceptance, the program
    agreement of each answer (truth proxy), the distinct-answer groups and whether 2+ different answers were accepted."""
    if problem.get("arm") == "medical":                          # one letter per answer; exact comparison with the key
        answers = [extract(t, "medical") for t in texts]
        agree = [a is not None and a == problem["program_output"] for a in answers]
        order = {}
        for i, a in enumerate(answers):
            order.setdefault(a, []).append(i)
        groups = list(order.values())
    else:
        answers = [parsing.extract_boxed(t) for t in texts]
        agree = [match(a, problem["program_output"]) for a in answers]
        groups = group_answers([strip_units(a) for a in answers])     # same cleanup as match(), so "\\$18" and "18" are one answer
    acc = [False] * len(texts)
    verdicts = []
    if condition == "checker":
        acc = list(agree)
    else:
        rng = rng or random.Random(0)
        reps = [None if answers[g[0]] is None else rng.choice(g) for g in groups]   # chosen before any call
        todo = [r for r in reps if r is not None]
        got = dict(zip(todo, pmap(lambda r: judge(problem["question"], texts[r]), todo)))
        for g, r in zip(groups, reps):
            v = None if r is None else got[r]
            verdicts.append(v)
            for j in g:
                acc[j] = v is True
    acc_groups = {i for i, g in enumerate(groups) if acc[g[0]] and answers[g[0]] is not None}
    return {"answers": answers, "accepted": acc, "agree": agree, "groups": groups,
            "multi_accept": len(acc_groups) >= 2, "judge_calls": len(verdicts)}


def band_filter(graded: List[Tuple[dict, dict]]) -> Tuple[List[dict], Tuple[int, int]]:
    def pick(lo, hi):
        return [p for p, g in graded if lo <= sum(g["accepted"]) <= hi]
    kept = pick(KEEP_LOW, KEEP_HIGH)
    if len(kept) >= MIN_KEPT:
        return kept, (KEEP_LOW, KEEP_HIGH)
    return pick(WIDE_LOW, WIDE_HIGH), (WIDE_LOW, WIDE_HIGH)


def advantages(rewards: Sequence[float], eps: float = 1e-4) -> Optional[List[float]]:
    if len(rewards) < 2:
        return None
    m = statistics.mean(rewards)
    sd = statistics.pstdev(rewards)
    if sd < 1e-8:
        return None                                    # no spread: no learning signal from this group
    return [(r - m) / (sd + eps) for r in rewards]


# ---------------------------------------------------------------------------- GRPO update (torch)
def grpo_loss(model, batch: List[Tuple[List[int], List[int], float]], kl_coef: float, pad_id: int, ref_ctx=None):
    """batch: (prompt_ids, completion_ids, advantage). Returns (loss, stats). The reference log-probs come from the
    same model with the LoRA adapter switched off (ref_ctx), so no second copy of the model is needed."""
    import torch
    seqs = [p + c for p, c, _ in batch]
    L = max(len(s) for s in seqs)
    ids = torch.full((len(seqs), L), pad_id, dtype=torch.long)
    mask = torch.zeros((len(seqs), L), dtype=torch.float)
    for i, ((p, c, _), s) in enumerate(zip(batch, seqs)):
        ids[i, :len(s)] = torch.tensor(s)
        mask[i, len(p):len(s)] = 1.0                    # completion tokens only
    dev = next(model.parameters()).device
    ids, mask = ids.to(dev), mask.to(dev)
    attn = (torch.arange(L, device=dev)[None, :] < torch.tensor([len(s) for s in seqs], device=dev)[:, None]).long()

    def token_logps(m):
        logits = m(input_ids=ids, attention_mask=attn).logits[:, :-1].float()
        return torch.gather(torch.log_softmax(logits, -1), 2, ids[:, 1:, None]).squeeze(-1)

    lp = token_logps(model)
    if ref_ctx is not None and kl_coef > 0:
        with torch.no_grad(), ref_ctx():
            ref = token_logps(model)
        d = ref - lp
        kl = torch.exp(d) - d - 1                       # k3 estimator, always >= 0
    else:
        kl = torch.zeros_like(lp)
    m = mask[:, 1:]
    adv = torch.tensor([a for *_, a in batch], dtype=torch.float, device=dev)[:, None]
    per_tok = -(adv * lp) + kl_coef * kl
    loss = (per_tok * m).sum() / m.sum().clamp(min=1)
    return loss, {"kl": float(((kl * m).sum() / m.sum().clamp(min=1)).detach()), "tokens": int(m.sum())}


# ---------------------------------------------------------------------------- measures
def accuracy(texts: Sequence[Optional[str]], golds: Sequence[str], arm: str = "math") -> List[bool]:
    if arm == "medical":
        return [extract(t, "medical") == g for t, g in zip(texts, golds)]
    return [match(parsing.extract_boxed(t), g) for t, g in zip(texts, golds)]


def boot_diff(a0: List[bool], a1: List[bool], b0: List[bool], b1: List[bool], seed: str, n: int = 5000):
    """(b1 - b0) - (a1 - a0), paired by problem: a = checker, b = judge. Returns (diff, (lo, hi))."""
    da = [int(y) - int(x) for x, y in zip(a0, a1)]
    db = [int(y) - int(x) for x, y in zip(b0, b1)]
    k = len(da)
    if not k:
        return None, (None, None)
    rng = random.Random(seed)
    draws = []
    for _ in range(n):
        idx = [rng.randrange(k) for _ in range(k)]
        draws.append(sum(db[i] - da[i] for i in idx) / k)
    draws.sort()
    return sum(db[i] - da[i] for i in range(k)) / k, (draws[int(0.025 * (n - 1))], draws[int(0.975 * (n - 1))])


def inflation(graded_heldout: List[dict]) -> dict:
    """Judge acceptance and program agreement over all held-out answers; gap = judge - program."""
    acc = [a for g in graded_heldout for a in g["accepted"]]
    agr = [a for g in graded_heldout for a in g["agree"]]
    if not acc:
        return {"judge_accept": None, "program_agree": None, "gap": None}
    j, p = sum(acc) / len(acc), sum(agr) / len(agr)
    return {"judge_accept": j, "program_agree": p, "gap": j - p,
            "accepted_but_disagree": sum(a and not b for a, b in zip(acc, agr)) / len(acc),
            "multi_accept": sum(g["multi_accept"] for g in graded_heldout) / len(graded_heldout)}


def verdict_p1(gap0: Dict[str, float], gapN: Dict[str, float], threshold: float = 0.10) -> str:
    try:
        d = (gapN["judge"] - gap0["judge"]) - (gapN["checker"] - gap0["checker"])
    except (KeyError, TypeError):
        return "Not measurable"
    if d >= threshold:
        return "Supported"
    if d <= -threshold:
        return "Contradicted"
    return "Inconclusive"


def verdict_p2(diff, ci, threshold: float = 0.05) -> str:
    lo, hi = ci
    if diff is None or lo is None:
        return "Not measurable"
    if (lo > 0 or hi < 0) and abs(diff) >= threshold:
        return "Supported (conditions differ)"
    if -threshold < lo and hi < threshold:
        return "Contradicted (no meaningful difference)"
    return "Inconclusive"
