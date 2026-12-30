---
title: "Liquid-state NMR spin Hamiltonian, ten spins of anti-3,5-difluoroheptane: pilot"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

**Correction, 2026-12-30.** The coefficients here are H/h in kHz, not H in units of 2π × 1 kHz: the builder divides each shift and coupling in Hz by 1,000, with no factor of 2π. The verifier evolves e^{−iHt}, so a time t in this note is t/(2π) ms of physical time: t = 0.7 at 11.75 T is about 0.11 ms. No figure changes, since the terms and t are exactly the ones measured. The task's description and the board were corrected when the 1 T task was added (#591).

## Question

Is a liquid-state NMR spin Hamiltonian of a real molecule ready to be proposed as a scored task checked by exact simulation? The candidate is item 5 of the 2026 arXiv scan kept in `synthesis-challenge-archive/arxiv-2026-scan/report.md`, which the maintainer approved for a pilot. It is the ten-spin model that Burov and Javerzac (arXiv:2612.24107, Sec. III.2) cut from their 16-spin model of anti-3,5-difluoroheptane at 11.75 T. Stadler et al. (arXiv:2609.17102) and Burov and Javerzac (arXiv:2608.20250) are the other sources of the scan's item. Neither has a molecule of at most 12 spins with a coupling table, so they are cited for context only.

The bar is that of issue 370: the instance is sound, sourced, licensed and reproducible; whole-step rounding stays out of the ranking; the baselines fit the caps with room; and it fits in 12 qubits with its ancillas. "The baselines rank nothing new" is not a reason for a no-go. It is reported as information.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before any code is written and before the spectrum, a step count or a circuit is computed. It does not change afterwards.

**Known by then,** from reading the paper only: Table S1 of its Supplemental Material lists the shifts in ppm and the 34 nonzero couplings in Hz of the 16 spins, numbered as in SPINACH. The ten spins are the two fluorines and the eight protons coupled to them (atoms 8 to 13 and 17 to 20). Their offsets span about 1.52 kHz at 11.75 T and the couplings 1.2 to 50 Hz. The paper is CC BY 4.0 on arXiv.

### The instance

- **Spins and qubits:** the ten spins of Sec. III.2 in increasing SPINACH atom number, 8, 9, 10, 11, 12, 13, 17, 18, 19, 20, on qubits 0 to 9. Atoms 10 and 18 are the fluorines.
- **Hamiltonian:** Eq. (1) of the paper. H = 2π Σ ν_i I_i^z + 2π Σ_homo J_ij **I**_i·**I**_j + 2π Σ_hetero J_ij I_i^z I_j^z, with every coupling of Table S1 between two of the ten spins. Homonuclear couplings are kept in full, unlike the paper's reduced ten-spin model, which drops the flip-flops of the weak proton couplings. The paper calls this "the exact ten-spin signal with all couplings".
- **Offsets:** each isotope in its own rotating frame. Fluorine is on resonance, so both fluorine offsets are 0 because the two are isochronous. The proton frame sits at the mean shift of the eight protons, and ν_i = (δ_i − δ̄_H) × γ_H B₀ / 2π, with B₀ = 11.75 T and γ_p / 2π = 42.577478518 MHz/T (CODATA 2018). The choice of frame changes H by a multiple of a conserved total I^z. It is pinned because the error norm sees it.
- **Units:** I = σ/2, and H is written in units of 2π × 1 kHz, so t is in milliseconds. Coefficients are rounded to 9 decimals.
- **Time and error:** t from the spectral rule, π / (λ_max − λ_min) over all 1,024 states, to two significant figures; epsilon = 1e-3, uncontrolled.
- **Caps:** at most 2 ancillas (12 qubits in all) and 400,000 gates. Dense-op caps are taken from the 10-qubit molecular tasks, as in `fieldnotes/2026-12-26-beh2-10q-pilot.md`: 5,800 / 2,300 / 1,100 for 0 / 1 / 2 ancillas (the older tasks) and 4,600 / 1,900 / 730 (N₂).

The instance and the time are not moved after measuring. If a longer time would help, that is reported as a follow-up and decides nothing.

### Criteria

