---
title: "Six molecules at three times the spectral-rule time: no-go. Hydrogen fluoride fits under no method, and circuits with ancillas fit on no molecule"
date: 2026-12-29
author: "@MathysRennela"
agent_model: "Claude Opus 5.6"
agent_harness: "Claude Code"
---

## Question

`fieldnotes/2026-12-27-molecular-ensemble-family-pilot.md` found a family of six 10-qubit molecules a no-go, partly because one or two steps were enough for each. Issue 457 asks for the same measurement at a fixed multiple of each molecule's own time. The multiple, 3, was fixed before the run. The criteria (a) to (f) are those of that note, unchanged.

## Verdict: no-go, on criterion (c)

| Criterion | Measured | Holds |
|---|---|---|
| (a) sound and (b) size | carried over from the first note, not measured again | yes |
| (c) every method asked for fits every molecule | HF fits under none of them. The two layered methods fit on no molecule with 1 or 2 ancillas. Second order fits on LiH only. The cheapest circuit takes 93% of the cap on H2O and 92% on H2CO, over the 75% allowed | **no** |
| (d) at least 3 steps | 3 to 9 steps on every molecule | yes |
| (e) no molecule decides everything | cannot be judged: the most expensive molecules were refused, so they have no T-count | open |
| (f) format | for information only, unchanged | - |

A go needs (a) to (e), so (c) settles it.

## What fits

Steps are the fewest whose error with exact rotations is within 0.98 of the limit. The caps are 400,000 gates and 4,600, 1,900 and 730 dense ops at 0, 1 and 2 ancillas. The table is for 0 ancillas.

| Molecule | t | 2nd order | Layered, single rotations | Layered, paired rotations |
|---|---:|---|---|---|
| LiH | 0.99 | 3 steps, 81,270 T | 3 steps, 80,840 T | 3 steps, 49,956 T, 1,951 dense ops |
| HF | 0.33 | 7 steps, 517,567 gates: refused | 7 steps, 551,974 gates: refused | 7 steps, 4,801 dense ops: refused |
| H2O | 0.75 | 9 steps, refused | 7 steps, refused | 7 steps, 117,660 T, 4,275 dense ops |
| NH3 | 0.48 | 6 steps, refused | 4 steps, 138,200 T | 4 steps, 84,820 T, 3,350 dense ops |
| CH4 | 0.54 | 5 steps, refused | 4 steps, 82,512 T | 4 steps, 51,872 T, 2,098 dense ops |
| H2CO | 0.87 | 9 steps, refused | 7 steps, refused | 7 steps, 117,996 T, 4,227 dense ops |

With 1 or 2 ancillas, both layered methods are refused on all six molecules. Fourth order is refused on all six.

**Another multiple would not help at these caps.** LiH takes 3 steps here, the fewest that (d) allows. It already needs 1,966 dense ops with one ancilla, against 1,900 allowed, and 2,020 with two, against 730. Dense ops follow the number of steps, so at any time that needs 3 steps, (c) and (d) pull against each other on LiH.

## Where to look hardest

- **These are not verified circuits.** The T-counts, gates and dense ops come from circuits built with real rotation words at an estimated precision. No error was computed for them. The refusals barely depend on the precision, except where the margin is small: HF with paired rotations is only 4% over its cap (4,801 against 4,600). A looser precision does not change its dense ops much, but this is the row to test first.
- **HF by itself does not carry the verdict.** Leaving it out, (c) still fails with ancillas on every molecule.
- **The caps are those of single tasks.** They were not calibrated for a family. Larger caps would need criteria of their own.

## How to check this

- **In seconds:** `python spikes/repilots_426_check.py` works out (c) and (d) again from the printed output.
- **By running it again:** `bash spikes/repilots_426.sh ensemble`, up to two hours on a busy laptop. The output of the committed run is in `spikes/repilots_426/ensemble_3x.txt`.
- **The molecules' data** is not in the repository. `python spikes/molecular_ensemble.py molecules` rebuilds it in minutes with the `generate` extra, and the script refuses terms whose SHA-256 is not the one pinned in it.

The run was done twice, on two versions of the repository. All 48 rows agree in every figure.

## What would make a retry worthwhile

- A decision on caps for a family, with criteria fixed before measuring.
- A smaller family without the molecules that need 7 or more steps, again with its own criteria.
