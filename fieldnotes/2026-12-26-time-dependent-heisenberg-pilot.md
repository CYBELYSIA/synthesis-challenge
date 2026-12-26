---
title: "A driven Heisenberg chain on 8 qubits as a time-dependent task: CFQM against time-dependent Suzuki"
date: 2026-12-26
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Issue 309 proposes a small time-dependent task, with target the time-ordered exponential of a driven Heisenberg chain instead of e^{-iHt}. Would such a task rank commutator-free quasi-Magnus (CFQM) operators against time-dependent Suzuki formulas, once both are Clifford+T circuits?

The model is Eq. 34 of Casares, Shokrian Zini and Arrazola, "Quantum simulation of time-dependent Hamiltonians via commutator-free quasi-Magnus operators", Quantum 8, 1567 (2024), arXiv:2403.13889. The paper gives no values for the phases and frequencies, so the task pins its own.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before any code is written and before anything is computed. The two criteria are those of issue 309, unchanged.

**The instance.**

- **Hamiltonian:** n = 8 qubits, open chain, H(t) = (1/4n) [ sum over i = 1..n-1 of (X_i X_{i+1} + Y_i Y_{i+1} + Z_i Z_{i+1}) + sum over i = 1..n of cos(phi_i + omega_i t) Z_i ], so every coefficient carries 1/32.
- **Drive:** phi_i = 2 pi (i - 1) / n and omega_i = 1 + (i - 1) / (n - 1), so the frequencies run from 1 to 2.
- **Target:** the time-ordered exponential from t = 0 to T = n = 8, the time the paper's Fig. 4 uses, uncontrolled, epsilon = 1e-3 in the verifier's phase-invariant spectral norm.

**(1) Target integrator.** The error of the computed target against the exact time-ordered exponential is at most 1e-10 by a stated bound. Truncation errors are bounded by proof. The floating-point part is bounded by a stated forward-error estimate, and is labelled as such.

**(2) Ranking.** At this instance, the cheapest verified CFQM circuit and the cheapest verified time-dependent Suzuki circuit differ by at least 5% in T-count, relative to the smaller, both at an error of at most 0.98 epsilon.

- **Suzuki family:** the time-dependent second- and fourth-order formulas of Wiebe, Berry, Hoyer and Sanders, "Higher order decompositions of ordered operator exponentials", J. Phys. A 43, 065203 (2010), arXiv:0812.0562, each stage evaluated at its own midpoint.
- **CFQM family:** the fourth-order CFQM with two exponentials and Gauss-Legendre nodes, each exponential split by a second- or fourth-order Suzuki formula, as the paper does. The second-order CFQM with one exponential gives the same circuit as the second-order Suzuki formula, so it counts on the Suzuki side only.
- **Common ground:** the same groups of commuting terms, Clifford+T rotations from the repository's GridSynth wrapper with one shared precision, and errors measured against the target of (1) with the verifier's error routine.
- **Groups:** the deciding grouping is by Pauli type: all XX terms, all YY terms, and all ZZ terms with the driven Z field. The second grouping is even bonds, odd bonds and the field.
- **Also reported:** the fourth-order pair on its own, and the second grouping, but neither decides the verdict.

**Verdict rule.** A go needs (1) and (2). The instance and the criteria do not change after measuring. Every T-count that decides the verdict belongs to a circuit that passes the verifier's error routine; anything else is labelled an estimate.
