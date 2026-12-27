---
title: "A molecular ensemble family, scored over molecules rather than sizes: pilot"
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
