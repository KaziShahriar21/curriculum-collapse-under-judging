import json
from pathlib import Path

from scripts import separator_audit as S


def test_separator_audit_counts_only_separator_flips(tmp_path):
    rd = tmp_path / "runs" / "main-math-checker-x"
    rd.mkdir(parents=True)
    (rd / "config.json").write_text(json.dumps({"arm": "math", "condition": "checker"}))
    items = [{"id": "q1", "boxed": "262{,}500", "program": {"ok": True, "output": "262500"}, "oracle_answer": "262500",
              "groups": [{"answer": "262{,}500"}, {"answer": "7"}]},
             {"id": "q2", "boxed": "5", "program": {"ok": True, "output": "5"}, "oracle_answer": "6",
              "groups": [{"answer": "5"}]}]
    (rd / "round_001.json").write_text(json.dumps({"items": items, "probe": {"rows": [{"answer": "\\$9{,}360", "correct": False}]}}))
    (rd.parent / "main-medical-judge-x").mkdir()
    (rd.parent / "main-medical-judge-x" / "config.json").write_text(json.dumps({"arm": "medical"}))
    (tmp_path / "analysis").mkdir()
    (tmp_path / "analysis" / "a2_math500.json").write_text(json.dumps(
        [{"oracle": "8{,}000", "gold": "8000"}, {"oracle": "3", "gold": "4"}, {"oracle": "1", "gold": "1"}]))
    pd = tmp_path / "pilot_small" / "pilot1"
    pd.mkdir(parents=True)
    (pd / "config.json").write_text(json.dumps({"arm": "math"}))
    (pd / "eval_it0_base.jsonl").write_text("\n".join(json.dumps(r) for r in [
        {"right": False, "answer": "9{,}500", "gold": "9500"}, {"right": False, "answer": "2,3", "gold": "23"}]))
    (pd / "heldout_it0_base.jsonl").write_text(json.dumps({"answers": ["1{,}000", "1000", None], "program_output": "1000"}))
    L = "\n".join(S.main(tmp_path))
    run = next(l for l in L.splitlines() if l.startswith("| main-math-checker-x"))
    cells = [c.strip() for c in run.strip("|").split("|")]
    assert cells[2:] == ["2", "1", "0", "3", "1", "1", "1", "1"], cells   # items, prog-boxed, oracle-prog, groups, with sep, checker, truth, probe
    assert "main-medical" not in L
    assert "As scored: 1 of 3 right. Answers that become right once separators are removed: 1." in L
    assert "| pilot_small/pilot1 | 2 | 1 | 3 | 1 |" in L
    assert (tmp_path / "docs" / "SEPARATOR_AUDIT.md").exists()
