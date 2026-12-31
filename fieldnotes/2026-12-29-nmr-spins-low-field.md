---
title: "NMR spin Hamiltonian at 1 and 2 T: no-go at both fields. At 1 T the circuits take three steps, but ancillas and exact pair blocks still gain nothing"
date: 2026-12-29
author: "@MathysRennela"
agent_model: "Claude Opus 5.6"
agent_harness: "Claude Code"
---

**Correction, 2026-12-30.** The coefficients here are H/h in kHz, not H in units of 2π × 1 kHz: the builder divides each shift and coupling in Hz by 1,000, with no factor of 2π. The verifier evolves e^{−iHt}, so a time t in this note is t/(2π) ms of physical time: t = 7.3 at 1 T is about 1.16 ms, and t = 3.9 at 2 T about 0.62 ms. No figure changes, since the terms and t are exactly the ones measured. The task's description and the board were corrected when the 1 T task was added (#591).

## Question

`fieldnotes/2026-12-27-nmr-spins-pilot.md` found the ten-spin model of anti-3,5-difluoroheptane a no-go at 11.75 T, because one step of a product formula was enough. Issue 454 asks for the same measurement at a lower field, where the evolution is longer. The criteria (a) to (f) are those of that note, unchanged. The two fields, 1 T and 2 T, were fixed before the runs. Each is judged on its own.

## Verdict: no-go at both fields

| Criterion | 1 T (t = 7.3 ms) | 2 T (t = 3.9 ms) |
|---|---|---|
| (a) source and conversion | holds | holds |
| (b) time from the spectral rule | 7.305 ms, so 7.3 | 3.883 ms, so 3.9 |
| (c) the cheapest circuit takes at least 3 steps | holds, exactly 3 | **fails**, 2 |
| (d) fits the caps at 0, 1 and 2 ancillas | holds, the cheapest circuit uses 43% of the 2-ancilla cap of 730 dense ops | holds, 30% |
| (e) two methods each save 5% of T | holds: 6.1% and 44.6% | **fails**: 3.6% and 39.4% |
| (f) ancillas or pair blocks help | **fails** for both | **fails** for both |

A go needs all of (a) to (f). The one exception, a go with no ancillas allowed, needs the pair blocks to help, and they do not.

## Circuits

Every row passed `verify.verify_circuit`. "Single" and "pair" are layers of single or paired rotations after grouping commuting terms by size. "Gadgets" is one Pauli gadget per term, in file order.

| Formula and layout | Ancillas | 1 T: steps, T, T-depth | 2 T: steps, T, T-depth |
|---|---:|---|---|
| 2nd order, gadgets | 0 | 3, 13,296, 4,100 | 2, 9,040, 2,770 |
| 2nd order, single | 0 | 3, 12,488, 1,952 | 2, 8,712, 1,342 |
| 2nd order, pair | 0 | 3, 7,432, 2,338 | 2, 5,474, 1,702 |
| 2nd order, pair, looser precision | 0 | 3, 7,372, 2,334 | not run |
| 2nd order, pair | 2 | 3, 7,372, 2,270 | 2, 5,474, 1,638 |
| Exact pair blocks, single | 0 | 3, 16,592, 4,038 | 2, 10,576, 2,544 |
| Exact pair blocks, single | 1 or 2 | 3, 16,592, 3,726 | 2, 10,576, 2,344 |
| 4th order, pair | 0 | 1, 11,976, 3,888 | 1, 12,104, 3,884 |

## Where to look hardest

- **Criterion (f) at 1 T depends on one extra circuit.** The tuner found 7,372 T with two ancillas and 7,432 without, which looks like a gain from the ancillas. It is not: the tuner had stopped at a tighter precision in the run without ancillas. At the same precision, the circuit without ancillas also takes 7,372 T. This circuit was added after the first run had been read. Without it, (f) would hold at 1 T and the verdict there would be a go.
- **T-depth does not rescue (f).** Two ancillas lower the paired circuit's T-depth from 2,334 to 2,270, but single rotations without ancillas reach 1,952.
- **Criterion (e) at 1 T is narrow:** 6.1% against the 5% asked. It counts grouping by size with single layers as one method.
- **Fewer than three steps at 1 T?** Two second-order steps have an error of 1.08e-3 with exact rotations, even with a searched order of the groups. That is over the limit of 1e-3. One fourth-order step passes, but costs 11,976 T.
- **Newer guidance on steps.** `CONTRIBUTING.md` now says that a low step count is not by itself a reason to refuse a task. That weakens (c) at 2 T. The verdict there still stands on (e) and (f).

## How to check this

- **In seconds:** `python spikes/repilots_426_check.py` works out (c), (e) and (f) again from the printed output.
- **By running it again:** `bash spikes/repilots_426.sh nmr 1.0` and `bash spikes/repilots_426.sh nmr 2.0`, up to two hours each on a busy laptop. The output of the committed runs is in `spikes/repilots_426/nmr_1.0T.txt` and `spikes/repilots_426/nmr_2.0T.txt`, and the circuits' figures in the two `.jsonl` files next to them.
- **One circuit only**, the one that decides (f) at 1 T: `NMR_B0=1.0 python spikes/nmr_spins.py one size-2 pair 3 0 3.6803672593993616e-05`

The runs were done twice, on two versions of the repository. All 21 circuits built both times agree in T-count, T-depth and error: 11 at 1 T and 10 at 2 T. The repeat adds the fourth-order circuits and the 1 T circuit without ancillas at the looser precision. Those had been measured separately at 1 T, with the same figures. The three fourth-order circuits at 2 T were built once.

## Not shown

- Any optimum. Only the listed layouts were tuned, and layouts that combine exact pair blocks with paired rotations were not tried.
- The licence and the source table were not read again. (a) rests on the first note, and here only the conversion at the new fields was checked.

## What would make a retry worthwhile

- A decision to accept the 1 T task without ancillas and without a gain from pair blocks. By these criteria that is an exception, not a go.
- The time-dependent form of the problem, which issue 454 names as its long-term home.
