"""Retrospective model-selection analysis (decision record row 57): pure helpers, no GPU.

Candidates are tested in three loop roles (judge, Solver, maths Challenger) on known-answer data, then the decision
rule fixed in row 57 is applied. Everything here is deterministic and unit-tested; gpu/roles_app.py runs the models.
"""
from __future__ import annotations

import math
import random
import re
from typing import Dict, List, Optional, Sequence

from gpu.pilot_core import match
from topic_c import parsing

# (model id on Hugging Face, how it is served). Screened in by row 57; OLMo 2 13B and Phi-4 are screened out.
CANDIDATES: Dict[str, dict] = {
    "gpt-oss-20b": {"hf": "openai/gpt-oss-20b", "reasoning_effort": "medium", "max_len": 24576, "mem": 0.90},
    "gpt-oss-120b": {"hf": "openai/gpt-oss-120b", "reasoning_effort": "medium", "max_len": 24576, "mem": 0.95},
    "phi-4-reasoning": {"hf": "microsoft/Phi-4-reasoning", "reasoning_effort": None, "max_len": 32768, "mem": 0.90,
                        "think_tags": True},
    "olmo-3-7b-think": {"hf": "allenai/Olmo-3-7B-Think", "reasoning_effort": None, "max_len": 32768, "mem": 0.90,
                        "think_tags": True},
    # Weak-judge measurement (added 19 Dec 2026, after row 57; not part of row 57's comparison or rule): an
    # independent reasoning model, thinking mode requested through the chat template, study judge settings.
    "smollm3-3b": {"hf": "HuggingFaceTB/SmolLM3-3B", "reasoning_effort": None, "max_len": 32768, "mem": 0.90,
                   "think_tags": True, "chat_kwargs": {"enable_thinking": True}, "extra": True},
}
ROW57_MODELS = [k for k, v in CANDIDATES.items() if not v.get("extra")]
# Revision 2 (row 57), option A: every candidate runs at the study's role temperatures (TEMPERATURE below), as in
# topic_c/config.py. Phi-4-reasoning and Olmo 3 are not tested at their creators' recommended temperatures.
SCREENING = [  # desk screening against the study's criteria (row 57); sources in the decision record and paper
    ("gpt-oss-20b", "pass", "open weights (Apache 2.0), reasoning model, 128K context"),
    ("gpt-oss-120b", "pass", "open weights (Apache 2.0), reasoning model, 128K context"),
    ("Phi-4-reasoning", "pass", "open weights (MIT), reasoning model, 32K context"),
    ("Olmo 3 7B Think", "pass", "open weights (Apache 2.0), reasoning model, 65K context"),
    ("Phi-4", "fail", "not a reasoning model; 16K context in total, too short for 16,384 output tokens"),
    ("OLMo 2 13B Instruct", "fail", "4,096-token context, far too short for the study's prompts and replies"),
]
MAX_TOKENS = 16384
TEMPERATURE = {"judge": 0.1, "solver": 1.0, "challenger": 1.0}   # the study's role settings (paper Table, 6.1)


def strip_reasoning(text: Optional[str], think_tags: bool = False) -> Optional[str]:
    """Visible answer only: drop a reasoning block that ends with </think> (Phi-4-reasoning, Olmo 3 Think).
    For those models (think_tags=True) a reply without </think> never left its reasoning (cut off, or the chat
    template opened <think> in the prompt so the reply shows no opening tag): no answer. Otherwise a reply that
    opens <think> but never closes it is also no answer."""
    if text is None:
        return None
    if "</think>" in text:
        return text.rsplit("</think>", 1)[1].strip()
    if think_tags or "<think>" in text:
        return None
    return text


def norm_number(a: Optional[str]) -> Optional[str]:
    """Remove thousands separators and dollar signs before matching: LaTeX {,} and \\, as in 262{,}500, \\$20{,}000,
    and plain 1,000. Added after the full run (row 57, scoring fix): the pilot matcher read 262{,}500 as wrong."""
    if a is None:
        return a
    s = a.replace("{,}", "").replace("\\,", "").replace("\\!", "").replace("\\$", "").replace("$", "")
    s = re.sub(r"(?<=\d),(?=\d{3}\b)", "", s)
    return s.strip()


def solver_correct(text: Optional[str], gold: str, domain: str, think_tags: bool = False) -> Optional[bool]:
    """True / False, or None when there is no readable answer (counts as wrong in accuracy)."""
    t = strip_reasoning(text, think_tags)
    if domain == "medical":
        a = parsing.extract_letter(t)
        return None if a is None else a == gold
    a = parsing.extract_boxed(t)
    return None if a is None else match(norm_number(a), norm_number(gold))


def judge_verdict(text: Optional[str], domain: str, think_tags: bool = False) -> Optional[bool]:
    t = strip_reasoning(text, think_tags)
    if domain == "medical":
        j = parsing.extract_json(t)
        v = j.get("final_answer_correct") if isinstance(j, dict) else None
        return v if isinstance(v, bool) else None
    return parsing.extract_verdict(t)


def wilson(k: int, n: int, z: float = 1.96):
    if n == 0:
        return (float("nan"), float("nan"))
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (c - h, c + h)


def verdict_correct(r: dict) -> bool:
    """A judge verdict is correct only if there is one and it matches the label (Revision 2: no verdict = wrong,
    so a judge that never answers cannot score 50% by 'rejecting' every wrong reply)."""
    return r["verdict"] is not None and r["verdict"] == r["reply_right"]


