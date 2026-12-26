---
title: "An error per site on the 100-qubit Hubbard lattice (pilot for issue 281)"
date: 2026-12-26
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
task: "lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3"
---

## Question

Should one 100-qubit task take an error that grows with the number of sites instead of the fixed epsilon = 1e-3 (https://github.com/unitaryfoundation/synthesis-challenge/issues/281)? The issue comes from `fieldnotes/2026-12-24-relevance-and-scale.md`. Its claim is that such a task would rank a different regime from today's 100-qubit tasks, where fourth-order formulas win: Kivlichan et al. (arXiv:1902.10673) write in their abstract that "low-order Trotter methods perform surprisingly well when used with phase estimation to compute relative precision quantities (e.g. energies per unit cell)". This pilot measures whether that holds under the board's own certified bound.

Sources, each checked on its arXiv page on 2026-12-26:

- Campbell, "Early fault-tolerant simulations of the Hubbard model" (arXiv:2012.09238). From its LaTeX source: phase estimation of the two-dimensional lattice "with u = 4, tau = 1 and additive error epsilon = 0.0051 L^2 (approx. half a percent of the total system energy)", in the caption of its Toffoli-count figure. That error is on the energy, of an L x L lattice of L^2 sites. In its phase-estimation section, the Trotterized unitary is U = exp(i H_eff t) with |H - H_eff| <= W t^2, and its appendix splits the target between the Trotter error and the phase-estimation error.
- Kivlichan et al., "Improved Fault-Tolerant Quantum Simulation of Condensed-Phase Correlated Electrons via Trotterization" (arXiv:1902.10673), abstract as quoted above.
- https://github.com/unitaryfoundation/synthesis-challenge/issues/241 (closed), which added a longer-time task so that the step count is a real choice.
- https://github.com/unitaryfoundation/synthesis-challenge/pull/392 (merged), which tightened the bound with patch norms on the chains and the ring. The 10 x 5 lattice has no windows, so it keeps the Pauli norm.

## Criteria, fixed before any new measurement

This section was committed alone, before anything new was computed. Known by then: the committed task `suite/tasks/lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3.json` (50 sites, U = 4, t_hop = 1, t = 0.97, epsilon = 1e-3, `max_work` 60,000,000, `max_terms` 20,000, bound expanded to order 4 as `baselines/baselines.py` does for `hubbard_grid`), and its baseline `submissions/baseline-hubbard-10x5-100q-suzuki4-certified/`, Suzuki 4 at 53 steps. Known from `verify/certified.py`: the bound's row m scales as t^(m+1), so the rows of one formula, computed once, give the bound at any time and step count; and the check `steps x (formula bound + word errors) <= epsilon` is linear in epsilon, so a larger epsilon needs no change to the verifier.

**The task.** The committed 10 x 5 lattice with its 491 terms unchanged, the same caps and the same groups (four hopping colours and the on-site term). Only epsilon, and possibly t, change. The lattice is the model of Campbell's paper at its parameters (u = 4, tau = 1), on 50 sites with open boundaries where the paper's lattice is L x L.

**Two rules for epsilon,** both a single number written into the task file, and both checked in the spectral norm as today:

- **R1, the board's epsilon per site:** epsilon = 1e-3 x N_sites = 0.05.
- **R2, Campbell's energy error turned into a spectral-norm error:** epsilon = 0.0051 x N_sites x t. If |H_eff - H| <= Delta then |e^{-i H_eff t} - e^{-i H t}| <= Delta t, so this is the whole of Campbell's energy budget given to the unitary. At t = 0.97 it is 0.24735.

**Times.** t = 0.97, the committed task's time, and t = 2.91 (three times it) as the one fallback in case whole steps decide the ranking at t = 0.97.

**Formulas.** Second-order Suzuki (Strang), Suzuki 4, BM4 and O4, as `baselines.tune_certified` builds them, each with its best middle group.

- **C1, the rule is simple and the verifier is unchanged.** Holds if the rule is one number in the task file, computed from N_sites (and t for R2), and the task passes `verify/certified.py` as it stands, with no change under `verify/`.
- **C2, baselines pass.** For each formula, `tune_certified` gives a formula that, written to the file format and parsed back, passes `certified.structure()` and `certified.certify()` at a certified error of at most 0.98 epsilon within the work cap. Second order, Suzuki 4 and BM4 must pass for a go.
- **C3, the regime changes. The question of the issue, and a criterion for a go.** Holds if, at the per-site epsilon, the second-order baseline has the lowest T-count of the four, or is within 10% of the lowest, while at epsilon = 1e-3 at the same time a fourth-order formula is lower than second order by more than 10%. The figures at epsilon = 1e-3 may come from the rows alone with the estimate of 3 log2(1 / precision) + 4 T gates a rotation, labelled as estimates; the figures at the per-site epsilon come from real words.
- **C4, room under the caps.** The heaviest baseline takes at most 50% of `max_work`, and every baseline is within `max_terms`.
- **C5, whole steps.** Every baseline that passes has at least 20 steps, so that one step is at most 5% of its T-count; and the order of the four by T-count is the same at 0.8 and 1.25 times the epsilon (estimated from the rows).
- **C6, the allowance on each word.** The sum of `certified.word_slack` over all rotations is at most 0.1% of epsilon for every baseline.
- **C7, size and time.** Each formula file is at most 2,000,000 bytes, and parsing plus `structure()`, `certify()` and `resources()` takes at most 120 s here with one process.

**Verdict rule.** A configuration is a (rule, time) pair. Go if at least one configuration meets C1 to C7. If several do, the note recommends one, preferring t = 0.97 (the frozen task's time) and then R2 (the rule a cited paper uses). No-go if none does; a no-go on C3 alone answers the issue: under this bound an error per site does not change which formulas win. The choice between R1 and R2, if both pass, is the maintainer's.

Every T-count, T-depth, error and work figure reported comes from `verify/certified.py`; anything else is labelled an estimate.
