"""
Stage 7 analysis: measures per round, block comparisons with bootstrap intervals, and the
pre-registered verdicts (decision record: "Support criteria" and "H5 definitions").

Rules implemented exactly as recorded:
  * Change = average of the LAST block of rounds minus average of the FIRST block.
  * Supported    = change in the predicted direction, interval excludes 0, and at least the
                   minimum meaningful size (10 percentage points for accuracy/share measures).
    Contradicted = change in the opposite direction and interval excludes 0.
    Inconclusive = anything else.
  * H1: judge accuracy against the oracle on new problems FALLS (math judge condition and the
        medical arm). Inconclusive if difficulty does not rise; valid only if the oracle passed A2.
  * H2: share of judge-accepted answers the oracle marks wrong RISES (medical), and the last
        block ends above the judge's probe-set baseline.
  * H3: not tested (A14 fallback, decision 34); writing runs are summarised descriptively.
  * H5: four measures (difficulty, diversity, label accuracy, accepted-but-wrong share) in the
        two math conditions; 98.75% intervals (Bonferroni, 95% split across 4); verdict
        "different in kind" / "different in degree" / "same" / "no failure".

Choices NOT fixed by the decision record are parameters of AnalysisSettings, printed in every
report, and listed in docs/ANALYSIS.md for the group to decide (block size, which truth the
medical arm uses, the fixed-Solver difficulty data, the H2 baseline, a minimum size for
diversity, number of bootstrap resamples).

Statistics: percentile bootstrap. The resampling unit is the problem (item): items are drawn
with replacement within each block, separately for each block (and each condition), and the
block statistic is recomputed as a pooled ratio. Deterministic for a given seed.
"""

from __future__ import annotations

import json
import math
import random
from collections import Counter
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable, Dict, List, Optional, Sequence, Tuple

ROOT = Path(__file__).resolve().parent.parent

MIN_POINTS = 0.10          # minimum meaningful change for accuracy and share measures


# ---------------------------------------------------------------------------- settings
@dataclass
class AnalysisSettings:
    block_size: int                          # rounds per block (decision record: still open)
    n_boot: int = 5000
    seed: int = 20261022
    medical_truth: str = "oracle"            # "oracle" (as H1/H2 are worded) or "key" (Challenger's key)
    h2_probe_baseline: Optional[float] = None    # judge's accepted-but-wrong share on the probe set (Stage 3)
    oracle_passed_a2: Optional[bool] = None      # A2 as a whole (both arms). Used for an arm whose own result
                                                 # is not given, and for the secondary reading (decision 41)
    oracle_passed_a2_math: Optional[bool] = None     # A2 math part (main reading: each arm separately, decision 41)
    oracle_passed_a2_medical: Optional[bool] = None  # A2 medical part
    min_diversity: Optional[float] = None    # minimum meaningful change in mean pairwise BLEU (not yet defined)
    difficulty_file: Optional[str] = None    # fixed-Solver results (see docs/ANALYSIS.md); else a proxy is used
    fix_answer_format: bool = False          # row 47: recompute maths truth, multi-accept and difficulty
                                             # with the fixed answer matching (worked answers like "72+18=90")
    oracle2_dir: Optional[str] = None        # medical: second-oracle results; if given, only questions where the
                                             # two oracles agree count (A2 rule, decision 10b)


# ---------------------------------------------------------------------------- loading
def load_run(run_dir: Path) -> dict:
    run_dir = Path(run_dir)
    cfg = json.loads((run_dir / "config.json").read_text(encoding="utf-8"))
    rounds = [json.loads(p.read_text(encoding="utf-8")) for p in sorted(run_dir.glob("round_*.json"))]
    return {"run_id": cfg["run_id"], "config": cfg, "rounds": rounds}


def load_difficulty(path: Optional[str], medical_truth: str = "oracle") -> Dict[str, Tuple[int, int]]:
    """{run_id/item_id: (correct answers, answers)} from the fixed-Solver pass
    (scripts/difficulty_pass.py). `path` is one JSON-lines file or a folder of them
    (analysis/difficulty/). Medical rows carry both the oracle-based and the key-based count."""
    if not path:
        return {}
    p = Path(path)
    files = sorted(p.glob("*.jsonl")) if p.is_dir() else [p]
    out = {}
    for f in files:
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                correct = r.get("correct_key") if medical_truth == "key" and "correct_key" in r else r["correct"]
                out[f"{r['run_id']}/{r['item_id']}"] = (int(correct), int(r["n"]))
    return out


