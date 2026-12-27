# The fitted-angle H₄ circuit with its Pauli rotations merged

## Approach

This is `submissions/h4-chain-8q-fitted-angles-word-choice/` with one rewrite on top, from https://github.com/unitaryfoundation/synthesis-challenge/issues/317 (pilot 4, `fieldnotes/2026-12-26-t-count-rewriters-headroom.md`).

- **Rotations about Paulis:** with every Clifford of the circuit pushed to its end, each T or T† gate is a π/8 rotation about a Pauli string (Zhang and Chen, arXiv:1903.12456).
- **Merging:** a rotation moves back to an earlier one about the same Pauli when every rotation between them commutes with it. The merged set becomes one phase gate where its first T gate was, and the others are dropped. Two merged T gates leave an S or nothing, so 40 T gates go.
- **Nothing else changes:** every Clifford and every other T gate stays where it was, so the T-depth cannot rise and the unitary is the same up to a global phase.

## Key parameters and reproducibility

- **Task:** `molecular-evolution.h4-chain-8q-uncontrolled-t0.62-eps1e-3`
- **Rebuild:** `uv run --frozen python spikes/issue317_rewriters.py fold h4-chain-8q-fitted-angles-word-choice --how merge --out gates.json`, then `cli/synth.py new` on `gates.json`. Seconds on one core.
- **Tests:** `tests/test_issue317_passes.py` checks on random circuits that the merge keeps the unitary.

## Results and tradeoffs

T-count 27,258, T-depth 5,240, no ancillas, verified error 9.978e-4, against 27,298, 5,247 and the same error for the entry it rewrites. That is 0.15% of the T-count, under the significance bar, and it inherits that entry's fitted angles and words, so it is `instance_specific`.

The same pass finds 4 T gates on the Heisenberg 10q frontier, 8 on stretched N₂, and none on the Hubbard and LiH frontiers.
