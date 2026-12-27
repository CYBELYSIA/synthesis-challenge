# TKET (pytket 2.18.6) with default settings

## Approach

A public compiler run as it is, to show what general compilation costs next to circuits tuned to this
task. It is not meant to compete, and existing entries need fewer T gates.

- **Input:** a second-order Suzuki formula over the Pauli terms in task-file order, with nothing
  special-cased for this task.
- **Compiler:** TKET (pytket 2.18.6): one `PauliExpBox` per term, then the `PauliSimp` pass with its
  default settings. TKET stops at Rz rotations, which go through gridsynth (`pygridsynth 2.0.0`, with
  the `GridSynth` wrapper in `baselines/baselines.py`).
- **Cleanup:** `peephole_circuit` from `baselines/baselines.py`.

## Key parameters and reproducibility

- **Task:** `molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3`
- **Tuned on the exact error:** the number of steps (4) and one shared rotation precision
  (`1.0901844923851268e-05`). Nothing else was, so the entry is `general`.
- **Source code:** `spikes/public_compilers.py`, with versions pinned in `spikes/public_compilers.txt`.
  Rebuild with `spikes/public_compilers.py tket
  molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3 --steps 4 --precision
  1.0901844923851268e-05`.

## Results and tradeoffs

Verified: T-count 58,700, T-depth 46,646, 0 ancillas, error 9.5555e-04. The circuit uses 156,786 of
the 400,000 gates and 2,769 of the 4,550 dense ops the task allows at 0 ancillas, so it fits the caps.
`fieldnotes/2026-12-24-first-wave-size-families.md` reports the same compiler overrunning the caps at
10 qubits on the Heisenberg and Hubbard families; there the tuner needed 27 to 48 steps, while this
task's formula passes at 4, which keeps the gate count well inside the cap.
