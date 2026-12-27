# BM4 with on-site terms and hops compiled as local blocks

## Approach

One of the first two entries to use certified local blocks (#340, PR #403): a fourth-order Blanes–Moan (BM4) product formula whose factors are given as small Clifford+T blocks with their own ancillas instead of one word per rotation.

- **Formula:** BM4 with even-odd-hopping grouping and the on-site group in the second position. These are the factors of `submissions/baseline-hubbard-chain-100q-bm4-certified/`, so the verifier computes the same formula bound for this entry as for that baseline.
- **On-site block:** −(1/2)(Z↑ + Z↓) + (1/2)Z↑Z↓ on one site is a phase on |11⟩. It is made by one rotation on the AND of the two spins, held in a clean ancilla: one synthesized rotation and 8 T gates instead of three rotations.
- **Hopping block:** the four hops of both spins on one bond become four rotations of one size after a CZ and two Givens frames. A full adder on a local ancilla turns them into three rotations (Hamming-weight phasing), at 8 T gates.
- **Ancillas:** 50. The blocks of a factor run in parallel on their own ancillas, which cuts the T-depth by almost three quarters.
- **Rotation synthesis:** gridsynth, with one shared word precision.

The verifier checks each distinct block by dense simulation against the exponential of its declared terms, with a proven rounding allowance (`verify/local_blocks.py`). It adds the block errors to the formula bound of `verify/certified.py`. The argument is in `fieldnotes/2026-12-25-certified-blocks-pilot.md`.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3`
- **Recipe:** BM4, even-odd-hopping grouping with group 2 second, 9 steps, one word precision 4.672e-8, 50 ancillas, in the `synthesis-formula 2` format.
- **Source code:** `spikes/certified_blocks.py` in this repository at 8ddc93885afdf9e4705ced61360cdda6f6ad9ed9 (`tune`, then `to_formula`). There is no external code.
- **Regime:** `instance_specific`: the group in the second position and the step count were chosen against this task's bound.

## Results and tradeoffs

| | T-count | T-depth | Ancillas |
|---|---:|---:|---:|
| This entry | 1,125,990 | 17,982 | 50 |
| `submissions/baseline-hubbard-chain-100q-bm4-certified/` | 2,041,632 | 65,376 | 0 |

- **Against the BM4 baseline:** 44.8% fewer T gates and 72.5% less T-depth. That baseline is the best entry without ancillas.
- **On the frontier:** ancillas are a ranked axis, so the entry opens its own frontier cell at 50 ancillas and displaces no entry without ancillas.
- **Certified error:** 4.511e-4 against ε = 1e-3. The formula bound contributes 2.511e-4 and the blocks 2.000e-4; every term is in a block, so the words contribute nothing. The work is 74.5M units, under the 120M cap.
- **Headroom:** the circuit was tuned before the tighter bound of #392, so it uses under half of ε. A retune at fewer steps or a coarser precision would probably lower the T-count further.

