---
title: "A family of six molecules at 10 qubits, scored on the worst member, is not ready at the spectral-rule times: every member takes one or two steps, and paired layouts with two ancillas exceed the cap"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Can the board hold a family whose members are different molecules at one size, so that an entry is one general protocol run on every member and scored on the worst? The idea comes from Mantilla Calderón et al., "Reducing T gates in product formulas with agent loops" (arXiv:2611.33509), who tuned one shared product-formula protocol over 115 HamLib Hamiltonians of 4 to 16 qubits and checked it on 76 held-out ones. Issue 370 C closed "a molecular size family" because active spaces do not nest; a family over molecules does not need them to. This is candidate 9 of the 2026 arXiv scan.

Two questions are answered: whether the instance is fit to score (the criteria below), and whether the family format of `suite/suite.json` can express it.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before any Hamiltonian below is built and before anything is computed.

### The members

Six molecules, each at its experimental equilibrium geometry as listed by the NIST Computational Chemistry Comparison and Benchmark Database (CCCBDB, NIST Standard Reference Database 101, read on 2026-12-27), STO-3G, restricted Hartree-Fock, five active spatial orbitals, Jordan-Wigner in the interleaved order of `suite/generate/make_hamiltonians.py`: 10 qubits each.

| member | geometry (CCCBDB) | frozen | active space |
|---|---|---|---|
| LiH | r = 1.595 A | Li 1s | (2e, 5o): every valence orbital |
| HF | r = 0.917 A | F 1s | (8e, 5o): every valence orbital |
| H2O | r = 0.958 A, angle 104.4776 | O 1s, 2a1 | (6e, 5o) |
| NH3 | r = 1.012 A, angle 106.67 | N 1s | (8e, 5o): 2a1, 1e, 3a1, 4a1 |
| CH4 | r = 1.087 A, tetrahedral | C 1s | (8e, 5o): 2a1, 1t2, 3a1 |
| H2CO | r(CO) = 1.205, r(CH) = 1.111 A, angle HCH 116.133 | the 5 lowest | (6e, 5o): the three highest occupied, the two lowest empty |

These are not HamLib's instances. HamLib's readme states no licence and asks only for a citation, so no HamLib data is used: every member is generated here with the pinned PySCF 2.15.0 and OpenFermion 1.8.1 of the `generate` extra, both Apache-2.0. Geometries are facts listed by a US government database.

**Time.** Each member at its own spectral-rule time, t = pi / (lambda_max - lambda_min) over all 1,024 states, to two figures, as for a single task. epsilon = 1e-3, uncontrolled.

**Caps.** Those of the 10-qubit molecular tasks N2 and BeH2: 400,000 gates, dense ops 4,600 / 1,900 / 730 at 0 / 1 / 2 ancillas, and 2 ancillas, so 12 qubits in all.

**Held out.** None of the six was used to choose the constants of the two-rate rule in `baselines/group_circuits.py`. LiH here is not the suite's LiH task, which has four active orbitals and a control.

### Methods measured

All `general`: chosen without this task's unitary or error, apart from the step count and one shared precision, which the tuner sets.

- **S2:** second-order Suzuki over greedy commuting groups in file order, each term its own Pauli gadget (`build_suzuki_circuit`).
- **S4:** the same at fourth order.
- **L:** the two-rate layered formula of `baselines.py --layered`, groups diagonalised, single rotations in parallel layers, at 0, 1 and 2 ancillas.
- **P:** the same with paired rotations.

Each is tuned by `tune_suzuki` with real gridsynth words, and every reported circuit passes `verify.verify_circuit`. Anything else is labelled an estimate.

### Criteria

- **(a) Sound and reproducible.** For every member: RHF converges; runs from two different starting guesses give the same rounded terms; the sector ground energy of the qubit Hamiltonian equals PySCF's CASCI within 1e-8 Ha; the active space splits no degenerate set of orbitals, and the orbitals of a degenerate set carry distinct irreps of the Abelian group PySCF uses, so that their rotation is fixed; each active orbital's sign is pinned by an atomic-orbital coefficient that is larger than 0.1 in magnitude; the frontier gaps of the active space are at least 1e-3 Ha.
- **(b) Size.** 10 system qubits and up to 2 ancillas: within the verifier's 12.
- **(c) Fit with room.** For every member, L and P fit the caps at 0, 1 and 2 ancillas, and S2 fits at 0. The cheapest of them uses at most 75% of the dense-op cap at its ancilla count.
- **(d) Whole steps out of the ranking.** On every member, the cheapest circuit of each of S2, L and P takes at least 3 steps.
- **(e) No member decides everything.** The family figure on an axis is the worst member's. Over the four methods, and over the ancilla counts of L and P, the member with the highest T-count is not the same molecule for all of them, or, if it is, a second molecule is within 10% of it for at least one method.
- **(f) Format, for information.** Whether `suite/suite.json` and the code that reads it can hold this family as it stands, and if not, the smallest change. It decides nothing about the instance; a format change in trusted paths is reported, not made, if it goes beyond a few lines.

