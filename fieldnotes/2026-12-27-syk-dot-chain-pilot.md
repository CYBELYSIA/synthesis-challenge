---
title: "Spin-SYK dot chains at 36 and 40 qubits under the certified bound: pilot"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Is a chain of dense spin-SYK dots joined by single ZZ links, the model of Dey, Carreras and Patra, "Spin SYK-dot chains: entanglement bound and resource estimates towards a quantum advantage" (arXiv:2611.03207), ready to be proposed as a task checked by the certified commutator bound of `verify/certified.py`? Issue 370 set dense SYK aside as over both caps and kept only an 8-qubit sparse SYK. A chain of dots caps the density by the dot size p, so the question is whether that is enough at 36 to 40 qubits.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before the instance is built or any coefficient drawn, and before anything is computed. Known by then, from the paper and by arithmetic only: a dot of p qubits has 16 C(p, 4) strings, so 240 at p = 6 and 1,120 at p = 8; the chain has q dots and q - 1 links.

### The instance

- **Model, as equations (1) to (3) of the paper:** H = sum over dots x of (J sqrt(6) / p^(3/2)) sum over i < j < k < l in dot x, and over mu in {X, Y}^4, of J_x,ijkl,mu sigma_i^mu1 sigma_j^mu2 sigma_k^mu3 sigma_l^mu4, plus K sum over x = 0 .. q - 2 of Z_((x+1)p-1) Z_((x+1)p). Qubits dot by dot: dot x holds qubits xp to xp + p - 1. Open chain.
- **Couplings:** J = 1 and K = 2, the values the paper uses at (p, q) = (8, 5). The J_x,ijkl,mu are independent standard normals.
- **Draw:** numpy's `default_rng` seeded with [2611, N, 1], N = pq, one generator for the whole chain, `standard_normal` drawn dot by dot (x = 0 first), within a dot over the quadruplets i < j < k < l in lexicographic order, within a quadruplet over mu in the order of `itertools.product("XY", repeat=4)`. Each coefficient is J sqrt(6) / p^(3/2) times its normal, rounded to six decimals, as the suite rounds the Heisenberg fields. The seed follows the suite's convention [year, size, 1] with the source's arXiv month in place of 2018, so that it shares no stream with the Heisenberg tasks. It is not redrawn, whatever it gives.
- **Term order:** the dots' strings in the order of the draw, then the q - 1 links in order of x.
- **Sizes:** (p, q) = (8, 5), 40 qubits, 5,604 terms, the paper's own size; and (6, 6), 36 qubits, 1,445 terms. Both are judged. If both pass, (8, 5) is preferred.
- **Time:** the bound path has no spectral rule, so a task borrows a time. t = 0.4, the time of the 100-qubit Heisenberg chain, the Ising lattice and the 6 x 6 lattice. Declared now as the only fallback: t = 0.1, judged by the same criteria, and reported as a fallback if it is the one that passes. The paper's own real-time window, its OTOCs to t = 7, is not a candidate here.
- **Error and caps:** epsilon = 0.001; the present caps of the bound tasks, 60,000,000 units of work and 20,000 terms, where `structure()` applies the term cap to the rotations of one step; no ancillas.
- **Patch norm:** the dots are runs of consecutive qubits, so the chain windows of `verify/certified.py` fit them. Each size is measured with the Pauli norm and with chain windows of width 10 (the largest allowed), and either may carry a pass; the task would then name the one used.

### Groupings and formulas

- **Halves:** the paper's own Trotter circuit. The 16 strings of a quadruplet split into two commuting halves of 8 (an even or an odd number of Y), and one factor holds the same half of the same quadruplet in every dot. Then one factor of the links. 2 C(p, 4) + 1 groups: 141 at p = 8, 31 at p = 6.
- **Greedy:** every term, largest coefficient first, put into the first group whose terms it all commutes with. Fewer, larger groups.
- **Formulas:** Suzuki 2, Suzuki 4 and BM4, expansion order 4, through the certified tuning of `baselines/baselines.py`.

### Criteria

- **S, sound.** The bound is at least the exact error, by dense matrices, on chains of 2 dots with p = 4, 5 and 6 (8, 10 and 12 qubits), drawn by the same rule with seed [2611, N, 1], at t = 0.4, for Suzuki 2 and Suzuki 4 in both groupings, at 1, 2, 4 and 8 steps. One violation is a no-go. 36 and 40 qubits are above the 12-qubit limit of the exact check.
- **A, two formulas fit with room.** Two baselines of two different formulas, tuned with real gridsynth words, pass `structure()` and `certify()` at no more than 0.98 epsilon, within 60,000,000 units and 20,000 rotations a step. The larger of the two uses at most 80% of the work cap, so that a longer formula or another grouping has room.
- **B, whole steps stay out of the ranking.** Each of the two baselines takes at least 10 steps, so one step is at most a tenth of its T-count, and one step of either is less than half the gap in T-count between the two.
- **C, real choices.** Both groupings fit the cap with at least one formula. A failure here gives a go with a caution, not a no-go.
- **D, a source.** The paper read at its source; the task says what of it is its instance and what is not (the draw and the time are the board's).
- **For information only:** distinct angles a step, the ratio of bound to exact error, rotations a step against the term cap.

**Verdict rule.** Go for a size if S, A, B and D hold for it at t = 0.4, or else at the fallback t = 0.1, which is then said. A failure of C alone is a go with a caution. Otherwise no-go. "The baselines rank nothing new" is not a reason for a no-go.

### Budget

A shared machine with about 5 GB free: every measurement over two minutes runs under the shared lock, capped at 6 GB, and anything expected over ten minutes goes through the queue or is listed, not run.

The section above is unchanged since that commit. Everything below was written after the measurements.
