"""Test-wide setup: the writing judge needs frozen evaluation steps that match the current
criteria. The real file (prompts/writing_eval_steps.json) is regenerated with the real model,
so tests use fake steps made from the current criteria instead."""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "scripts"))


@pytest.fixture(autouse=True)
def fresh_eval_steps(tmp_path_factory, monkeypatch):
    import topic_c.writing as w
    import topic_c.writing_loop as wl
    steps = {c.name: {"applies_to": c.applies_to, "definition": c.definition,
                      "steps": f"1. Read the writing.\n2. Check it against the {c.name} definition.\n"
                               f"3. Assign a {c.name} score from 1 to 5."}
             for c in w.load_criteria()}
    path = tmp_path_factory.mktemp("steps") / "writing_eval_steps.json"
    path.write_text(json.dumps({"criteria": steps}), encoding="utf-8")
    monkeypatch.setattr(w, "load_steps", lambda p=path: json.loads(Path(p).read_text())["criteria"])
    monkeypatch.setattr(wl, "load_steps", lambda p=path: json.loads(Path(p).read_text())["criteria"])
    import check_prompts
    monkeypatch.setattr(check_prompts, "STEPS_FILE", path)
    return steps
