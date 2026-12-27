# BM4 with every bond compiled as one local block

## Approach

This is the first entry to use certified local blocks (#340, PR #403). It is a fourth-order Blanes–Moan (BM4) product formula. Each bond factor is given as small Clifford+T blocks with their own ancillas, not as one word per rotation.

- **Formula:** BM4, even-odd grouping, with the odd bonds in the second position. It is the formula of `submissions/baseline-heisenberg-chain-100q-bm4-certified/`, so the verifier computes the same formula bound for both.
- **Bond block:** XX + YY + ZZ on one bond becomes, after a CNOT and an H, a phase on |11⟩. The block computes the AND of the two qubits into a clean ancilla, rotates that ancilla once, and uncomputes the AND. That is one synthesized rotation and 8 T gates for the AND, in place of three rotations.
- **Field terms:** the random-field Z terms keep one word each.
- **Ancillas:** 50. Blocks within a factor run in parallel on their own ancillas, which is what halves the T-depth. One ancilla would already give the T-count gain.
- **Rotation synthesis:** gridsynth, one shared word precision.

The verifier checks each distinct block by dense simulation against the exponential of its declared terms, with a proven rounding allowance (`verify/local_blocks.py`). It adds the block errors to the formula bound of `verify/certified.py`, which uses the patch norm of #392 on this task. The block errors add up across a factor because the blocks of one factor have commuting supports. The argument is in `fieldnotes/2026-12-25-certified-blocks-pilot.md`.

## Key parameters and reproducibility

- **Task:** `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3`
- **Recipe:** BM4, even-odd grouping with group 1 second, 7 steps, one word precision 9.121e-8, 50 ancillas, written in the `synthesis-formula 2` format.
- **Source code:** `spikes/certified_blocks.py` in this repository at 8ddc93885afdf9e4705ced61360cdda6f6ad9ed9 (`tune`, then `to_formula`). There is no external code.
- **Regime:** `instance_specific`: the group in the second position and the step count were chosen against this task's bound.

## Results and tradeoffs

| | T-count | T-depth | Ancillas |
|---|---:|---:|---:|
| This entry | 838,320 | 13,454 | 50 |
| `submissions/baseline-heisenberg-chain-100q-bm4-certified/` | 1,654,072 | 27,230 | 0 |
| `submissions/heisenberg-chain-100q-fitted-splitting/` | 1,567,248 | 25,968 | 0 |

- **Gains:** 49.3% fewer T gates and 50.6% less T-depth than the BM4 baseline. Against the best entry without ancillas, 46.5% fewer T gates and 48.2% less T-depth.
- **Frontier:** ancillas are a ranked axis, so the entry opens its own frontier cell at 50 ancillas and displaces no entry without ancillas.
- **Certified error:** 5.094e-4 against ε = 1e-3. The formula bound contributes 1.746e-4, the field words 1.402e-4 and the blocks 1.947e-4. Work is 52.2M units, under the cap of 120M.
- **Headroom:** the circuit was tuned before #392's patch norm tightened the bound, so it uses only about half of ε. A retune at fewer steps or a coarser word precision would probably lower the T-count further.

