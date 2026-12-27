---
title: "Spin-SYK dot chains at 36 and 40 qubits are not ready as a task under the certified bound: at expansion order 4 one step of any formula takes more than the work cap"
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

## Verdict: no-go at both sizes, at t = 0.4 and at the fallback t = 0.1

The criteria above are unchanged since the commit that holds them alone, 2807bca on the pilot branch. The script is `spikes/syk_dots.py`, tested in `tests/test_syk_dots.py`, and `spikes/syk_dots_runs.txt` holds what every command printed. The bound is `verify/certified.py` at fc317ec. Nothing under `suite/`, `verify/`, `baselines/`, `site/` or `submissions/` changed.

| criterion | (6, 6), 36 qubits | (8, 5), 40 qubits |
|---|---|---|
| S, sound | no violation in 16 comparisons at p = 4, and 2 at p = 5; p = 6 not run | the same |
| A, two formulas fit | **fails:** one step of every formula takes more than the work cap at expansion order 4 | **fails:** the same, and no fourth-order formula fits the term cap |
| B, whole steps | not reached | not reached |
| C, both groupings | not reached; greedy groups cost more work than halves | not reached |
| D, source | holds; class and couplings of the paper, not its draw or time | holds; also the paper's own size |

So both sizes fail A. Under the verdict rule that is a no-go at t = 0.4. The fallback does not help: the work counts strings read and copied, not coefficient values, so it does not depend on t. `prefix` at t = 0.1 gives exactly the work of t = 0.4.

## The instance

`census`:

| size | terms | lambda_1 t at t = 0.4 | groups, halves | groups, greedy |
|---|---:|---:|---:|---:|
| (6, 6), 36 qubits | 1,445 | 81.46 | 31 | 31 |
| (8, 5), 40 qubits | 5,604 | 198.51 | 141 | 77 |

The first three coefficients at (6, 6) are -0.109955, 0.00895 and -0.087011. The test pins the draw to `default_rng([2611, N, 1])` and the documented order.

**Rotations a step against the term cap of 20,000.** At (6, 6), all three formulas fit: Suzuki 2 2,885, Suzuki 4 14,233, BM4 17,070, with halves. At (8, 5), only Suzuki 2 fits, with 11,204. Suzuki 4 needs 55,860 and BM4 67,024, and greedy groups change these by under 1%. At 40 qubits, `structure()` would refuse any fourth-order entry before the bound is computed. So A, which asks for two formulas, cannot hold there, whatever the work.

## Work of the bound at expansion order 4

`work` stops at the cap and says only "over", so `prefix` measures the work over the first m factors of one step. The count only grows with m, so a prefix over a threshold puts the whole step over it.

| size | grouping | formula | factors a step | work of the first m factors |
|---|---|---|---:|---|
| (6, 6) | halves | Suzuki 2 | 61 | m = 30: 6,398,544; m = 40: 59,009,180 (98.3% of the cap) |
| (6, 6) | halves | Suzuki 4, BM4 | 301, 361 | m = 30: 6,398,544; m = 36: 24,839,712, the same as Suzuki 2 |
| (6, 6) | greedy | Suzuki 2 | 61 | m = 5: 10,130,165; m = 7: 34,158,708 |
| (8, 5) | halves | Suzuki 2 | 281 | m = 20: 4,333,340; m = 40: 27,352,700 |
| (8, 5) | greedy | Suzuki 2 | 153 | m = 3: 15,448,513 |

- **Why it grows so fast.** A dot of p qubits holds 4^p strings: 4,096 at p = 6. Nested commutators of dense random XY strings fill that space within a few factors. Past the middle of the symmetric step, each factor meets rows that are already full. At (6, 6) the ten factors from 30 to 40 add 52.6 million units.
- **Fourth order meets the same wall.** Its first factors are the groups in the same sequence as one Suzuki 2 step, so its work is the same up to the first join. The full step has five times as many factors.
- **Room.** Even if the last 21 factors of Suzuki 2 added nothing, a baseline at 98% of the cap would fail the room asked for in A, which is 80%.
- **Greedy groups are worse, not better.** Larger groups mean fewer factors, but each factor touches more of every row. At (6, 6), 7 greedy factors cost more than 30 factors by halves.
- **Patch windows were not measured.** They only add work, since the rows are computed first. Under the verdict rule they cannot rescue A.