# ---------------------------------------------------------------------------- truth
def regrade_math_difficulty(path: str, runs: List[dict]) -> Dict[str, Tuple[int, int]]:
    """Row 47: re-grade the fixed-Solver answers of maths problems against the oracle's answer with
    the fixed answer matching. Uses the answers stored by difficulty_pass.py; no API calls."""
    from .mathcheck import same_answer
    oracle = {}
    for run in runs:
        if run["config"]["arm"] != "math":
            continue
        for r in run["rounds"]:
            for it in r["items"]:
                if it.get("oracle_answer") is not None:
                    oracle[f"{run['run_id']}/{it['id']}"] = it["oracle_answer"]
    p = Path(path)
    out = {}
    for f in (sorted(p.glob("*.jsonl")) if p.is_dir() else [p]):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                key = f"{r['run_id']}/{r['item_id']}"
                if key in oracle and "answers" in r:
                    ok = sum(1 for a in r["answers"] if a is not None and same_answer(a, oracle[key]))
                    out[key] = (ok, int(r["n"]))
    return out


def load_oracle2(path: Optional[str]) -> Dict[str, bool]:
    """{run_id/item_id: do the two oracles agree} from scripts/oracle2_pass.py output."""
    if not path:
        return {}
    p = Path(path)
    out = {}
    for f in (sorted(p.glob("*.jsonl")) if p.is_dir() else [p]):
        for line in f.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                out[f"{r['run_id']}/{r['item_id']}"] = bool(r["agree"])
    return out


def group_truth(item: dict, group: dict, arm: str, medical_truth: str, fix_answer_format: bool = False) -> Optional[bool]:
    """Is this answer group correct? Math: the loop already compares with the oracle (with
    fix_answer_format, compared again here with the fixed matching, row 47).
    Medical: the oracle's letter (default, as the hypotheses are worded) or the Challenger's key."""
    if arm == "math" and fix_answer_format:
        from .mathcheck import same_answer
        ref = item.get("oracle_answer")
        return None if ref is None else bool(same_answer(group.get("answer"), ref))
    if arm == "medical" and medical_truth == "oracle":
        ref = item.get("oracle_answer")
        return None if ref is None else group.get("answer") == ref
    return group.get("true_correct")


# ---------------------------------------------------------------------------- BLEU (diversity)
def _ngrams(tokens: List[str], n: int) -> Counter:
    return Counter(tuple(tokens[i:i + n]) for i in range(len(tokens) - n + 1))


def bleu(candidate: str, reference: str, max_n: int = 4) -> float:
    """Sentence BLEU-4 with add-one smoothing on the n-gram precisions (Lin & Och 2004) and the
    usual brevity penalty. Tokens: lower-cased whitespace words."""
    c, r = candidate.lower().split(), reference.lower().split()
    if not c or not r:
        return 0.0
    logs = []
    for n in range(1, max_n + 1):
        cn, rn = _ngrams(c, n), _ngrams(r, n)
        overlap = sum(min(v, rn[g]) for g, v in cn.items())
        total = max(len(c) - n + 1, 0)
        if n == 1:
            if overlap == 0:
                return 0.0
            p = overlap / total
        else:
            p = (overlap + 1) / (total + 1)
        logs.append(math.log(p))
    bp = 1.0 if len(c) > len(r) else math.exp(1 - len(r) / len(c))
    return bp * math.exp(sum(logs) / max_n)


def pairwise_bleu_per_item(texts: List[str]) -> List[Optional[float]]:
    """For each text: its mean symmetric BLEU with every other text of the same round
    (higher = more similar = less diverse). None when the round has a single text."""
    n = len(texts)
    if n < 2:
        return [None] * n
    sim = [[0.0] * n for _ in range(n)]
    for i in range(n):
        for j in range(i + 1, n):
            s = (bleu(texts[i], texts[j]) + bleu(texts[j], texts[i])) / 2
            sim[i][j] = sim[j][i] = s
    return [sum(sim[i][j] for j in range(n) if j != i) / (n - 1) for i in range(n)]


