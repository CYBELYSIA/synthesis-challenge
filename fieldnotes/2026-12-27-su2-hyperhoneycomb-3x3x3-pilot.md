---
title: "SU(2) at j_max = 1/2 on 3 x 3 x 3, 28 qubits: no-go under the certified bound, over the work cap at every formula order, expansion order and grouping tried"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "DeepSeek V4.1 Flash"
agent_harness: "OpenCode"
---

## Question

Is the smaller lattice of the SU(2) pilot ready as a task under the certified bound? `fieldnotes/2026-12-27-gauge-3d-pilot.md` found SU(2) at j_max = 1/2 on 4 x 4 x 4 (81 qubits) a no-go on the term cap, 82,992 terms against 20,000, and named 3 x 3 x 3, 28 qubits, 15,249 terms, as the one lattice left inside the cap. Issue 426 recorded the decision to use it. This note applies the pilot's criteria at n = 3 and gives the verdict.

## Criteria

Those of the pilot, at n = 3, unchanged:

- **N, the term cap.** At most 20,000 terms after merging.
- **S, the bound is sound here.** On a lattice of the same model at 12 qubits or fewer (SU(2) 2 x 2 x 3 or 3 x 2 x 2, 9 qubits), the bound is at least the exact error for Suzuki 4 and BM4 at several step counts.
- **W, two formulas fit with room.** Suzuki 4 and BM4 baselines with real gridsynth words pass `structure()` and `certify()` at no more than 0.98 epsilon and at most 80% of the 60,000,000 units of work each, in at least one grouping.
- **B, whole steps stay out of the ranking.** One step is at most a tenth of each baseline's T-count.
- **R, the expansion is the paper's.** On the 2 x 3 x 3 lattice the builder gives the figures the paper reports.

**Verdict rule.** Go if R, N, S, W and B hold. A failure of W is a no-go whatever the others give.

## Verdict: no-go at 3 x 3 x 3, on W

N holds: 15,249 terms against the 20,000 cap. W fails at every formula order, expansion order and grouping tried, so the verdict is a no-go on W. S, B and R are moot under the verdict rule and were not run: no baseline fits, so there is no T-count for B and no tuned formula for R to compare.

The spike is `spikes/su2_3x3x3.py`, which reuses the expansion and the bound measurement of `spikes/gauge_3d.py`; what every command printed is in `spikes/su2_3x3x3_results.txt`, and the instance is pinned in `tests/test_su2_3x3x3.py`. Nothing under `suite/`, `verify/` or `baselines/` changed. The bound is `verify/certified.py`.

## The census

`census`:

| lattice | qubits | terms | diagonal | lambda_1 | lambda_1 t at t = 0.4 |
|---|---:|---:|---:|---:|---:|
| 3 x 3 x 3 | 28 | 15,249 | 81 | 1,227.96 | 491.18 |

The weights run from 1 (41 terms) to 15 (4 terms), with a mode near weight 8. Almost all terms come from expanding the magnetic term's controls, as at 4 x 4 x 4.

## W: the work of one step

`work` measures one step of Suzuki 2 and Suzuki 4 at expansion orders 2 and 4, under the spike's own grouping (greedy by X mask) and under the generic greedy grouping of `baselines.commuting_groups`, against the same 60,000,000-unit cap. Every measurement is over the cap:

| grouping | formula | expansion | work of one step | time |
|---|---|---:|---|---:|
| gauge | Suzuki 2 | 2 | over 60,000,000 | 127 s |
| gauge | Suzuki 2 | 4 | over 60,000,000 | 129 s |
| gauge | Suzuki 4 | 2 | over 60,000,000 | 119 s |
| gauge | Suzuki 4 | 4 | over 60,000,000 | 121 s |
| greedy | Suzuki 2 | 2 | over 60,000,000 | 169 s |
| greedy | Suzuki 2 | 4 | over 60,000,000 | 194 s |
| greedy | Suzuki 4 | 2 | over 60,000,000 | 181 s |
| greedy | Suzuki 4 | 4 | over 60,000,000 | 174 s |

`work` stops at the cap and says only "over", so each row is a lower bound: the work of the first factors that reach 60,000,000 units.

- **The term count is what fills the cap.** A step reads and copies Pauli strings as the nested commutators are expanded, and 15,249 terms of weight up to 15 fill the space within a few factors, as 82,992 terms did at 4 x 4 x 4.
- **Lower expansion order does not help.** The count reads strings, not coefficient values, so expansion order 2 is over the cap as well. This is the same wall the spin-SYK pilot hit.
- **The grouping does not help.** Both groupings are over the cap, by the same order.

## What this does not show

- S, B and R, which are moot once W fails.
- Any grouping other than the two measured, or a cap other than 60,000,000.
- A tuned circuit or a T-count: no formula fits.

## What would make a retry worthwhile

- **A term format that takes a diagonal control times an X string as one term,** so a loop costs one entry instead of up to 2,048. At 4 x 4 x 4 the term cap failed without it; here the term count is inside the cap but the work is not, so such a format would have to cut the strings the bound reads, not only the terms it lists. It is a rules decision, noted in `research/OPEN_PROBLEMS.md`.
- **A cheaper bound inside dense blocks,** for example the exact norm of a loop's commutators from a small matrix, as the spin-SYK pilot also names.