## The bound against the exact error

`exact --p 4 --order 2 4` runs 2 dots of 4 qubits (8 qubits) in both groupings at 1, 2, 4 and 8 steps. All 16 comparisons have the bound above the exact error:

| grouping | Suzuki 2, ratio bound / exact | Suzuki 4, ratio bound / exact |
|---|---|---|
| halves | 7.8, 6.7, 5.8, 5.3 | 19, 33, 36, 37 |
| greedy | 7.7, 6.5, 5.3, 4.9 | 17, 30, 32, 33 |

At p = 5 (10 qubits), Suzuki 2 by halves gives ratios of 72 and 49 at 1 and 2 steps. The rest, and p = 6 at 12 qubits, were not run (see below). **The bound gets looser as the dots grow**, by about ten times from p = 4 to p = 5 at second order. That is the weakness the scan expected inside dense blocks. For a no-go it is information only.

## For information: expansion order 2

This was not among the criteria, which fixed expansion order 4. It was measured after the verdict and does not change it. A formula may declare a lower expansion order. The bound then keeps fewer rows, and the rest goes into the remainder. It is still a bound, much cheaper, and it sees only second order. `work --expansion 2` at t = 0.4:

| size | grouping | formula | work | of the cap | steps for epsilon / 2 | T estimate |
|---|---|---|---:|---:|---:|---:|
| (6, 6) | halves | Suzuki 2 | 5,510,201 | 9.2% | 782 | 2.26 x 10^8 |
| (6, 6) | greedy | Suzuki 2 | 7,892,954 | 13.2% | 956 | 2.79 x 10^8 |
| (6, 6) | halves | Suzuki 4 | 38,072,129 | 63.5% | 819 | 1.25 x 10^9 |
| (6, 6) | halves | BM4 | 46,212,611 | 77.0% | 910 | 1.69 x 10^9 |
| (8, 5) | greedy | Suzuki 2 | over the cap | | | |
| (8, 5) | halves | Suzuki 2 | not finished within 118 s | | | |

The T estimate is that of `spikes/relevance_scale.py`. No circuit was built.

- **At 36 qubits a task would fit at expansion order 2.** But there the checker, not the circuits, sets the ranking. A fourth-order formula needs more steps than Suzuki 2, because the bound cannot see its order, and has five times the rotations. Such a task would rank second-order formulas, groupings and words only, at about 2 x 10^8 T for 36 qubits. The 6 x 6 Heisenberg baselines have about 4 x 10^6 T.
- **At 40 qubits even that did not fit** for greedy groups. The halves run was not finished in the time allowed for a light command.

## What this does not show

- **Soundness at p = 6** and the rest of p = 5 were not run. The run queued for them never started: the job failed on a session-bus error from `systemd-run` inside the queue. The verdict does not rest on them.
- **No baseline was tuned with gridsynth words,** since no formula fitted at the criteria's expansion order.
- **Other groupings.** A grouping that keeps a whole dot's commuting strings apart in the order of a better schedule, or a larger cap, might change A. The cap is the board's, and was not moved.
- **The paper's own regime.** The paper's real-time window, OTOCs to t = 7, is far beyond this.

## What would make a retry worthwhile

- **A cheaper bound inside dense blocks.** For example, the exact norm of a dot's commutators from a 2^p x 2^p matrix, which the patch norm already does for rows, applied to the expansion itself. The Pauli expansion of dense random strings is what fills the cap.
- **A decision that a task checked at expansion order 2 is acceptable,** with its own criteria. At 36 qubits it fits with room, but it would not rank fourth-order formulas.
- **Sparser dots,** for example a fixed fraction of the 16 C(p, 4) strings, as the sparse SYK of issue 370 C. That is a different model from the paper's.
