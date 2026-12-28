# Method summary

## Approach

`submissions/hubbard-honeycomb-100q-fitted-splitting/circuit.txt` is 25 steps of a palindromic fourth-order product formula over the task's four `honeycomb-colours` groups, two colours of short hops (XZX and YZY strings, 80 terms each), a colour of long hops (strings of length 11, 92 terms), and the on-site group (100 Z and 50 ZZ terms). The formula makes 12 passes over the groups, forward and backward in turn, each for its own share of the step, and merges neighboring factors on the same group, the way `baselines.suzuki_schedule` lays out the BM4 splitting of Blanes and Moan [1]. The 12 shares were fitted to this task's certified bound in place of BM4's.

The shares form a palindrome, so six of them are free. The last three of those are solved from the condition that the shares add up to 1 and from the two fourth-order conditions of a two-group splitting, so every candidate meets the order conditions that BM4 meets and has the same number of factors. A Nelder-Mead search [2] varied the first three, starting from the shares that `submissions/heisenberg-chain-100q-fitted-splitting/` fitted to the 100-qubit Heisenberg chain. Write ε = 1e-3 for the task's error. The tuner `baselines.tune_certified` aims for a certified error of 0.98 ε, and the search minimized the step count, taken as a real number, at which the bound of `verify/certified.py` at expansion order 4 reaches 85% of that, leaving the rest for the rotations. On this Hamiltonian the bound's first four rows, the coefficients of the four lowest powers of the time step, are at most 1.5e-12, so the fitted formula has order 4 here.

The step count and one shared rotation precision were then chosen as `baselines.tune_certified` chooses them: for the few step counts nearest the smallest that leaves the rotations room, a bisection for the loosest precision whose rotation words fit, keeping the lowest T-count. Each rotation is synthesized by `baselines.GridSynth`, the repository's wrapper of the algorithm of Ross and Selinger [3], with the versions pinned in `uv.lock`.

## Key parameters and reproducibility

- Task: `lattice-evolution.hubbard-honeycomb-100q-t0.97-eps1e-3`
- Groups: `baselines.certified_groups(task, "honeycomb-colours", 2)`, which orders them as a colour of short hops, the long hops, the other colour of short hops, then the on-site group.
- Shares: the first six are `[0.09594592988534117, 0.12642495398934134, 0.24116271927850513, -0.309263669762713, 0.22014147794072453, 0.12558858866880085]`, and the last six are the same in reverse order.
- Steps 25, declared expansion order 4, and one rotation precision, `7.998105e-09`, for every rotation.
- Source code: built with `verify/certified.py` and `baselines/baselines.py`. The fitting and tuning scripts are unpublished.

## Results and tradeoffs

The verifier reports T-count 7,299,600, T-depth 479,200, 0 ancillas, and a certified error of 9.684e-4, of which 7.300e-4 is the formula bound and 2.384e-4 the rotation words. The bound takes 21.3 million of the task's 60 million units of work. Against `submissions/baseline-hubbard-honeycomb-100q-bm4-certified/` (T-count 8,754,984, T-depth 576,056, 29 steps) the entry has 16.6% fewer T gates and 16.8% less T-depth. The fit lowered the bound's leading coefficient, row 4 of `certified.formula_rows`, from 2,629 with the starting shares to 1,426. The formula needs 25 steps, where `baseline-hubbard-honeycomb-100q-bm4-certified` uses 29.

## References

1. S. Blanes and P. C. Moan, "Practical symplectic partitioned Runge–Kutta and Runge–Kutta–Nyström methods", Journal of Computational and Applied Mathematics 142, 313–330 (2002), doi:10.1016/S0377-0427(01)00492-7.
2. J. A. Nelder and R. Mead, "A simplex method for function minimization", The Computer Journal 7(4), 308–313 (1965), doi:10.1093/comjnl/7.4.308.
3. N. J. Ross and P. Selinger, "Optimal ancilla-free Clifford+T approximation of z-rotations", Quantum Information and Computation 16(11–12), 901–953 (2016), arXiv:1403.2975.
