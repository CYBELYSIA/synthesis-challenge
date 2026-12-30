---
title: "Spin-SYK dot chain at 36 qubits, checked at expansion order 2"
date: 2026-12-30
author: "@vprusso"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Issue 604 asks whether the 36-qubit spin-SYK dot chain, (p, q) = (6, 6), can be a task checked by the certified bound expanded to order 2. `fieldnotes/2026-12-29-syk-dot-chain-40q.md` settled 40 qubits and left 36 qubits for criteria of its own. At expansion order 2 the bound keeps only the second-order rows and puts the rest in its remainder, so it cannot see a formula's fourth-order cancellation. The question is whether a board checked this way would still rank circuits by their error, or rank an artifact of the check.

## Go/no-go criteria, fixed before any new measurement

This section is committed on its own, before anything below is run.

### Known before this note

From issue 604, the first pilot batch of 2026-12-29, run before #601 merged:

- One step at expansion order 2, t = 0.4, takes 5.5M (Suzuki 2), 38.1M (Suzuki 4), and 46.2M (BM4) units of work by halves, and 7.9M, 45.8M, and 55.2M greedy. The bound's estimate of the steps for ε/2 is 782, 819, and 910 by halves, and 956, 879, and 869 greedy.
- One tuned baseline: Suzuki 2 by halves, 578 steps, 171,914,540 T, T-depth 29,243,332, certified error 9.733e-4, work 5,626,337 units.
- On 2 dots of p = 4, the bound at order 2 was above the exact error in 16 of 16 comparisons, by a ratio of 5.7 to 8.9 for Suzuki 2 and about 7,000 for Suzuki 4 at 8 steps.

The last figure already suggests that the order-2 bound overstates a fourth-order formula's error by far more than a second-order one's. Criterion R below measures that directly instead of assuming it.

### The instance

The instance of `fieldnotes/2026-12-27-syk-dot-chain-pilot.md` at (p, q) = (6, 6), unchanged: its model, couplings, draw, term order, t = 0.4, ε = 0.001, 60,000,000 units of work, 20,000 rotations a step, and no ancillas. The bound is expanded to order 2. No fallback time is declared. The Pauli norm or chain windows of width 10 may carry a pass, and the task would name the one used.

### Formulas and groupings

Suzuki 2, Suzuki 4, and BM4, by halves and greedy, as in the first note, tuned with `spikes/syk_dots.py` after #601.

### Criteria

- **S, sound.** On chains of 2 dots with p = 4, 5, and 6 (8, 10, and 12 qubits), drawn by the same rule, at t = 0.4, the bound expanded to order 2 is at least the exact error for Suzuki 2, Suzuki 4, and BM4 in both groupings, at 1, 2, 4, and 8 steps. One violation is a no-go.
- **A, two formulas fit.** Two baselines of two different formulas, tuned with gridsynth words, pass `structure()` and `certify()` at no more than 0.98 ε, within 60,000,000 units and 20,000 rotations a step. The frontier baseline uses at most 80% of the work cap. Following `CONTRIBUTING.md`, the 80% rule does not apply to a dominated baseline.
- **B, whole steps stay out of the ranking.** Each of the two baselines takes at least 10 steps, and one step of either is less than half the gap in T-count between them.
- **R, the check ranks the circuits.** On 2 dots of p = 4, 5, and 6 at t = 0.4, by halves, for Suzuki 2, Suzuki 4, and BM4, find the fewest steps that reach ε/2 by the exact error and by the order-2 bound, and multiply by the rotations a step. R fails if, at p = 6, the exact error needs at least 5% fewer rotations (the suite's significance bar) for the cheaper fourth-order formula than for Suzuki 2 while the bound needs at least 5% more. The bound would then rank Suzuki 2 above a formula that the exact error ranks above it, and a board checked this way would rank the check, not the circuits.
- **D, a source.** The paper as read in the first note. The task says that its draw and time are the board's.
- **For information only:** the same counts at p = 4 and 5, both groupings in R, and the ratio of bound to exact error.

Issue 604 asks whether a board that ranks only second-order formulas is acceptable. It is acceptable if R holds: then the restriction reflects the circuits at this size. If R fails, it is not acceptable, because entries would be ranked by how the remainder of the bound treats them.

**Verdict rule.** Go if S, A, B, R, and D all hold. Otherwise no-go. "The baselines rank nothing new" is not a reason for a no-go.

### Budget

Shared Tailscale machines (k11 and bos-game, 16 threads each, already loaded), at low priority with one BLAS thread per process unless a step says otherwise.

The section above is unchanged since the commit that holds it alone. Everything below was written after the measurements.
