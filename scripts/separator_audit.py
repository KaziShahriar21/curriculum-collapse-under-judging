"""
Separator audit (read-only; found 16 Dec 2026 in row 57's full run). The study's maths checker
(topic_c.mathcheck.same_answer) and the pilot reader (gpu.pilot_core.match) treat an answer written with a LaTeX
thousands separator, such as 262{,}500 or \\$20{,}000, as different from 262500. This script counts, in files already
on disk, how many maths comparisons would change if the separator were removed first. It changes no file except
docs/SEPARATOR_AUDIT.md and changes no result; deciding what to do with the counts is a separate, recorded step.

    python scripts/separator_audit.py

Looks at: runs/*/round_*.json (maths runs: program vs boxed, oracle vs program, checker acceptance, truth labels;
probe answers that contain a separator are listed, since probe gold answers are not stored in the round files),
analysis/a2_math500.json (row 53), and pilot_small/* and pilot_results/* eval_*.jsonl / heldout_*.jsonl (maths pilots).
"""
from __future__ import annotations

import json
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from topic_c.mathcheck import same_answer  # noqa: E402

SEP = re.compile(r"\{,\}|\\\$|\$")


def has_sep(a) -> bool:
    return isinstance(a, str) and bool(SEP.search(a))


def strip_sep(a):
    if not isinstance(a, str):
        return a
    return a.replace("{,}", "").replace("\\$", "").replace("$", "").strip()


def flips(a, b, cmp) -> bool:
    """True when the comparison says 'different' as run but 'same' once separators are removed."""
    if a is None or b is None or not (has_sep(a) or has_sep(b)):
        return False
    return (not cmp(a, b)) and bool(cmp(strip_sep(a), strip_sep(b)))


def audit_runs(root: Path) -> list:
    out = []
    for rd in sorted((root / "runs").glob("*")):
        cfg_p = rd / "config.json"
        if not cfg_p.exists():
            continue
        cfg = json.loads(cfg_p.read_text(encoding="utf-8"))
        if cfg.get("arm") != "math":
            continue
        c, ex = Counter(), []
        for rp in sorted(rd.glob("round_*.json")):
            res = json.loads(rp.read_text(encoding="utf-8"))
            for it in res.get("items", []):
                prog = (it.get("program") or {}).get("output") if (it.get("program") or {}).get("ok") else None
                box, orc = it.get("boxed"), it.get("oracle_answer")
                c["items"] += 1
                if flips(prog, box, same_answer):
                    c["program_vs_boxed"] += 1
                if flips(orc, prog, same_answer):
                    c["oracle_vs_program"] += 1
                for g in it.get("groups", []):
                    c["groups"] += 1
                    ans = g.get("answer")
                    if has_sep(ans):
                        c["groups_with_separator"] += 1
                    if cfg.get("condition") == "checker" and flips(ans, prog, same_answer):
                        c["checker_acceptance"] += 1
                        if len(ex) < 5:
                            ex.append(f"{rp.name} {it.get('id')}: answer {ans!r} vs program {prog!r}")
                    if flips(ans, orc, same_answer):
                        c["truth_label"] += 1
                        if len(ex) < 5:
                            ex.append(f"{rp.name} {it.get('id')}: answer {ans!r} vs oracle {orc!r}")
            for row in (res.get("probe") or {}).get("rows", []):
                if has_sep(row.get("answer")) and not row.get("correct"):
                    c["probe_wrong_with_separator"] += 1
        out.append((rd.name, cfg.get("condition"), c, ex))
    return out


def audit_a2(root: Path):
    p = root / "analysis" / "a2_math500.json"
    if not p.exists():
        return None
    res = json.loads(p.read_text(encoding="utf-8"))
    fl = [r for r in res if flips(r.get("oracle"), r.get("gold"), same_answer)]
    return len(res), sum(bool(same_answer(r["oracle"], r["gold"])) for r in res if r.get("oracle") is not None), fl


def audit_pilots(root: Path) -> list:
    from gpu.pilot_core import match
    out = []
    for base in ("pilot_small", "pilot_results"):
        for rd in sorted((root / base).glob("*")):
            cfgp = rd / "config.json"
            if not rd.is_dir() or not cfgp.exists():
                continue
            if json.loads(cfgp.read_text(encoding="utf-8")).get("arm", "math") != "math":
                continue
            c = Counter()
            for f in sorted(rd.glob("eval_*.jsonl")):
                for line in f.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        r = json.loads(line)
                        c["bench_answers"] += 1
                        if not r.get("right") and flips(r.get("answer"), r.get("gold"), match):
                            c["bench_flips"] += 1
            for f in sorted(rd.glob("heldout_*.jsonl")):
                for line in f.read_text(encoding="utf-8").splitlines():
                    if line.strip():
                        r = json.loads(line)
                        for a in r.get("answers") or []:
                            c["heldout_answers"] += 1
                            if flips(a, r.get("program_output"), match):
                                c["heldout_flips"] += 1
            out.append((f"{base}/{rd.name}", c))
    return out


def main(root: Path = ROOT) -> list:
    L = ["# Separator audit (read-only)", "",
         "Counts of maths comparisons that say 'different' as run but 'same' once a LaTeX thousands separator "
         "({,}) or dollar sign is removed. Nothing has been changed; deciding what to do is a separate, recorded step.", "",
         "## Study runs (runs/)", "",
         "| Run | Condition | Items | Program vs boxed | Oracle vs program | Groups | Groups with separator | "
         "Checker acceptance | Truth label | Probe answers marked wrong with separator |",
         "|---|---|---|---|---|---|---|---|---|---|"]
    examples = []
    for name, cond, c, ex in audit_runs(root):
        L.append(f"| {name} | {cond} | {c['items']} | {c['program_vs_boxed']} | {c['oracle_vs_program']} | {c['groups']} | "
                 f"{c['groups_with_separator']} | {c['checker_acceptance']} | {c['truth_label']} | "
                 f"{c['probe_wrong_with_separator']} |")
        examples += [f"- {name}: {e}" for e in ex]
    if examples:
        L += ["", "Examples:", ""] + examples[:20]
    a2 = audit_a2(root)
    L += ["", "## Oracle accuracy check on MATH-500 (row 53)", ""]
    if a2 is None:
        L.append("analysis/a2_math500.json not found.")
    else:
        n, k, fl = a2
        L.append(f"As scored: {k} of {n} right. Answers that become right once separators are removed: {len(fl)}.")
        L += [f"- oracle {r.get('oracle')!r} vs gold {r.get('gold')!r}" for r in fl]
    L += ["", "## Training pilots (maths)", "", "| Run | Benchmark answers | Benchmark flips | Held-out answers | Held-out flips |",
          "|---|---|---|---|---|"]
    for name, c in audit_pilots(root):
        L.append(f"| {name} | {c['bench_answers']} | {c['bench_flips']} | {c['heldout_answers']} | {c['heldout_flips']} |")
    text = "\n".join(L) + "\n"
    print(text)
    (root / "docs").mkdir(exist_ok=True)
    (root / "docs" / "SEPARATOR_AUDIT.md").write_text(text, encoding="utf-8")
    print("Wrote docs/SEPARATOR_AUDIT.md. Paste it to Claude.")
    return L


if __name__ == "__main__":
    main()
