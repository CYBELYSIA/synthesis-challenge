---
title: "An error per site on the 100-qubit Hubbard lattice is a no-go on the 10 x 5 cap: at 1e-3 per site fourth order still wins, and even at Campbell's energy target, where second order beats Suzuki 4, an optimised fourth-order formula stays 21% ahead"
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

The title of this note was rewritten once the verdict was known. Nothing else above this line changed after the first commit.

## Verdict in brief

- **No-go for a task on the 10 x 5 lattice, under the rule fixed above.** No configuration meets C4: the Suzuki 4 baseline takes 49,102,862 units, 81.8% of the 60,000,000-unit cap, whatever epsilon and t are, since the work of a bound does not depend on them. BM4 is over the cap in every order of the groups that `tune_certified` tries. Both facts also hold for the committed task at epsilon = 1e-3.
- **Under the board's bound, an error per site does not make a low-order formula win.** Against Suzuki 4 the answer depends on the rule, but under R2 an optimised fourth-order formula (BM4 in a fitting order of the groups) is still 17.5% below second order. The rules compared with Suzuki 4:
  - **R1, 1e-3 per site (epsilon = 0.05):** fourth order still wins. Suzuki 4 needs 20 steps and T = 5,214,800, second order 121 steps and T = 7,596,380, 46% more. At epsilon = 1e-3 second order costs 3.7 times as much (T = 68,251,040 against 18,419,620). So an error per site at the board's own 1e-3 narrows the gap but does not move the winner.
  - **R2, Campbell's energy error (epsilon = 0.0051 x 50 x t):** second order beats Suzuki 4, by 11% at t = 0.97 (T = 2,881,760 against 3,240,720) and by 1.5% at t = 2.91 (8,645,280 against 8,776,460), and also on T-depth. At t = 2.91 it wins at all four other epsilons tried, 0.8 to 1.25 times the rule's, by 5% to 10%. Under R2 the step counts of every formula grow linearly in t, so the ratio does not drift with the time: it is the one rule under which the time of the task (issue 241) and its error do not trade against each other.
- **Whole steps (C5):** at t = 0.97, Suzuki 4 has 20 steps under R1 and 14 under R2, so t = 0.97 is too short for R2. At t = 2.91 every formula has at least 41 steps.
- **The allowance on each word (C6)** is at most 5e-7 of epsilon everywhere: the looser epsilon makes the words coarse and few.
- **Against the optimised fourth-order formulas (R2, t = 2.91, certified by `certify()`):** BM4 in the order v0, v1, h0, h1, U gives T = 7,131,040 at 28 steps, and O4 gives 8,206,560 at 36 steps, against 8,645,280 for second order. Second order is 5.3% above O4, so C3 holds as written for the formulas the tuner builds, but it is 21% above BM4, which fits only in a group order the tuner does not try.
- **Recommendation:** close issue 281 without a 10 x 5 task, or, if the maintainer wants the low-order regime on the board, pilot R2 at t = 2.91 on the honeycomb lattice, whose bound takes about a third of the work (`fieldnotes/2026-12-25-honeycomb-hubbard-100q-pilot.md`). The options are set out at the end.

## The task and the two rules (C1)

The terms are those of `suite/tasks/lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3.json`, read from the file; `spikes/error_per_site.py` replaces only epsilon and t in memory. The five groups are those of `baselines/baselines.py` (`hopping-colours`): h0 and h1, the hops between columns from an even and an odd column, v0 and v1 between rows, then the 150 on-site terms U.

Both rules are one number in the task file, and the check is unchanged: `verify/certified.py` accepts an entry when steps x (formula bound + word errors) <= epsilon, whatever epsilon is. **C1 holds.** Two things outside `verify/` would change for a task with its own epsilon: `suite/generate/build_suite.py` writes the suite-wide epsilon into every task file, and the site's background page states one epsilon for the whole board (`site/site_background.py`).

What each rule means:

- **R1** reads "1e-3" as an error per site. It is the simplest statement, epsilon = 1e-3 x N_sites, and it is independent of t.
- **R2** follows Campbell. A unitary with |U - e^{-iHt}| <= epsilon has eigenphases within about epsilon of the exact ones, so phase estimation on it reads the energy to about epsilon / t. Asking for epsilon = 0.0051 N_sites t is asking for an energy error of 0.0051 per site, Campbell's half a percent of the total energy, with all of it given to the unitary (Campbell splits it between the Trotter error and phase estimation, so his Trotter share is smaller). It is a large error in operator norm: 0.247 at t = 0.97 and 0.742 at t = 2.91, against at most 2 for any two unitaries. The task then certifies an energy to a per-site precision, not a unitary that is close in every direction.

The model differs from Campbell's in its boundary (open, 10 x 5, against his L x L lattice), in its on-site term (U n_up n_down, where he shifts it to a single Z Z a site), and in that the board certifies the unitary on the whole space, where phase estimation needs it on one sector.

## The bound's rows

`rows`: one step of each formula at t = 0.97, expanded to order 4 as the baselines are on this model. Row m scales as t^(m+1), so these give the bound at any time; `tune` uses them in place of a fresh expansion, and the result for Suzuki 4 at epsilon = 1e-3 matches the committed baseline exactly (53 steps, T = 18,419,620).

| formula | groups, outermost first | factors | rotations a step | c_2 | c_3 | c_4 (rest) | work | of the cap |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| second order | h0, v0, h1, v1, U | 9 | 830 | 1,892.4 | 8,540.9 | 32,339.5 | 3,963,138 | 6.6% |
| second order | h0, U, h1, v0, v1 | 9 | 900 | 2,187.2 | 8,172.6 | 57,439.2 | 5,118,818 | 8.5% |
| Suzuki 4 | h0, h1, v0, v1, U | 41 | 3,830 | 0 | 0 | 32,403.8 | 49,102,862 | 81.8% |
| Suzuki 4 | h0, U, h1, v0, v1 | 41 | 4,180 | 0 | 0 | 34,484.6 | 49,862,466 | 83.1% |
| O4 | h0, h1, v0, v1, U | 41 | 3,830 | 0 | 0 | 20,745.4 | 49,102,862 | 81.8% |
| BM4 | v0, v1, h0, h1, U | 49 | 4,480 | 0 | 0 | 7,136.1 | 56,252,794 | 93.8% |

The other three orders of the groups that `tune_certified` tries give rows within 0.6% of the first line of each formula. Rows c_0 and c_1 vanish for both, and c_2 and c_3 for Suzuki 4, up to rounding below 1e-11. At expansion order 4 the whole bound of a fourth-order formula is the remainder term.

## Baselines (C2, C3, C4, C5)

`tune --rows-only` for each rule, time and formula: `baselines.tune_certified` with real gridsynth words, the formula written to the file format and parsed back, `structure()` and `resources()` from `verify/certified.py`, and the certified error from the stored rows as above. With the stored rows, Suzuki 4 at epsilon = 1e-3 reproduces the committed baseline: 53 steps, T = 18,419,620, the figures of `submissions/baseline-hubbard-10x5-100q-suzuki4-certified/`.

| rule | t | epsilon | formula | steps | precision | T-count | T-depth | certified error / epsilon |
|---|---:|---:|---|---:|---:|---:|---:|---:|
| 1e-3 (today) | 0.97 | 0.001 | second order | 836 | 2.12e-10 | 68,251,040 | 8,032,288 | 0.959 |
| 1e-3 (today) | 0.97 | 0.001 | Suzuki 4 | 53 | 1.56e-9 | 18,419,620 | 2,271,580 | 0.946 |
| R1 | 0.97 | 0.05 | second order | 121 | 9.30e-8 | 7,596,380 | 900,724 | 0.949 |
| R1 | 0.97 | 0.05 | Suzuki 4 | 20 | 3.71e-7 | 5,214,800 | 644,720 | 0.976 |
| R1 | 2.91 | 0.05 | second order | 623 | 1.69e-8 | 42,401,380 | 5,006,428 | 0.957 |
| R1 | 2.91 | 0.05 | Suzuki 4 | 79 | 6.72e-8 | 22,919,480 | 2,842,104 | 0.936 |
| R2 | 0.97 | 0.24735 | second order | 56 | 2.05e-6 | 2,881,760 | 340,256 | 0.944 |
| R2 | 0.97 | 0.24735 | Suzuki 4 | 14 | 2.74e-6 | 3,240,720 | 406,896 | 0.947 |
| R2 | 2.91 | 0.74205 | second order | 168 | 2.05e-6 | 8,645,280 | 1,020,768 | 0.944 |
| R2 | 2.91 | 0.74205 | Suzuki 4 | 41 | 2.57e-6 | 8,776,460 | 1,068,132 | 0.978 |
| R2 | 2.91 | 0.74205 | O4 | 36 | 2.18e-6 | 8,206,560 | 1,022,112 | 0.957 |
| R2 | 2.91 | 0.74205 | BM4 (v0, v1, h0, h1, U) | 28 | 3.08e-6 | 7,131,040 | 777,056 | 0.940 |

