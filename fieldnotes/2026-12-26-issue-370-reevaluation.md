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

## Status, 2026-12-29

The runs queued below were stopped on 2026-12-27 and did not return; this note was not completed with them. Where each item went:

- **R1, the Schwinger cap:** settled. The order-5 baselines fit the 120,000,000-unit cap without patch windows, the heaviest at 63%, and the task is on the board (PR #473).
- **P1, Ising at the QDK sample's values:** tuned since, and it passes all six criteria; its suite PR is tracked in issue #422.
- **P3 and P4, the triangular and cubic Ising lattices:** issue #422 drops C4, following `CONTRIBUTING.md` (a task with few steps is not by itself a reason to refuse it), and tunes both as a go at t = 0.4. P2, the periodic lattice, stays out.
- **P5, Hubbard at U = 8, and P6, the cubic Heisenberg lattice:** not measured yet; tracked in issue #422.

The verdicts below are as first written.

## Verdicts in brief

- **R1, the Schwinger cap; P5, Hubbard at U = 8; P6, the cubic Heisenberg lattice: not yet measured.** They need the heavy lock, which other jobs held for the whole of this round; the runs are queued, and this note will be completed when they return. Nothing in this section depends on them.
- **P1, Ising at the QDK sample's values: C3 and C4 hold by the bound's rows; C2, C5 and C6 wait for the tuning, queued with R1.** Suzuki 4 needs about 1,800 steps and BM4 about 850, at 6% to 8% of the cap (table below).
- **R2, BeH2 with one step: settled by the maintainers.** Suite 0.7.0 added it (https://github.com/unitaryfoundation/synthesis-challenge/pull/378) with the step criterion missed, since several scored tasks already have leaders at one or two steps. No measurement is needed. For later pilots it means that a task whose cheapest circuits take one step is not refused for that alone, provided what it ranks is then said in its text (there: the order of the groups and how one step is compiled). This note's own C4 is about the bound tasks, where one step of a baseline is a large share of a T-count in the millions, and is kept.
- **P2, periodic Ising 10 x 10 at t = 0.4: no-go on C4.** It fits with much room (BM4 at 10.6% of the cap), but BM4 needs only 8 to 9 steps.
- **P3, triangular Ising 10 x 10 at t = 0.4: no-go on C4.** Suzuki 4 needs 22 steps, BM4 10, at 35% and 44% of the cap.
- **P4, cubic Ising 5 x 5 x 4 at t = 0.4: no-go on C4.** Suzuki 4 needs 20 steps, BM4 9 to 10, at 25% and 31% of the cap.

## Ising at J = g = 1 and t = 30 (P1), the rows only

`work --case tfim-qdk --order 4 bm4 --middle 0 1`, expansion order 6:

| formula | middle group | factors | rotations a step | work | of 60M | steps | steps, 95% | T estimate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Suzuki 4 | ZZ | 11 | 1,500 | 3,498,384 | 5.8% | 1,859 | 1,883 | 335M |
| Suzuki 4 | X | 11 | 1,580 | 3,674,480 | 6.1% | 1,783 | 1,805 | 339M |
| BM4 | ZZ | 13 | 1,780 | 4,370,568 | 7.3% | 840 | 850 | 174M |
| BM4 | X | 13 | 1,860 | 4,546,664 | 7.6% | 859 | 870 | 187M |

The work does not depend on t, so it is the board's square lattice's at another field; the room is large. At about 1.5 to 2.8 million rotations, the allowance on each word (C5) is near the 0.1% of epsilon that the Schwinger t = 14 baselines met with 1.8 to 2.6 million; the tuning will say which side it falls.

## The three Ising lattices at t = 0.4 (P2, P3, P4)

`work --case <case> --order 4 bm4 --middle 0 1`, expansion order 6 as for the board's Ising task. "Steps" are the fewest for the bound's rows alone to reach 0.98 epsilon, and for them to leave 5% of it to the words; "T estimate" is the estimate of `spikes/relevance_scale.py` at half of epsilon. Each ran in 10 to 75 s of CPU and under 130 MB.

| case | formula | middle group | factors | rotations a step | work | of 60M | steps | steps, 95% | T estimate |
|---|---|---|---:|---:|---:|---:|---:|---:|---:|
| periodic | Suzuki 4 | ZZ | 11 | 1,600 | 4,896,200 | 8.2% | 18 | 18 | 2.8M |
| periodic | Suzuki 4 | X | 11 | 1,700 | 5,161,300 | 8.6% | 18 | 18 | 2.9M |
| periodic | BM4 | ZZ | 13 | 1,900 | 6,122,900 | 10.2% | 9 | 9 | 1.5M |
| periodic | BM4 | X | 13 | 2,000 | 6,388,000 | 10.6% | 8 | 9 | 1.6M |
| triangular | Suzuki 4 | ZZ | 11 | 1,905 | 19,971,892 | 33.3% | 22 | 22 | 4.0M |
| triangular | Suzuki 4 | X | 11 | 2,066 | 21,320,859 | 35.5% | 22 | 22 | 4.3M |
| triangular | BM4 | ZZ | 13 | 2,266 | 25,032,685 | 41.7% | 10 | 11 | 2.2M |
| triangular | BM4 | X | 13 | 2,427 | 26,381,652 | 44.0% | 10 | 10 | 2.4M |
| cubic | Suzuki 4 | ZZ | 11 | 1,775 | 13,991,163 | 23.3% | 20 | 20 | 3.5M |
| cubic | Suzuki 4 | X | 11 | 1,910 | 14,935,962 | 24.9% | 20 | 20 | 3.8M |
| cubic | BM4 | ZZ | 13 | 2,110 | 17,542,990 | 29.2% | 10 | 10 | 1.9M |
| cubic | BM4 | X | 13 | 2,245 | 18,487,789 | 30.8% | 9 | 10 | 2.0M |

The tuning was not run for these three. `tune_certified` takes its candidates from the fewest steps that leave the words 5% of the budget to 8 more, so a BM4 baseline would take at most 11 + 8 = 19 steps: C4 cannot hold. C1, C3 and, by these figures, C6 would. The work of the triangular and cubic lattices is two to four times that of the square one, from the extra bonds a site, and still leaves room.

The square lattice on the board would fail this C4 too: its Suzuki 4 baseline takes 17 steps (`submissions/baseline-tfim-10x10-100q-suzuki4-certified/`). That task was admitted under a different rule. Where it leaves these three: the same lattices at a longer time would pass C4, since the steps grow faster than t. By the step counts above, BM4 would need about t = 0.7 for 20 steps (an estimate from the bound's order, not measured). That time would be ours, with no source, as t = 0.4 is.

## Not piloted in this round

The rest of issue 370's unchecked items, with why each waits:

- **Lattice phi^4, both grids (A).** Their open questions (the paired second-order circuit, the gate cap, ancillas, the time) need the exact tuner of `spikes/bosonic_task.py` at 8 qubits, minutes to an hour a circuit; not reached here.
- **Cuprate and pnictide Hubbard models (B).** The sign convention of the hoppings is unsettled, and the pnictide's inter-orbital v has no value in arXiv:2411.02160's main text; both have to be read from its source before a builder can be written.
- **Vibrational and Bose-Hubbard Hamiltonians (B).** HamLib (arXiv:2306.13126) states no data licence; the instances would have to be regenerated, which needs their own builders.
- **Kitaev honeycomb in a field (B).** Couplings, field and time from a source are still missing; `spikes/honeycomb_hubbard.py` measured 7.1% of the cap at values of its own.
- **Hubbard at U = 8, small and simulated (B).** Suite 0.6.0 added the chain family at U = 2, 4 and 6; whether the order of methods changes at U = 8 is an exact-simulation question, not reached.
- **Extended Hubbard at 100 qubits (B).** Not built; arXiv:2501.10314's honeycomb values (U = 4, V = 2, per issue 370) would be the source to check first.
- **Every item of C except the Ising ones above,** and the exact-simulation items of G: these need the exact tuner, a source to check, or both, and none was reached.
- **The bound-checked items of G** other than the cubic Heisenberg lattice: Z2 gauge theory (static charges missing), Pariser-Parr-Pople acenes, the Anderson model (bath energies missing), KYbSe2, SrCu2(BO3)2, the cubic Hubbard lattice and pionless EFT each need a builder and a source read in full.
