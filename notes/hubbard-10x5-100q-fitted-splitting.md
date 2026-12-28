# Method summary

## Approach

`submissions/hubbard-10x5-100q-fitted-splitting/circuit.txt` is 39 steps of a palindromic fourth-order product formula over the task's five `hopping-colours` groups, two colours of short hops (XZX and YZY strings, 80 terms each), the on-site group (100 Z and 50 ZZ terms), and two colours of long hops (strings of length 11, 100 and 80 terms). The formula makes 10 passes over the groups, forward and backward in turn, each for its own share of the step, and merges neighboring factors on the same group, the way `baselines.suzuki_schedule` lays out the O4 splitting of Ostmeyer [1]. The 10 shares were fitted to this task's certified bound in place of O4's.

The shares form a palindrome, so five of them are free. The last three of those are solved from the condition that the shares add up to 1 and from the two fourth-order conditions of a two-group splitting, so every candidate meets the order conditions that O4 meets and has the same number of factors. A Nelder-Mead search [2] varied the first two, starting from O4's shares. Write ε = 1e-3 for the task's error. The tuner `baselines.tune_certified` aims for a certified error of 0.98 ε, and the search minimized the step count, taken as a real number, at which the bound of `verify/certified.py` at expansion order 4 reaches 85% of that, leaving the rest for the rotations. On this Hamiltonian the bound's first four rows, the coefficients of the four lowest powers of the time step, are at most 1.4e-12, so the fitted formula has order 4 here.

The step count and one shared rotation precision were then chosen as `baselines.tune_certified` chooses them: for the few step counts nearest the smallest that leaves the rotations room, a bisection for the loosest precision whose rotation words fit, keeping the lowest T-count. Each rotation is synthesized by `baselines.GridSynth`, the repository's wrapper of the algorithm of Ross and Selinger [3], with the versions pinned in `uv.lock`.

## Key parameters and reproducibility

- Task: `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3`
- Groups: `baselines.certified_groups(task, "hopping-colours", 4)`, which orders them as a colour of short hops, the on-site group, the other colour of short hops, then the long hops with 100 terms and those with 80.
- Shares: the first five are `[0.12811062759917774, 0.17873881633789138, 0.2814835486689102, -0.3803125391387146, 0.2919795465327353]`, and the last five are the same in reverse order.
- Steps 39, declared expansion order 4, and one rotation precision, `3.330703e-09`, for every rotation.
- Source code: built with `verify/certified.py` and `baselines/baselines.py`. The fitting and tuning scripts are unpublished.

## Results and tradeoffs

The verifier reports T-count 14,233,440, T-depth 1,309,152, 0 ancillas, and a certified error of 9.659e-4, of which 7.510e-4 is the formula bound and 2.149e-4 the rotation words. The bound takes 49.9 million of the task's 60 million units of work. Against `submissions/hubbard-10x5-100q-o4-catalogue/` (T-count 16,124,760, T-depth 1,996,936, 47 steps) the entry has 11.7% fewer T gates and 34.4% less T-depth. The fit lowered the bound's leading coefficient, row 4 of `certified.formula_rows`, from 14,389 with O4's shares to 8,687. The formula needs 39 steps, where `hubbard-10x5-100q-o4-catalogue` uses 47.

## References

1. J. Ostmeyer, "Optimised Trotter decompositions for classical and quantum computing", Journal of Physics A: Mathematical and Theoretical 56, 285303 (2023), doi:10.1088/1751-8121/acde7a, arXiv:2211.02691.
2. J. A. Nelder and R. Mead, "A simplex method for function minimization", The Computer Journal 7(4), 308–313 (1965), doi:10.1093/comjnl/7.4.308.
3. N. J. Ross and P. Selinger, "Optimal ancilla-free Clifford+T approximation of z-rotations", Quantum Information and Computation 16(11–12), 901–953 (2016), arXiv:1403.2975.
