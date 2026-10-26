# Carry-over methods, in order of simplicity (A13 / decision 5) — PROPOSED, for group confirmation

Rule (decision 5): use the simplest method that fits the prompt limit AND passes A12.
Try them in this order; stop at the first that passes.

| Order | Method | What goes into the prompt | Extra API calls | Things that can go wrong |
|---|---|---|---|---|
| 1 | **Last-k window** (k = 5) | The 5 most recently kept problems (Challenger) / problems + accepted answers (Solver, Option B) | None | Only recent rounds are visible, so the Challenger may repeat older problems |
| 2 | **Fixed-seed random pool** | 5 problems drawn uniformly from all kept problems so far, using a recorded seed | None | Slightly more code; results depend on the seed (log it) |
| 3 | **Model-written summary** | A short summary of all past problems, written by the model each round | One per round | The summary can contain errors, which then enter the loop; adds a new role (`summariser`) |

Why this order: 1 and 2 add no calls and copy past items unchanged; 3 adds calls and a
new source of error. Absolute Zero sampled its past problems uniformly and reported that
recency-weighted sampling risked collapse (p. 51), which is a reason to keep 2 as the
fallback before 3.

The same k (5) is used for the Solver's examples (Option B, decision 4), so both roles
see the same amount of history.

If method 1 fails A12, record the failure and move to 2; the choice is also one of the
sensitivity reruns.
