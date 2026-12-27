# The parity-block Heisenberg circuit with its Pauli rotations merged

## Approach

This is `submissions/heisenberg-10q-parity-blocks-word-choice/` with one rewrite on top, from https://github.com/unitaryfoundation/synthesis-challenge/issues/317 (pilot 4, `fieldnotes/2026-12-26-t-count-rewriters-headroom.md`).

- **Rotations about Paulis:** with every Clifford of the circuit pushed to its end, each T or T† gate is a π/8 rotation about a Pauli string (Zhang and Chen, arXiv:1903.12456).
- **Merging:** a rotation moves back to an earlier one about the same Pauli when every rotation between them commutes with it. The merged set becomes one phase gate where its first T gate was, and the others are dropped. Two merged T gates leave an S or nothing, so 4 T gates go.
- **Nothing else changes:** every Clifford and every other T gate stays where it was, so the T-depth cannot rise and the unitary is the same up to a global phase.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.heisenberg-10q-uncontrolled-t0.11-eps1e-3`
- **Rebuild:** `uv run --frozen python spikes/issue317_rewriters.py fold heisenberg-10q-parity-blocks-word-choice --how merge --out gates.json`, then `cli/synth.py new` on `gates.json`. Seconds on one core.
- **Tests:** `tests/test_issue317_passes.py` checks on random circuits that the merge keeps the unitary.

## Results and tradeoffs

T-count 2,948, T-depth 505, no ancillas, verified error 9.809e-4, against 2,952 and 507 for the entry it rewrites, whose unitary it keeps. That is 0.14% of the T-count, under the significance bar, and it inherits that entry's fitted angles and searched words, so it is `instance_specific`.

Phase folding over path variables finds the same 4 T gates here. The same merging finds 40 on the H₄ frontier, 8 on stretched N₂, and none on the Hubbard and LiH frontiers.
