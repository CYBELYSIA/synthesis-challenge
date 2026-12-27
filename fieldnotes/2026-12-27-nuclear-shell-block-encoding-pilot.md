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

The section above is unchanged since the commit that holds it alone, 88f2770 on the pilot branch. Everything below was written after the measurements.

## Verdict: go for step 4, as an estimate

(a), (b) and (c) hold. No circuit was built, and nothing was checked by `verify/block_encoding.py`: every cost below is a count from a formula, not a verified figure. The task can only be opened once step 4 supports what the last section lists.

| criterion | measured | holds |
|---|---|---|
| (a1) licence | MIT, over a file of numbers published by Brown and Richter under the APS default licence: the maintainer decides | yes, with that question |
| (a2) convention | ground state J = 0 at -87.104 MeV; lowest J ≥ 2 at 1.502 MeV (measured 1.369); lowest J ≥ 4 at 4.372 MeV (measured 4.123) | yes, 0.13 and 0.25 MeV off |
| (a3) reproduction | one-body 76.8336 MeV against 76.83; M = ±5 at 3.963 MeV against 3.96; the other nine blocks do not match | yes |
| (b) fits the track | 24 system qubits; about 116 qubits and 0.22 to 0.70 million operations by estimate, against 2,000 and 1,000,000 | yes, by estimate |
| (c) near the paper | Pauli LCU α × T per use 1.42e8 MeV, 2.7 to 4.1 times the paper's derived figure after the factor of 2 | yes |
| (d) room | fermionic LCU 5.9e7 MeV, 2.4 times below the Pauli LCU | information |

The script is `spikes/nuclear_shell_be.py`, with every printed line in `spikes/nuclear_shell_be_results.txt`. It reads the data file from outside the repository and refuses any file but the one pinned by SHA-256, 8b880547…a27e. `census` and `pauli` take about a second. `spectrum` takes four minutes on one thread, under 2 GB.

## The instance

- **Data:** github.com/SotaYoshida/nuqulib @ b60375c, `tests/interaction_file/usdb.msnt`: 24 single-particle energies and 4,858 m-scheme two-body elements, every one listed with a < b, c < d and (ab) ≤ (cd). The file has no mass factor applied. The two-body part is scaled by (18/24)^0.3 = 0.91733.
- **Hamiltonian:** as pinned above. On the 12 proton modes with Z = 4, the Jordan-Wigner terms and the determinant Hamiltonian give the same five lowest eigenvalues to 1e-6. The 495 × 495 proton and neutron spaces make the full Z = N = 4 space of 245,025 states. The M = 0 part has 28,503 states.
- **Spectrum at fixed M,** the lowest three each, in MeV:
  - M = 0: -87.1044, -85.6021, -82.9883;
  - M = 1: -85.6021, -82.9883, -82.7320;
  - M = 2: the same three as M = 1;
  - M = 4: -82.7320, -81.2219, -79.3076.

  So the ground state has J = 0. The level at 1.502 MeV has J = 2, since it appears at M = 2 and not at M = 4. The lowest J ≥ 4 level is at 4.372 MeV. Magnesium-24's measured 2+ and 4+ levels are at 1.369 and 4.123 MeV.
- **The paper's equation (39)** writes the mass factor with p = 3. USDB's is 0.3, and the one block that matches, M = ±5, matches with 0.3 (3.963 MeV) and not with 3 (1.82 MeV). So p = 3 is read as a misprint.

### Table 3, block by block

The file, with the mass factor, against the paper's Table 3, for each sign of M:

| M | file: Σ s\|V\| | file: count | paper: Σ\|V\| | paper: count |
|---:|---:|---:|---:|---:|
| 0 | 385.88 | 1,472 | 462.37 | 592 |
| ±1 | 274.84 | 1,045 | 339.17 | 453 |
| ±2 | 159.51 | 522 | 211.51 | 261 |
| ±3 | 66.33 | 106 | 90.72 | 73 |
| ±4 | 21.18 | 19 | 29.23 | 16 |
| ±5 | 3.963 | 1 | 3.96 | 1 |

- **The pattern:** the paper has fewer elements with a larger sum, more so at small |M|. That fits a different way of indexing V_pqrs, for example one that merges elements the file lists apart, more than different numbers.
- **What was tried:** the file as listed, with and without the mass factor, and with (18/24)^3. The paper does not state its convention for V_pqrs and (pq) ≤ (rs) in the text read, so the other nine blocks are left unmatched.
- **What it means for the task:** it fixes the Hamiltonian, and the spectrum confirms it. Only the comparison with the paper's 1-norm is affected.
- **The totals:**
  - The paper's formula, Σ\|e\|/2 + Σ\|V\|, gives 1,475.9 MeV from the file, against 1,849.97 MeV from Table 3.
  - The Pauli 1-norm is 912.6 MeV.

## The estimates

Jordan-Wigner gives 12,892 Pauli strings besides the identity, which is -90.56 MeV. Their weight is at most 24, with a median of 9.

All counts below assume uncomputation without measurement, as the track requires. They count 4 T for each AND, each way.

