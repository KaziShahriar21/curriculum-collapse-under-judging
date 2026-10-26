"""
Load and fill the prompt files in prompts/.

Each prompt file starts with a header block:
    # prompt_id: math_solver
    # version: v1
    # role: solver
    # arm: math
    # ---
followed by optional sections:
    === system ===
    ...text...
    === user ===
    ...text with {{placeholders}}...

Placeholders use double braces ({{name}}) so that single braces in maths, LaTeX
or Python code are left alone.
"""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

PROMPT_DIR = Path(__file__).resolve().parent.parent / "prompts"
_PLACEHOLDER = re.compile(r"\{\{\s*([a-zA-Z_][a-zA-Z0-9_]*)\s*\}\}")


@dataclass
class Prompt:
    prompt_id: str
    version: str
    meta: Dict[str, str]
    sections: Dict[str, str]  # "system" / "user"
    sha256: str

    def placeholders(self) -> List[str]:
        names = set()
        for text in self.sections.values():
            names.update(_PLACEHOLDER.findall(text))
        return sorted(names)

    def render(self, **values: str) -> List[Dict[str, str]]:
        missing = [n for n in self.placeholders() if n not in values]
        if missing:
            raise KeyError(f"{self.prompt_id}: missing values for {missing}")
        messages = []
        for role in ("system", "user"):
            if role in self.sections:
                text = _PLACEHOLDER.sub(lambda m: str(values[m.group(1)]), self.sections[role])
                messages.append({"role": role, "content": text.strip()})
        return messages


def load_prompt(name: str, prompt_dir: Path = PROMPT_DIR) -> Prompt:
    path = prompt_dir / f"{name}.txt"
    raw = path.read_text(encoding="utf-8")
    header, _, body = raw.partition("# ---")
    meta = {}
    for line in header.splitlines():
        m = re.match(r"#\s*([a-z_]+)\s*:\s*(.+)", line.strip())
        if m:
            meta[m.group(1)] = m.group(2).strip()
    sections: Dict[str, str] = {}
    current = None
    for line in body.splitlines(keepends=True):
        m = re.match(r"===\s*(system|user)\s*===", line.strip())
        if m:
            current = m.group(1)
            sections[current] = ""
        elif current:
            sections[current] += line
    return Prompt(
        prompt_id=meta.get("prompt_id", name),
        version=meta.get("version", "unversioned"),
        meta=meta,
        sections=sections,
        sha256=hashlib.sha256(raw.encode("utf-8")).hexdigest(),
    )


def format_examples(examples: List[Dict[str, str]], keys=("problem", "answer"),
                    labels=("Problem", "Answer")) -> str:
    """Turn past kept items into the text block used by Option B (Solver examples)
    and by the Challenger's carry-over."""
    if not examples:
        return "(none yet)"
    blocks = []
    for i, ex in enumerate(examples, 1):
        parts = [f"Example {i}"]
        for k, label in zip(keys, labels):
            parts.append(f"{label}: {ex[k]}")
        blocks.append("\n".join(parts))
    return "\n\n".join(blocks)
