---
title: "Lattice block encodings on the block-encoding track: Pauli-LCU checks in seconds at 200 qubits, but the explicit Hubbard construction needs a check the verifier does not have yet"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Should the block-encoding track of issue 381 get lattice tasks next to its molecules: the open Fermi–Hubbard lattice of 10 × 10 sites (200 system qubits, U = 4 or 8) as the main one, and the Kitaev honeycomb as a second? They were the first candidate of the maintainer's 2026 arXiv scan. Two papers make them timely:
- Della Chiara, Shen, Nibbi and Van Beeumen (arXiv:2612.39759) give explicit block encodings of the Hubbard model, with exact counts in their Section VI.
- Ma et al. (arXiv:2609.11153) count the T gates of block encodings unitarily, without measurement, as the board does.

The maintainer fixed two criteria before anything was measured:

1. **Can the structural check verify the constructions fast?** A construction may need a builder of its own in `verify/be_recipe.py`.
2. **Do the baselines fit?**

The scan's own go condition, in the report the pilot started from, is the same plus one more: two constructions both check within the CI time limit, and their α × T per use differ by at least 20%.

## What was run

`spikes/lattice_be_pilot.py` builds a Pauli-LCU block encoding with `encode` from `spikes/double_factorization.py`, without measurement:
- **PREPARE:** alias sampling;
- **SELECT:** a unary-iteration lookup of the strings.

The circuit is checked by the trusted verifier on main, `verify/block_encoding.py`, against the task's Pauli strings, in the Majorana form. The models are:
- **Hubbard:** `hubbard_grid` from `suite/generate/build_suite.py` (row-major Jordan–Wigner, the convention of the 10 × 5 task);
- **Kitaev:** J = 1 on the x, y and z bonds of its `brick_wall_bonds`.

δ was set to 5% of α: the pilot measures the check and the figures, not a task's precision. The runs are in `spikes/lattice_be_pilot_results.jsonl`.

| model | system qubits | terms | α | T per use | α × T | qubits | lines (bytes) | check | bound | rounding allowance |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Hubbard 4 × 4, U = 4 | 32 | 144 | 96 | 6,528 | 6.3 × 10⁵ | 158 | 9,057 (96 kB) | 0.4 s | 0.020 | 1.3 × 10⁻⁸ |
| Hubbard 6 × 6, U = 4 | 72 | 348 | 228 | 13,896 | 3.2 × 10⁶ | 282 | 21,343 (249 kB) | 0.8 s | 0.050 | 3.2 × 10⁻⁷ |
| Hubbard 10 × 10, U = 4 | 200 | 1,020 | 660 | 32,832 | 2.17 × 10⁷ | 676 | 66,859 (812 kB) | 2.2 s | 0.057 | 1.9 × 10⁻⁵ |
| Hubbard 10 × 10, U = 8 | 200 | 1,020 | 960 | 32,832 | 3.15 × 10⁷ | 676 | 62,977 (761 kB) | 2.1 s | 0.091 | 2.8 × 10⁻⁵ |
| Kitaev 10 × 10, no field | 100 | 135 | 135 | 6,432 | 8.7 × 10⁵ | 368 | 8,517 (99 kB) | 0.4 s | 0.0061 | 5.0 × 10⁻⁷ |
| Kitaev 10 × 10, field 0.05 on X and Z | 100 | 335 | 145 | 13,720 | 2.0 × 10⁶ | 372 | 17,685 (206 kB) | 0.7 s | 5.7 × 10²¹⁹ | 5.7 × 10²¹⁹ |

The check times are wall-clock seconds on a shared workstation, not the pinned runner. The Hubbard α is that of the paper's formula, 2N_b|t| + (3/4)mn|U|: 360 + 300 = 660 at U = 4.

## What 2612.39759 needs

The paper's Section VI (Table VII) counts the lattice block encoding exactly:
- **T:** 60mn − 24n − 8m − 8 + 8 A_pad exact T gates, plus 8 rotations that must be synthesised. That is about 5,700 exact T gates on 10 × 10, and some 6,200 with the rotations at 3 log₂(1/ε) T each.
- **Normalisation:** after padding it is Ñ₂ = 4 · 2^⌈log₂ U_mn⌉ |t| + (3/4) 2^⌈log₂ mn⌉ |V|, which is 896 at U = 4.
- **α × T:** about 5.5 × 10⁶, a quarter of the Pauli-LCU baseline's.
- **No measurement or feed-forward:** its Toffolis are Margolus gates, whose signs cancel between PREPARE and its inverse.

Its PREPARE, however, is not what the verifier's theorem covers:
- **What it does:** it prepares a non-uniform state on about 4mn + 1 ≈ 400 ancillas, with Dicke-state trees of Ry rotations, and SELECT is controlled by one ancilla per term.
- **What the theorem needs:** `block_encoding.certify` handles Hadamards on the block qubits, and comparisons of uniform coins for alias sampling.
- **Why a builder alone will not do:** writing this circuit as a recipe would not change that. It needs a check of its own. One that fits it is the following:
  - follow PREPARE and its inverse exactly, on the few hundred basis states of the ancillas the circuit reaches (the stencils);
  - take SELECT as the Clifford it is;
  - read off B = Σ_x conj(ℓ_x) r_x P_x, with a rounding bound for the amplitudes.

## Verdict: not yet

- **Criterion 1, for the paper's construction: no.** The structural check cannot verify it as it stands.
  - It holds for Pauli-LCU, which checks in 2.2 s at 200 system qubits and 0.4 s on the 100-spin honeycomb.
  - The scan's condition of two checkable constructions 20% apart is therefore not met.
- **Criterion 2: yes.** The Pauli-LCU baselines fit easily, at 812 kB and 67k lines for the 10 × 10 Hubbard lattice, under the 8 MiB and 1,000,000-line caps.
  - The paper's circuit, about 15k gates, would fit too.
- **Kitaev with a field: a looseness of the check, not of the circuit.**
  - Its operator error is 5.5 × 10⁻³, but the rounding allowance is 5.7 × 10²¹⁹.
  - The cause: with single-qubit X terms, the Paulis of SELECT reach the system at more than one place. The bound then multiplies the l1 norms of the coefficients through the products: 2 × 10²³ on 4 × 4.
  - Without the field, the honeycomb checks with an allowance of 5 × 10⁻⁷.

No suite pull request follows from this pilot.

## What would make a retry worthwhile

1. **A sparse-state check** for constructions whose PREPARE is a circuit of rotations on many ancillas: FOQCS-LCU (2612.39759), and the explicit LCU of 2609.11153 for the honeycomb. This would be a trusted module next to the staged check of PR 404. Then measure the paper's circuit at 4 × 4 and 10 × 10 against the Pauli-LCU baseline.
2. **A tighter allowance for Paulis at several places in the Majorana form:** the products should be bounded by the operators' norms, not by their coefficients' l1 norms. Then the honeycomb in a field can be checked.
3. **A Pauli-string target in the task format.** The verifier reads a block-encoding task's target as integrals only, and a lattice model is not naturally given as (pq|rs).

With 1 and 3 done, the go condition can be tested as the scan stated it: two constructions, both checked in CI time, at least 20% apart on α × T. With 2 done, the same holds for the honeycomb.
