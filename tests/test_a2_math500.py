import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scripts.a2_math500 as M  # noqa: E402


def test_prepare_and_score(tmp_path, monkeypatch):
    rows = [{"problem": f"Compute problem number {i}.", "answer": str(i), "level": 1 + i % 5, "unique_id": f"u{i}"} for i in range(500)]
    data = "\n".join(json.dumps(r) for r in rows).encode()
    sample = M.prepare(tmp_path, fetch=lambda u: data)
    assert len(sample) == 100 and len({s["_id"] for s in sample}) == 100
    again = json.loads((tmp_path / "data/splits/math500_a2_sample.json").read_text())
    assert again["seed"] == 20261209 and len(again["source_sha256"]) == 64
    res = [{"id": s["_id"], "gold": s["answer"], "level": s["level"], "oracle": s["answer"] if i else "wrong"}
           for i, s in enumerate(sample)]
    (tmp_path / "analysis").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "analysis/a2_math500.json").write_text(json.dumps(res))
    out = M.score(tmp_path)
    assert out == {"right": 99, "n": 100, "verdict": "PASS"}
