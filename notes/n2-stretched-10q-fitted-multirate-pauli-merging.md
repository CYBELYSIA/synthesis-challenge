# The fitted multirate N₂ circuit with its Pauli rotations merged

## Approach

This is `submissions/n2-stretched-10q-fitted-multirate-pairs/` with one rewrite on top, from https://github.com/unitaryfoundation/synthesis-challenge/issues/317 (pilot 4, `fieldnotes/2026-12-26-t-count-rewriters-headroom.md`).

- **Rotations about Paulis:** with every Clifford of the circuit pushed to its end, each T or T† gate is a π/8 rotation about a Pauli string (Zhang and Chen, arXiv:1903.12456).
- **Merging:** a rotation moves back to an earlier one about the same Pauli when every rotation between them commutes with it. The merged set becomes one phase gate where its first T gate was, and the others are dropped. Two merged T gates leave an S or nothing, so 8 T gates go.
- **Nothing else changes:** every Clifford and every other T gate stays where it was, so the T-depth cannot rise and the unitary is the same up to a global phase.

## Key parameters and reproducibility

- **Task:** `molecular-evolution.n2-stretched-10q-uncontrolled-t0.64-eps1e-3`
- **Rebuild:** `uv run --frozen python spikes/issue317_rewriters.py fold n2-stretched-10q-fitted-multirate-pairs --how merge --out gates.json`, then `cli/synth.py new` on `gates.json`. Seconds on one core.
- **Tests:** `tests/test_issue317_passes.py` checks on random circuits that the merge keeps the unitary.

## Results and tradeoffs

T-count 17,376, T-depth 5,206, no ancillas, verified error 6.844e-4, against 17,384 and 5,212 for the entry it rewrites, whose unitary it keeps. That is 0.05% of the T-count, under the significance bar, and it inherits that entry's fitted angles, so it is `instance_specific`.

The same pass finds 40 T gates on the H₄ frontier, 4 on Heisenberg 10q, and none on the Hubbard and LiH frontiers.