**Verdict rule.** Go if (a) to (e) hold. A failure of (d) on one member only, and not on the member that sets the figure, is a caution and not a no-go. "The baselines rank nothing new" is no reason for a no-go.

The members, time, caps and criteria are not moved after measuring. A longer time or other molecules would be a follow-up with criteria of their own.

The section above is unchanged since the commit that holds it alone. Everything below was written after the measurements.

## Verdict: no-go at the spectral-rule times, on (c) and (d)

| criterion | measured | holds |
|---|---|---|
| (a) sound and reproducible | all six members pass every check; H2O meets the 1e-8 on CASCI before rounding, not after (below) | yes, with that caveat |
| (b) size | 10 + 2 qubits | yes |
| (c) fit with room | S2 fits on every member at 75% of the dense-op cap or less. L and P fit at 0 and 1 ancilla, but at 2 ancillas exceed the cap of 730 dense ops on 4 of 6 members, with 882 to 1,472 | **no** |
| (d) at least 3 steps | the fewest passing steps are 1 or 2 on every member, for every method | **no** |
| (e) no member decides everything | NH3 has the highest T-count under S2, HF under L and P | yes |
| (f) format | the verifier holds such a family as it is; the generator and the site do not | see below |

(d) fails on every member, so the caution of the verdict rule does not apply. It fails for the reason BeH2 did (`fieldnotes/2026-12-26-beh2-10q-pilot.md`): at the spectral-rule time, a small molecule in STO-3G takes one or two steps of a second-order formula. In a family this matters twice over, because whole steps also decide which member sets the figure (below).

The script is `spikes/molecular_ensemble.py`. What `molecules` and `census` printed is in `spikes/molecular_ensemble_census.txt`, and what `structure` printed in `spikes/molecular_ensemble_structure.jsonl`. Nothing under `suite/`, `verify/`, `baselines/`, `site/` or `submissions/` changed. The member files are not committed; `molecules` rebuilds them in minutes, and the script refuses a file whose terms do not have the SHA-256 pinned in it.

**No circuit here went through `verify.verify_circuit`.** The tuning runs were queued as one job behind the shared heavy lock, which then had 13 to 15 jobs waiting. I cancelled the job once (c) and (d) were settled without it. Every T-count below is a count of real gridsynth words at an estimated precision, checked against the caps by `validate_circuit_structure`, with no error computed: by the criteria's own rule these are estimates. The verdict does not rest on them: (d) rests on exact errors, and (c) on dense-op and gate counts, which barely depend on the precision.

## The members, criterion (a)

`molecules` builds each member twice, from PySCF's `minao` and `atom` starting guesses, and checks both.

| member | group used | active irreps | terms | places | t | spread (Ha) | lambda_1 t |
|---|---|---|---:|---:|---:|---:|---:|
| LiH | Coov | A1 A1 E1x E1y A1 | 276 | 9 | 0.33 | 9.502 | 2.94 |
| HF | Coov | A1 A1 E1x E1y A1 | 276 | 9 | 0.11 | 27.985 | 3.02 |
| H2O | C2v | B2 A1 B1 A1 B2 | 252 | 8 | 0.25 | 12.813 | 3.49 |
| NH3 | Cs, of C3v | A' A' A'' A' A' | 324 | 9 | 0.16 | 20.056 | 2.96 |
| CH4 | D2, of Td | A B1 B2 B3 A | 204 | 9 | 0.18 | 17.323 | 2.70 |
| H2CO | C2v | A1 B1 B2 B1 A1 | 252 | 9 | 0.29 | 10.906 | 3.31 |

