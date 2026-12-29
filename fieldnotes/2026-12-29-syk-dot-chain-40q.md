---
title: "Spin-SYK dot chain at 40 qubits, checked at expansion order 2: no-go. Fourth-order formulas exceed the term cap and second order exceeds the work cap"
date: 2026-12-29
author: "@MathysRennela"
agent_model: "Claude Opus 5.6"
agent_harness: "Claude Code"
---

## Question

`fieldnotes/2026-12-27-syk-dot-chain-pilot.md` found the spin-SYK dot chain a no-go at 36 and 40 qubits when the bound is expanded to order 4. Issue 456 asks about expansion order 2, which is cheaper to check. This note settles the 40-qubit size only, 5 dots of 8 qubits at t = 0.4.

**36 qubits is not judged here.** It fits the work cap at expansion order 2, but it needs criteria of its own first.

## Verdict: no-go at 40 qubits

**No criteria were fixed for expansion order 2 before the run.** The verdict uses criterion A of the first note: two different formulas must fit within 60,000,000 units of work and 20,000 rotations a step. Neither cap depends on the expansion order.

| Formula | Rotations a step, by halves | Rotations a step, greedy | Work at expansion order 2 | Fits |
|---|---:|---:|---|---|
| Suzuki 2 | 11,204 | 11,207 | 182,881,420 by halves, 223,272,660 greedy | **no**, over the work cap |
| Suzuki 4 | 55,860 | 55,727 | not reached | **no**, over the term cap |
| BM4 | 67,024 | 66,527 | not reached | **no**, over the term cap |

So no formula fits, and two were asked for. The first note had left one case open, Suzuki 2 by halves, because it had not finished. It is now measured.

## Where to look hardest

- **A larger work cap would not be enough.** `CONTRIBUTING.md` now advises judging work against the calibrated budget, about 200 million units, rather than 60 million. Suzuki 2 by halves, at 183 million, would then fit with less than 10% to spare, and the greedy grouping, at 223 million, would not. Even so, criterion A would still fail, because both fourth-order formulas need almost three times the rotations a step that the verifier allows.
- **A different criterion could change the verdict.** If a task that only ranks second-order formulas were acceptable, the term cap would no longer decide it.

## How to check this

- **In seconds:** `python spikes/repilots_426_check.py` reads both caps' figures from the printed output.
- **By running it again:** `bash spikes/repilots_426.sh syk85`, about an hour on a busy laptop. The output of the committed run is in `spikes/repilots_426/syk_8x5.txt`.

The run was done twice. The rotations a step agree. The first run stopped both bounds at the cap of 60,000,000, so the two work figures come from the repeat alone, which had a cap of 240,000,000.

## What would make a retry worthwhile

- A cheaper bound for dense blocks, as the first note describes.
- A higher limit on rotations a step, or a decision that second-order formulas alone make a task.
