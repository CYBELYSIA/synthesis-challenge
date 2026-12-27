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

These criteria were committed on their own, before any build (commit bd1af87).

## Setup

- **Code.** `research/kit/groupexp.py` builds the pass; `spikes/issue317_passes.py` counts rotations (`census`), builds and tunes circuits (`build`) and rebuilds the rows below (`rows`); `tests/test_issue317_passes.py` checks on small systems that each block's circuit is its exponential to 1e-10, controlled or not, with the ancillas returned clean, and that the paper's Case III takes three rotations.
- **One change after the criteria, before any figure below:** pieces that share their affine directions (the three of a Case III block do) share one ladder of ANDs. The ladder moves from piece to piece by flipping literals, and the AND at the level of a flipped literal is updated by one CNOT (AND(a, not l) = a XOR AND(a, l)); a search over the changes of literals finds the cheapest path. Case III then takes 3 ANDs, 24 T gates, where one ladder per piece takes 6, as the paper's 4 Toffoli pairs would.
- **Check of the whole pass.** With exact rotations the pass gives the same operator: on H₄, one S2 step, its error is 9.451087122467715e-3 with the pass and 9.451087122468286e-3 without.
- **Read at** `main` commit cbced6e on 2026-12-26.
- **Machine.** One process per build under a 2 GB cap, on a shared machine with a load average of 20 to 28. Every circuit with ancillas on 10 qubits was checked as a heavy job, under the shared lock or in one of its two slots.

## Rotations, as the paper counts them

One S2 step, an Rz or a controlled Rz counting one rotation, with exact rotations (`census`):

| Task | Ancilla cap | Without the pass | With it | Cut |
|---|---:|---:|---:|---:|
| Hubbard 2×2 | 4 | 32 | 20 | 37.5% |
| Hubbard 1×4, controlled | 3 | 28 | 18 | 35.7% |
| Heisenberg 10q | 0 | 60 | 46 | 23.3% |
| H₄ | 4 | 364 | 278 | 23.6% |
| LiH, controlled | 3 | 204 | 156 | 23.5% |
| N₂, stretched | 2 | 490 | 370 | 24.5% |
| BeH₂, stretched | 2 | 308 | 260 | 15.6% |
| N₂, the layered baselines' groups | 2 | 604 | 314 | 48.0% |
| BeH₂, the layered baselines' groups | 2 | 318 | 226 | 28.9% |

Which blocks the pass takes, on H₄ with the kit's groups: 15 hopping pairs (XZ…ZX + YZ…ZY, one controlled Rz each, no AND), 14 blocks of four strings of a double excitation (one controlled Rz on an AND of two literals), and a few blocks of four or eight with two to sixteen pieces. It leaves the diagonal block (36 Z strings on 8 qubits, many sizes) and blocks of a hopping term dressed by number operators, such as (XZZZX + YZZZY)(a + b Z₆ + c Z₇ + …) on BeH₂, whose sizes are many and not affine. The paper's Case III, all eight strings of a double excitation in one block, occurs neither on H₄ nor on BeH₂: the greedy groups split those strings, or stretched geometries leave fewer than eight.

## T-counts

Each pair of rows is like for like: the same formula, steps, groups and precision, with and without the pass.

| Task | Circuit | Steps | Precision | T-count | T-depth | Ancillas | Error | Source |
|---|---|---:|---:|---:|---:|---:|---:|---|
| Heisenberg 10q | kit S2, one word per rotation | 6 | 6.4e-6 | 16,170 | 2,196 | 0 | 9.27e-4 | receipt, pilot 1 |
| Heisenberg 10q | the same with the pass | 6 | 6.4e-6 | 13,496 | 2,356 | 0 | 9.23e-4 | receipt |
| LiH, controlled | kit S2, controlled rotations | 1 | 2.8e-5 | 12,136 | 3,851 | 0 | 9.30e-4 | receipt, pilot 2 |
| LiH, controlled | the same with the pass | 1 | 2.8e-5 | 9,520 | 4,830 | 3 | 8.31e-4 | receipt |
| H₄ | kit S2, one word per rotation | 1 | 1e-5 | 19,288 | 7,262 | 0 | | built, not checked |
| H₄ | kit S2, equal rotations paired | 1 | 1e-5 | 16,004 | 7,784 | 0 | | built, not checked |
| H₄ | kit S2 with the pass | 1 | 1e-5 | 13,756 | 6,753 | 4 | | built, not checked |
| N₂, stretched | the layered baseline (pairs) | 2 | 1.55e-5 | 35,264 | 10,516 | 0 | | `submissions/baseline-n2-stretched-10q-layered-pairs/` |
| N₂, stretched | the same with the pass | 2 | 1.55e-5 | 28,714 | 12,366 | 2 | | built, not checked |
| BeH₂, stretched | the layered baseline (pairs) | 1 | 8.6e-6 | 10,456 | 3,832 | 0 | | `submissions/baseline-beh2-stretched-10q-layered-pairs/` |
| BeH₂, stretched | the same with the pass | 1 | 8.6e-6 | 9,820 | 3,259 | 2 | | built, not checked |
| BeH₂, stretched | the same with the pass | 1 | 7.5e-6 | 9,956 | 3,311 | 2 | | built, not checked |
| BeH₂, stretched | the same with the pass | 1 | 9.5e-6 | 9,728 | 3,195 | 2 | | built, not checked |
| BeH₂, stretched | the same with the pass | 1 | 1.1e-5 | 9,600 | 3,151 | 2 | 9.41e-4 | receipt |

