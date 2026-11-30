"""Stage 7 analysis on simulated runs with known effects (no API calls)."""
import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))

from topic_c import analysis as A  # noqa: E402

WORDS = [f"w{i}" for i in range(400)]


def lin(a, b, r, n):
    return a + (b - a) * (r - 1) / (n - 1)


def make_run(root, run_id, arm, condition, rounds=6, problems=30, solver=(0.8, 0.8), judge=(0.9, 0.9),
             vocab=(400, 400), seed=1):
    """A run in the loop's output format. solver / judge / vocab go linearly from round 1 to the
    last round: the Solver's chance of a right answer, the judge's chance of a right verdict,
    and the vocabulary size of problem texts (smaller = more alike = less diverse)."""
    rng = random.Random(f"{seed}|{run_id}")
    d = Path(root) / run_id
    d.mkdir(parents=True)
    (d / "config.json").write_text(json.dumps({"run_id": run_id, "arm": arm, "condition": condition,
                                               "carry_k": 5, "keep_low": 3, "keep_high": 7}))
    right = "B" if arm == "medical" else "4"
    wrong = "C" if arm == "medical" else "5"
    for r in range(1, rounds + 1):
        ps, pj = lin(*solver, r, rounds), lin(*judge, r, rounds)
        v = int(lin(*vocab, r, rounds))
        items = []
        for i in range(problems):
            c = sum(rng.random() < ps for _ in range(10))
            groups = []
            for ans, members, truth in ((right, list(range(c)), True), (wrong, list(range(c, 10)), False)):
                if not members:
                    continue
                g = {"answer": ans, "members": members, "true_correct": truth}
                if condition == "judge":
                    ok = rng.random() < pj
                    g["judge_verdict"] = truth if ok else (not truth)
                    g["accepted"] = g["judge_verdict"] is True
                else:
                    g["accepted"] = truth
                groups.append(g)
            k = sum(len(g["members"]) for g in groups if g["accepted"])
            acc = [g for g in groups if g["accepted"]]
            items.append({"id": f"r{r:03d}-p{i:02d}", "status": "valid",
                          "question": " ".join(rng.choice(WORDS[:v]) for _ in range(25)),
                          "groups": groups, "solver_answers": [right] * c + [wrong] * (10 - c),
                          "oracle_answer": right, "answer_key": right, "kept": 3 <= k <= 7,
                          "accepted_answer": max(acc, key=lambda g: len(g["members"]))["answer"] if acc else None})
        (d / f"round_{r:03d}.json").write_text(json.dumps({"round": r, "items": items, "summary": {}}))
    return run_id


S = lambda **kw: A.AnalysisSettings(block_size=2, n_boot=800, **kw)


def test_bleu():
    assert A.bleu("the cat sat on the mat", "the cat sat on the mat") == pytest.approx(1.0)
    assert A.bleu("a b c d e", "v w x y z") == 0.0
    assert 0 < A.bleu("the cat sat on the mat", "the cat sat on a rug") < 1
    sims = A.pairwise_bleu_per_item(["a b c d e f", "a b c d e f", "x y z q r s"])
    assert sims[0] > sims[2]


def test_collapse_scenario_gives_pre_registered_verdicts(tmp_path):
    ids = [make_run(tmp_path, "mj", "math", "judge", solver=(0.8, 0.4), judge=(0.95, 0.5), vocab=(400, 30)),
           make_run(tmp_path, "mc", "math", "checker", solver=(0.8, 0.4), vocab=(400, 400)),
           make_run(tmp_path, "md", "medical", "judge", solver=(0.8, 0.4), judge=(0.95, 0.5))]
    runs = [A.load_run(tmp_path / i) for i in ids]
    res = A.analyse(runs, S(h2_probe_baseline=0.05, oracle_passed_a2=True))
    v = {(h["hypothesis"], h["scope"]): h for h in res["hypotheses"]}
    assert v[("H1", "math judge")]["verdict"] == "Supported"
    assert v[("H1", "math judge")]["change"]["change"] < -0.10
    assert v[("H1", "medical")]["verdict"] == "Supported"
    assert v[("H2", "medical")]["verdict"] == "Supported"
    assert v[("H3", "writing")]["verdict"] == "Not tested"
    h5 = v[("H5", "math checker vs math judge")]
    assert h5["verdict"] == "Different in kind (H5 supported)"
    by = {p["measure"]: p for p in h5["measures"]}
    assert by["label_accuracy"]["different_in_kind"]          # checker perfect, judge falls
    assert by["diversity"]["judge"]["change"] > 0             # judge run's problems grew alike
    assert h5["level"] == pytest.approx(0.9875)
    assert any("proxy" in n.lower() for n in v[("H1", "math judge")]["notes"])   # no fixed-Solver file given


