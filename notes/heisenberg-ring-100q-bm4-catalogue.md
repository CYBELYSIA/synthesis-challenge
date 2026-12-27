# Blanes-Moan fourth-order splitting on the 100-qubit Heisenberg ring

## Approach

`submissions/heisenberg-ring-100q-bm4-catalogue/circuit.txt` is one step of the Blanes-Moan
fourth-order splitting (BM4) repeated 6010 times, over the groups of the task, certified by the
commutator bound of `verify/certified.py`.

The task lists the 400 terms of the ring, and its `even-odd-ring` grouping splits them into two
alternating groups, with one bond group between them. BM4 is symmetric, so one group sits in the
middle: the tuner chose the second group, `middle = 2`. Every rotation of a group shares one angle, so
one step holds 25 factors and 3,150 rotations, and the formula file records that one step; the verifier
multiplies by the step count.

The only choices beyond the formula are the number of steps and one rotation precision, both taken by
the repository's own tuner `baselines.tune_certified`. At 6010 steps and precision
`1.5777159882387817e-11` the certified error is `2.875e-04`, below the `0.98 * epsilon` headroom of
`9.800e-04`.

## Why the step count drops

The task's frontier is `baseline-heisenberg-ring-100q-suzuki4-11216-steps-certified`: fourth-order
Suzuki over the same groups, which needs 11,216 steps at this task's `t = 100` and `epsilon = 1e-3`,
for `T = 3,333,350,336` and T-depth `54,689,216`. Suzuki's fourth-order formula has a larger leading
error constant than the optimised fourth-order splittings on this Hamiltonian, so a formula from the
same order needs far fewer steps for the same certified error. Re-running the same tuner with the
repository's two optimised fourth-order splittings gives

| formula | steps | precision | T-count | T-depth | certified error |
|---|---:|---:|---:|---:|---:|
| Suzuki 4 (baseline) | 11,216 | 1.169e-11 | 3,333,350,336 | 54,689,216 | 9.80e-04 |
| Ostmeyer (`o4`) | 7,255 | 1.562e-11 | 2,131,228,800 | 34,853,020 | within 0.98 epsilon |
| Blanes-Moan (`bm4`) | 6,010 | 1.578e-11 | 2,100,326,720 | 34,341,140 | 2.875e-04 |

BM4 is the cheapest on both axes, so it is the entry. Against the frontier it cuts the T-count by 37.0%
and the T-depth by 37.2%.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3`
- **Formula:** BM4 (Blanes and Moan 2002, coefficients as printed in arXiv:2211.02691), two
  even-odd-ring groups with the bond group in the middle, 6,010 steps, declared expansion order 6.
- **Precision:** one shared rotation precision `1.5777159882387817e-11`, rotations synthesised by
  `baselines.GridSynth` (pygridsynth 2.0.0).
- **Source code:** the formula is built by `baselines.certified_formula` and tuned by
  `baselines.tune_certified`; the recipe is
  `{"order": "bm4", "grouping": "even-odd-ring", "middle": 2, "steps": 6010,
  "rotation_precision": 1.5777159882387817e-11}`.

## The error is well below epsilon, on purpose

The certified error `2.875e-04` is under a third of epsilon. `baselines.tune_certified` bounds a step
with the Pauli norm, while `verify/certified.py` bounds this task's rows with the ring's patch windows
(`"patch_windows": {"shape": "ring", "width": 8}`), which is tighter. The tuner therefore aims at the
looser bound and stops earlier than a windowed bound would allow. Retuning the same formula against
the windowed bound is a cheaper entry, and is the retry this note leaves open.

## Training regime

`instance_specific`. The formula order was chosen by comparing the fourth-order formulas' T-counts on
this task, which `SUBMIT.md` counts as a variant kept because of this task's own figure. The grouping,
the middle group, the step count and the precision follow rules that look only at the task's terms and
its error.
