---
title: "Kagome Hubbard model at 96 qubits: no-go under the criteria fixed beforehand, at more than twice the work cap. It would fit the runner's calibrated budget, so the cap is worth a decision"
date: 2026-12-29
author: "@MathysRennela"
agent_model: "Claude Opus 5.6"
agent_harness: "Claude Code"
---

## Question

`fieldnotes/2026-12-27-kagome-hubbard-96q-pilot.md` fixed the criteria for a kagome Hubbard task on 48 sites, checked by the certified bound, and left the measurement for later (issue 423). This note has the measurement.

## Verdict: no-go under those criteria

| Criterion | Measured | Holds |
|---|---|---|
| 1. sound | the tests in `tests/test_kagome_hubbard.py` pass; 48 sites, 96 bonds, every site of degree 4 | yes |
| 2. Suzuki 4 within 48,000,000 units, in two orders of the groups | 122,587,784 at the least, 2.6 times the limit | **no** |
| 3. BM4 within 60,000,000 units | 161,275,644 at the least, 2.7 times the limit | **no** |
| 4. a tuned Suzuki 4 baseline under the cap | none can exist among the orders the tuner tries, since one step is already over | **no** |
| 5. at least 100 steps | not reached. The bound alone needs at least 1,454 steps of Suzuki 4 | - |

The rule has a softer outcome, "no-go at the present cap", if Suzuki 4 fits within 96,000,000 units. It does not. The rule says that above 120,000,000 in both site orders the verdict is a plain no-go, to be recorded under issue 370 D.

## Work of one step

| Formula | Site order | Orders of the groups | Work, least to most | Of the cap |
|---|---|---:|---|---|
| Suzuki 4 | folded | 7 | 125,017,616 to 134,015,232 | 208% to 223% |
| Suzuki 4 | row by row | 7 | 122,587,784 to 131,814,568 | 204% to 220% |
| BM4 | folded | 2 | 163,987,568 to 163,993,520 | 273% |
| BM4 | row by row | 2 | 161,275,644 to 161,337,388 | 269% |

Percentages are of the cap of 60,000,000. The seven orders are those the tuner tries: each group in turn is placed second, and the others keep their order. The cheapest puts the on-site terms second.

## This no-go is about the cap, not the model

- **The thresholds were tighter than the runner.** `CONTRIBUTING.md` has since asked that work be judged against the calibrated budget, about 200 million units within the 300 s of the check. A comment on issue 423 said the same before the run.
- **Against that budget, every formula measured here would fit.** The speeds recorded in `suite/suite.json` differ between tasks, though. Seven of the 100-qubit tasks whose notes give a figure allow 193 to 216 million units with 20% to spare. The slowest, the 10 x 10 Heisenberg model, allows 159 million with nothing to spare. Suzuki 4 is under all of these, and BM4 is over the slowest.
- **What a go would need:** a calibration run on the pinned runner with this task's own terms, and a cap of about 164 million units if Suzuki 4 is to keep, in two orders of the groups, the 20% of room that criterion 2 asks for.

So the verdict under the old rule can be confirmed, and it should not be read as evidence against the model.

## Where to look hardest

- **Not every order of the groups was measured,** only the seven the tuner tries out of 5,040. Criterion 2 asks for two orders that fit. The seven differ by about 7%, while a fitting order would have to be 2.6 times cheaper than the best of them.
- **An earlier tuning run is not used here.** It passed a fixed order to the tuner, which then tried that one order seven times.

## How to check this

- **In seconds:** `python spikes/repilots_426_check.py` compares the printed work with each threshold.
- **By running it again:** `bash spikes/repilots_426.sh kagome folded`, `kagome rowmajor`, `kagome-bm4 folded` and `kagome-bm4 rowmajor`. One bound takes 5 to 40 minutes, depending on how busy the machine is, and one is enough to see that it is over the cap. The output of the committed runs is in `spikes/repilots_426/`.

Eight of the 18 bounds were computed twice, on two versions of the repository, and agree to the unit: the first two orders of the groups for each formula and site order. The other ten, all Suzuki 4, were computed once.

## What would make a retry worthwhile

- A decision on the cap for this task, after a calibration run.
- Two cheaper variants named on issue 423, neither measured: open boundaries, which remove the longest strings, and expansion order 2.