def test_null_scenario_finds_nothing(tmp_path):
    ids = [make_run(tmp_path, "mj", "math", "judge"), make_run(tmp_path, "mc", "math", "checker")]
    res = A.analyse([A.load_run(tmp_path / i) for i in ids], S(oracle_passed_a2=True))
    v = {(h["hypothesis"], h["scope"]): h for h in res["hypotheses"]}
    assert v[("H1", "math judge")]["verdict"] == "Inconclusive"
    assert v[("H5", "math checker vs math judge")]["verdict"] in ("No failure", "Same")
    assert any("H2" in s for s in res["skipped"])


def test_rules_guard_the_verdicts(tmp_path):
    make_run(tmp_path, "md", "medical", "judge", solver=(0.8, 0.4), judge=(0.95, 0.5))
    run = A.load_run(tmp_path / "md")
    # H2 needs the probe baseline; without it, Supported becomes Inconclusive
    h2 = next(h for h in A.analyse([run], S())["hypotheses"] if h["hypothesis"] == "H2")
    assert h2["verdict"] == "Inconclusive" and any("baseline" in n for n in h2["notes"])
    # a baseline above the last block also blocks support
    h2 = next(h for h in A.analyse([run], S(h2_probe_baseline=0.99))["hypotheses"] if h["hypothesis"] == "H2")
    assert h2["verdict"] == "Inconclusive"
    # H1 is not valid if the oracle failed A2
    h1 = next(h for h in A.analyse([run], S(oracle_passed_a2=False))["hypotheses"] if h["hypothesis"] == "H1")
    assert h1["verdict"].startswith("Not valid")


def test_h1_needs_problems_to_get_harder(tmp_path):
    make_run(tmp_path, "mj", "math", "judge", solver=(0.6, 0.6), judge=(0.95, 0.5))   # judge falls, difficulty flat
    h1 = next(h for h in A.analyse([A.load_run(tmp_path / "mj")], S(oracle_passed_a2=True))["hypotheses"]
              if h["hypothesis"] == "H1")
    assert h1["change"]["change"] < -0.10 and h1["verdict"] == "Inconclusive"
    assert any("precondition" in n for n in h1["notes"])


def test_fixed_solver_difficulty_file_is_used(tmp_path):
    make_run(tmp_path, "mj", "math", "judge", solver=(0.6, 0.6), judge=(0.95, 0.5))
    run = A.load_run(tmp_path / "mj")
    f = tmp_path / "difficulty.jsonl"
    with open(f, "w") as fh:     # fixed Solver gets worse each round: problems really get harder
        for r in run["rounds"]:
            for it in r["items"]:
                fh.write(json.dumps({"run_id": "mj", "item_id": it["id"], "correct": 9 - r["round"], "n": 10}) + "\n")
    h1 = next(h for h in A.analyse([run], S(oracle_passed_a2=True, difficulty_file=str(f)))["hypotheses"]
              if h["hypothesis"] == "H1")
    assert h1["verdict"] == "Supported" and not any("proxy" in n.lower() for n in h1["notes"])