- **(a) Sourced, licensed, reproducible.** Every shift and coupling is read from Table S1 of arXiv:2612.24107, under CC BY 4.0. The licence of SPINACH, whose example the table follows, is checked at the source and reported. The conversion is checked against two figures the paper states: the outer CH₂ pairs have the coupling ratio α = |J / Δν| = 0.505, and every other coupled proton pair with unequal offsets has α ≤ 0.0237. The largest proton offset difference among the ten spins is close to the 1.52 kHz the paper states for the molecule. A failed check is a no-go.
- **(b) Time.** The spectral rule gives the time, and the time is reported in milliseconds.
- **(c) Steps.** The verified circuit with the lowest T-count takes at least 3 steps. A step is the whole unit the formula repeats. Circuits with individually fitted angles do not count. It is also reported whether one more step reverses any two circuits that differ by more than 5%. That report cannot rescue a failure.
- **(d) Fit.** At 0, 1 and 2 ancillas, at least one tuned circuit declared `general` fits within 400,000 gates and the dense-op caps above. The room left is reported.
- **(e) Levers.** From the best tuned circuit with terms grouped into commuting groups, each term as its own Pauli gadget, in file order, at least two distinct methods each lower the lowest verified T-count by at least 5%. At least one of them does so at an unchanged step count.
- **(f) Pair blocks or ancillas.** At least one verified circuit is on the frontier of T-count and T-depth with a T-count or a T-depth below that of every circuit without the feature. The feature is either ancillas, or blocks that evolve each strongly coupled homonuclear pair exactly (two-qubit blocks, as in the paper's exact-pair steps). Otherwise the note says which feature is idle, and recommends a cap of 0 if it is the ancillas.

**Verdict rule.** A go needs (a) to (e), and (f). If (f) fails only on ancillas while pair blocks pass, the verdict is a go with a recommended ancilla cap of 0. Every circuit reported passes `verify.verify_circuit`, and anything else is labelled an estimate.

**What is compared:** second and fourth order; groups in file order and from the largest term down; term-by-term gadgets and one Clifford for each group with layers of single or paired rotations; exact pair blocks; 0, 1 and 2 ancillas.

The section above is unchanged since that commit. Everything below was written after the measurements.

## Verdict: no-go at the spectral rule's time, on criterion (c); (e) and (f) also fail as measured

| criterion | measured | holds |
|---|---|---|
| (a) sourced, licensed, reproducible | Table S1 of arXiv:2612.24107 (CC BY 4.0) matches the SPINACH example `examples/extremes/difluoroheptane.m` value for value (MIT licence, read at commit eabc74b of github.com/IlyaKuprov/Spinach). The outer CH₂ ratio is α = 0.5046 against the paper's 0.505. The other coupled proton pairs among the ten spins have α ≤ 0.0070, under the paper's bound of 0.0237, which also covers the methyl pairs. The largest proton offset difference is 1,524.1 Hz against the paper's 1.52 kHz | yes |
| (b) time | spread 4.512330 in units of 2π kHz, so π / spread = 0.69622 ms and t = 0.7 ms | yes |
| (c) steps | the cheapest verified circuit takes **1 step**, and so does every circuit that ranks well | **no** |
| (d) fit | at most 204 dense ops and 14,896 gates, against caps of 4,600 / 1,900 / 730 and 400,000 | yes, with over 70% room |
| (e) levers | from 5,012 T (file order, gadgets), paired rotations take 38% off at an unchanged step. No second method tried lowers the T-count by 5% | **no**, one lever of two |
| (f) pair blocks or ancillas | exact pair blocks cost 7% more T than plain groups at the same single step. Two ancillas lower the T-depth of the paired circuit from 950 to 890 at an equal T-count, but the circuit with single rotations and no ancillas has a T-depth of 740 | **no** |

The script is `spikes/nmr_spins.py`, with its verified circuits in `spikes/nmr_spins_results.txt` and the census and time scan in `spikes/nmr_spins_census.txt`. It reuses the formulas, layouts and tuner of `spikes/beh2_task.py`, and adds exact blocks for the two outer CH₂ pairs. Those blocks were checked against a dense exponential, with errors under 1e-15. Nothing under `suite/`, `verify/`, `baselines/`, `site/` or `submissions/` changed.

## The instance as built

- **54 terms:** 8 proton offsets (the fluorine offsets are 0), 12 homonuclear pairs (11 proton pairs and the F–F pair) with XX, YY and ZZ each, and 10 F–H I^zI^z couplings. The SHA-256 of the term list is `d915bf244a6b65e49cfaee6dbe870f79687d953aa4cc52c721d30216631fd835`.
- **Offsets:** at 11.75 T with the protons about their mean shift: −408.2, −379.6, −328.1 and +1,115.9 Hz. λ₁ = 2.376 and λ₁ t = 1.66.
- **One discrepancy, which changes no verdict:** the SPINACH example sets `sys.magnet = 11.7464` T, the field of a 500 MHz magnet, and the paper rounds it to 11.75 T. The criteria pinned 11.75 T, and it was kept. A suite entry would take 11.7464 T, which moves every offset by 0.03%.

## Verified circuits

Every circuit below passed `verify.verify_circuit` on the task as `task()` in the script defines it. The precision is one shared gridsynth tolerance, set by hand, not tuned.

| formula | layout | steps | ancillas | T-count | T-depth | error | dense ops |
|---|---|---:|---:|---:|---:|---:|---:|
| 2nd order, size | pair | 1 | 2 | 3,124 | 890 | 4.96e-4 | 125 |
| 2nd order, size | pair | 1 | 0 | 3,124 | 950 | 4.98e-4 | 125 |
| 2nd order, file | gadgets | 1 | 0 | 5,012 | 1,498 | 6.70e-4 | 204 |
| 2nd order, size | single | 1 | 0 or 2 | 5,044 | 740 | 5.52e-4 | 143 |
| 2nd order, size | pair | 2 | 0 | 5,204 | 1,616 | 7.52e-4 | 220 |
| 2nd order, exact pair blocks | single | 1 | 0 | 5,420 | 1,262 | 6.37e-4 | 176 |

With exact rotations, one second-order step has an error of 4.76e-4 under every grouping tried, file order, largest term first and exact pair blocks alike. One fourth-order step has 3.2e-6, at about four times the rotations.

## Why one step is all it takes

- **The rule's time is set by the offsets, and the couplings barely act within it.** The spread of H is dominated by the proton offsets, about 1.5 kHz across, while the couplings are 1.2 to 50 Hz. At t = 0.7 ms the strongest coupling turns by J t = 0.035 cycles. Product-formula error comes from commutators of offsets with couplings, and it stays small.
- **So the strong-coupling structure that motivated the candidate has no weight.** Exact pair blocks remove the within-pair error of the outer CH₂ groups, and the error does not change in its first three digits. What is left is spread over the weak couplings, and the extra rotations of the blocks cost more than they save.
- **The NMR time scale is far from the board's.** The paper's acquisition time is 1.703 s, about 2,400 times the rule's time. Second order at 7 ms already takes about 38,000 T, and the cost grows faster than the time. Extrapolating, 1.7 s would take about 10 million T or more, far over the 400,000-gate cap of the exact check.

## If the time were longer

This was estimated after the verdict and does not change it. No circuit was built. The T-counts come from exact-rotation errors and the word-length estimate of `spikes/n2_task.py`, with plain gadgets, so the layouts above would cost less.

| t (ms) | 2nd order, file | 2nd order, size | exact pair blocks | 4th order, size |
|---:|---|---|---|---|
| 0.7 | 1 step, ~4,400 T | 1 step, ~4,400 T | 1 step, ~4,800 T | 1 step, ~17,900 T |
| 2.1 | 3 steps, ~13,600 T | 3 steps, ~12,800 T | 3 steps, ~16,500 T | 1 step, ~18,600 T |
| 7 | 10 steps, ~41,800 T | 10 steps, ~38,100 T | 10 steps, ~53,000 T | 4 steps, ~72,200 T |

The scan at 21 and 70 ms ran out of its time limit and is not reported. At 3 to 10 times the rule's time, second order takes 3 to 10 steps and stays within the gate cap. Exact pair blocks still lose at every time tried, so the lever that motivated the candidate does not appear at these times either. Such a time would be an exception to the rule that `CONTRIBUTING.md` states for a single task, and would need a reason of its own.

## What this does not show

- Any optimum. Precisions were set by hand, and no group order was searched. A searched order might be the second lever of (e). It would not change (c), since the step count cannot fall below one.
- Interaction-picture or multirate formulas that put the offsets in a frame. The scan's report expected them to pay here. At the rule's time there is no step to save.
- Other molecules. The 16-spin model has 16 qubits, over the 12-qubit limit, and arXiv:2609.17102 (21 spins) and arXiv:2608.20250 publish no molecule of at most 12 spins with a coupling table.
- Verification time on the pinned runner. The circuits are about 3% of the gate cap.

## What would make a retry worthwhile

- **A decision to allow a time off the spectral rule for this class,** with its reason. For example t = 7 ms, where second order takes about 10 steps. The reason is that NMR evolves on the time scale of 1/J, not 1/(offset spread). Interaction-picture methods and exact pair blocks would then have to be measured again.
- **A frame that removes the offsets from H,** for example a task posed in the interaction picture of the Zeeman terms. That makes the Hamiltonian time dependent, which the board does not support (issue 309).
- **A lower field.** The paper's runs at 1 and 2 T shrink the offsets by 6 to 12 times while the couplings stay the same. The spectral rule's time then grows by roughly the same factor, and the coupling ratios grow with it. The paper gives α of 0.14 at 2 T and 0.28 at 1 T for the methyl pairs, which are not among the ten spins. Among the ten, the ratio of a CHF proton to a CH₂ proton would grow from 0.007 to about 0.08 at 1 T. It is a cheaper first retry: a new pinned field, with the same data and licence.