- **Pauli LCU:**
  - **Gates:** SELECT is a unary iteration over the 12,892 strings, 51,564 T. PREPARE is coherent alias sampling with μ = 18 keep bits, 51,820 T each way.
  - **α × T:** 155,204 T per use, so 1.42e8 MeV.
  - **Operations:** about 0.70 million in the track's grammar, with AND and AND_UNC one each. That is 70% of the grammar's 1,000,000, which `calibrate_caps.py` timed at about 46 s on the hydrogen-chain tasks of step 4.
- **Fermionic LCU of the paper's kind:**
  - **Gates:** a QROM over the 4,882 one- and two-body elements, out and back, and SwapUp SELECTs of 24 Toffolis.
  - **α × T:** about 40,000 T per use at λ = 1,475.9 MeV, so 5.9e7 MeV.
  - **Operations:** about 0.22 million.
- **The paper's own figure, derived:**
  - A QPE to ΔE = 0.01 MeV takes about π λ / (2 √x ΔE) walk steps, with x the share of the error budget the paper gives to QPE, which the text read does not give.
  - So α × T per use ≈ Toffolis × 4 × 2 √x ΔE / π, whatever λ is.
  - For the whole Hamiltonian, the paper's best count is 1.07e9 Toffolis. That gives 1.9e7 to 2.6e7 MeV for x from 0.5 to 0.9, and 3.9e7 to 5.2e7 MeV after the factor of 2.
  - The Pauli LCU is 2.7 to 3.7 times that. The factor 2.7 to 4.1 in the table above also covers the M-block count of 9.52e8.
  - Rounding the number of walk steps up to a power of two could double these ratios, to at most about 8. They stay under 10.
- **Which figure is comparable:** the board checks ‖αB − A‖ on the whole space, so the comparable figure is the paper's whole Hamiltonian at 1.07e9. The M-block approach encodes one block at a time, which the track does not rank.

**For information:** the fermionic LCU is 2.4 times below the Pauli LCU, so at least two method families separate on this instance. The paper's own numbers suggest that its circuit does better again. There is room below both baselines.

## What step 4 must support for this task

The step-4 verifier on the branch `block-encoding-track-tasks` reads `target_source` as chemistry integrals of the hydrogen-chain tasks, with spins interleaved, and declares a shift in the electron number. For this task it needs:

1. **A target given as m-scheme fermion terms.** That means t_p and antisymmetrised V_abcd over 24 modes, with no spatial eightfold symmetry, real, in MeV. Step 11's comparison on antisymmetrised coefficients already fits. What is missing is a loader that does not assume spin-orbital integrals.
2. **A mode order.** The verifier's rotation check works "per spin", on interleaved spins. Either pin the nuclear modes interleaved by isospin, proton then neutron for each m-state, so that "spin" reads "isospin" and the check is reused, or generalise it to two named species in blocks. The first changes only the task's qubit order, and is the smaller change.
3. **The shift in nucleon numbers.** f(N) on the total N = Z + N = 8 is enough for a valid task, since H conserves both. A shift f(Z, N) with separate linear terms would let entries lower α further, and is a choice for the maintainer.
4. **Words for the units.** "Electrons" becomes "nucleons" in the task text and the declaration's `f_at_electrons`. δ and the QPE accuracy are in MeV: δ = 0.01 MeV and a QPE accuracy of 0.01 MeV, the paper's ε, are proposed.
5. **Caps.** 24 system qubits, about 116 qubits in all, and 0.2 to 0.7 million operations by estimate, all inside the present caps. The Pauli baseline would use 70% of the operation cap, so calibrate on the built baseline before freezing it.
6. **Data in the repository.** The interaction file, or the generated terms, committed under `suite/` with their source and licence: see the open question below.

## Open questions for the maintainer

- **Licence of the numbers.**
  - **What is known:** the file is under MIT in nuqulib. The matrix elements are Brown and Richter's, published under the APS default licence, and the file does not say whether they were copied from the paper or regenerated.
  - **The options:**
    - (A) Commit the generated terms with the MIT notice and the citation.
    - (B) Ask the nuqulib author, or B. A. Brown, for an explicit statement first.
    - (C) Use another interaction published under an open licence.
  - **Recommendation:** (B), then (A).
- **Mode order:** interleaved by isospin, to reuse step 4's per-spin rotation check, or blocked as in the file. Interleaved is recommended.
- **Shift:** total nucleon number only, or protons and neutrons apart. Total only is recommended for a first task.

## What this does not show

- Any built or verified circuit, or the T-count of the paper's circuit, which the text read does not give per walk step.
- Whether the paper uncomputes its QROM by measurement. The comparison assumes it does, and adds the factor of 2 for that.
- Why nine of the eleven M-blocks of Table 3 differ from the file.
- Verification time on the pinned runner.

## What would make a retry worthwhile

- Step 4 merged with the first four items of the list above. Then a built Pauli-LCU baseline, verified on the full space, and the calibrated caps.
- A reply on the data licence.