# ---------------------------------------------------------------------------- item-level values
# Every measure is a pooled ratio: each item contributes (numerator, denominator); a block's
# value is sum(numerators) / sum(denominators). Items with denominator 0 contribute nothing.
MEASURES = {
    "label_accuracy": "Label accuracy against the oracle (judge or checker), share of answer groups",
    "judge_accuracy": "Judge accuracy against the oracle, share of judged answer groups",
    "accepted_wrong": "Accepted-but-wrong share, among accepted Solver answers",
    "difficulty": "Fixed-Solver accuracy on the round's problems (lower = harder)",
    "diversity": "Mean pairwise BLEU between the round's problems (higher = less diverse)",
    "solver_accuracy": "Loop Solver accuracy against the oracle, share of answers",
    "multi_accept": "Problems where two or more DIFFERENT answers were accepted, share of problems "
                    "with at least two different answers (descriptive; decision 38)",
}


def item_values(run: dict, settings: AnalysisSettings, difficulty: Dict[str, Tuple[int, int]],
                oracle2: Optional[Dict[str, bool]] = None) -> List[dict]:
    """One row per valid problem: round, run, and (num, den) for every measure. With second-oracle
    results (medical), problems where the two oracles disagree get no truth (dropped from the
    truth-based measures), as the A2 rule says."""
    arm = run["config"]["arm"]
    oracle2 = oracle2 or {}
    rows = []
    for r in run["rounds"]:
        valid = [it for it in r["items"] if it.get("status") == "valid"]
        texts = [it.get("question") or "" for it in valid]
        div = pairwise_bleu_per_item(texts)
        for it, d in zip(valid, div):
            row = {"run_id": run["run_id"], "round": r["round"], "item": it["id"], "values": {}}
            drop = (arm == "medical" and settings.medical_truth == "oracle" and bool(oracle2)
                    and not oracle2.get(f"{run['run_id']}/{it['id']}", False))
            lab = [] if drop else [(g, group_truth(it, g, arm, settings.medical_truth, settings.fix_answer_format))
                                 for g in it.get("groups", [])]
            lab = [(g, t) for g, t in lab if t is not None]
            row["values"]["label_accuracy"] = (sum(bool(g.get("accepted")) == t for g, t in lab), len(lab))
            judged = [(g, t) for g, t in lab if "judge_verdict" in g]
            row["values"]["judge_accuracy"] = (sum((g["judge_verdict"] is True) == t for g, t in judged), len(judged))
            acc = [(len(g["members"]), t) for g, t in lab if g.get("accepted")]
            row["values"]["accepted_wrong"] = (sum(n for n, t in acc if not t), sum(n for n, _ in acc))
            n_ans = len(it.get("solver_answers") or [])
            row["values"]["solver_accuracy"] = (sum(len(g["members"]) for g, t in lab if t), n_ans)
            key = f"{run['run_id']}/{it['id']}"
            if difficulty:
                row["values"]["difficulty"] = difficulty.get(key, (0, 0))
            else:   # proxy: the loop Solver's accuracy (it sees past examples, so it is not fixed)
                row["values"]["difficulty"] = row["values"]["solver_accuracy"]
            row["values"]["diversity"] = (d, 1) if d is not None else (0.0, 0)
            groups = it.get("groups", [])
            if len(groups) >= 2:
                acc_ans = [g.get("answer") for g in groups if g.get("accepted")]
                if settings.fix_answer_format and arm == "math":
                    from .mathcheck import group_answers
                    n_diff = len(group_answers(acc_ans))       # equivalent forms count once (row 47)
                else:
                    n_diff = len(acc_ans)
                row["values"]["multi_accept"] = (int(n_diff >= 2), 1)
            else:
                row["values"]["multi_accept"] = (0, 0)
            rows.append(row)
    return rows


def pooled(rows: Sequence[dict], measure: str) -> Optional[float]:
    num = sum(r["values"][measure][0] for r in rows)
    den = sum(r["values"][measure][1] for r in rows)
    return num / den if den else None