The H₄ rows are one step, whose formula alone misses ε (9.45e-3), so they compare the pass and not a passing circuit; the kit's S2 needs about three steps there. The rebuild of the layered baselines (`layered` in the spike) gives their receipts' T-count and T-depth exactly, so the pass is the only difference in each pair of rows.

## Verdict

- **BeH₂: go.** The check ran the four BeH₂ circuits from the loosest precision down and stopped at the first that passed. That was the first one: at 1.1e-5 the receipt gives 9,600 T, a T-depth of 3,151 and 2 ancillas, with error 9.41e-4. That is 8.2% fewer T gates than the frontier's 10,456, so no entry matches or beats it on T-count (G1 and G2 hold). The baseline with 2 ancillas keeps the lower T-depth, 2,680. The circuit is `instance_specific`, because the two-rate rule was chosen on BeH₂, and it is filed at the maintainer's request as `submissions/beh2-stretched-10q-layered-pairs-group-exponentials/`. The three tighter BeH₂ rows were built and not checked.

- **H₄, N₂, LiH, Hubbard 2×2, Hubbard 1×4, Heisenberg 10q: no-go.** On each the pass trails the frontier by far: 13,496 T against 2,952 on Heisenberg at the same ancillas; 9,520 T against 7,082 on LiH; 28,714 T against 17,384 on N₂; on H₄ the one-step circuit with the pass already has 13,756 T, and the kit's S2 needs about three steps there, so an estimate, not a built circuit, puts it near 40,000 T against 27,298. The two Hubbard tasks were not built: the kit's S2 needs 7 steps and 10,080 T on Hubbard 2×2 (pilot 1), and cutting 37.5% of its rotations leaves several times the frontier's 1,144 T; the pass replaces each hopping pair by one controlled Rz, which costs what a paired rotation does, and the frontier entries already diagonalise the hopping with a fermionic Fourier transform or a sine transform.
- **C3, the paper's claim:** the rotation count falls by 23.5% on LiH at one step and by 20.7% on Heisenberg at six (285 to 226 rotations; 23.3% at one step), against the 22% set in advance, and the verified T-count falls by 16.5% on Heisenberg. On LiH the verified T-count falls by 21.6% (12,136 to 9,520, error 8.31e-4), so C3 is met on LiH. The paper's 1.8 to 3.2 times is for qDRIFT on terms that fermionic swaps make adjacent, where every double excitation is one block; on these tasks most blocks are single hopping pairs, which the paper's lemma takes from two rotations to one controlled rotation, two axis words, which is what pairing already costs.

## Why the gain is small

- **A controlled rotation is not one rotation.** The paper counts it as one. Built from two axis words (`rotations.controlled`) it costs about 4 log2(1/ε) T gates against 3 log2(1/ε) for a gridsynth rotation, so a hopping pair gains a third, as pairing does, and not a half.
- **The ANDs.** A piece whose states need k literals costs 8(k - 1) T gates of ANDs; at 1e-5 a rotation saved is worth about 50. Sharing the ladder (above) halves this on Case III. The 4-string blocks of H₄ and BeH₂ need one AND each, 8 T gates, for two pairs of rotations made one controlled rotation, so they save about 60 T gates each.
- **Structure.** The pass needs each eigenvalue size on an affine set of states. Diagonal blocks and dressed hoppings have many sizes on scattered sets, and they keep their rotations; the paper's Algorithm 1, which splits coefficients to create the symmetry, is what would address them.

## What would make a retry worthwhile

- The paper's Algorithm 1: allocate parts of a coefficient to several blocks so that a dressed hopping or a diagonal block gains equal sizes, priced by the T-count model of `groupexp.estimate`.
- A grouping that keeps the eight strings of each double excitation together (the paper's fermionic-swap order), where Case III takes three rotations and 24 T gates of ANDs for eight rotations.
- On BeH₂ and N₂, the pass on top of the fitted-angle construction of `submissions/n2-stretched-10q-fitted-multirate-pairs/`, whose angles were fitted to the circuit without it: the fit would have to be redone, so the result would be `instance_specific`.