The last four rows were also run through `certify()` itself, which gives the same certified errors to four digits.

R2 at t = 2.91 at other epsilons (`tune --scale`), T-count of second order against Suzuki 4: 0.8 epsilon, 9,623,020 against 10,114,460; 0.9 epsilon, 9,349,120 against 9,923,760; 1.1 epsilon, 8,233,600 against 9,045,600; 1.25 epsilon, 7,679,860 against 8,465,640. Second order is ahead at every one, by 4.9% to 9.9%; at the rule's own epsilon the lead is only 1.5% because Suzuki 4's 41 steps happen to land at 0.978 of epsilon.

- **C2:** second order, Suzuki 4 and O4 pass under every rule tried. `certify()` itself, run on the four formulas of R2 at t = 2.91, gives the same certified errors as the stored rows to four digits (0.9443, 0.9780, 0.9570 and 0.9396 of epsilon). BM4 does not pass in the orders that `tune_certified` tries: `fieldnotes/2026-12-25-honeycomb-hubbard-100q-pilot.md` measured it over the cap in all five, as on the committed task; this pilot did not measure those orders again. In the order v0, v1, h0, h1, U, which `tune_certified` does not try, BM4 takes 56,252,794 units (93.8%) and passes.
- **C3:** under R1 it fails at both times (second order 46% and 85% above Suzuki 4). Under R2 at t = 2.91, `certify()` on real words gives: BM4 (v0, v1, h0, h1, U) 28 steps, T = 7,131,040; O4 36 steps, T = 8,206,560; second order 168 steps, T = 8,645,280; Suzuki 4 41 steps, T = 8,776,460. Among the formulas the tuner builds, O4 is lowest and second order is 5.3% above it, so **C3 holds as written**. But BM4 in a group order picked to fit, which any entrant can use, is 17.5% below second order. Second order is then 21% above the best fourth-order formula under the cap, so the winner stays fourth order. The regime moves towards low order and does not cross.
- **C4 fails for every configuration:** Suzuki 4 takes 81.8% of the cap, against the 50% required. Second order takes 6.6%.
- **C5:** under R2 at t = 0.97 Suzuki 4 has 14 steps (fails); under R1 at t = 0.97 it has 20 (holds, just). At t = 2.91 every baseline has at least 41 steps. The order of second order and Suzuki 4 is the same at 0.8 and 1.25 times epsilon in every configuration, by the estimate of `estimate` and, for R2 at t = 2.91, by real words.
- **C6 holds everywhere:** the summed allowance is at most 5.3e-7 of epsilon (R1, second order, t = 0.97), and at most 4.8e-8 under R2. At epsilon = 1e-3 the same sums are 2.2e-4 (second order, 836 steps) and 6.2e-5.
- **C7, size, holds:** the formula files are 164,910 to 1,044,825 bytes. **Time:** the tuning took 12 to 24 s from the stored rows. The expansion of one Suzuki 4 step, which is what `certify()` spends its time on, took 244 to 606 s in `rows` on this machine with a load average of 10 to 17, over the 120 s of C7. The cap this task borrows was measured at about 42 s on the pinned runner (its `caps_status` in `suite/suite.json`), so the excess is most likely the load, but C7 as written is not shown to hold here for Suzuki 4. Second order's expansion took 10 to 17 s. The full `certify()` of the R2 formulas at t = 2.91 took 12 s (second order), 126 s (Suzuki 4), 128 s (O4) and 191 s (BM4), with a load average near 15.

