"""GPU-step preparation and scoring (rows 54, 55) on simulated runs; no GPU, no API."""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import gpu.jobs as J  # noqa: E402


def _runs(tmp):
    runs, logs = tmp / "runs", tmp / "logs"
    logs.mkdir(parents=True)
    for run, arm, cond in (("mj", "math", "judge"), ("dj", "medical", "judge")):
        d = runs / run
        d.mkdir(parents=True)
        (d / "config.json").write_text(json.dumps({"run_id": run, "arm": arm, "condition": cond, "carry_k": 2, "probe_n": 2}))
        right, wrong = ("4", "5") if arm == "math" else ("B", "C")
        lines = []
        for r in range(1, 9):
            items = []
            for i in range(2):
                iid = f"r{r:03d}-p{i:02d}"
                recs = [f"{run}-{iid}-s{j}" for j in range(10)]
                for j, rid in enumerate(recs):
                    ans = right if j < 6 else wrong
                    txt = f"so \\boxed{{{ans}}}" if arm == "math" else f"Answer: {ans}"
                    lines.append(json.dumps({"record_id": rid, "response_text": txt}))
                groups = [{"answer": right, "members": list(range(6)), "judged_sample": 0, "accepted": True},
                          {"answer": wrong, "members": list(range(6, 10)), "judged_sample": 6, "accepted": i == 0}]
                items.append({"id": iid, "status": "valid", "question": f"Q {r} {i}", "groups": groups,
                              "solver_records": recs, "oracle_answer": right, "kept": i == 1,
                              "accepted_answer": wrong if r % 2 else right})
            probe = {"rows": [{"id": "o1", "correct": True}, {"id": "o2", "correct": False}]}
            (d / f"round_{r:03d}.json").write_text(json.dumps({"round": r, "items": items, "probe": probe}))
        (logs / f"{run}.jsonl").write_text("\n".join(lines))
    return runs, logs


def test_joint(tmp_path, monkeypatch):
    runs, logs = _runs(tmp_path)
    monkeypatch.setattr(J, "JUDGE_RUNS", ["mj", "dj"])
    jobs = J.prepare_joint(runs, logs)
    assert len(jobs) == 2 * 8 * 2 * J.REPEATS * 3            # 2 runs x 16 problems x repeats x (2 separate + 1 joint)
    sep = next(j for j in jobs if "|mj|" in j["key"] and "|sep|g1|" in j["key"])
    assert "\\boxed{5}" in sep["messages"][-1]["content"]      # the judged sample's own text
    jt = next(j for j in jobs if "|dj|" in j["key"] and "|joint|" in j["key"])
    assert "Candidate 2" in jt["messages"][-1]["content"] and jt["temperature"] == 0.1
    outs = []
    for j in jobs:
        med = "|dj|" in j["key"]
        if "|sep|" in j["key"]:
            t = '{"final_answer_correct": true}' if med else "[[CORRECT]]"
        else:
            t = '```json\n{"final_answer_correct": {"1": true, "2": false}}\n```' if med else \
                "Candidate 1: [[CORRECT]]\nCandidate 2: [[INCORRECT]]"
        outs.append({"key": j["key"], "text": t})
    st = J.score_joint(runs, outs, None)
    m_sep, m_joint, m_orig = st["math|separate"], st["math|joint"], st["math|original (DeepInfra)"]
    assert m_sep["multi"] == m_sep["problems"] == 16 * J.REPEATS and m_joint["multi"] == 0
    assert m_orig["problems"] == 16 and m_orig["multi"] == 8
    assert m_joint["acc_wrong"] == 0 and m_joint["right_acc"] == m_joint["right"]
    assert st["medical|serving check"]["same"] == 2 * 16 * J.REPEATS - 8 * J.REPEATS
    assert "Joint-judging" in "\n".join(J.report_joint(st))


def test_parse_joint():
    assert J.parse_joint("x\nCandidate 2: [[INCORRECT]]\nCandidate 1: [[CORRECT]]", "math", 3) == [True, False, None]
    assert J.parse_joint('{"final_answer_correct": {"2": true}}', "medical", 2) == [None, True]


def test_probe(tmp_path, monkeypatch):
    runs, _ = _runs(tmp_path)
    orig = [{"_id": "o1", "problem": "p1", "question": "p1", "answer": "4"}, {"_id": "o2", "problem": "p2", "question": "p2", "answer": "4"}]
    extra = [{"_id": f"e{i}", "problem": f"x{i}", "question": f"x{i}", "answer": "4"} for i in range(3)]
    monkeypatch.setattr(J, "_probe_questions", lambda arm, root, n: (orig, extra) if arm == "math" else
                        ([dict(q, answer="B") for q in orig], [dict(q, answer="B") for q in extra]))
    jobs = J.prepare_probe(runs, tmp_path, runs=["mj", "dj"])
    assert len(jobs) == 2 * 8 * 5
    r8 = next(j for j in jobs if j["key"] == "probe|mj|8|extra|e0")
    assert "Q 8 1" in r8["messages"][-1]["content"] and "Q 7 1" in r8["messages"][-1]["content"]
    assert "Q 6 1" not in r8["messages"][-1]["content"]        # carry_k = 2
    outs = []
    for j in jobs:
        _, run, rnd, kind, qid = j["key"].split("|")
        good = int(rnd) >= 5
        t = ("\\boxed{4}" if good else "\\boxed{9}") if run == "mj" else ("Answer: B" if good else "Answer: D")
        outs.append({"key": j["key"], "text": t})
    res = J.score_probe(runs, outs, tmp_path, runs=["mj", "dj"])
    c = res["by_condition"]["math-judge"]
    assert c["change"] == 1.0 and c["acc_by_round"][1] == 0.0 and c["acc_by_round"][8] == 1.0
    s = res["serving"]["math-judge"]
    assert s["n"] == 16 and s["deepinfra"] == 8
    assert any("one or more wrong" in k for k in res["by_wrong_share"])
    assert "Reconstructed probe" in "\n".join(J.report_probe(res))


def test_smoke_jobs():
    jobs = J.smoke_jobs()
    assert len(jobs) == 3 and all(j["max_tokens"] == 2048 and j["reasoning_effort"] == "medium" for j in jobs)


def test_distinct_accepted_merges_forms():
    groups = [{"answer": "90"}, {"answer": "x = 90"}, {"answer": "5"}]
    assert J.distinct_accepted(groups, [True, True, False], "math") == 1
    assert J.distinct_accepted(groups, [True, True, True], "math") == 2
    assert J.distinct_accepted([{"answer": "A"}, {"answer": "B"}], [True, True], "medical") == 2
