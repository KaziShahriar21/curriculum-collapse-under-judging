"""
Writing-arm helpers: read the criteria in prompts/writing_criteria.md, read the
frozen evaluation steps in prompts/writing_eval_steps.json, and build the
G-Eval judge prompt for one criterion.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional

from .prompts import PROMPT_DIR, load_prompt

CRITERIA_FILE = PROMPT_DIR / "writing_criteria.md"
STEPS_FILE = PROMPT_DIR / "writing_eval_steps.json"


@dataclass
class Criterion:
    name: str               # e.g. "Coherence"
    definition: str         # e.g. "Coherence (1-5) - the collective quality ..."
    applies_to: str         # "all", "persuasive" or "explanation"


def load_criteria(path: Path = CRITERIA_FILE) -> List[Criterion]:
    """Each criterion is a '## Name (1-5)' heading followed by a line that starts
    with 'Name (1-5) -' (the definition). Lines directly after it, up to the next blank
    line, belong to the definition too (v2: the 'Score guide' line). '— persuasive tasks
    only' or '— explanation tasks only' in the heading limits it to one task type."""
    text = path.read_text(encoding="utf-8")
    out = []
    for block in re.split(r"^## ", text, flags=re.M)[1:]:
        heading, _, body = block.partition("\n")
        m = re.match(r"(.+?)\s*\(1-5\)", heading)
        if not m:
            continue
        name = m.group(1).strip()
        applies = "all"
        if "persuasive tasks only" in heading:
            applies = "persuasive"
        elif "explanation tasks only" in heading:
            applies = "explanation"
        definition = None
        lines = body.splitlines()
        for i, line in enumerate(lines):
            if line.strip().startswith(f"{name} (1-5)"):
                parts = [line.strip()]
                for nxt in lines[i + 1:]:
                    if not nxt.strip():
                        break
                    parts.append(nxt.strip())
                definition = "\n".join(parts)
                break
        if definition is None:
            raise ValueError(f"No definition line starting with '{name} (1-5)' under '## {heading}'")
        out.append(Criterion(name, definition, applies))
    if not out:
        raise ValueError(f"No criteria found in {path}")
    return out


def criteria_for(task_type: str, path: Path = CRITERIA_FILE) -> List[Criterion]:
    return [c for c in load_criteria(path) if c.applies_to in ("all", task_type)]


def load_steps(path: Path = STEPS_FILE) -> Dict[str, dict]:
    if not path.exists():
        raise FileNotFoundError(
            f"{path.name} not found. Run: python scripts/generate_eval_steps.py")
    return json.loads(path.read_text(encoding="utf-8"))["criteria"]


def check_steps_match_criteria(steps: Dict[str, dict], criteria: Optional[List[Criterion]] = None) -> List[str]:
    """Names of criteria whose frozen steps were generated from a different definition
    (for example, criteria v2 with steps still from v1). Empty list = all match."""
    criteria = criteria if criteria is not None else load_criteria()
    return [c.name for c in criteria if c.name not in steps or steps[c.name].get("definition") != c.definition]


def count_numbered_steps(text: Optional[str]) -> int:
    if not text:
        return 0
    return len(re.findall(r"^\s*\d+[.)]\s+\S", text, flags=re.M))


def judge_messages(criterion: Criterion, task: str, text: str,
                   steps: Optional[Dict[str, dict]] = None):
    """Messages for one G-Eval judge call (one criterion)."""
    steps = steps if steps is not None else load_steps()
    if criterion.name not in steps:
        raise KeyError(f"No frozen evaluation steps for {criterion.name}")
    p = load_prompt("writing_judge")
    return p, p.render(criterion_definition=criterion.definition,
                       evaluation_steps=steps[criterion.name]["steps"],
                       task=task, text=text, criterion_name=criterion.name)
