# Method summary

## Approach

`submissions/hubbard-chain-100q-fitted-splitting/circuit.txt` is 7 steps of a palindromic fourth-order product formula over the task's three `even-odd-hopping` groups, the hops on alternating bonds (100 and 96 XZX and YZY terms) and the on-site group (100 Z and 50 ZZ terms). The formula makes 12 passes over the groups, forward and backward in turn, each for its own share of the step, and merges neighboring factors on the same group, the way `baselines.suzuki_schedule` lays out the BM4 splitting of Blanes and Moan [1]. The 12 shares were fitted to this task's certified bound in place of BM4's.

The shares form a palindrome, so six of them are free. The last three of those are solved from the condition that the shares add up to 1 and from the two fourth-order conditions of a two-group splitting, so every candidate meets the order conditions that BM4 meets and has the same number of factors. A Nelder-Mead search [2] varied the first three, starting from BM4's shares. Write ε = 1e-3 for the task's error. The tuner `baselines.tune_certified` aims for a certified error of 0.98 ε, and the search minimized the step count, taken as a real number, at which the bound of `verify/certified.py` at expansion order 6 reaches 85% of that, leaving the rest for the rotations. On this Hamiltonian the bound's first four rows, the coefficients of the four lowest powers of the time step, are at most 2.0e-13, so the fitted formula has order 4 here.

The step count and one shared rotation precision were then chosen as `baselines.tune_certified` chooses them: for the few step counts nearest the smallest that leaves the rotations room, a bisection for the loosest precision whose rotation words fit, keeping the lowest T-count. Each rotation is synthesized by `baselines.GridSynth`, the repository's wrapper of the algorithm of Ross and Selinger [3], with the versions pinned in `uv.lock`.

## Key parameters and reproducibility

- Task: `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3`
- Groups: `baselines.certified_groups(task, "even-odd-hopping", 1)`, which orders them as the hops with 100 terms, the hops with 96, then the on-site group.
- Shares: the first six are `[0.07430979333600785, 0.11094740290880922, 0.22535925064903173, -0.33986324035996146, 0.28436157045017046, 0.1448852230159422]`, and the last six are the same in reverse order.
- Steps 7, declared expansion order 6, and one rotation precision, `6.706805e-08`, for every rotation.
- Source code: built with `verify/certified.py` and `baselines/baselines.py`. The fitting and tuning scripts are unpublished.

## Results and tradeoffs

The verifier reports T-count 1,438,248, T-depth 45,864, 0 ancillas, and a certified error of 8.855e-4, of which 4.352e-4 is the formula bound and 4.504e-4 the rotation words. The bound takes 62.4 million of the task's 120 million units of work. Against `submissions/baseline-hubbard-chain-100q-bm4-certified/` (T-count 2,041,632, T-depth 65,376, 9 steps) the entry has 29.6% fewer T gates and 29.8% less T-depth. On this task the verifier applies its patch-window rule (`patch_windows` in the task file), which bounds the formula's error more tightly than the plain bound the shares were fitted to, and the step scan used the same rule, as `baselines.tune_certified` does on such a task. In the plain bound the fit lowered the leading coefficient from 19.59 with BM4's shares to 7.42. Under the patch-window rule, BM4 with the same groups needs 8 steps, for T-count 1,633,728 and T-depth 52,416. With middle group 2 it fits in 7 steps, for T-count 1,718,248 and T-depth 42,616, which is 7% less T-depth than this entry and 19% more T gates. Neither BM4 circuit is on the board. With 50 ancillas, `submissions/hubbard-chain-100q-bm4-local-blocks/` keeps lower figures, so this entry improves the frontier at 0 ancillas.

## References

1. S. Blanes and P. C. Moan, "Practical symplectic partitioned Runge–Kutta and Runge–Kutta–Nyström methods", Journal of Computational and Applied Mathematics 142, 313–330 (2002), doi:10.1016/S0377-0427(01)00492-7.
2. J. A. Nelder and R. Mead, "A simplex method for function minimization", The Computer Journal 7(4), 308–313 (1965), doi:10.1093/comjnl/7.4.308.
3. N. J. Ross and P. Selinger, "Optimal ancilla-free Clifford+T approximation of z-rotations", Quantum Information and Computation 16(11–12), 901–953 (2016), arXiv:1403.2975.