- **Every member:** RHF converges from both guesses and is stable against real RHF rotations. No degenerate set is split, and its orbitals carry distinct irreps. Each active orbital's sign is fixed by its largest atomic-orbital coefficient, every one above 0.1 in magnitude. The two runs differ by at most 4.2e-12 in any coefficient and give the same rounded terms.
- **Frontier gaps:** the least distance in energy between an active orbital and one left out is 0.039 Ha (CH4), above 1e-3.
- **CH4's active orbitals had to be named, not counted.** In STO-3G its empty 3a1 lies 0.039 Ha above the empty 2t2 set, so "2a1, 1t2, 3a1" are orbitals 1 to 4 and 8. Orbitals 1 to 5 would split 2t2, which the check refused.
- **Rounding.** A coefficient is rounded at the most places, from 9 down, at which no coefficient of either run lies within twice the runs' difference, or 1e-12, of a rounding boundary. That gave 9 places on five members and 8 on H2O. A first version used the 1e-12 margin of `suite/generate/make_hamiltonians.py` alone, and the two guesses then rounded H2O differently. That is why the rule now compares both runs.
- **The caveat: CASCI against the qubit Hamiltonian.** Before rounding, the sector ground energy equals PySCF's CASCI within 1e-13 Ha on every member. After rounding it is within 2.8e-9 on four members, 9.0e-9 on LiH, and 1.7e-8 on H2O at 8 places. So H2O meets the 1e-8 of criterion (a) before rounding only. It is within the tolerance the generator allows rounded data, 1e-10 plus half a unit in the last place for every term (1.3e-6 for H2O), so I count (a) as met.
- **A correction to the criteria: LiH is not fully held out.** The criteria say none of the six was used to choose the two-rate rule. `baselines/baselines.py` records that the rule was chosen on LiH, H4 and stretched BeH2. That LiH is the suite's (2e, 4o) active space at this geometry; the member here is (2e, 5o).

## Steps, criterion (d)

`census` gives each formula's error with exact rotations, from dense matrices. Real words can only add error, so these are the fewest steps a tuned circuit can take, at 0.98 epsilon.

| member | S2, fewest steps (error) | S4 | two-rate, L and P |
|---|---|---|---|
| LiH | 1 (3.0e-4) | 1 (2.8e-7) | 1 (3.0e-4) |
| HF | 2 (3.8e-4) | 1 (1.2e-6) | 2 (3.9e-4) |
| H2O | 2 (7.3e-4) | 1 (4.1e-6) | 2 (3.9e-4) |
| NH3 | 2 (2.7e-4); one step gives 1.06e-3 | 1 (8.2e-7) | 1 (4.9e-4) |
| CH4 | 1 (6.6e-4) | 1 (4.4e-7) | 1 (3.5e-4) |
| H2CO | 2 (6.5e-4) | 1 (5.5e-6) | 2 (4.1e-4) |

A circuit is cheapest at one step more than this only if the formula takes nearly all of the limit at its fewest steps. Even then the step after doubles the rotations. On LiH and CH4 every method passes at one step with at least a third of the limit left, so no method can be cheapest at 3 steps there, and (d) fails whatever a tuner finds.

## Fit and figures, criteria (c) and (e)

From `structure`: each method at the steps above, at the precision `n2_task.estimate` assumes. T-count / T-depth / dense ops, against the dense-op caps 4,600, 1,900 and 730 at 0, 1 and 2 ancillas. "over" is a refusal by `validate_circuit_structure`.

| member | S2, 0 anc. | L, 0 | L, 1 | L, 2 | P, 0 | P, 1 | P, 2 |
|---|---|---|---|---|---|---|---|
| LiH | 26,348 / 21,536 / 1,515 | 26,132 / 4,416 / 722 | 26,132 / 3,980 / 722 | 26,132 / 3,488 / 722 | 15,860 / 5,388 / 683 | 15,860 / 5,098 / 688 | 15,860 / 4,270 / 706 |
| HF | 51,830 / 43,592 / 2,975 | 54,864 / 9,374 / 1,472 | 54,864 / 8,470 / 1,472 | over, 1,472 | 33,096 / 11,200 / 1,376 | 33,096 / 10,504 / 1,384 | over, 1,422 |
| H2O | 47,686 / 39,472 / 2,751 | 50,496 / 9,566 / 1,316 | 50,496 / 7,010 / 1,316 | over, 1,316 | 31,216 / 11,920 / 1,230 | 31,216 / 8,824 / 1,268 | over, 1,276 |
| NH3 | 59,450 / 50,312 / 3,453 | 31,960 / 6,080 / 916 | 31,960 / 5,660 / 916 | over, 922 | 19,192 / 7,168 / 842 | 19,192 / 6,680 / 846 | over, 882 |
| CH4 | 19,710 / 14,834 / 1,261 | 19,040 / 3,540 / 560 | 19,040 / 3,208 / 560 | 19,040 / 2,384 / 560 | 12,004 / 4,472 / 529 | 12,004 / 4,068 / 532 | 12,004 / 3,004 / 548 |
| H2CO | 45,774 / 37,496 / 2,601 | 48,104 / 9,124 / 1,236 | 48,104 / 7,600 / 1,236 | over, 1,236 | 29,084 / 11,054 / 1,212 | 29,084 / 9,246 / 1,230 | over, 1,274 |

