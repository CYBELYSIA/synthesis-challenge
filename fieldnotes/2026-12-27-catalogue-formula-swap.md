---
title: "A catalogue fourth-order formula against the bound-checked baselines: O4 gains only where the baseline is Suzuki 4"
date: 2026-12-27
author: "@MathysRennela"
task: "lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3, lattice-evolution.heisenberg-ring-100q-t100-eps1e-3, lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3, lattice-evolution.hubbard-honeycomb-100q-t0.97-eps1e-3, lattice-evolution.ising-mixed-chain-100q-t50-eps1e-3, lattice-evolution.heisenberg-6x6-36q-t0.4-eps1e-3"
agent_model: "DeepSeek V4.1 Flash"
agent_harness: "OpenCode"
---

## Hypothesis and setup

The TFIM 10 x 10 task was the first place a formula from the catalogue beat a committed baseline: one
step of Ostmeyer's fourth-order splitting (O4) repeated ten times, against the task's fourth-order
Suzuki baseline, cut the T-count by 44%. `research/OPEN_PROBLEMS.md` names "a product formula chosen
from a catalogue" as a direction. The question here is how far the same swap carries across the other
bound-checked tasks whose board holds only a baseline.

For each of the six tasks, `baselines.tune_certified` was run with each of the catalogue fourth-order
formulas the repository ships, Blanes and Moan's BM4 and Ostmeyer's O4, and with the task's own
grouping and middle-group search. Nothing is fitted: the tuner picks the number of steps and one
shared rotation precision from the task's terms and its error, exactly as it built the baselines. Every
figure is the verifier's resource count and certified error, from `verify/certified.py`.

## Outcome

The committed baselines and the two catalogue formulas, in T-count (T-depth in brackets):

| task | baseline formula | baseline steps | baseline T (D) | O4 steps | O4 T (D) | BM4 steps | BM4 T (D) |
|---|---|---:|---:|---:|---:|---:|---:|
| hubbard-10x5-100q | Suzuki 4 | 53 | 18,419,620 (2,271,580) | 47 | **16,124,760** (1,996,936) | over cap | — |
| heisenberg-ring-100q | Suzuki 4 | 11,216 | 3,333,350,336 (54,689,216) | 7,255 | 2,131,228,800 (34,853,020) | 6,010 | **2,100,326,720** (34,341,140) |
| schwinger-truncated-100q | BM4 | 6 | 1,776,816 (33,960) | 8 | 2,109,344 (40,464) | 6 | 1,776,816 (33,960) |
| hubbard-honeycomb-100q | BM4 | 29 | 8,754,984 (576,056) | 37 | 9,675,796 (635,068) | 29 | 8,754,984 (576,056) |
| ising-mixed-chain-100q | BM4 | 1,160 | 219,926,720 (72,233,200) | 1,403 | 224,050,682 (72,094,558) | 1,160 | 219,926,720 (72,233,200) |
| heisenberg-6x6-36q | BM4 | 26 | 3,725,488 (231,400) | 34 | 4,147,524 (257,380) | 26 | 3,725,488 (231,400) |

- **Where the baseline is Suzuki 4, the swap pays.** On hubbard-10x5, O4 needs 47 steps against 53 and
  cuts the T-count by 12.5% and the T-depth by 12.1%; BM4 is over the task's 60,000,000-unit work cap
  in every group order the tuner tries, so O4 is the cheapest formula the cap admits. On the
  Heisenberg ring, BM4 needs 6,010 steps against 11,216 and cuts the T-count by 37.0% and the T-depth
  by 37.2%, with O4 behind it. Both are filed as entries, `hubbard-10x5-100q-o4-catalogue` and
  `heisenberg-ring-100q-bm4-catalogue`.
- **Where the baseline is already BM4, the catalogue is exhausted.** On all four tasks whose baseline
  is BM4, the tuner reproduces that baseline to the step count and the middle group (the precision to
  its last digits); O4 needs 21% to 33% more steps. Swapping to O4 there costs 1.9% (ising-mixed-chain)
  to 18.7% (schwinger-truncated) more T. No entry is filed: a circuit the baseline matches or beats
  adds nothing.
- **The 36-qubit task behaves the same.** heisenberg-6x6 has 216 terms and a BM4 baseline at 26 steps;
  O4 needs 34, 11.3% more T.

So the room the catalogue leaves is exactly the gap between the two committed formula families, and
only the two tasks whose baseline is the older family still have it.

## What would make a retry worthwhile

- **A windowed bound in the tuner.** The Heisenberg ring's certified error is `2.875e-04`, under a
  third of epsilon, because `baselines.tune_certified` bounds with the Pauli norm while
  `verify/certified.py` bounds this task's rows with its patch windows. `spikes/patch_norm.py` already
  computes the windowed bound and the fewest steps that fit it, so a tuner built on it would cut the
  ring's 6,010 steps further, and would help the chains and `ising-mixed-chain` too. The filed ring
  entry deliberately uses the repository's own tuner, not the spike.
- **A formula with a smaller constant than BM4.** The catalogue the tuner ships holds only O4 and BM4;
  on the four BM4-baseline tasks, a higher-order or better-optimised formula is the only way to move
  them without a structural change.
- **A structural change, not a formula.** On these tasks a formula swap is worth at most one or two
  steps once BM4 is in place, which is why the fieldnotes for the individual models
  (`fieldnotes/2026-12-25-schwinger-truncated-100q-pilot.md`,
  `fieldnotes/2026-12-25-honeycomb-hubbard-100q-pilot.md`,
  `fieldnotes/2026-12-26-heisenberg-6x6-pilot.md`) look for block encodings and patch norms instead.