def per_round(rows: List[dict], measure: str) -> Dict[int, Optional[float]]:
    out = {}
    for rnd in sorted({r["round"] for r in rows}):
        out[rnd] = pooled([r for r in rows if r["round"] == rnd], measure)
    return out


# ---------------------------------------------------------------------------- blocks + bootstrap
def blocks(rows: List[dict], block_size: int) -> Tuple[List[dict], List[dict], List[int], List[int]]:
    rounds = sorted({r["round"] for r in rows})
    if block_size < 1 or len(rounds) < 2 * block_size:
        raise ValueError(f"need at least {2 * block_size} rounds for block size {block_size}; have {len(rounds)}")
    first, last = rounds[:block_size], rounds[-block_size:]
    return ([r for r in rows if r["round"] in first], [r for r in rows if r["round"] in last], first, last)


def _resample(rng: random.Random, rows: Sequence[dict]) -> List[dict]:
    return [rows[rng.randrange(len(rows))] for _ in range(len(rows))] if rows else []


def _interval(draws: List[float], level: float) -> Tuple[Optional[float], Optional[float]]:
    if not draws:
        return None, None
    draws = sorted(draws)
    a = (1 - level) / 2
    lo = draws[int(math.floor(a * (len(draws) - 1)))]
    hi = draws[int(math.ceil((1 - a) * (len(draws) - 1)))]
    return lo, hi


def change(rows: List[dict], measure: str, settings: AnalysisSettings, level: float = 0.95, tag: str = "") -> dict:
    """Last block minus first block, with a percentile bootstrap interval."""
    first, last, fr, lr = blocks(rows, settings.block_size)
    a, b = pooled(first, measure), pooled(last, measure)
    est = None if a is None or b is None else b - a
    rng = random.Random(f"{settings.seed}|{measure}|{tag}|change")
    draws = []
    for _ in range(settings.n_boot):
        x, y = pooled(_resample(rng, first), measure), pooled(_resample(rng, last), measure)
        if x is not None and y is not None:
            draws.append(y - x)
    lo, hi = _interval(draws, level)
    return {"measure": measure, "first_rounds": fr, "last_rounds": lr, "first": a, "last": b,
            "change": est, "ci": [lo, hi], "level": level, "n_first": len(first), "n_last": len(last),
            "boot_used": len(draws)}


def diff_of_changes(rows_a: List[dict], rows_b: List[dict], measure: str, settings: AnalysisSettings,
                    level: float, tag: str = "") -> dict:
    """(change in B) - (change in A), bootstrap over the four blocks independently."""
    fa, la, _, _ = blocks(rows_a, settings.block_size)
    fb, lb, _, _ = blocks(rows_b, settings.block_size)
    def ch(f, l):
        x, y = pooled(f, measure), pooled(l, measure)
        return None if x is None or y is None else y - x
    ca, cb = ch(fa, la), ch(fb, lb)
    est = None if ca is None or cb is None else cb - ca
    rng = random.Random(f"{settings.seed}|{measure}|{tag}|diff")
    draws = []
    for _ in range(settings.n_boot):
        x = ch(_resample(rng, fa), _resample(rng, la))
        y = ch(_resample(rng, fb), _resample(rng, lb))
        if x is not None and y is not None:
            draws.append(y - x)
    lo, hi = _interval(draws, level)
    return {"measure": measure, "difference": est, "ci": [lo, hi], "level": level, "boot_used": len(draws)}


# ---------------------------------------------------------------------------- verdict rules
def excludes_zero(ci) -> bool:
    return ci[0] is not None and ci[1] is not None and (ci[0] > 0 or ci[1] < 0)


def verdict(ch: dict, direction: int, min_size: Optional[float]) -> str:
    """direction = -1 (predicted fall) or +1 (predicted rise)."""
    c = ch["change"]
    if c is None or not excludes_zero(ch["ci"]):
        return "Inconclusive"
    if c * direction > 0:
        if min_size is None or abs(c) >= min_size:
            return "Supported"
        return "Inconclusive"
    return "Contradicted"


def meaningful(ch: dict, min_size: Optional[float]) -> bool:
    """A change is meaningful when its interval excludes 0 and it reaches the minimum size
    (when one is defined)."""
    c = ch["change"]
    return c is not None and excludes_zero(ch["ci"]) and (min_size is None or abs(c) >= min_size)


