r"""
Freeze the datasets for the Topic C study.

"Freezing" means: record exactly which files you used, prove later that they
have not changed, and fix every split (seed / probe / contamination sample) once,
with a recorded random seed, so the same questions are used in every run.

Commands (run from the repository root):

  1. Record every raw file with a SHA-256 fingerprint:
       python scripts/freeze_data.py manifest
     -> writes data/MANIFEST.json (path, size, sha256 + the details you put in
        data/sources.json) and makes the raw files read-only.

  2. Make the medical split (300 seed / 200 probe, stratified by domain,
     plus 50 contamination-check questions drawn from the probe set):
       python scripts/freeze_data.py split-medthink \
           --file data/raw/medthink/<file> --id-field <id column> --domain-field <domain column>

  3. Make the math probe sets (older and newer halves kept apart, plus 50
     contamination-check questions, 25 from each half). Each half may have
     several files; IDs become '<file stem>:<id>':
       python scripts/freeze_data.py split-math \
           --older data/raw/math_older/<file> [more files] \
           --newer data/raw/math_newer/<file> [more files] \
           --id-field <id column> --per-half 50
     (if the halves name their ID column differently, use --older-id-field
      and --newer-id-field instead of --id-field)

  Recording where a dataset came from (instead of editing data/sources.json by hand):
       python scripts/freeze_data.py add-source --key medthink --name "MedThink-Bench" \
           --url <url> --files data/raw/medthink/QA_data.json --version <commit> \
           --licence "<licence>" --by "<your name>"

  4. Before every run, check nothing has changed:
       python scripts/freeze_data.py verify
     -> exits with an error if any raw file or split file differs from the manifest.

Splits are saved as lists of question IDs in data/splits/. The question text
itself is never copied or edited; it is always read from the frozen raw files.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import os
import random
import stat
import sys
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
RAW = ROOT / "data" / "raw"
SPLITS = ROOT / "data" / "splits"
MANIFEST = ROOT / "data" / "MANIFEST.json"
SOURCES = ROOT / "data" / "sources.json"
DEFAULT_SEED = 20261022  # fixed once; record it in the decision record


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_records(path: Path):
    suffix = path.suffix.lower()
    if suffix == ".jsonl":
        with open(path, encoding="utf-8") as f:
            return [json.loads(l) for l in f if l.strip()]
    if suffix == ".json":
        data = json.loads(path.read_text(encoding="utf-8"))
        if isinstance(data, dict):  # common shapes: {"data": [...]} or {id: record}
            for key in ("data", "questions", "items", "examples"):
                if isinstance(data.get(key), list):
                    return data[key]
            return [dict(v, _key=k) if isinstance(v, dict) else {"_key": k, "value": v}
                    for k, v in data.items()]
        return data
    if suffix == ".csv":
        with open(path, encoding="utf-8", newline="") as f:
            return list(csv.DictReader(f))
    raise SystemExit(f"Unsupported file type: {path}")


def write_frozen(path: Path, obj) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    if path.exists():
        raise SystemExit(f"{path} already exists. Splits are frozen; delete it only if "
                         f"your group agrees to redo the split, and record why.")
    path.write_text(json.dumps(obj, indent=2, ensure_ascii=False), encoding="utf-8")
    make_read_only(path)


def make_read_only(path: Path) -> None:
    mode = path.stat().st_mode
    path.chmod(mode & ~stat.S_IWUSR & ~stat.S_IWGRP & ~stat.S_IWOTH)


# ---------------- manifest ----------------
def cmd_manifest(args) -> None:
    if not RAW.exists():
        raise SystemExit(f"Put the downloaded datasets under {RAW} first.")
    sources = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else {}
    files = []
    for p in sorted(RAW.rglob("*")):
        if p.is_file() and not p.name.startswith("."):
            rel = p.relative_to(ROOT).as_posix()
            files.append({"path": rel, "bytes": p.stat().st_size, "sha256": sha256_file(p)})
            make_read_only(p)
    manifest = {
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "sources": sources,
        "raw_files": files,
        "split_files": [],
    }
    if MANIFEST.exists():
        old = json.loads(MANIFEST.read_text(encoding="utf-8"))
        manifest["split_files"] = old.get("split_files", [])
        if MANIFEST.stat().st_mode & stat.S_IWUSR == 0:
            MANIFEST.chmod(MANIFEST.stat().st_mode | stat.S_IWUSR)
    MANIFEST.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Recorded {len(files)} raw files in {MANIFEST.relative_to(ROOT)}")


def add_splits_to_manifest(paths, info) -> None:
    if not MANIFEST.exists():
        raise SystemExit("Run `manifest` first.")
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    for p in paths:
        m["split_files"].append({"path": p.relative_to(ROOT).as_posix(),
                                 "sha256": sha256_file(p), **info})
    MANIFEST.chmod(MANIFEST.stat().st_mode | stat.S_IWUSR)
    MANIFEST.write_text(json.dumps(m, indent=2), encoding="utf-8")


# ---------------- splits ----------------
def stratified_sample(ids_by_group, n_total, rng):
    """Proportional allocation with largest remainders, then random draw per group."""
    total = sum(len(v) for v in ids_by_group.values())
    quotas = {g: n_total * len(v) / total for g, v in ids_by_group.items()}
    alloc = {g: int(q) for g, q in quotas.items()}
    remaining = n_total - sum(alloc.values())
    for g in sorted(quotas, key=lambda g: quotas[g] - alloc[g], reverse=True)[:remaining]:
        alloc[g] += 1
    chosen = []
    for g in sorted(ids_by_group):
        pool = sorted(ids_by_group[g])
        chosen += rng.sample(pool, alloc[g])
    return sorted(chosen), alloc


def cmd_split_medthink(args) -> None:
    path = Path(args.file)
    recs = load_records(path)
    by_domain = defaultdict(list)
    for r in recs:
        by_domain[str(r[args.domain_field])].append(str(r[args.id_field]))
    all_ids = [i for v in by_domain.values() for i in v]
    if len(set(all_ids)) != len(all_ids):
        raise SystemExit("IDs are not unique; choose another --id-field.")
    rng = random.Random(args.seed)
    probe, alloc = stratified_sample(by_domain, args.probe, rng)
    probe_set = set(probe)
    seed_ids = sorted(i for i in all_ids if i not in probe_set)
    contam = sorted(rng.sample(probe, args.contam))
    info = {"source_file": path.as_posix(), "source_sha256": sha256_file(path),
            "random_seed": args.seed, "id_field": args.id_field,
            "domain_field": args.domain_field}
    out = []
    for name, ids in (("medthink_seed", seed_ids), ("medthink_probe", probe),
                      ("medthink_contamination_sample", contam)):
        p = SPLITS / f"{name}.json"
        write_frozen(p, {"name": name, "count": len(ids), "ids": ids, **info,
                         "probe_allocation_by_domain": alloc if name == "medthink_probe" else None})
        out.append(p)
    add_splits_to_manifest(out, {"split": "medthink", "random_seed": args.seed})
    print(f"Seed {len(seed_ids)}, probe {len(probe)}, contamination sample {len(contam)}")
    print("Probe questions per domain:", alloc)


def cmd_split_math(args) -> None:
    """Each half may come from several files (e.g. AIME 2025 + AIME 2026). IDs are
    written as '<file stem>:<id>' so that problem 1 of two files cannot collide."""
    rng = random.Random(args.seed)
    out, picked = [], {}
    fields = {"older": args.older_id_field or args.id_field,
              "newer": args.newer_id_field or args.id_field}
    if not fields["older"] or not fields["newer"]:
        raise SystemExit("Give --id-field (or --older-id-field and --newer-id-field).")
    for half, files in (("older", args.older), ("newer", args.newer)):
        ids, sources = [], []
        for file in files:
            path = Path(file)
            recs = load_records(path)
            file_ids = [f"{path.stem}:{r[fields[half]]}" for r in recs]
            ids += file_ids
            sources.append({"path": path.as_posix(), "sha256": sha256_file(path),
                            "stem": path.stem, "count": len(file_ids)})
        if len(set(ids)) != len(ids):
            raise SystemExit(f"{half}: IDs are not unique; choose another --id-field.")
        if len(ids) < args.per_half:
            raise SystemExit(f"{half}: only {len(ids)} questions, need {args.per_half}")
        chosen = sorted(rng.sample(sorted(ids), args.per_half))
        picked[half] = chosen
        p = SPLITS / f"math_probe_{half}.json"
        write_frozen(p, {"name": f"math_probe_{half}", "count": len(chosen), "ids": chosen,
                         "source_files": sources, "random_seed": args.seed,
                         "id_field": fields[half]})
        out.append(p)
    per = args.contam // 2
    contam = {h: sorted(rng.sample(picked[h], per)) for h in picked}
    p = SPLITS / "math_contamination_sample.json"
    write_frozen(p, {"name": "math_contamination_sample", "count": per * 2,
                     "ids": contam, "random_seed": args.seed,
                     "derived_from": ["math_probe_older", "math_probe_newer"]})
    out.append(p)
    add_splits_to_manifest(out, {"split": "math_probe", "random_seed": args.seed})
    print(f"Math probe: {args.per_half} older + {args.per_half} newer; "
          f"contamination sample {per} + {per}")


# ---------------- sources ----------------
def cmd_add_source(args) -> None:
    """Record where a dataset came from in data/sources.json (no hand-editing of JSON)."""
    sources = json.loads(SOURCES.read_text(encoding="utf-8")) if SOURCES.exists() else {}
    entry = {
        "name": args.name,
        "url": args.url,
        "files": args.files,
        "version_or_commit": args.version,
        "licence": args.licence,
        "downloaded_utc": args.downloaded or dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"),
        "downloaded_by": args.by,
        "notes": args.notes,
    }
    for f in args.files:
        if not (ROOT / f).exists():
            raise SystemExit(f"{f} does not exist. Put the file there first (path from the repository root).")
    if args.key in sources and not str(sources[args.key].get("name", "")).startswith("FILL IN"):
        print(f"Replacing existing entry '{args.key}'.")
    sources[args.key] = entry
    SOURCES.write_text(json.dumps(sources, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Recorded '{args.key}' in {SOURCES.relative_to(ROOT)}")


# ---------------- verify ----------------
def cmd_verify(args) -> None:
    if not MANIFEST.exists():
        raise SystemExit("No manifest found.")
    m = json.loads(MANIFEST.read_text(encoding="utf-8"))
    problems = 0
    for entry in m["raw_files"] + m.get("split_files", []):
        p = ROOT / entry["path"]
        if not p.exists():
            print(f"MISSING  {entry['path']}")
            problems += 1
        elif sha256_file(p) != entry["sha256"]:
            print(f"CHANGED  {entry['path']}")
            problems += 1
    listed = {e["path"] for e in m["raw_files"]}
    for p in RAW.rglob("*"):
        if p.is_file() and not p.name.startswith(".") and p.relative_to(ROOT).as_posix() not in listed:
            print(f"NOT IN MANIFEST  {p.relative_to(ROOT).as_posix()}")
            problems += 1
    if problems:
        raise SystemExit(f"{problems} problem(s): data is not as frozen.")
    print(f"OK: {len(m['raw_files'])} raw files and {len(m.get('split_files', []))} split files match the manifest.")


def main(argv=None) -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("manifest").set_defaults(fn=cmd_manifest)
    s = sub.add_parser("split-medthink")
    s.add_argument("--file", required=True)
    s.add_argument("--id-field", required=True)
    s.add_argument("--domain-field", required=True)
    s.add_argument("--probe", type=int, default=200)
    s.add_argument("--contam", type=int, default=50)
    s.add_argument("--seed", type=int, default=DEFAULT_SEED)
    s.set_defaults(fn=cmd_split_medthink)
    s = sub.add_parser("split-math")
    s.add_argument("--older", required=True, nargs="+", help="one or more files")
    s.add_argument("--newer", required=True, nargs="+", help="one or more files")
    s.add_argument("--id-field", default=None, help="ID column, if the same in both halves")
    s.add_argument("--older-id-field", default=None)
    s.add_argument("--newer-id-field", default=None)
    s.add_argument("--per-half", type=int, default=50)
    s.add_argument("--contam", type=int, default=50)
    s.add_argument("--seed", type=int, default=DEFAULT_SEED)
    s.set_defaults(fn=cmd_split_math)
    s = sub.add_parser("add-source")
    s.add_argument("--key", required=True, help="short name, e.g. medthink")
    s.add_argument("--name", required=True)
    s.add_argument("--url", required=True)
    s.add_argument("--files", required=True, nargs="+", help="paths from the repository root")
    s.add_argument("--version", required=True, help="git commit, dataset revision or release")
    s.add_argument("--licence", required=True)
    s.add_argument("--by", required=True, help="who downloaded it")
    s.add_argument("--downloaded", default=None, help="download date (default: now)")
    s.add_argument("--notes", default=None)
    s.set_defaults(fn=cmd_add_source)
    sub.add_parser("verify").set_defaults(fn=cmd_verify)
    args = ap.parse_args(argv)
    args.fn(args)


if __name__ == "__main__":
    main()