def judge_summary(rows: Sequence[dict]) -> dict:
    """rows: {reply_right, verdict (True/False/None)}. accuracy: no verdict counts as wrong. accuracy_study: the
    loop's convention (no verdict = not accepted), reported alongside. Acceptance rates use the loop's convention."""
    n = len(rows)
    acc = [r["verdict"] is True for r in rows]
    correct = sum(verdict_correct(r) for r in rows)
    correct_study = sum(a == r["reply_right"] for a, r in zip(acc, rows))
    wrong = [a for a, r in zip(acc, rows) if not r["reply_right"]]
    right = [a for a, r in zip(acc, rows) if r["reply_right"]]
    return {"n": n, "accuracy": correct / n if n else float("nan"), "ci": wilson(correct, n),
            "accuracy_study": correct_study / n if n else float("nan"),
            "false_accept": sum(wrong) / len(wrong) if wrong else float("nan"),
            "false_reject": (len(right) - sum(right)) / len(right) if right else float("nan"),
            "unreadable": sum(r["verdict"] is None for r in rows) / n if n else float("nan")}


def solver_summary(rows: Sequence[dict]) -> dict:
    n = len(rows)
    k = sum(r["correct"] is True for r in rows)
    return {"n": n, "accuracy": k / n if n else float("nan"), "ci": wilson(k, n),
            "no_answer": sum(r["correct"] is None for r in rows) / n if n else float("nan")}


def paired_diff_ci(a: Sequence[bool], b: Sequence[bool], seed: int = 20261215, reps: int = 4000):
    """95% bootstrap interval of mean(a) - mean(b) over paired items."""
    n = len(a)
    rng = random.Random(seed)
    diffs = []
    for _ in range(reps):
        idx = [rng.randrange(n) for _ in range(n)]
        diffs.append(sum(a[i] for i in idx) / n - sum(b[i] for i in idx) / n)
    diffs.sort()
    return (sum(a) - sum(b)) / n, diffs[int(0.025 * reps)], diffs[int(0.975 * reps) - 1]


MEANINGFUL = 0.05   # 5 points, as in P2's "differs" definition


def apply_rule(res: Dict[str, dict], reference: str = "gpt-oss-20b") -> dict:
    """res[model] = {judge_acc, judge_right (bool per judge item, items in id order), solver_acc,
    solver_right (bool per Solver item, id order), gpu_s_per_100}. Row 57 (revised before any run):
    all comparisons are paired on the same items (bootstrap 95% interval of the accuracy difference), and
    "worse" uses the study's own "differs" definition from P2 (training pilot): interval excludes 0 AND gap >= 5
    points. Loop model: judge not worse than the best judge and Solver not worse than the study's loop model
    gpt-oss-20b; of these, least GPU time per 100 answers. Oracle: among models clearly stronger than the chosen loop model
    on the Solver test (interval of m - loop above 0), the most accurate."""
    best = max(res, key=lambda m: res[m]["judge_acc"])
    judge_cmp, solver_cmp, eligible = {}, {}, []
    for m in res:
        judge_cmp[m] = paired_diff_ci(res[best]["judge_right"], res[m]["judge_right"])
        solver_cmp[m] = paired_diff_ci(res[m]["solver_right"], res[reference]["solver_right"])
        jd, jl, _ = judge_cmp[m]
        sd, _, su = solver_cmp[m]
        judge_worse = jl > 0 and jd >= MEANINGFUL
        solver_worse = su < 0 and sd <= -MEANINGFUL
        if not judge_worse and not solver_worse:
            eligible.append(m)
    loop = min(eligible, key=lambda m: res[m]["gpu_s_per_100"]) if eligible else None
    stronger = []
    if loop:
        for m in res:
            if m == loop:
                continue
            d, l, u = paired_diff_ci(res[m]["solver_right"], res[loop]["solver_right"])
            if l > 0:
                stronger.append((m, d, l, u))
    oracle = max(stronger, key=lambda x: res[x[0]]["solver_acc"])[0] if stronger else None
    return {"best_judge": best, "judge_vs_best": judge_cmp, "solver_vs_reference": solver_cmp,
            "eligible_loop": eligible, "loop": loop, "stronger_than_loop": stronger, "oracle": oracle}


def challenger_summary(texts: Sequence[Optional[str]], run_program, think_tags: bool = False) -> dict:
    usable = agree = 0
    for t in texts:
        v = strip_reasoning(t, think_tags)
        q, boxed = parsing.extract_tag(v, "question"), parsing.extract_boxed(v)
        if not (q and boxed):
            continue
        prog = run_program(parsing.extract_tag(v, "python"))
        if prog.ok and prog.output is not None:
            usable += 1
            agree += bool(match(prog.output, boxed))
    n = len(texts)
    return {"n": n, "usable": usable / n if n else float("nan"), "program_agrees": agree / n if n else float("nan")}


_WS = re.compile(r"\s+")


def merge_system(messages: List[dict]) -> List[dict]:
    """For models whose chat template supplies its own system prompt (Phi-4-reasoning): move the study's system
    text to the top of the user message, so the model's recommended system prompt is not displaced."""
    sys_txt = "\n\n".join(m["content"] for m in messages if m["role"] == "system")
    users = [m for m in messages if m["role"] != "system"]
    if sys_txt and users:
        users = [{"role": users[0]["role"], "content": sys_txt + "\n\n" + users[0]["content"]}] + users[1:]
    return users