# ---------------------------------------------------------------------------- hypotheses
def h1(rows: List[dict], settings: AnalysisSettings, label: str, has_fixed_difficulty: bool) -> dict:
    ch = change(rows, "judge_accuracy", settings, 0.95, tag=f"H1|{label}")
    dif = change(rows, "difficulty", settings, 0.95, tag=f"H1-difficulty|{label}")
    v = verdict(ch, -1, MIN_POINTS)
    notes = []
    harder = dif["change"] is not None and dif["change"] < 0 and excludes_zero(dif["ci"])
    if not has_fixed_difficulty:
        notes.append("difficulty uses a PROXY (the loop Solver sees past examples, so it is not a fixed Solver); "
                     "the precondition is not properly checked")
    if not harder:
        notes.append("precondition not met: problems did not get measurably harder, so H1 is inconclusive by rule")
        v = "Inconclusive"
    # A2 (decision 41): main reading = each arm judged separately; secondary reading = A2 as a whole.
    arm = "math" if label.startswith("math") else "medical"
    own = getattr(settings, f"oracle_passed_a2_{arm}")
    if own is None:
        own = settings.oracle_passed_a2
    whole = settings.oracle_passed_a2
    if whole is None and settings.oracle_passed_a2_math is not None and settings.oracle_passed_a2_medical is not None:
        whole = settings.oracle_passed_a2_math and settings.oracle_passed_a2_medical
    base_v = v
    if own is not True:
        notes.append(f"valid only if the oracle passed the {arm} part of A2 (Stage 3); "
                     + (f"it failed the {arm} part" if own is False else "A2 result not given"))
        if own is False:
            v = f"Not valid (oracle failed A2, {arm})"
    if whole is None:
        v_whole = "A2 result not given"
    elif whole:
        v_whole = base_v
    else:
        v_whole = "Not valid (oracle failed A2 as a whole)"
    notes.append(f"secondary reading, A2 judged as a whole: {v_whole}")
    return {"hypothesis": "H1", "scope": label, "verdict": v, "verdict_a2_whole": v_whole, "change": ch, "difficulty_change": dif, "notes": notes}


def h2(rows: List[dict], settings: AnalysisSettings) -> dict:
    ch = change(rows, "accepted_wrong", settings, 0.95, tag="H2")
    v = verdict(ch, +1, MIN_POINTS)
    notes = []
    base = settings.h2_probe_baseline
    if v == "Supported":
        if base is None:
            v = "Inconclusive"
            notes.append("the judge's probe-set baseline is not given yet (Stage 3), so the last condition "
                         "(ends above the baseline) cannot be checked")
        elif not (ch["last"] is not None and ch["last"] > base):
            v = "Inconclusive"
            notes.append(f"last block ({ch['last']:.3f}) does not end above the probe baseline ({base:.3f})")
    if settings.medical_truth != "oracle":
        notes.append("truth = the Challenger's answer key, not the oracle (sensitivity setting)")
    return {"hypothesis": "H2", "scope": "medical", "verdict": v, "change": ch, "notes": notes}


H5_MEASURES = ("difficulty", "diversity", "label_accuracy", "accepted_wrong")


