# Qiskit 2.6.3 with default settings

## Approach

A public compiler run as it is, to show what general compilation costs next to circuits tuned to this
task. It is not meant to compete, and existing entries need fewer T gates.

- **Input:** a second-order Suzuki formula over the Pauli terms in task-file order, with nothing
  special-cased for this task.
- **Compiler:** Qiskit (2.6.3): one `PauliEvolutionGate` with `SuzukiTrotter(order=2, reps=steps)`,
  then `transpile` to `Clifford+Rz` at its default optimisation level, then Qiskit's own
  `gridsynth_rz`. The transpiler may relabel qubits; the harness undoes that with the circuit's
  routing permutation before synthesis.
- **Cleanup:** `peephole_circuit` from `baselines/baselines.py`.

## Key parameters and reproducibility

- **Task:** `molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3`
- **Tuned on the exact error:** the number of steps (4) and one shared rotation precision
  (`1.122018454301963e-05`). Nothing else was, so the entry is `general`.
- **Source code:** `spikes/public_compilers.py`, with versions pinned in `spikes/public_compilers.txt`.
  Rebuild with `spikes/public_compilers.py qiskit
  molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3 --steps 4 --precision
  1.122018454301963e-05`.

## Results and tradeoffs

Verified: T-count 58,325, T-depth 40,431, 0 ancillas, error 9.2304e-04. The circuit uses 157,081 of
the 400,000 gates and 2,843 of the 4,550 dense ops the task allows at 0 ancillas, so it fits the caps.
Of the three compilers run on this task, Qiskit comes out lowest on both axes: TKET stays within 1%
more T gates (58,700), PyZX about 10% more (64,442). At its default optimisation level the transpiler
approximates the circuit as well as the rotations; here the exact error still passes at the first
step count that the untranspiled formula allows, unlike on the Heisenberg family where the same
setting forced a much larger step count (`fieldnotes/2026-12-24-first-wave-size-families.md`).
