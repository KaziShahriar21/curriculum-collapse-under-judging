# Analysis report

Runs: .

Settings (those marked * are not fixed by the decision record yet; see docs/ANALYSIS.md): block size* 2 rounds; 5000 bootstrap resamples (unit: problem); seed 20261022; medical truth* = oracle; H2 probe baseline* = None; oracle passed A2 = None; minimum change for diversity* = None; difficulty = PROXY (loop Solver)*.

Accuracy and share values are in percent; changes are in percentage points.

## Verdicts

| Hypothesis | Scope | Verdict | Change (last - first block) | Interval |
|---|---|---|---|---|
| H3 | writing | Not tested | - | - |

Notes:
- H3 (writing): A14 failed three times; pre-planned fallback applied (decision 34): the writing arm is reported descriptively
- skipped H1 math: no math judge run
- skipped H1 medical, H2: no medical run
- skipped H5: needs both a math checker run and a math judge run

## Per round