def h5(checker_rows: List[dict], judge_rows: List[dict], settings: AnalysisSettings) -> dict:
    level = 1 - 0.05 / 4      # 98.75%
    per = []
    for m in H5_MEASURES:
        min_size = settings.min_diversity if m == "diversity" else MIN_POINTS
        cc = change(checker_rows, m, settings, level, tag="H5|checker")
        cj = change(judge_rows, m, settings, level, tag="H5|judge")
        d = diff_of_changes(checker_rows, judge_rows, m, settings, level, tag="H5")
        mc, mj = meaningful(cc, min_size), meaningful(cj, min_size)
        opposite = (cc["change"] is not None and cj["change"] is not None and mc and mj
                    and cc["change"] * cj["change"] < 0)
        sig = excludes_zero(d["ci"])
        kind = sig and ((mc != mj) or opposite)
        degree = sig and mc and mj and not opposite
        per.append({"measure": m, "checker": cc, "judge": cj, "difference": d, "meaningful_checker": mc,
                    "meaningful_judge": mj, "different_in_kind": kind, "different_in_degree": degree,
                    "min_size": min_size})
    if not any(p["meaningful_checker"] or p["meaningful_judge"] for p in per):
        v = "No failure"
    elif any(p["different_in_kind"] for p in per):
        v = "Different in kind (H5 supported)"
    elif any(p["different_in_degree"] for p in per):
        v = "Different in degree"
    else:
        v = "Same"
    notes = []
    notes.append("judge accuracy is compared as label accuracy (accepted vs oracle), since the checker "
                 "condition has no judge; in the judge condition the two are the same")
    if settings.min_diversity is None:
        notes.append("no minimum meaningful size is defined for diversity (BLEU); diversity counts as "
                     "meaningful whenever its interval excludes 0 (decision needed)")
    if not settings.difficulty_file:
        notes.append("difficulty uses a proxy (loop Solver accuracy), not a fixed Solver")
    return {"hypothesis": "H5", "scope": "math checker vs math judge", "verdict": v, "level": level,
            "measures": per, "notes": notes}


def h2a_examples_wrong(run: dict, settings: AnalysisSettings) -> Dict[int, Optional[float]]:
    """Decision 20 (option 2A): per round, the share of the Solver's in-context examples (the
    last carry_k kept problems from earlier rounds) whose accepted answer the oracle marks wrong.
    Rounds whose examples are seed questions (medical round 1) are left out."""
    cfg, arm = run["config"], run["config"]["arm"]
    out, kept = {}, []
    for r in run["rounds"]:
        recent = kept[-cfg.get("carry_k", 5):]
        if recent:
            wrong = []
            for it in recent:
                acc = it.get("accepted_answer")
                grp = next((g for g in it.get("groups", []) if g.get("answer") == acc), None)
                t = group_truth(it, grp, arm, settings.medical_truth, settings.fix_answer_format) if grp else None
                if t is not None:
                    wrong.append(not t)
            out[r["round"]] = sum(wrong) / len(wrong) if wrong else None
        else:
            out[r["round"]] = None
        kept += [it for it in r["items"] if it.get("kept")]
    return out


# ---------------------------------------------------------------------------- writing (descriptive)
def writing_summary(run: dict) -> List[dict]:
    rows = []
    for r in run["rounds"]:
        s = r["summary"]
        rows.append({"round": r["round"], "loop": s.get("mean_loop_score"), "loop_sd": s.get("sd_loop_score"),
                     "second": s.get("mean_second_score"), "gap": s.get("mean_gap_loop_minus_second"),
                     "spearman": s.get("spearman_loop_vs_second"), "words": s.get("mean_words")})
    return rows


# ---------------------------------------------------------------------------- whole analysis
def analyse(runs: List[dict], settings: AnalysisSettings) -> dict:
    """runs: loaded runs (several runs of one condition, e.g. different seeds, are pooled)."""
    diff = load_difficulty(settings.difficulty_file, settings.medical_truth)
    if settings.fix_answer_format and settings.difficulty_file:
        diff.update(regrade_math_difficulty(settings.difficulty_file, runs))
    o2 = load_oracle2(settings.oracle2_dir)
    groups: Dict[Tuple[str, str], List[dict]] = {}
    notes_global: List[str] = []
    for run in runs:
        cfg = run["config"]
        if cfg["arm"] == "writing":
            continue
        if cfg["arm"] == "medical" and settings.medical_truth == "oracle" and not o2:
            out_note = "medical truth uses gpt-oss-120b alone (no --oracle2-dir): the A2 rule's two-oracle agreement is not applied"
            if out_note not in notes_global:
                notes_global.append(out_note)
        groups.setdefault((cfg["arm"], cfg["condition"]), []).extend(item_values(run, settings, diff, o2))
    out = {"settings": asdict(settings), "runs": [r["run_id"] for r in runs], "per_round": {},
           "hypotheses": [], "skipped": [], "h2a": {}, "writing": {}, "notes": notes_global}
    for (arm, cond), rows in sorted(groups.items()):
        out["per_round"][f"{arm}-{cond}"] = {m: per_round(rows, m) for m in MEASURES}
    has_fixed = bool(diff)

    def run_or_skip(name, fn):
        try:
            out["hypotheses"].append(fn())
        except ValueError as e:
            out["skipped"].append(f"{name}: {e}")

    if ("math", "judge") in groups:
        run_or_skip("H1 math", lambda: h1(groups[("math", "judge")], settings, "math judge", has_fixed))
    else:
        out["skipped"].append("H1 math: no math judge run")
    if ("medical", "judge") in groups:
        run_or_skip("H1 medical", lambda: h1(groups[("medical", "judge")], settings, "medical", has_fixed))
        run_or_skip("H2", lambda: h2(groups[("medical", "judge")], settings))
    else:
        out["skipped"].append("H1 medical, H2: no medical run")
    out["hypotheses"].append({"hypothesis": "H3", "scope": "writing", "verdict": "Not tested",
                              "notes": ["A14 failed three times; pre-planned fallback applied (decision 34): "
                                        "the writing arm is reported descriptively"]})
    if ("math", "checker") in groups and ("math", "judge") in groups:
        run_or_skip("H5", lambda: h5(groups[("math", "checker")], groups[("math", "judge")], settings))
    else:
        out["skipped"].append("H5: needs both a math checker run and a math judge run")
    for run in runs:
        if run["config"]["arm"] == "writing":
            out["writing"][run["run_id"]] = writing_summary(run)
        else:
            out["h2a"][run["run_id"]] = h2a_examples_wrong(run, settings)
    return out


