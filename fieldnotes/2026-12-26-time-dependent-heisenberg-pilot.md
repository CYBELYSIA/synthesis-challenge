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

## Verdict

**Go, on both criteria.** The criteria above are unchanged since the commit that holds them alone, 3a44ed1 on the pilot branch. The script is `spikes/time_dependent.py`, tested in `tests/test_time_dependent.py`, and its figures are in `spikes/time_dependent_results.json`. Nothing under `suite/`, `verify/`, `baselines/`, `site/` or `submissions/` changed in this pull request.

- **(1) Target integrator: pass.** The bound is 3.6e-12, of which 1.7e-15 is proven and the rest is the rounding estimate, 28 times below 1e-10.
- **(2) Ranking: pass.** The cheapest verified CFQM circuit has 35,168 T gates, and the cheapest verified time-dependent Suzuki circuit 69,416. The Suzuki circuit costs 97% more, so the gap is far past 5%.

The suite change that adds the task is its own pull request, #410.

## The target integrator

The integrator takes 16 equal steps of h = 0.5. On each step it does three things:

- **The drive.** It replaces the drive by its Taylor polynomial of degree 28 in the time since the step began. By Duhamel's formula, the two propagators differ by at most the integral of the norm of H(t) - H_p(t). The Lagrange remainder of the cosine gives that integral in closed form.
- **The series.** It computes the propagator of the polynomial Hamiltonian as its Taylor series in time, by the exact recursion (m+1) U_{m+1} = -i (H_0 U_m + sum_j D_j U_{m-j}), and stops it once the tail is below 1e-30. That takes 43 or 44 terms. A scalar majorant bounds the tail, ||U_m|| <= u_m with u' = p u. Its value at h is exp of the integral of p, computed exactly in 60 digits with mpmath.
- **The rounding.** A forward-error estimate covers the recursion in IEEE double: gamma_k bounds in the Frobenius norm on every sum, carried through the majorant, plus the Horner sum. The drive's coefficients are computed in 60 digits and rounded once.

| Part | Bound | Status |
|---|---:|---|
| Drive replaced by its polynomial | 1.7e-15 | proven |
| Tail of the series | 6.8e-30 | proven |
| Rounding | 3.6e-12 | stated estimate |
| Total | 3.6e-12 | |

**Checks against the bound.**

- The same integrator at 32 steps moves the target by 8.9e-16, and its bound there is 4.3e-12.
- A second integrator, the fourth-order CFQM with dense matrix exponentials, converges onto it at fourth order. It is 5.7e-8 from it at 64 steps, 3.5e-9 at 128 and 2.2e-10 at 256: 16.0 times closer at each doubling.
- The unitarity drift of the target, ||U*U - I||, is 1.0e-15.
- The suite's version of the integrator moves its own target by 1.1e-15 between 16 and 32 steps.
- The trusted rewrite of the suite change gives the same target within 3.5e-16, with a bound of 3.5e-12.

**Cost.** 17 to 32 seconds at 8 qubits on a loaded machine. Almost all of it goes to the recursion's products with the drive's diagonals.

**What is proven and what is not.** The truncation is proven: both the drive's polynomial and the series. The rounding is an estimate, as criterion (1) allows. It assumes that numpy's sums and scipy's sparse products round as the gamma_k model says. Under that model the estimate holds whatever the order of summation, but it is not a proof. It is 28 times below 1e-10, and the numerical margin's floor is 1e-10.

## Circuits

Every circuit is a product of exponentials of commuting groups, one Clifford per group and its rotations, written with `research/kit/formulas.py` and `baselines/baselines.py`'s GridSynth wrapper at one shared precision. The tuning rule is the same for every formula:

- Start from the fewest steps whose error with exact rotations is at most 0.9 x 0.98 epsilon, and try two step counts more.
- At each step count, bisect the precision in seven rounds for the fewest T gates at an error of at most 0.98 epsilon.

The error is the verifier's phase-invariant error against the target above. The cheapest circuit of each formula then went through `verify.verify_circuit` with that target, and every one passed.

- **td-s2, td-s4:** the time-dependent Suzuki formulas of Wiebe et al. at orders 2 and 4. Each second-order stage takes H at its own midpoint.
- **cf4-s2, cf4-s4:** the fourth-order CFQM with two exponentials at the two Gauss–Legendre nodes, which Casares et al. take from Blanes and Moan (2006). The nodes are at 1/2 -+ sqrt(3)/6 of the step. The first exponential weighs H at the earlier node by 1/4 + sqrt(3)/6 and at the later one by 1/4 - sqrt(3)/6, and the second swaps the weights. Alvermann and Fehske, "High-order commutator-free exponential time-propagation of driven quantum systems", J. Comput. Phys. 230, 5930 (2011), arXiv:1102.5071, give such operators up to order eight. Each exponential is split by a second- or a fourth-order Suzuki sweep of its own, time-independent, Hamiltonian. The tests check the orders with exact rotations: the error falls 4 or 16 times when the steps double.

**By Pauli type (the deciding grouping).**

| Formula | Steps | Rotations | T-count | T-depth | Error | Formula error | Dense ops |
|---|---:|---:|---:|---:|---:|---:|---:|
| cf4-s2 | 9 | 655 | 35,168 | 11,000 | 0.817e-3 | 0.819e-3 | 1,247 |
| td-s4 | 7 | 1,267 | 69,416 | 20,998 | 0.846e-3 | 0.514e-3 | 2,403 |
| td-s2 | 34 | 1,231 | 72,556 | 22,088 | 0.949e-3 | 0.847e-3 | 2,335 |
| cf4-s4 | 7 | 2,527 | 145,300 | 45,192 | 0.771e-3 | 0.457e-3 | 4,783 |