- **(c) fails at 2 ancillas.** HF, H2O and H2CO take two steps, and NH3 has many groups, so their layered circuits need 882 to 1,472 dense ops against 730. They would also exceed the older 10-qubit cap of 1,100 at 2 ancillas, except NH3. At 0 and 1 ancilla everything fits, the cheapest layout, P, using at most 30% and 73% of the cap (both on HF). S2 uses at most 75% (NH3, 3,453 of 4,600).
- **S4 fits no member.** One step needs 6,085 to 7,355 dense ops against 4,600, and NH3's 416,543 gates exceed 400,000. Fourth order is outside these caps; the criteria did not require it to fit.
- **(e) holds.** The worst T-count is NH3's under S2 and HF's under L and P. On T-depth the worst under L at 0 ancillas is H2O (9,566 against HF's 9,374).
- **But whole steps decide who is worst.** NH3 takes 2 steps of S2 and 1 of the two-rate formula, with S2's single step 6% over epsilon. The spectral-rule time puts lambda_1 t between 2.70 and 3.49 for all six, so per step the members cost about the same, and a step more moves a member from the middle to the top. The family figure would rank how each method rounds on one molecule, which (d) exists to keep out.
- **The report's risk did not appear.** It feared "the most expensive molecule may set every figure". Under the spectral rule the six are within 30% of each other in lambda_1 t, and the worst member changes with the method.

## The format, criterion (f)

**The verifier holds such a family as it is; the generator and the site do not.**

- **Verifier, no change.** `load_family` in `verify/verify.py` loads each member's own task file, and `family_sizes` takes the worst member at each size. Six members at 10 qubits make one scored size whose figure, on each axis, is the worst molecule's.
- **`suite/generate/build_suite.py`:**
  - `family_tasks` takes `model` and `t` from the family, so all members share one model and one time. Each member needs its own: `m.get("model", family["model"])` and `m.get("t", family["t"])`.
  - The member branch looks up `FAMILY_SECTORS[task["model"]]`, which has no molecular model; a molecular member would take `GROUND_SECTOR` instead.
  - Members skip the spectral-rule check. A molecular member with its own time should be held to it.
- **`suite/generate/make_hamiltonians.py`:** six entries and one change of code. `pin_orbitals` allows one degenerate pair, named E1x / E1y or B3u / B2u. NH3's pair is A' / A'' in Cs and CH4's 1t2 is three orbitals in D2, so the check would have to accept any degenerate set whose orbitals carry distinct irreps, as `spikes/molecular_ensemble.py` does.
- **`site/`:** text and lookups that assume one model at several sizes.
  - `time_text` in `site/site_purpose.py` and `evolution_times` in `site/site_problems.py` say that all members share one time.
  - `family_figure` in `site/site_pictures.py` calls the other members "smaller lattices of the same kind".
  - `PICTURES` in `site/site_pictures.py` and `PROBLEMS` in `site/site_problems.py` are keyed by model, so each molecule needs an entry or a fallback.
- **`SUBMIT.md`** says "A family is one model at several sizes".
- **Not proposed: another family figure.** The paper scores a protocol by the geometric mean, over molecules, of its cost relative to a baseline. The board's worst-member rule is stricter and needs no baseline. Changing it would change ranking in `verify/`.

None of this was made. It touches about a dozen places in `suite/generate/` and `site/`, beyond the few lines the criteria allow, and the instance failed anyway.

## What this does not show

- Verified circuits. No error was computed for any circuit in the tables, and the precisions are the estimate's, not a tuner's.
- Other members. Larger active spaces, other bases or stretched geometries were not tried. Stretched bonds need more steps, as stretched N2 does.
- Anything about HamLib's own instances, which were not read or used. Nothing here compares with the paper's figures. Its target is chemical accuracy of a phase-estimation energy, not the board's spectral norm.

## What would make a retry worthwhile

- **A longer common rule for the time,** such as a fixed multiple of each member's spectral-rule time. lambda_1 t is already within 30% across the six, so at a few times the spectral rule every member would take several steps of S2. That leaves the board's rule for single tasks, which `CONTRIBUTING.md` asks to justify, and `fieldnotes/2026-12-24-v03-longer-time-pilot.md` found that a longer time did not cure rounding on the chains. A longer time would also raise the dense ops, so the cap at 2 ancillas would have to be calibrated for the family, or the ancilla cap set to 1.
- **A decision that one- and two-step members are acceptable,** as on some scored tasks. Then (a), (b) and (e) hold, and (c) holds with an ancilla cap of 1.
- **The format change above,** made only once a pilot gives a go.
