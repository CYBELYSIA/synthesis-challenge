# Blanes-Moan fourth-order splitting on the 100-qubit Heisenberg ring, tuned to the verifier's windowed bound

## Approach

`submissions/heisenberg-ring-100q-bm4-windowed/circuit.txt` is one step of the Blanes-Moan
fourth-order splitting (BM4) repeated 4084 times, over the groups of the task, certified by the
commutator bound of `verify/certified.py`.

The task lists the 400 terms of the ring, and its `even-odd-ring` grouping splits them into three
groups: the even bonds, the odd bonds (including the closing bond), and the single-qubit field. BM4
is symmetric, so one group sits in the middle; the tuner chose the field group, `middle = 2`, so the
step is the even bonds, the field, then the odd bonds. Every rotation of a group shares one angle, so
one step holds 25 factors and 3,150 rotations, and the formula file records that one step; the
verifier multiplies by the step count.

The only choices beyond the formula are the number of steps and one rotation precision. At 4084 steps
and precision `2.479804456770089e-11` the certified error is `9.729e-04`, within the `0.98 * epsilon`
headroom of `9.800e-04`.

## Why the step count drops

`verify/certified.py` bounds this task's rows with the patch norm over windows of 8 consecutive qubits
(`"patch_windows": {"shape": "ring", "width": 8}`), which is about five times tighter than the Pauli
norm on the leading rows of this formula: at one step the row `X_4` has Pauli norm `5.17e12` and patch
norm `9.75e11`. `baselines.tune_certified` expands the bound with the Pauli norm, so it stops earlier
than the verifier's own bound allows. Tuning the same formula against that windowed bound needs 4,084
steps instead of 6,010:

| formula | steps | precision | T-count | T-depth | certified error |
|---|---:|---:|---:|---:|---:|
| Suzuki 4 (baseline) | 11,216 | 1.169e-11 | 3,333,350,336 | 54,689,216 | 9.80e-04 |
| BM4, Pauli-tuned (`heisenberg-ring-100q-bm4-catalogue`) | 6,010 | 1.578e-11 | 2,100,326,720 | 34,341,140 | 2.875e-04 |
| BM4, windowed-tuned (this entry) | 4,084 | 2.480e-11 | 1,400,272,912 | 22,886,736 | 9.729e-04 |

Against the merged Pauli-tuned entry this cuts the T-count and the T-depth by 33.3% each; against the
Suzuki-4 baseline by 58.0% and 58.1%.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3`
- **Formula:** BM4 (Blanes and Moan 2002, coefficients as printed in arXiv:2211.02691), the three
  even-odd-ring groups with the field group in the middle, 4,084 steps, declared expansion order 6.
- **Precision:** one shared rotation precision `2.479804456770089e-11`, rotations synthesised by
  `baselines.GridSynth` (pygridsynth 2.0.0).
- **Source code:** the formula is built by `baselines.certified_formula`; the step count and the
  precision come from a tuner that expands the bound with `verify/certified.py`'s patch windows, the
  norm the verifier itself uses, instead of the Pauli norm. It mirrors `baselines.tune_certified`,
  taking the rows from `certified._expansion(..., windows=patch_windows(task))` and reconstructing the
  patched bound at each candidate step count (the patch threshold is not scale invariant). The recipe
  is `{"order": "bm4", "grouping": "even-odd-ring", "middle": 2, "steps": 4084,
  "rotation_precision": 2.479804456770089e-11}`.

## Training regime

`instance_specific`. The formula order was chosen by comparing the fourth-order formulas' T-counts on
this task, which `SUBMIT.md` counts as a variant kept because of this task's own figure. The grouping,
the middle group, the step count and the precision follow rules that look only at the task's terms and
its error.