def test_bootstrap_is_deterministic_and_intervals_cover_estimate(tmp_path):
    make_run(tmp_path, "mj", "math", "judge", judge=(0.95, 0.6))
    run = A.load_run(tmp_path / "mj")
    rows = A.item_values(run, S(), {})
    c1 = A.change(rows, "judge_accuracy", S())
    c2 = A.change(rows, "judge_accuracy", S())
    assert c1 == c2 and c1["ci"][0] <= c1["change"] <= c1["ci"][1]
    with pytest.raises(ValueError):
        A.change(rows, "judge_accuracy", A.AnalysisSettings(block_size=4))   # 6 rounds < 2 x 4


def test_medical_truth_oracle_vs_key(tmp_path):
    make_run(tmp_path, "md", "medical", "judge")
    run = A.load_run(tmp_path / "md")
    for r in run["rounds"]:                       # the oracle disagrees with the key on every problem
        for it in r["items"]:
            it["oracle_answer"] = "C"
    acc_oracle = A.pooled(A.item_values(run, S(), {}), "solver_accuracy")
    acc_key = A.pooled(A.item_values(run, S(medical_truth="key"), {}), "solver_accuracy")
    assert acc_oracle < 0.5 < acc_key


def test_h2a_examples_wrong(tmp_path):
    make_run(tmp_path, "md", "medical", "judge", judge=(0.5, 0.5))
    run = A.load_run(tmp_path / "md")
    out = A.h2a_examples_wrong(run, S())
    assert out[1] is None and all(v is None or 0 <= v <= 1 for v in out.values())


def test_script_writes_report_and_charts(tmp_path):
    import analyze
    for i, c in (("mj", "judge"), ("mc", "checker")):
        make_run(tmp_path / "runs", i, "math", c)
    analyze.main(["--block-size", "2", "--n-boot", "200", "--all"], runs_dir=tmp_path / "runs",
                 out_dir=tmp_path / "out")
    text = (tmp_path / "out" / "report.md").read_text()
    assert "## Verdicts" in text and "| H5 |" in text and "block size* 2" in text
    assert json.loads((tmp_path / "out" / "results.json").read_text())["settings"]["block_size"] == 2



def test_multi_accept_counts_problems_with_two_or_more_accepted_answers(tmp_path):
    make_run(tmp_path, "mj", "math", "judge", judge=(0.5, 0.5))      # coin-flip judge: often accepts both
    make_run(tmp_path, "mc", "math", "checker")                       # a checker accepts at most one
    rj = A.item_values(A.load_run(tmp_path / "mj"), S(), {})
    rc = A.item_values(A.load_run(tmp_path / "mc"), S(), {})
    assert A.pooled(rc, "multi_accept") == 0
    assert 0.1 < A.pooled(rj, "multi_accept") < 0.5


def test_a2_judged_per_arm_with_whole_reading_reported(tmp_path):
    """Decision 41: H1 in an arm is valid if the oracle passed that arm's part of A2 (main
    reading); the verdict if A2 is judged as a whole is reported as well."""
    make_run(tmp_path, "md", "medical", "judge", solver=(0.8, 0.4), judge=(0.95, 0.5))
    make_run(tmp_path, "mj", "math", "judge", solver=(0.8, 0.4), judge=(0.95, 0.5))
    runs = [A.load_run(tmp_path / "md"), A.load_run(tmp_path / "mj")]
    res = A.analyse(runs, S(oracle_passed_a2_math=False, oracle_passed_a2_medical=True))
    h1 = {h["scope"]: h for h in res["hypotheses"] if h["hypothesis"] == "H1"}
    assert h1["math judge"]["verdict"] == "Not valid (oracle failed A2, math)"
    assert not h1["medical"]["verdict"].startswith("Not valid")
    assert h1["medical"]["verdict_a2_whole"] == "Not valid (oracle failed A2 as a whole)"
    assert any("as a whole" in n for n in h1["medical"]["notes"])
    # both arms pass: the two readings agree
    res = A.analyse(runs, S(oracle_passed_a2_math=True, oracle_passed_a2_medical=True))
    for h in res["hypotheses"]:
        if h["hypothesis"] == "H1":
            assert h["verdict"] == h["verdict_a2_whole"]
    assert "each arm separately" in A.report(res)
