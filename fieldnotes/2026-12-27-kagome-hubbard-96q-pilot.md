---
title: "Kagome Hubbard model at 96 qubits, the MegaQuOp benchmark, under the certified bound: pilot (criteria fixed before measuring)"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

The 2026 arXiv scan ranked this third among the tasks the board has not proposed. Erickson et al., "Quantum computing at the MegaQuOp scale: lattice surgery resource estimates for a condensed matter application" (arXiv:2611.41716), define a benchmark for early fault-tolerant machines: Trotter dynamics of a Hubbard model on a periodic Lieb-kagome lattice of 48 sites, 96 qubits, with the physics from Ying, Strand, Zhou and van Loon, "Magnons in multiorbital Hubbard models, from Lieb to kagome" (arXiv:2601.07562). Does its kagome point make a task checked by the bound of `verify/certified.py` at the board's epsilon = 1e-3 on the full space, or do the Jordan-Wigner strings across the periodic edges push the bound over the work cap?

## What the paper states (read on arxiv.org, HTML of v1)

- **Hamiltonian, Eq. 11:** H = -tau sum_<i,j>,sigma (a^dag a + h.c.) - tau' sum_<<i,j>>,sigma (a^dag a + h.c.) + U sum_i (n_up - 1/2)(n_down - 1/2). tau' = 0 is the Lieb lattice and tau' = tau the kagome lattice. Under Jordan-Wigner, Eq. 12: -tau/2 (X Z..Z X + Y Z..Z Y) on each bond and spin, and (U / 4) Z_up Z_down on each site, with no single-qubit Z terms.
- **Lattice:** "the periodic 4 x 4 lattice, consisting of 48 sites", three sites a unit cell. Appendix H.2.3 builds the kagome lattice from disjoint 3-site clusters within the cells and a second set of 3-site clusters between them: corner-sharing triangles.
- **Case study:** kagome, tau = tau' = 1, U = 4 (Sec. IV), delta t = 0.1 / tau, at most 128 Trotter steps, T_max = 2 pi / (0.5 tau), about 12.6. Each step has 240 arbitrary rotations; the 128-step circuit has 30,720.
- **Error model:** quasi-probability sampling overhead for the rotations' synthesis error, and a heuristic Trotter-error argument (Appendix I). The paper explicitly sets aside worst-case bounds as too pessimistic. So no figure of the paper compares with a certified spectral-norm error.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before the lattice is built in code or anything is computed on it.

### The instance

- **Lattice:** kagome on a 4 x 4 torus of unit cells (i, j), i, j in 0..3, sites (i, j, k), k in {0, 1, 2}. Up triangles: the three bonds among (i, j, 0), (i, j, 1), (i, j, 2). Down triangles: (i, j, 1)-(i + 1, j, 0), (i, j, 2)-(i, j + 1, 0) and (i, j, 1)-(i + 1, j - 1, 2), indices mod 4. 48 sites, 96 bonds, every site of degree 4. This is the Lieb lattice (k = 0 the corner site, 1 and 2 the edge sites) with the next-nearest bonds that make it kagome at tau' = tau.
- **Model:** Eq. 12 at tau = tau' = 1, U = 4: 384 hopping strings of coefficient -1/2 and 48 terms (U / 4) Z Z of coefficient 1, 432 terms, lambda_1 = 240.
- **Qubits:** Jordan-Wigner with qubit 2 s + sigma for site s, spin up first, as the paper's appendices use. Two site orders are measured, both fixed here: **row-major**, s = 12 i + 3 j + k; and **folded**, the paper's Eq. 119, s = 12 fold(i) + 3 fold(j) + k with fold = (0, 2, 3, 1) from its Eq. 118. The task would take the one with less work.
- **Groups:** seven. The six bond types (up 01, up 12, up 02, down 1-0, down 2-0, down 1-2), each a set of disjoint bonds for both spins, then the on-site term.
- **Time and error:** t = 12.8, the 128 steps of delta t = 0.1 of the paper's circuit, so that a T-count can be set beside its 30,720 rotations; epsilon = 1e-3 in the phase-invariant spectral norm on the full space (issue 303). Uncontrolled.
- **The check:** `verify/certified.py` as on `main` at fc317ec, Pauli norm (no patch windows, as on every 2D task), expansion order 4 as on the other 2D Hubbard tasks. The cap is the 2D tasks' 60,000,000 units.

### Criteria

1. **Sound.** The builder reproduces Eq. 11 under Jordan-Wigner at a 4-site or 6-site fragment against fermionic operators built directly, every bond is checked against the triangle construction above (48 sites, 96 bonds, degree 4, each group of disjoint bonds), and the bound is above the exact formula error on a small fragment.
2. **Room.** In the better of the two site orders, Suzuki 4 takes at most 80% of the cap, 48,000,000 units, in at least two orders of the groups, the scan's criterion.
3. **Second formula.** BM4 in the same site order takes at most the cap, 60,000,000 units, in at least one order of the groups.
4. **Baseline.** `tune_certified` with Suzuki 4 gives a formula that passes `structure()` and `certify()` under the cap with a certified error of at most 0.98 epsilon, every rotation a real gridsynth word.
5. **Steps.** That baseline has at least 100 steps: one step at most 1% of its T-count.

**Verdict rule.** Go if 1, 2, 4 and 5 hold, with 3 judged next to them as on the honeycomb pilot (a failed 3 keeps the go, with the caution that the task ranks Suzuki-length formulas only). The work does not depend on t, so a time is changed only if criterion 5 or the verifier's limits fail at t = 12.8, and then only to t = 6.4 (the 64 steps of the paper's delta t = 0.2) under the same criteria. If criterion 2 fails at 60,000,000 but would hold at 80% of 120,000,000, the cap of the patch-norm tasks, the verdict is "no-go at the present cap", recorded with the cap it would need, for the maintainer to decide. If the work exceeds 120,000,000 in both orders, no-go: recorded under issue 370 D.

### Reported next to them, not criteria

- String weights in each site order, and the longest string.
- Rotations a step, against the paper's 240 (tile Trotterisation with fermionic swaps, which the board's file-order layout cannot express).
- U = 8 and the Lieb point tau' = 0, if the budget allows, since the work does not depend on the couplings but the steps do.

### Budget

Heavy commands under the shared lock, one at a time; anything over 10 minutes through the queue.
