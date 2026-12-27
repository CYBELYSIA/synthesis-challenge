---
title: "Liquid-state NMR spin Hamiltonian, ten spins of anti-3,5-difluoroheptane: pilot"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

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
