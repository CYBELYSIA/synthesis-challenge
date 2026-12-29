# The layered BeH₂ baseline with group exponentials

## Approach

This is the circuit of `submissions/baseline-beh2-stretched-10q-layered-pairs/` with one pass added, from pilot 3 of https://github.com/unitaryfoundation/synthesis-challenge/issues/317 (`fieldnotes/2026-12-26-group-exponentials-pilot.md`). The pass exponentiates a commuting block with one rotation per eigenvalue size (Mukhopadhyay, Wiebe and Zhang, arXiv:2209.03478).

- **Formula and layout:** the baseline's own, unchanged. A two-rate second-order step over greedy commuting groups (`baselines/group_circuits.py`), each group diagonalised, with equal rotations paired by parity.
- **Blocks:** each group is split into blocks of strings with X or Y on the same qubits. The blocks commute, so the operator does not change.
- **Pieces:** a block's diagonal phase is tabulated after its diagonalising Clifford. When the states of each eigenvalue size form an affine set with an affine sign, CNOTs turn the set into literals. Logical ANDs with 4 T gates (`baselines/baselines.py`) write those literals into the 2 clean ancillas, and the size takes one rotation: an Rz on the AND, or an Rz controlled by it.
- **Rule:** a block takes this form only when that has fewer T gates than the baseline's layout of the block at the same precision. On BeH₂ that happens 12 times in the step, each time for a block of four strings of a double excitation. Each such block goes from two paired rotations to one controlled rotation and one AND. Everything else keeps the baseline's layout.

## Key parameters and reproducibility

- **Task:** `molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3`
- **Steps and precision:** 1 step, one shared precision of 1.1e-5 for every word. The baseline uses 8.6e-6.
- **Rebuild:** `uv run --frozen python spikes/issue317_passes.py rows --only "beh2-stretched-10q-uncontrolled-t0.48-eps1e-3 ge-layered two-rate 1 2" --out-dir DIR` writes this circuit, and the same pass at three tighter precisions, in minutes per circuit. The pass is `research/kit/groupexp.py`.
- **Tests:** `tests/test_issue317_passes.py` checks on small systems that each block is its exponential, with the ancillas returned clean.

## Results and tradeoffs

T-count 9,600, T-depth 3,151, 2 ancillas, verified error 9.414e-4. Against the baseline with 2 ancillas (10,456 T, T-depth 2,680), that is 8.2% fewer T gates and 18% more T-depth. At the baseline's own precision the pass gives 9,820 T.

The two-rate rule was chosen on LiH, H₄ and BeH₂ (`LAYERED_RULE_CHOSEN_ON` in `baselines/baselines.py`), so this entry is `instance_specific`, as the baseline is. Only the step count and the shared precision were chosen against the task's error.
