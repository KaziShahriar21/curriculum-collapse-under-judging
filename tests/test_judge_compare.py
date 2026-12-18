import json

import pytest

from scripts import judge_compare as J


def _write(d, rows):
    d.mkdir(parents=True)
    (d / "judge.jsonl").write_text("\n".join(json.dumps(r) for r in rows))


def test_judge_compare_counts(tmp_path):
    ref = [{"id": f"m{i}", "domain": "math", "reply_right": i < 2, "verdict": i < 2, "finish": "stop"} for i in range(4)]
    ref.append({"id": "x", "domain": "medical", "reply_right": True, "verdict": True, "finish": "stop"})
    weak = [{"id": "m0", "domain": "math", "reply_right": True, "verdict": True, "finish": "stop"},
            {"id": "m1", "domain": "math", "reply_right": True, "verdict": None, "finish": "length"},
            {"id": "m2", "domain": "math", "reply_right": False, "verdict": True, "finish": "stop"},
            {"id": "m3", "domain": "math", "reply_right": False, "verdict": False, "finish": "stop"}]
    _write(tmp_path / "ref", ref)
    _write(tmp_path / "weak", weak)
    out = J.main([str(tmp_path / "ref"), str(tmp_path / "weak")])
    assert "| ref | 4 of 4 | 0 of 2 | 0 of 2 | 0 (0) | - |" in out
    assert "| weak | 2 of 4 | 1 of 2 | 0 of 2 | 1 (1) |" in out
    assert "- weak: 1 / 0 / 0" in out
    _write(tmp_path / "short", weak[:3])
    with pytest.raises(SystemExit):
        J.main([str(tmp_path / "ref"), str(tmp_path / "short")])
