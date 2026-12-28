# Method summary

## Approach

`submissions/heisenberg-6x6-36q-fitted-splitting/circuit.txt` is 23 steps of a palindromic fourth-order product formula over the task's three `pauli-type` groups, the XX couplings, the YY couplings, and the ZZ couplings with the Z field (60, 60, and 96 terms). The formula makes 12 passes over the groups, forward and backward in turn, each for its own share of the step, and merges neighboring factors on the same group, the way `baselines.suzuki_schedule` lays out the BM4 splitting of Blanes and Moan [1]. The 12 shares were fitted to this task's certified bound in place of BM4's.

The shares form a palindrome, so six of them are free. The last three of those are solved from the condition that the shares add up to 1 and from the two fourth-order conditions of a two-group splitting, so every candidate meets the order conditions that BM4 meets and has the same number of factors. A Nelder-Mead search [2] varied the first three, starting from BM4's shares. Write ε = 1e-3 for the task's error. The tuner `baselines.tune_certified` aims for a certified error of 0.98 ε, and the search minimized the step count, taken as a real number, at which the bound of `verify/certified.py` at expansion order 4 reaches 85% of that, leaving the rest for the rotations. On this Hamiltonian the bound's first four rows, the coefficients of the four lowest powers of the time step, are at most 1.1e-13, so the fitted formula has order 4 here.

The step count and one shared rotation precision were then chosen as `baselines.tune_certified` chooses them: for the few step counts nearest the smallest that leaves the rotations room, a bisection for the loosest precision whose rotation words fit, keeping the lowest T-count. Each rotation is synthesized by `baselines.GridSynth`, the repository's wrapper of the algorithm of Ross and Selinger [3], with the versions pinned in `uv.lock`.

## Key parameters and reproducibility

- Task: `lattice-evolution.heisenberg-6x6-36q-t0.4-eps1e-3`
- Groups: `baselines.certified_groups(task, "pauli-type", 0)`, which orders them as the YY couplings, the XX couplings, then the ZZ couplings with the Z field.
- Shares: the first six are `[0.09100327612493372, 0.122499542267379, 0.2357352417050274, -0.3129465821826672, 0.23366035153738954, 0.13004817054793752]`, and the last six are the same in reverse order.
- Steps 23, declared expansion order 4, and one rotation precision, `1.051137e-08`, for every rotation.
- Source code: built with `verify/certified.py` and `baselines/baselines.py`. The fitting and tuning scripts are unpublished.

## Results and tradeoffs

The verifier reports T-count 3,242,172, T-depth 201,296, 0 ancillas, and a certified error of 9.450e-4, of which 8.051e-4 is the formula bound and 1.400e-4 the rotation words. The bound takes 38.9 million of the task's 60 million units of work. Against `submissions/baseline-heisenberg-6x6-36q-bm4-certified/` (T-count 3,725,488, T-depth 231,400, 26 steps) the entry has 13.0% fewer T gates and 13.0% less T-depth. The fit lowered the bound's leading coefficient, row 4 of `certified.formula_rows`, from 1,830 with BM4's shares to 1,126. The formula needs 23 steps, where `baseline-heisenberg-6x6-36q-bm4-certified` uses 26.

## References

1. S. Blanes and P. C. Moan, "Practical symplectic partitioned Runge–Kutta and Runge–Kutta–Nyström methods", Journal of Computational and Applied Mathematics 142, 313–330 (2002), doi:10.1016/S0377-0427(01)00492-7.
2. J. A. Nelder and R. Mead, "A simplex method for function minimization", The Computer Journal 7(4), 308–313 (1965), doi:10.1093/comjnl/7.4.308.
3. N. J. Ross and P. Selinger, "Optimal ancilla-free Clifford+T approximation of z-rotations", Quantum Information and Computation 16(11–12), 901–953 (2016), arXiv:1403.2975.
