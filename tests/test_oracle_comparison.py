import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
import scripts.oracle_comparison as OC  # noqa: E402
from topic_c import providers  # noqa: E402
from topic_c.config import MODELS, ROLE_SETTINGS  # noqa: E402


def test_oracle_comparison(tmp_path):
    rows = ([{"id": str(i), "oracle_120b": "A", "oracle_qwen": "A", "key": "A"} for i in range(6)]
            + [{"id": "6", "oracle_120b": "A", "oracle_qwen": "B", "key": "A"},
               {"id": "7", "oracle_120b": None, "oracle_qwen": "A", "key": "A"},
               {"id": "8", "oracle_120b": "C", "oracle_qwen": "D", "key": "A"}])
    (tmp_path / "analysis/stage3").mkdir(parents=True)
    (tmp_path / "analysis/stage3/a2.json").write_text(json.dumps({"medical": rows}))
    (tmp_path / "logs").mkdir()
    lines = []
    for role in ("oracle", "second_judge"):
        for r in rows:
            for mt in (8192, ROLE_SETTINGS[role]["max_tokens"]):
                lines.append(json.dumps({"item_id": f"a2-med:{role}:{r['id']}", "settings": {"max_tokens": mt},
                                         "usage": {"prompt_tokens": 100, "completion_tokens": 1000 if mt != 8192 else 1},
                                         "latency_s": 2.0, "cut_off": False}))
    (tmp_path / "logs" / f"{providers.run_name('stage3-a2')}.jsonl").write_text("\n".join(lines))
    out = OC.main([], root=tmp_path)
    o, q = out["oracle"], out["second_judge"]
    assert (o["right"], q["right"], o["no_answer"]) == (7, 7, 1)
    assert out["mcnemar"]["b"] == 1 and out["mcnemar"]["c"] == 1 and out["mcnemar"]["p"] == 1.0
    assert o["calls_logged"] == 9 and o["completion_tokens"] == 9000      # only the final-run settings
    assert abs(o["cost"] - providers.cost(MODELS["oracle"], 900, 9000)) < 1e-12
    assert out["agree"] == {"n": 6, "right": 6}


def test_mcnemar_exact():
    assert OC.mcnemar_exact(0, 0) == 1.0
    assert abs(OC.mcnemar_exact(1, 9) - 0.021484375) < 1e-9
