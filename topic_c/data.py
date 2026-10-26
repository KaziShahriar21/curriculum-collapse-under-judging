"""
Read frozen splits back as question records.

    from topic_c.data import load_split
    probe = load_split("medthink_probe")        # list of dicts, each with "_id"
    older = load_split("math_probe_older")

The split file stores only IDs; the questions are read from the raw files, and the
raw files' fingerprints are checked against the ones recorded at split time, so a
changed file is caught before it is used.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

ROOT = Path(__file__).resolve().parent.parent
SPLITS = ROOT / "data" / "splits"


def _sha256(path: Path) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _records(path: Path) -> List[dict]:
    import sys
    sys.path.insert(0, str(ROOT / "scripts"))
    from freeze_data import load_records  # same reader as the freeze script
    return load_records(path)


def load_split(name: str, root: Path = ROOT) -> List[Dict]:
    split = json.loads((root / "data" / "splits" / f"{name}.json").read_text(encoding="utf-8"))
    by_id: Dict[str, dict] = {}
    if "derived_from" in split:                          # a sample drawn from other splits
        for parent in split["derived_from"]:
            for r in load_split(parent, root=root):
                by_id[r["_id"]] = {k: v for k, v in r.items() if k != "_id"}
    elif "source_files" in split:                          # math: several files, IDs 'stem:id'
        for src in split["source_files"]:
            path = root / src["path"]
            if _sha256(path) != src["sha256"]:
                raise RuntimeError(f"{src['path']} changed since the split was made")
            for r in _records(path):
                by_id[f"{src['stem']}:{r[split['id_field']]}"] = r
    else:                                                # medthink: one file
        path = root / split["source_file"]
        if _sha256(path) != split["source_sha256"]:
            raise RuntimeError(f"{split['source_file']} changed since the split was made")
        for r in _records(path):
            by_id[str(r[split["id_field"]])] = r
    ids = split["ids"]
    if isinstance(ids, dict):                            # contamination sample {half: [...]}
        ids = [i for half in sorted(ids) for i in ids[half]]
    missing = [i for i in ids if i not in by_id]
    if missing:
        raise RuntimeError(f"{len(missing)} IDs in {name} not found in the raw files, e.g. {missing[:3]}")
    return [dict(by_id[i], _id=i) for i in ids]
