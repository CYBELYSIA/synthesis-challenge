---
title: "Magnesium-24 in the sd shell as a block-encoding task: criteria for an estimate, before the track's verifier can check it"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Can the nuclear shell-model Hamiltonian of Benstead et al. (arXiv:2607.21563) for magnesium-24 be pinned as a task of the block-encoding track? It has 24 spin-orbitals, 4 valence protons and 4 valence neutrons, and a published fault-tolerant count. The track's verifier is being finished in step 4 (the pull request on the branch `block-encoding-track-tasks`). So this pilot only fixes the instance, estimates a baseline, and lists what step 4 must support. It builds no circuit and changes nothing under `suite/`, `verify/` or `baselines/`.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before the spike is written and before any Hamiltonian, spectrum or cost below is computed.

**Known by then:**

- From the paper's HTML text on arxiv.org (CC BY 4.0), magnesium-24 uses the USDB interaction of Brown and Richter (Phys. Rev. C 74, 034315, 2006, DOI 10.1103/PhysRevC.74.034315, checked on Crossref). The scan report calls it USD.
- The paper states the target error, 0.01 MeV, and 11 M-blocks. Its Table 3 gives the one-body 1-norm, 76.83 MeV over 24 elements, and the two-body 1-norm and count of each M-block, from 462.37 MeV over 592 elements at M = 0 to 3.96 MeV over 1 element at M = ±5. Its Table 1(a) gives 9.52e8 Toffolis over 208 qubits by M-blocks, and 1.07e9 over 608 qubits for the whole Hamiltonian. Its equation (39) writes the mass scaling as (18/A)^p with p = 3.
- The text read does not say whether the QROM is uncomputed by measurement.
- One m-scheme file of USDB was found under an explicit open licence: github.com/SotaYoshida/nuqulib @ b60375c, `tests/interaction_file/usdb.msnt`, in a repository under the MIT licence. Its single-particle energies are USDB's: -3.9257 MeV for d5/2, -3.2079 MeV for s1/2 and 2.1117 MeV for d3/2.
- A first look at that file, before this section was written: its one-body 1-norm is 76.8336 MeV. Its two-body elements summed by |M| give 8.64 MeV over 2 elements at |M| = 5. Scaled by (18/24)^0.3, half of that is 3.963 MeV, which is the paper's 3.96. The other blocks did not match under that first reading. Nothing else was computed.

**The instance, as it will be pinned:**

- **Modes:** the 24 m-scheme states of the file in its order: protons 0 to 11, then neutrons 12 to 23. Each nucleon has s1/2, d3/2 and d5/2, with m rising. Jordan-Wigner puts mode k on qubit k.
- **Hamiltonian:** H = sum_p e_p n_p + s * sum over the file's listed (ab) <= (cd) of V_abcd (a†_a a†_b a_d a_c + h.c., the conjugate added only off the diagonal). Here s = (18/24)^0.3 is the standard USDB mass factor, applied to the two-body part only. Whether this convention is the file's is decided by criterion (a2), not assumed.
- **Sector:** Z = 4 and N = 4 valence nucleons. The track's δ is in MeV.

**Criteria:**

- **(a) Sound, sourced and licensed.**
  - (a1) The data file carries an explicit licence that allows redistribution, and its values trace to Brown and Richter (2006). A repository licence over third-party numbers is reported as such, and the maintainer decides whether it suffices.
  - (a2) The convention is right, judged by exact diagonalisation in the Z = 4, N = 4 sector at fixed total M. The lowest energy at M = 1 lies above the lowest at M = 0, so the ground state has J = 0. The lowest energy at M = 2 (the lowest level with J ≥ 2) lies within 0.3 MeV of magnesium-24's measured 2+ level at 1.369 MeV above the ground state. The lowest at M = 4 lies within 0.3 MeV of its measured 4+ level at 4.123 MeV. USDB is fitted to such levels, so a wrong sign or factor would show.
  - (a3) Reproduction. The one-body 1-norm equals the paper's 76.83 MeV. At least one two-body M-block matches the paper's Table 3 to 1%. The other blocks are reported, matched or not, with the conventions tried.
- **(b) Fits the track.** 24 system qubits, a baseline's qubits under the track's cap of 2,000, and its gate count under 1,000,000 operations.
- **(c) A baseline close to the published figure.** A Pauli-LCU baseline is estimated from the Jordan-Wigner terms: its α is the Pauli 1-norm, and its T per use is counted for unary-iteration SELECT and alias-sampling PREPARE, uncomputed without measurement. Its α × T per use is within 10 times the figure derived from the paper's Toffoli count, after the factor of 2 for uncomputation without measurement that the report names. The derivation of the paper's figure is stated with its assumptions. Failing that is a no-go for the instance as a scored task.
- **(d) Room, for information.** A second method, a fermionic-operator LCU of the paper's kind, is estimated the same way. Whether its α × T differs from the Pauli baseline's by at least 20% is reported. With estimates only, it decides nothing.

**Verdict rule.** "Go for step 4" if (a), (b) and (c) hold. Otherwise, no-go with the failing criterion named. Every figure is an estimate: no circuit is built and none is checked by `verify/block_encoding.py`. The instance and the criteria do not change after measuring.
