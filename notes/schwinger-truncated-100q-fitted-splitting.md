# Method summary

## Approach

`submissions/schwinger-truncated-100q-fitted-splitting/circuit.txt` is 4 steps of a palindromic fourth-order product formula over the task's three `even-odd-diagonal` groups, two hopping groups on alternating bonds (98 and 100 XX and YY terms) and the diagonal group (242 ZZ and 100 Z terms). The formula makes 12 passes over the groups, forward and backward in turn, each for its own share of the step, and merges neighboring factors on the same group, the way `baselines.suzuki_schedule` lays out the BM4 splitting of Blanes and Moan [1]. The 12 shares were fitted to this task's certified bound in place of BM4's.

The shares form a palindrome, so six of them are free. The last three of those are solved from the condition that the shares add up to 1 and from the two fourth-order conditions of a two-group splitting, so every candidate meets the order conditions that BM4 meets and has the same number of factors. A Nelder-Mead search [2] varied the first three, starting from BM4's shares. Write ε = 1e-3 for the task's error. The tuner `baselines.tune_certified` aims for a certified error of 0.98 ε, and the search minimized the step count, taken as a real number, at which the bound of `verify/certified.py` at expansion order 4 reaches 85% of that, leaving the rest for the rotations. On this Hamiltonian the bound's first four rows, the coefficients of the four lowest powers of the time step, are at most 7.3e-15, so the fitted formula has order 4 here.

The step count and one shared rotation precision were then chosen as `baselines.tune_certified` chooses them: for the few step counts nearest the smallest that leaves the rotations room, a bisection for the loosest precision whose rotation words fit, keeping the lowest T-count. Each rotation is synthesized by `baselines.GridSynth`, the repository's wrapper of the algorithm of Ross and Selinger [3], with the versions pinned in `uv.lock`.

## Key parameters and reproducibility

- Task: `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3`
- Groups: `baselines.certified_groups(task, "even-odd-diagonal", 0)`, which orders them as the hopping group with 98 terms, the one with 100, then the diagonal group.
- Shares: the first six are `[0.08193390954068383, 0.13503878691714075, 0.33763154123332917, -0.37296677116578464, 0.20839809216575161, 0.10996444130887928]`, and the last six are the same in reverse order.
- Steps 4, declared expansion order 4, and one rotation precision, `1.618495e-08`, for every rotation.
- Source code: built with `verify/certified.py` and `baselines/baselines.py`. The fitting and tuning scripts are unpublished.

## Results and tradeoffs

The verifier reports T-count 1,271,872, T-depth 24,512, 0 ancillas, and a certified error of 9.686e-4, of which 8.725e-4 is the formula bound and 9.616e-5 the rotation words. The bound takes 16.4 million of the task's 60 million units of work. Against `submissions/baseline-schwinger-truncated-100q-bm4-certified/` (T-count 1,776,816, T-depth 33,960, 6 steps) the entry has 28.4% fewer T gates and 27.8% less T-depth. The fit lowered the bound's leading coefficient, row 4 of `certified.formula_rows`, from 2.951 with BM4's shares to 1.117. The formula needs 4 steps, where `baseline-schwinger-truncated-100q-bm4-certified` uses 6.

## References

1. S. Blanes and P. C. Moan, "Practical symplectic partitioned Runge–Kutta and Runge–Kutta–Nyström methods", Journal of Computational and Applied Mathematics 142, 313–330 (2002), doi:10.1016/S0377-0427(01)00492-7.
2. J. A. Nelder and R. Mead, "A simplex method for function minimization", The Computer Journal 7(4), 308–313 (1965), doi:10.1093/comjnl/7.4.308.
3. N. J. Ross and P. Selinger, "Optimal ancilla-free Clifford+T approximation of z-rotations", Quantum Information and Computation 16(11–12), 901–953 (2016), arXiv:1403.2975.