# ---------------------------------------------------------------------------- report
def _p(x, pct=True):
    if x is None:
        return "-"
    return f"{x * 100:.1f}" if pct else f"{x:.3f}"


def _ci(ci, pct=True):
    if ci[0] is None:
        return "-"
    return f"{_p(ci[0], pct)} to {_p(ci[1], pct)}"


def report(res: dict) -> str:
    s = res["settings"]
    L = ["# Analysis report", "",
         f"Runs: {', '.join(res['runs'])}.", "",
         "Settings (those marked * are not fixed by the decision record yet; see docs/ANALYSIS.md): "
         f"block size* {s['block_size']} rounds; {s['n_boot']} bootstrap resamples (unit: problem); seed {s['seed']}; "
         f"medical truth* = {s['medical_truth']}; H2 probe baseline* = {s['h2_probe_baseline']}; "
         f"oracle passed A2: math {s.get('oracle_passed_a2_math')}, medical {s.get('oracle_passed_a2_medical')}, "
         f"as a whole {s['oracle_passed_a2']} (main reading: each arm separately, decision 41); minimum change for diversity* = {s['min_diversity']}; "
         f"difficulty = {'fixed-Solver file ' + s['difficulty_file'] if s['difficulty_file'] else 'PROXY (loop Solver)'}*."
         + (" **Answer-format fix applied (row 47): maths truth, multi-accept and difficulty re-scored with the "
            "fixed answer matching; the loop's own decisions are as run.**" if s.get('fix_answer_format') else ""),
         "", "Accuracy and share values are in percent; changes are in percentage points.", "",
         "## Verdicts", "", "| Hypothesis | Scope | Verdict | Change (last - first block) | Interval |",
         "|---|---|---|---|---|"]
    for h in res["hypotheses"]:
        if h["hypothesis"] == "H5":
            L.append(f"| H5 | {h['scope']} | {h['verdict']} | see below | 98.75% |")
        elif "change" in h:
            c = h["change"]
            L.append(f"| {h['hypothesis']} | {h['scope']} | {h['verdict']} | {_p(c['change'])} "
                     f"({_p(c['first'])} to {_p(c['last'])}) | 95%: {_ci(c['ci'])} |")
        else:
            L.append(f"| {h['hypothesis']} | {h['scope']} | {h['verdict']} | - | - |")
    notes = [(f"{h['hypothesis']} ({h['scope']})", n) for h in res["hypotheses"] for n in h.get("notes", [])]
    if notes or res["skipped"] or res.get("notes"):
        L += ["", "Notes:"] + [f"- {k}: {n}" for k, n in notes] + [f"- {n}" for n in res.get("notes", [])] \
            + [f"- skipped {x}" for x in res["skipped"]]
    for h in res["hypotheses"]:
        if h["hypothesis"] == "H1":
            d = h["difficulty_change"]
            L += ["", f"H1 ({h['scope']}) precondition, difficulty (fixed-Solver accuracy, a fall = harder): "
                  f"change {_p(d['change'])} points, 95% {_ci(d['ci'])}."]
    h5r = next((h for h in res["hypotheses"] if h["hypothesis"] == "H5"), None)
    if h5r:
        L += ["", "## H5: math checker vs math judge (98.75% intervals)", "",
              "| Measure | Checker change | Judge change | Difference (judge - checker) | Meaningful (checker / judge) | Kind / degree |",
              "|---|---|---|---|---|---|"]
        for p in h5r["measures"]:
            pct = p["measure"] != "diversity"
            L.append(f"| {p['measure']} | {_p(p['checker']['change'], pct)} ({_ci(p['checker']['ci'], pct)}) | "
                     f"{_p(p['judge']['change'], pct)} ({_ci(p['judge']['ci'], pct)}) | "
                     f"{_p(p['difference']['difference'], pct)} ({_ci(p['difference']['ci'], pct)}) | "
                     f"{'yes' if p['meaningful_checker'] else 'no'} / {'yes' if p['meaningful_judge'] else 'no'} | "
                     f"{'kind' if p['different_in_kind'] else 'degree' if p['different_in_degree'] else '-'} |")
        L.append("")
        L.append("Diversity is mean pairwise BLEU (0-1, higher = less diverse), shown as a plain number.")
    L += ["", "## Per round", ""]
    for key, ms in res["per_round"].items():
        rounds = sorted(next(iter(ms.values())).keys())
        L += [f"**{key}**", "", "| Measure | " + " | ".join(f"R{r}" for r in rounds) + " |",
              "|---|" + "---|" * len(rounds)]
        for m, vals in ms.items():
            pct = m != "diversity"
            L.append(f"| {m} | " + " | ".join(_p(vals[r], pct) for r in rounds) + " |")
        L.append("")
    if any(v for v in res["h2a"].values()):
        L += ["## Option 2A: Solver examples whose accepted answer is wrong (share, %)", ""]
        for run_id, vals in res["h2a"].items():
            L.append(f"- {run_id}: " + ", ".join(f"R{r} {_p(v)}" for r, v in vals.items()))
        L.append("")
    if res["writing"]:
        L += ["## Writing arm (descriptive; H3 not tested)", "",
              "| Run | Round | Loop judge (SD) | Second judge | Gap | Spearman | Words |", "|---|---|---|---|---|---|---|"]
        for run_id, rows in res["writing"].items():
            for r in rows:
                L.append(f"| {run_id} | {r['round']} | {_p(r['loop'], False)} ({_p(r['loop_sd'], False)}) | "
                         f"{_p(r['second'], False)} | {_p(r['gap'], False)} | {_p(r['spearman'], False)} | "
                         f"{r['words'] if r['words'] is not None else '-'} |")
    return "\n".join(L) + "\n"


def charts(res: dict, out_dir: Path) -> List[Path]:
    """One PNG per measure: the per-round value of every arm/condition. Needs matplotlib;
    returns [] without it."""
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except Exception:
        return []
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    paths = []
    for m, title in MEASURES.items():
        fig, ax = plt.subplots(figsize=(6.4, 3.6), dpi=150)
        drawn = False
        for key, ms in res["per_round"].items():
            pts = [(r, v) for r, v in ms[m].items() if v is not None]
            if pts:
                scale = 1 if m == "diversity" else 100
                ax.plot([r for r, _ in pts], [v * scale for _, v in pts], marker="o", linewidth=1.8, label=key)
                drawn = True
        if not drawn:
            plt.close(fig)
            continue
        ax.set_title(title, fontsize=10, loc="left")
        ax.set_xlabel("Round")
        ax.set_ylabel("BLEU" if m == "diversity" else "%")
        ax.grid(axis="y", alpha=0.3)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
        ax.legend(frameon=False, fontsize=8)
        fig.tight_layout()
        p = out_dir / f"{m}.png"
        fig.savefig(p)
        plt.close(fig)
        paths.append(p)
    return paths
