---
title: "Issue 317, pilot 3: exponentials of commuting groups with one rotation per distinct eigenvalue (arXiv:2209.03478)"
date: 2026-12-26
author: "@MathysRennela"
task: "molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3, molecular-evolution.h4-chain-8q-uncontrolled-t0.62-eps1e-3, molecular-evolution.n2-stretched-10q-uncontrolled-t0.64-eps1e-3, molecular-evolution.lih-8q-controlled-t0.63-eps1e-3, lattice-evolution.hubbard-2x2-8q-uncontrolled-t0.26-eps1e-3, lattice-evolution.hubbard-1x4-8q-controlled-t0.28-eps1e-3, lattice-evolution.heisenberg-10q-uncontrolled-t0.11-eps1e-3"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

The third item of https://github.com/unitaryfoundation/synthesis-challenge/issues/317: does group-exponential synthesis (Mukhopadhyay, Wiebe and Zhang, "Synthesizing efficient circuits for Hamiltonian simulation", arXiv:2209.03478, v3), run as the paper specifies on the board's product formulas, give a verified circuit that moves the frontier of a scored task of 8 to 10 qubits?

## What the paper claims, read before building

The abstract page and the TeX source of v3 were read on 2026-12-26. The paper links no code, and none was found.

- **Lemma (its section "Circuit for arbitrary exponentiated Hamiltonians").** For commuting Pauli strings, exp(-iHt) needs at most m (controlled) rotations, with m the number of distinct non-zero eigenvalues of H up to sign. The construction diagonalises the group with a Clifford W, reads the phase φ(x) of each computational basis state, and for each distinct value |θ| flips a clean ancilla c on the states with φ = ±θ (and a second ancilla r on those with -θ) with multi-controlled X gates, applies one controlled Rz on r controlled by c, and uncomputes.
- **Chemistry (its section "Optimized circuits for quantum chemistry").** The eight strings of one real double excitation, with the pattern of coefficients of its equation for H_gen, have a phase that vanishes except on three basis patterns. Their exponential takes 3 controlled rotations and 4 Toffoli pairs (its Case III), where the usual circuit takes 8 rotations.
- **Numbers.** It counts a controlled rotation as one rotation, and reports 1.8 to 3.2 times fewer non-Clifford gates for qDRIFT on Heisenberg models of 4 and 6 qubits, LiH and H2.
- **Also in the paper, not built here:** its greedy Algorithm 1, which splits a coefficient between several groups so that each group gains a symmetry, and its qDRIFT analysis.

## Criteria, committed before any build or measurement

Known by then: the paper, `research/kit/`, `baselines/group_circuits.py`, the frontier of each task from `cli/synth.py frontier`, and the notes of pilots 1 and 2 (`fieldnotes/2026-12-25-ncf-and-controlled-halving-pilots.md`). Nothing had been built.

**What gets built.** A pass on each factor exp(-i dt G) of a product formula, G a commuting group:

- G is split into blocks of the strings that have X or Y on the same qubits (the eight strings of a double excitation form one block, the two of a hopping term another). The blocks commute, so this changes no operator.
- Each block is diagonalised by the kit's Clifford (`groups.diagonalise`), and its phase φ is tabulated on the qubits its images touch. A constant shift s of φ is allowed: a global phase on an uncontrolled task, a phase on the control of a controlled one (merged into the identity term's rotation).
- The values of φ - s are grouped by their size |θ|, as in the lemma. A size is built as one piece when the states that have it form an affine subspace A of the frame's qubits and its sign there is (-1) to an affine function ℓ. That covers the paper's Case III. CNOTs turn A into a set of literals, which a ladder of 4-T logical ANDs (`baselines.py`) writes into clean ancillas, and the piece is one rotation: an Rz on the AND if ℓ is constant on A, and an Rz on ℓ controlled by the AND (two axis words, `rotations.controlled`) if not. On a controlled task the control is one more literal.
- A block is built this way only if it then has fewer T gates than the circuit it replaces, and if every size forms a piece within the ancilla cap. Otherwise it keeps the ordinary circuit. That rule reads only the strings, the coefficients and the shared precision.

**Formulas.**

- **(a) Like for like:** the kit's second-order formula (S2) with its greedy groups (`formulas.circuit`), on the seven scored tasks above, against the same circuit without the pass, one gridsynth word per rotation (the paper's reference) and, on uncontrolled tasks, with equal rotations paired (`rotations.paired`).
- **(b) Against the best structure the kit can rebuild:** on the uncontrolled molecular tasks, the two-rate schedule and groups of `baselines/group_circuits.py` (the layered baselines), with and without the pass.
- **Regime:** only the number of steps and one shared precision are chosen against the task in (a), so it is `general`. The two-rate rule of (b) was chosen on LiH, H4 and stretched BeH2 (`LAYERED_RULE_CHOSEN_ON` in `baselines/baselines.py`), so a (b) circuit on those tasks is `instance_specific`, as the baselines declare.

**Go (an entry for the maintainer to decide on) if, on at least one task:**

- **G1, valid:** the receipt of `cli/synth.py new ... --dry-run` says `"passed": true`, under every cap.
- **G2, frontier:** no entry on the board matches or beats it on all three of T-count, T-depth and ancillas.

**The paper's claim, like for like, whatever G2 gives:**

- **C3:** at the same formula, steps, groups and precision, the pass cuts the number of rotations (an Rz or a controlled Rz counting one, as the paper counts) by at least 22% (half the paper's lowest gain, 1.8 times, which is 44%) on at least one of Heisenberg 10q and LiH, and the verified T-count falls against the one-word-per-rotation circuit.

**No-go otherwise.** The note then gives, per task, the verified figures against the frontier point at the same ancilla budget, by how much it trails and why.
