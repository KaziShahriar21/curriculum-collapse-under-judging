# How to freeze the datasets

For the full beginner walkthrough, see **docs/STAGE0_HOWTO.md** (part C). This page is the short reference.

"Freezing" means three things:
1. **Record** exactly which files you used (a SHA-256 fingerprint of each).
2. **Fix the splits once** (seed set, probe set, contamination sample) with a recorded random seed (20261022).
3. **Check before every run** that nothing has changed.

You never edit a dataset file. If a question is wrong, you note it in a separate
exclusions file with the reason; the raw file stays as downloaded.

## Steps

**1. Put the downloads in place** (one folder per source):
```
data/raw/medthink/QA_data.json
data/raw/math_older/<file>
data/raw/math_newer/<file>
data/raw/persuade/<file>
data/raw/eli5/<file>
```

**2. Record each source** with `python scripts/freeze_data.py add-source ...`
(URL, version or git commit from `git -C <clone> rev-parse HEAD`, licence, who downloaded it).
The math download script records its sources itself. Full commands: docs/STAGE0_HOWTO.md, step C2.

**3. Record fingerprints** (this also makes the raw files read-only):
```
python scripts/freeze_data.py manifest
```

**4. Make the medical split** (300 seed / 200 probe, stratified by the 10 domains,
50 contamination questions from the probe set):
```
python scripts/freeze_data.py split-medthink --file data/raw/medthink/QA_data.json --id-field Index --domain-field QA_Type
```

**5. Make the math probe set** (each half can have several files; IDs become `<file stem>:<id>`):
```
python scripts/freeze_data.py split-math --older data/raw/math_older/aimo_validation_aime.jsonl --newer data/raw/math_newer/aime_2025.jsonl data/raw/math_newer/aime_2026.jsonl --older-id-field id --newer-id-field problem_idx
```
(Proposed sources, downloaded with `python scripts/download_math.py --by "<name>"`; see docs/STAGE0_HOWTO.md.)

**6. Commit** `data/MANIFEST.json`, `data/sources.json` and `data/splits/*.json`.
Commit raw files only if their licence allows it (MedThink-Bench has no licence
file, so it is not committed; the manifest's fingerprint proves which copy was used).

**7. Before every run:**
```
python scripts/freeze_data.py verify
```
It prints `OK` or lists anything MISSING, CHANGED or NOT IN MANIFEST, and stops with an error.

## Rules
- A split file can't be overwritten by the script. Redoing a split needs group agreement and an entry in the decision record.
- At submission, archive the manifest, splits and (licence permitting) the raw files on Zenodo/OSF (decision 9c).

## Reading frozen data in code
```python
from topic_c.data import load_split
probe = load_split("medthink_probe")   # each record has an "_id"
```
It re-checks the raw files' fingerprints before returning anything.
