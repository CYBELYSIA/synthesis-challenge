# PyZX 0.10.9 with default settings

## Approach

A public compiler run as it is, to show what general compilation costs next to circuits tuned to this
task. It is not meant to compete, and existing entries need fewer T gates.

- **Input:** a second-order Suzuki formula over the Pauli terms in task-file order, with nothing
  special-cased for this task.
- **Compiler:** PyZX (0.10.9): one Pauli gadget per term, then `teleport_reduce` and
  `basic_optimization` with their default settings. PyZX stops at Rz rotations, which go through
  gridsynth (`pygridsynth 2.0.0`, with the `GridSynth` wrapper in `baselines/baselines.py`).
- **Cleanup:** `peephole_circuit` from `baselines/baselines.py`.

## Key parameters and reproducibility

- **Task:** `molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3`
- **Tuned on the exact error:** the number of steps (4) and one shared rotation precision
  (`7.943282347242805e-06`). Nothing else was, so the entry is `general`.
- **Source code:** `spikes/public_compilers.py`, with versions pinned in `spikes/public_compilers.txt`.
  Rebuild with `spikes/public_compilers.py pyzx
  molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3 --steps 4 --precision
  7.943282347242805e-06`.

## Results and tradeoffs

Verified: T-count 64,442, T-depth 42,352, 0 ancillas, error 9.5798e-04. The circuit uses 170,703 of
the 400,000 gates and 2,492 of the 4,550 dense ops the task allows at 0 ancillas, so it fits the caps.
On the same input, the other two compilers' runs on this task come out at 58,700 T (TKET) and 58,325
T (Qiskit), so PyZX's T-count is 9.8% to 10.5% higher, while its T-depth of 42,352 sits between
their 46,646 and 40,431. The PyZX search left the first step count it could pass at, unlike on the
Heisenberg and Hubbard families where its cheapest circuit overran the gate cap
(`fieldnotes/2026-12-24-first-wave-size-families.md`).
