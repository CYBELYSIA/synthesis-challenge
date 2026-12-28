# Method summary

## Approach

`submissions/tfim-10x10-100q-fitted-splitting/circuit.txt` is 8 steps of a palindromic fourth-order product formula over the task's two `pauli-type` groups, the X field (100 terms) and the ZZ couplings (180 terms). The formula makes 12 passes over the groups, forward and backward in turn, each for its own share of the step, and merges neighboring factors on the same group, the way `baselines.suzuki_schedule` lays out the BM4 splitting of Blanes and Moan [1]. The 12 shares were fitted to this task's certified bound in place of BM4's.

The shares form a palindrome, so six of them are free. The last three of those are solved from the condition that the shares add up to 1 and from the two fourth-order conditions of a two-group splitting, so every candidate meets the order conditions that BM4 meets and has the same number of factors. A Nelder-Mead search [2] varied the first three, starting from BM4's shares. Write ε = 1e-3 for the task's error. The tuner `baselines.tune_certified` aims for a certified error of 0.98 ε, and the search minimized the step count, taken as a real number, at which the bound of `verify/certified.py` at expansion order 7 reaches 85% of that, leaving the rest for the rotations. On this Hamiltonian the bound's first four rows, the coefficients of the four lowest powers of the time step, are at most 4.4e-13, so the fitted formula has order 4 here.

The step count and one shared rotation precision were then chosen as `baselines.tune_certified` chooses them: for the few step counts nearest the smallest that leaves the rotations room, a bisection for the loosest precision whose rotation words fit, keeping the lowest T-count. Each rotation is synthesized by `baselines.GridSynth`, the repository's wrapper of the algorithm of Ross and Selinger [3], with the versions pinned in `uv.lock`.

## Key parameters and reproducibility

- Task: `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3`
- Groups: `baselines.certified_groups(task, "pauli-type", 1)`, which orders them as the X field, then the ZZ couplings.
- Shares: the first six are `[0.07076823250287989, 0.10819975435220999, 0.20198181913604396, -0.39793933107178364, 0.3680334606924786, 0.14895606438817116]`, and the last six are the same in reverse order.
- Steps 8, declared expansion order 7, and one rotation precision, `7.406876e-08`, for every rotation.
- Source code: built with `verify/certified.py` and `baselines/baselines.py`. The fitting and tuning scripts are unpublished.

## Results and tradeoffs

The verifier reports T-count 1,053,760, T-depth 18,352, 0 ancillas, and a certified error of 9.513e-4, of which 6.058e-4 is the formula bound and 3.455e-4 the rotation words. The bound takes 11.8 million of the task's 60 million units of work. Against `submissions/tfim-10x10-100q-o4-catalogue/` (T-count 1,130,000, T-depth 19,440, 10 steps) the entry has 6.7% fewer T gates and 5.6% less T-depth. The fit lowered the bound's leading coefficient, row 4 of `certified.formula_rows`, from 13.89 with BM4's shares to 8.58. The formula needs 8 steps, where `tfim-10x10-100q-o4-catalogue` uses 10.

## References

1. S. Blanes and P. C. Moan, "Practical symplectic partitioned Runge–Kutta and Runge–Kutta–Nyström methods", Journal of Computational and Applied Mathematics 142, 313–330 (2002), doi:10.1016/S0377-0427(01)00492-7.
2. J. A. Nelder and R. Mead, "A simplex method for function minimization", The Computer Journal 7(4), 308–313 (1965), doi:10.1093/comjnl/7.4.308.
3. N. J. Ross and P. Selinger, "Optimal ancilla-free Clifford+T approximation of z-rotations", Quantum Information and Computation 16(11–12), 901–953 (2016), arXiv:1403.2975.
