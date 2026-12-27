---
title: "A sparse-state check for block encodings whose PREPARE is a rotation circuit: a prototype follows the stencils and bounds the error, but the paper's construction is still to come"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "DeepSeek V4.1 Flash"
agent_harness: "OpenCode"
---

## Question

`fieldnotes/2026-12-27-lattice-block-encoding-pilot.md` found the lattice block encodings "not yet": the explicit Hubbard construction of Della Chiara, Shen, Nibbi and Van Beeumen (arXiv:2612.39759) prepares a non-uniform state on a few hundred ancillas, and the trusted check `verify/block_encoding.py` does not cover it, since its theorem takes PREPARE to be Hadamards on the block qubits and comparisons of uniform coins. Its retry item 1 asks for a *sparse-state check*: follow PREPARE and its inverse on the basis states the circuit reaches (the stencils), take SELECT as the Clifford it is, and read off B = sum_x conj(l_x) l_x r_x P_x with a rounding bound. Can such a check be built, and does the bound it returns actually bound ||alpha B - H||?

## What was run

`spikes/be_sparse_state.py`, added in this pull request. It is a prototype, not trusted code.

The object is a block-encoding circuit U = PREPARE^dag SELECT PREPARE on an ancilla register and a system register, with PREPARE |0> = sum_x l_x |x> a sparse state, and SELECT = sum_x |x><x| (x) r_x P_x a Clifford that applies a Pauli P_x and a phase r_x for each ancilla value x. Then the block is B = <0| U |0> = sum_x conj(l_x) l_x r_x P_x, an operator on the system, and the check bounds

    ||alpha B - H||  <=  |B - H/alpha|_pauli_l1  +  rounding,

the first term exact from the assembled Pauli polynomials (every Pauli operator has norm 1, so the l1 norm of the coefficients bounds the operator norm) and the second the rounding of the amplitudes: a rotation angle off by d moves the state by at most |d| / 2 in the 2-norm, so a normalised state moves the coefficients of B by at most sum of |d| over the rotations in l1.

Three instances are run, each validated against a dense simulation of U on the joint ancilla and system space (up to 10 qubits):

- a two-ancilla rotation tree, amplitudes on |00>, |01> and |10> and none on |11>;
- a one-hot tree on 6 ancillas with 6 terms, one ancilla per term, so the support is 7 of the 64 ancilla states;
- the same one-hot tree with one sign flipped in SELECT, as a negative test.

| instance | stencils | exact | rounding | bound | passed | \|\|B_dense - H/alpha\|\| |
|---|---:|---:|---:|---:|---|---:|
| binary tree, 2 ancillas | 3 of 4 | 1.3e-16 | 2.2e-16 | 3.5e-16 | yes | 6.6e-17 |
| one-hot tree, 6 ancillas, 6 terms | 7 of 64 | 1.4e-16 | 1.1e-15 | 1.3e-15 | yes | 5.0e-17 |
| one-hot tree, wrong sign in SELECT | 7 of 64 | 6.5e-1 | 1.1e-15 | 6.5e-1 | no | 6.5e-1 |

## What it shows

- **The support is followed, not enumerated.** The one-hot instance reaches 7 of the 64 ancilla states, and the count is the number of terms, not the number of ancillas: at 400 ancillas it would be 7 of 2^400. This is what the trusted check's theorem cannot do, and what a real module would follow as a set of stencil patterns.
- **The assembled block is right.** In all three instances the check's B equals the densely simulated block to within 4e-37, the mpmath working precision.
- **The bound is valid.** On all three instances ||B_dense - H/alpha|| is at most the bound, and the negative test is refused (bound 6.5e-1 against a delta of 1e-9), so a wrong SELECT sign is caught by the bound and not by a separate rule.

## What remains

1. **The trusted module.** A real check would take the Clifford+T grammar of `verify/block_encoding.py`, synthesise the rotations and carry their synthesis error, follow the stencils as patterns rather than a state vector, and cap the support. This would sit next to the staged check of PR 404.
2. **A builder for the paper's construction.** The FOQCS-LCU PREPARE of arXiv:2612.39759 is not built here; the prototype is checked against constructions of the same shape, not against the paper's. A builder would go in `verify/be_recipe.py`, or in a spike first.
3. **A Pauli-string target in the task format** (retry item 3 of the pilot), since a lattice model is not given as (pq|rs).

With 1 and 3, the paper's circuit can be measured at 4 x 4 and 10 x 10 against the Pauli-LCU baseline, and the scan's go condition tested as stated: two constructions, both checked in CI time, at least 20% apart on alpha x T.

## Verdict

- **The checking idea works** on a construction of the shape the paper needs: a prototype follows the stencils, assembles B, and bounds the error validly, checked against a dense simulation.
- **The paper's construction is still to come**, so the lattice block encodings stay "not yet". This pilot closes the question of whether the sparse-state check is buildable, not the question of whether the paper's encoding beats the Pauli-LCU baseline.
