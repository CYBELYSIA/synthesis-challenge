# Ostmeyer's fourth-order splitting on the 10 x 5 Hubbard lattice

## Approach

`submissions/hubbard-10x5-100q-o4-catalogue/circuit.txt` is one step of Ostmeyer's fourth-order
splitting (O4) repeated 47 times, over the five groups of the task, certified by the commutator bound
of `verify/certified.py`.

The task lists the 491 Pauli terms as four hopping colours and one on-site group, and its
`hopping-colours` grouping keeps those five groups. O4 is symmetric, so one group sits in the middle:
the tuner chose the third group, `middle = 3`. Every rotation of a group shares one angle, so one step
holds 41 factors and 3,830 rotations, and the formula file records that one step; the verifier
multiplies by the step count.

The only choices beyond the formula are the number of steps and one rotation precision, both taken by
the repository's own tuner `baselines.tune_certified`. At 47 steps and precision
`1.7739892315443483e-09` the certified error is `9.683e-04`, below the `0.98 * epsilon` headroom of
`9.800e-04`.

## Why the step count drops

The task's frontier is `baseline-hubbard-10x5-100q-suzuki4-certified`: fourth-order Suzuki over the
same five groups, which needs 53 steps at this task's `t = 0.97` and `epsilon = 1e-3`, for
`T = 18,419,620` and T-depth `2,271,580`. Suzuki's fourth-order formula has a larger leading error
constant than the optimised fourth-order splittings on this Hamiltonian. The rows table of
`fieldnotes/2026-12-26-error-per-site-pilot.md` gives the remainder coefficient `c_4` of one step at
this time: 32,403.8 for Suzuki 4 against 20,745.4 for O4 in the order `h0, h1, v0, v1, U`. The bound
at `steps` steps carries that coefficient as `c_4 / 5 / steps^5`, so the smaller constant buys the
same certified error in fewer steps.

Blanes-Moan (BM4) has a still smaller coefficient, 7,136.1, but its one-step bound takes more work
than the task's `max_work` of 60,000,000 units in every order of the groups that `tune_certified`
tries, so no BM4 entry is available under the cap. O4 is the cheapest catalogue formula that fits.

Against the frontier the entry cuts the T-count by 12.5% and the T-depth by 12.1%.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3`
- **Formula:** O4 (Ostmeyer, arXiv:2211.02691), five hopping/on-site groups, third group in the
  middle, 47 steps, declared expansion order 4.
- **Precision:** one shared rotation precision `1.7739892315443483e-09`, rotations synthesised by
  `baselines.GridSynth` (pygridsynth 2.0.0).
- **Source code:** the formula is built by `baselines.certified_formula` and tuned by
  `baselines.tune_certified`; the recipe is
  `{"order": "o4", "grouping": "hopping-colours", "middle": 3, "steps": 47,
  "rotation_precision": 1.7739892315443483e-09}`.

The tuner orders the five middle groups by T-count; the second-best, `middle = 4`, needs 43 steps and
gives `T = 16,252,280` with T-depth `1,492,272`, trading 0.8% more T for 25% less depth. The tuner
keeps the lower T-count, so that is the entry.

## Training regime

`instance_specific`. The formula order was chosen by comparing the fourth-order formulas' step counts
on this task, which `SUBMIT.md` counts as a variant kept because of this task's own figure. The
grouping, the middle group, the step count and the precision follow rules that look only at the
task's terms and its error.
