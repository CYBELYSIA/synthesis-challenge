---
title: "Issue 370, first round: candidate tasks checked by the bound, re-evaluated against fixed criteria"
date: 2026-12-26
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Issue 370 lists candidate tasks that were left out for reasons that were a guess, were never measured, or no longer hold. This round takes the cheapest of them: those that are checked by the bound of `verify/certified.py`, need no new verifier code, and are built from the suite's own builders or a few lines more. It also re-checks two items the issue marks as done:

- **R1. Schwinger at t = 14, the cap.** `fieldnotes/2026-12-26-schwinger-100q-t14-pilot.md` found the work cap of 60,000,000 units 1.6% below the cheapest bound at expansion order 5, which roughly halves the T-count. Since then, suite 0.11.0 gave the 1D tasks a cap of 120,000,000 and a patch-norm bound (`patch_windows`). Does either settle the decision?
- **R2. BeH2 with one step.** `fieldnotes/2026-12-26-beh2-10q-pilot.md` was a no-go on its step criterion alone. Suite 0.7.0 added the task anyway.

The new pilots, each on 64 or 100 qubits:

- **P1. Ising 10 x 10 at the QDK sample's values:** the board's open lattice with J = g = 1 and t = 30, the values of `samples/estimation/Dynamics.qs` in microsoft/qdk as `fieldnotes/2026-12-24-ising-2d-published-estimate-pilot.md` read it (issue 370, C).
- **P2. Ising 10 x 10 with periodic edges,** at the board's J = 1, g = 3 and t = 0.4 (issue 370, C).
- **P3. Ising on a triangular lattice,** open 10 x 10, antiferromagnetic (J = +1, which frustrates it), g = 3, t = 0.4 (issue 370, B).
- **P4. Ising on a cubic lattice,** open 5 x 5 x 4, J = 1, g = 3, t = 0.4 (issue 370, B and G).
- **P5. Hubbard 10 x 5 at U = 8,** t = 0.97, otherwise the board's task (issue 370, B: "Hubbard at stronger coupling", 100 qubits).
- **P6. Heisenberg on a cubic lattice,** open 4 x 4 x 4, 64 qubits, J = 1 and a field drawn as for the 6 x 6 task, t = 0.4 (issue 370, G: "3D lattices from HamLib").

The bar is the issue's: the instance is sound, sourced and reproducible; rounding to whole steps stays out of the ranking; baselines fit the caps with room for other methods. That our own baselines rank nothing new is not a reason for a no-go.

## Criteria, fixed before any measurement

This section was committed alone, before anything below it was computed. Known by then: the census of `spikes/reeval_370.py` (540, 280, 300, 361, 335, 490 and 496 terms; two groups for every Ising case, five for Hubbard, three for Heisenberg) and every figure in the notes named above. Nothing else.

For each pilot P1 to P6:

- **C1, the instance.** Built in memory by `spikes/reeval_370.py` from the builders of `suite/generate/build_suite.py` or a few lines it shows; at most 20,000 terms. Each parameter (lattice, couplings, field, time) is either taken from a named source, with the place named, or stated to be our own choice. A choice of ours does not fail C1; it is reported, and it counts against the pilot when gos are ranked.
- **C2, baselines pass.** `baselines.tune_certified` with the case's grouping and the expansion order `baselines/baselines.py` would use for the model (4 for the Hubbard and Heisenberg lattices, 6 otherwise), for Suzuki 4 and BM4, each written to the file format, parsed back, and passed through `certified.structure()` and `certified.certify()` at a certified error of at most 0.98 epsilon. If expansion order 6 is over the cap, order 4 is used instead and the note says so.
- **C3, room.** The heavier of the two baselines takes at most 50% of the work cap of 60,000,000 units, the cap of the 2D tasks. If it takes 50% to 100%, the go is qualified with the cap it would need for 50%. If no baseline fits 240,000,000 units, it is a no-go.
- **C4, whole steps.** Each baseline that passes takes at least 20 steps, so one step is at most 5% of its T-count.
- **C5, the allowance on each word.** The verifier's allowance (`certified.word_slack`) summed over the circuit is at most 0.1% of epsilon, as in the Schwinger t = 14 pilot.
- **C6, size.** A formula file is at most 2,000,000 bytes, and `structure()` + `certify()` + `resources()` take at most 120 s here.

**Verdict rule for P1 to P6.** Go if C1 to C6 hold; C3 between 50% and 100% qualifies a go. No-go otherwise, with the failing criterion named.

**Which gos become suite pull requests.** At most two from this round, besides R1. They are ranked by: (i) parameters taken from a source over parameters of our choice; (ii) structure the board does not have (a lattice, a dimension, a regime) over a new time or coupling on a board task; (iii) the room in C3. A tie goes to the cheaper suite change. The gos not taken are listed.

For **R1**: the work and steps of Suzuki 4, BM4 and O4 on the t = 14 task at expansion orders 4 and 5, with and without patch windows along the qubit order (width 8, as on the 1D tasks). **The decision is settled** if there is a cap C, either 60,000,000 or 120,000,000, and one choice of patch windows, such that (a) every baseline formula has an expansion order whose bound fits within 0.8 C, and (b) the next order up for each of them takes more than 1.5 C, or is over 240,000,000. Then the t = 14 task goes ahead as a suite PR with that cap, its windows, and baselines at the best order that fits. If (b) fails, the cliff the pilot found has only moved, and the note says where. A bound with windows must not be looser than without them; if it is, the windows are dropped.

For **R2**: no measurement. The note records the maintainer's decision and what it implies for the step criterion of later pilots.

Every T-count, T-depth, error and work figure comes from `verify/certified.py`; anything else is labelled an estimate. The title of this note will be rewritten once the verdicts are known; nothing else above this line changes after the first commit.
