# Ostmeyer's fourth-order splitting on the 2D transverse-field Ising lattice

## Approach

`submissions/tfim-10x10-100q-o4-catalogue/circuit.txt` is one step of Ostmeyer's fourth-order
splitting (O4) repeated ten times, over the two Pauli-type groups of the task, certified by the
commutator bound of `verify/certified.py`.

The task lists the 180 `ZZ` couplings in four colours of disjoint bonds and the 100 `X` fields, so
its `pauli-type` grouping puts every `ZZ` term in one factor and every `X` term in another: the two
factors commute internally, and the O4 step alternates them five times, with the `ZZ` factor in the
middle (the tuner's `middle = 1`). Every rotation of a factor shares one angle, so a step holds 11
factors and 1,500 rotations, and ten steps hold 15,000 rotations.

The only choice beyond the formula is the number of steps and one rotation precision, both taken by
the repository's own tuner `baselines.tune_certified`. At 10 steps and precision `3.577e-08` the
certified error is `9.679e-04`, below the `0.98 * epsilon` headroom of `9.800e-04`.

## Why the step count drops

The task's frontier is `baseline-tfim-10x10-100q-suzuki4-certified`: fourth-order Suzuki over the
same two groups, whose bound needs 17 steps at this task's `t = 0.4` and `epsilon = 1e-3`, for
`T = 2,025,040` and T-depth `35,360`. Suzuki's fourth-order formula has a larger leading error
constant than the optimised fourth-order splittings on this Hamiltonian, so a formula from the same
order needs far fewer steps for the same certified error. Re-running the same tuner with the
repository's two optimised fourth-order splittings gives

| formula | steps | precision | T-count | T-depth | certified error |
|---|---:|---:|---:|---:|---:|
| Suzuki 4 (`order 4`) | 17 | 1.682e-08 | 2,025,040 | 35,360 | 9.80e-04 |
| Blanes-Moan (`bm4`) | 8 | 3.130e-08 | 1,175,360 | 21,504 | within 0.98 epsilon |
| Ostmeyer (`o4`) | 10 | 3.577e-08 | 1,130,000 | 19,440 | 9.679e-04 |

O4 is the cheapest, so it is the entry. Against the frontier it cuts the T-count by 44.2% and the
T-depth by 45.0%.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3`
- **Formula:** O4 (Ostmeyer, arXiv:2211.02691), two Pauli-type factors (`ZZ` group then `X` group,
  `ZZ` in the middle), 10 steps, declared expansion order 6.
- **Precision:** one shared rotation precision `3.5774790835477956e-08`, rotations synthesised by
  `baselines.GridSynth` (pygridsynth 2.0.0).
- **Source code:** the formula is built by `baselines.certified_formula` and tuned by
  `baselines.tune_certified`; the recipe is
  `{"order": "o4", "grouping": "pauli-type", "middle": 1, "steps": 10,
  "rotation_precision": 3.5774790835477956e-08}`.

## Training regime

`instance_specific`. The formula order was chosen by comparing three fourth-order formulas' T-counts
on this task, which `SUBMIT.md` counts as a variant kept because of this task's own figure. The
grouping, the step count and the precision follow rules that look only at the task's terms and its
error.