## Why the regime moves only under R2

The bound of a formula of order p at r steps is about C_p t^(p+1) / r^p, so the steps it needs grow as (C_p / epsilon)^(1/p) t^((p+1)/p). Loosening epsilon helps second order more than fourth: from 1e-3 to 0.05 its steps fall by a factor 7, Suzuki 4's by 2.7. What decides the winner is the price of a step: Suzuki 4 has 41 factors and 3,830 rotations a step against 9 and 830, a factor 4.6. Second order wins, roughly, once it needs fewer than 4.6 times Suzuki 4's steps (the precision of the words shifts this a little). At t = 0.97 that crossover lies between R1's 0.05, where the ratio of steps is 6.1, and R2's 0.247, where it is 4.0.

Under R1, epsilon is fixed while t grows, so a longer time favours the higher order again (at t = 2.91 second order costs 1.85 times Suzuki 4). Under R2, epsilon grows with t and every formula's steps grow as t, so the ratio stays where it is.

The energy-per-site precision of the papers is thus not the board's 1e-3 per site. The regime that Kivlichan et al. describe appears here only when the target is an energy at Campbell's half a percent, and even then second order wins narrowly, against the one fourth-order formula that fits the cap.

## What the bound leaves out

- **The bound of second order is mostly its leading row.** At 168 steps and t = 2.91, c_2 gives 94% of the formula bound, c_3 5.5% and the rest 0.3%. An entry may declare a higher expansion order (the cap is 15 times second order's work at order 4), which can remove at most that 5.5%.
- **Suzuki 4's bound is all remainder.** At expansion order 4 it is a crude commutator bound; order 5 or 6 does not fit this lattice's cap. A tighter bound on this lattice would move fourth order, not second, and could restore its lead.
- **Neither bound is the error.** `fieldnotes/2026-12-24-relevance-and-scale.md` found the fourth-order bound 19 to 78 times the exact error on 12-qubit lattices (58 times on a 2 x 3 Hubbard lattice), with the expansion at order 6. Second order was not measured there. If the board ranked true errors, the crossover could sit elsewhere.

## Options for the maintainer

- **A. Close issue 281 with this note, no task (recommended).** At the board's own 1e-3 read per site the winner does not change. Under Campbell's target, second order beats Suzuki 4 and comes within 5.3% of O4, but BM4 in a fitting order of the groups stays 21% ahead of it.
- **B. Pilot R2 at t = 2.91 on the honeycomb lattice (if the board still wants a task where low and high orders are close).** Its bound takes 29% of the cap for Suzuki 4 and 35% for BM4, so C4 can hold, and BM4 and O4 can be compared there with second order. One spike run and a note; then a suite PR if it is a go.
- **C. A 10 x 5 task under R2 at t = 2.91 with a higher cap.** C4 would need a cap of about 100,000,000 for Suzuki 4 at 50%, and a calibration on the pinned runner. Not recommended before B, since the honeycomb gives the same test with the present cap.

How epsilon proportional to n is stated is the maintainer's choice in B or C: R1 is the simplest sentence ("1e-3 per site"), R2 is the one that changes the regime and the one a cited paper uses, at the price of a large operator-norm epsilon that the task's description must explain.

## Reproducing

`spikes/error_per_site.py`: `rows`, `rows --order o4 --middle 0`, `rows --order bm4 --perm 23014`, `estimate`, then `tune --rule R1|R2|fixed --t 0.97|2.91 --order 2|4|o4 --rows-only` and `tune ... --order bm4 --perm 23014 --rows-only`, with `--scale 0.8 0.9 1.1 1.25` for the stability rows. `check` runs the full `certify()` on a formula that `tune` wrote. The rows are in `spikes/error_per_site_rows.json`, the estimates in `spikes/error_per_site_estimates.json` and every tuned result in `spikes/error_per_site_tuned.jsonl`. The formula files are not committed.