**By bonds (even bonds, odd bonds, then the field).** Reported, and not deciding. It agrees: the CFQM costs about half.

| Formula | Steps | Rotations | T-count | T-depth | Error | Formula error | Dense ops |
|---|---:|---:|---:|---:|---:|---:|---:|
| cf4-s2 | 9 | 696 | 35,868 | 6,636 | 0.843e-3 | 0.685e-3 | 1,080 |
| td-s4 | 7 | 1,342 | 73,574 | 13,580 | 0.811e-3 | 0.514e-3 | 2,066 |
| td-s2 | 34 | 1,304 | 78,354 | 14,478 | 0.939e-3 | 0.851e-3 | 2,008 |
| cf4-s4 | 7 | 2,672 | 155,326 | 28,742 | 0.825e-3 | 0.457e-3 | 4,096 |

Grouped by bonds, each group's rotations sit on disjoint pairs, so the T-depth falls to 60 to 65% of that by Pauli type, for 2 to 8% more T gates. The two largest circuits, cf4-s4 in either grouping, use 390,638 and 397,908 gates, just under the 400,000 that the 8-qubit tasks allow.

**Exact rotations, by Pauli type.** These are the formulas' own errors, for every count of steps that the script swept.

| Steps | td-s2 | cf4-s2 | td-s4 | cf4-s4 |
|---:|---:|---:|---:|---:|
| 2 | | | 2.86e-1 | 2.44e-1 |
| 4 | 9.05e-2 | 7.65e-3 | 7.00e-3 | 6.17e-3 |
| 8 | 1.65e-2 | 1.05e-3 | 2.91e-4 | 2.59e-4 |
| 16 | 3.88e-3 | 2.55e-4 | 1.67e-5 | 1.49e-5 |
| 32 | 9.56e-4 | 6.36e-5 | | |
| 64 | 2.38e-4 | 1.59e-5 | | |

## Why the CFQM wins, and what that means for a task

- **The win is in the sampling of time.** Nine steps of cf4-s2 make the same circuit, gate for gate, as 18 steps of td-s2: two second-order sweeps a step, with the same couplings. Only the field's angles differ. Those are sums of the field at the two Gauss nodes with the CFQM's weights, instead of the field at a midpoint. At equal rotations, 583 of them, cf4-s2 has an error of 1.05e-3 and td-s2 one of 3.88e-3. So the midpoint sampling is what costs td-s2, not its splitting of the couplings.
- **Fourth order does not pay inside the CFQM.** At equal steps, cf4-s4 has about the error of td-s4 for twice the rotations. On this instance the error of the inner sweep is small next to that of the time sampling, which a second-order sweep already gets right.
- **Against the paper.** Casares et al. count exponentials, assume each fast-forwardable, and find CFQMs up to ten times cheaper at n = 128. Here, once each exponential is a Clifford+T circuit with its own splitting, the cheapest CFQM saves half the T gates of the best Suzuki circuit. That is less than ten times, but well past the 5% bar.
- **The risk named in the issue.** Sampling H(t) piecewise does reduce a CFQM to a sequence of time-independent product formulas, and the cheapest one here is a second-order formula. But it ranks a choice that the board's other tasks do not have: where and how to sample H in time. The task gives that choice its own method tag.

## What the verifier and suite change contain

The suite change is #410. It holds:

- **A new verifier module, `time_ordered.py`**, the trusted integrator. It is the integrator of this pilot, rewritten without mpmath, since the verifier imports only numpy and scipy: the drive's Taylor coefficients come from numpy's cosine, and the tail of the series is bounded by a geometric majorant of the scalar recursion in place of the closed form. Its truncation parts stay proven; the coefficients' error joins the rounding estimate, at two ulps per cosine.
- **`verify/verify.py`**: `target_unitary` calls it for a task whose file says `"target": "time-ordered"`, and refuses a drive without that field or the field without a drive. The circuit side, the error routine and the margin are unchanged.
- **The task file** gains `target`, `drive` (one `[pauli, amplitude, phase, frequency]` per driven string, diagonal strings only), `integrator` (steps, Taylor degree and order, pinned in `suite/suite.json`) and `target_error_bound`. `terms` holds the static part. There is no `spectral_spread_t` or ground-state energy, since H has no one spectrum.
- **`suite/generate/build_suite.py`** builds the model, and refuses the task unless the bound is at most a tenth of the margin's floor, the same integrator at twice the steps agrees within the two bounds, and the identity clears the non-triviality floor.
- **Baselines** from a new script among the baselines, `driven.py`: the time-dependent second- and fourth-order Suzuki formulas of this pilot at its step counts. Each term there is its own Pauli gadget, since the baselines may not import `research/`. That leaves the T-counts within 0.04% of the table above: 72,556 and 69,442.
- **Calibration**: `calibration/calibrate_caps.py` adds the target's integration time to the error computation of a driven task.
- **A method tag**, `time-quadrature`, for where and how a formula samples H in time.
- **The board**: the task's problem, purpose and picture, the time-ordered target in its pass condition, the drive in its term list, and the rules page's account of times.

## What this does not show

- **Any optimum.** Only one CFQM was tried. Others, with three exponentials or of sixth order, and Magnus operators with commutators, are for entries.
- **Other levers.** No paired rotations, phase folding, ancillas or fitted angles were tried, and no tuning of the shared precision against the step count beyond the rule above.
- **Other instances.** Only this instance was measured. How the gap moves with the drive's frequency, the time or the size was not measured.
