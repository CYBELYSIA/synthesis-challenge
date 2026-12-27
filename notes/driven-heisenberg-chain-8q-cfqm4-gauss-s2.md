# Fourth-order commutator-free quasi-Magnus operator with second-order sweeps

## Approach

The driven chain's target is the time-ordered exponential of H(t) = H_0 + D(t), where D(t) is the Z field that swings in time. This entry samples H at the two Gauss–Legendre nodes of each step, t + (1/2 ∓ √3/6) h. It uses the fourth-order commutator-free quasi-Magnus (CFQM) operator with two exponentials, the operator that Casares, Shokrian Zini and Arrazola, [Quantum simulation of time-dependent Hamiltonians via commutator-free quasi-Magnus operators](https://arxiv.org/abs/2403.13889) (Quantum 8, 1567, 2024), take from Blanes and Moan:

- the first exponential is exp(−i h (a₁ H(t₁) + a₂ H(t₂))), with a₁ = 1/4 + √3/6 and a₂ = 1/4 − √3/6;
- the second swaps the weights.

Each exponential is a time-independent Hamiltonian with total weight h/2. It is split by one second-order Suzuki sweep over three commuting groups, by Pauli type: all XX, all YY, then all ZZ with the field. Each group is one diagonalising Clifford and its rotations (`research/kit/formulas.py`). Neighbouring halves of a group merge.

Nine steps of this formula are the same circuit, gate for gate, as 18 steps of the time-dependent second-order Suzuki formula of Wiebe et al. (arXiv:0812.0562). Only the field's angles differ: a weighted sum of the field at the two Gauss nodes, in place of the field at a midpoint. At equal rotations that cuts the formula's error about 3.7 times on this task, which is where the saving comes from. A fourth-order sweep inside each exponential doubles the rotations without helping (`fieldnotes/2026-12-26-time-dependent-heisenberg-pilot.md`).

## Key parameters and reproducibility

- **Task:** `lattice-evolution.driven-heisenberg-chain-8q-t8-eps1e-3`
- **Formula:** `cf4-s2`, 9 equal steps of h = 8/9, grouping `pauli`. That gives 655 rotations.
- **Rotation precision:** 4.775417843893941e-06 for every rotation, through the `GridSynth` wrapper of `baselines/baselines.py` (pygridsynth 2.0.0), then `peephole_circuit`. gridsynth's output changes in jumps, so a rebuild needs the full value.
- **Source:** `spikes/time_dependent.py` at the commit in `provenance.source_revision`: `circuit(instance(8), "pauli", "cf4-s2", 9, GridSynth(), 4.775417843893941e-06)`. The precision came from its `tune` command, a seven-round bisection at 9 to 11 steps.
- **Training regime:** general. Only the number of steps and one shared precision were chosen on this task.

## Results and tradeoffs

T-count 35,168, T-depth 11,000, no ancillas. The verifier's error is 8.17e-4, against a formula error of 8.19e-4 with exact rotations. The time-dependent Suzuki baselines take 69,442 T (fourth order, 7 steps) and 72,556 T (second order, 34 steps), so this entry uses 49% fewer T gates than the better of them.

The T-depth could fall further by grouping by bonds (even bonds, odd bonds, then the field), which in the pilot gave T-depth 6,636 for 35,868 T. Other quadratures, CFQMs with three exponentials or of sixth order, and paired rotations are untried.
