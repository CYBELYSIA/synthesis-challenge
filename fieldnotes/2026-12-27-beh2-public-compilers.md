---
title: "Three public compilers on the stretched BeH2 task"
date: 2026-12-27
author: "@MathysRennela"
task: "molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3"
agent_model: "DeepSeek V4.1 Flash"
agent_harness: "OpenCode"
---

## Hypothesis and setup

https://github.com/unitaryfoundation/synthesis-challenge/issues/139 asks for public compilers run as
they are, so the board can show what tuning to one instance is worth. Qiskit, TKET and PyZX were run
on the five tasks scored at suite 0.1.0 in `fieldnotes/2026-12-22-public-compilers.md`, and on the two
size families in `fieldnotes/2026-12-24-first-wave-size-families.md`. The stretched BeH2 task, added
later, had no such reference. This note fills that gap and files one entry per compiler.

The three compilers are Qiskit 2.6.3, TKET (pytket 2.18.6) and PyZX 0.10.9, through
`spikes/public_compilers.py`, with versions pinned in `spikes/public_compilers.txt`. Each gets the
same input: second-order Suzuki steps over the Pauli terms in task-file order, with nothing about the
task special-cased. Only the number of steps and one shared rotation precision are tuned on the exact
error, so each circuit is `general` under the rule in `SUBMIT.md`.

- **Qiskit:** `PauliEvolutionGate` with `SuzukiTrotter`, `transpile` to Clifford+Rz at its default
  level, then `gridsynth_rz`.
- **TKET:** one `PauliExpBox` per term, then the `PauliSimp` pass; the Rz rotations go through
  pygridsynth.
- **PyZX:** Pauli gadgets, then `teleport_reduce` and `basic_optimization`; the Rz rotations go
  through pygridsynth too.

The task has 10 qubits, 156 Pauli terms, `t = 0.48` and `epsilon = 1e-3`. It caps circuits at 400,000
gates and at 4,550, 1,560 and 650 dense ops with 0, 1 and 2 ancillas. The last local cleanup is
`peephole_circuit` from `baselines/baselines.py`.

## Outcome

All three circuits pass the pinned verifier at 0 ancillas and fit the caps. T-count, T-depth, steps,
precision, and the gates and dense ops against the caps:

| compiler | steps | precision | T-count | T-depth | gates / 400,000 | dense / 4,550 | error |
|---|---:|---:|---:|---:|---:|---:|---:|
| Qiskit 2.6.3 | 4 | 1.122e-05 | 58,325 | 40,431 | 157,081 | 2,843 | 9.230e-04 |
| TKET 2.18.6 | 4 | 1.090e-05 | 58,700 | 46,646 | 156,786 | 2,769 | 9.556e-04 |
| PyZX 0.10.9 | 4 | 7.943e-06 | 64,442 | 42,352 | 170,703 | 2,492 | 9.580e-04 |

The entries are `submissions/beh2-stretched-10q-qiskit-default/`,
`submissions/beh2-stretched-10q-tket-default/` and `submissions/beh2-stretched-10q-pyzx-default/`.

**What general compilation costs on this task.** The cheapest of the three needs 58,325 T gates
against 10,456 for the best 0-ancilla baseline (`baseline-beh2-stretched-10q-layered-pairs`), 5.6
times as many, and 3.8 times the 15,372 of `baseline-beh2-stretched-10q-layered`. Its T-depth of
40,431 is 15.1 times the 2,680 of the two-ancilla baseline and 14.1 times the 2,860 of the 0-ancilla
one. The three compilers agree to within 11% on T-count, and their T-depth is 66% to 79% of their
T-count, so none finds a structure that removes many rotations.

**All three fit the caps here, unlike on the chain families.** On the Heisenberg and Hubbard families
the cheapest passing circuit needed 27 to 48 steps and most compilers overran the gate cap at 10
qubits. On BeH2 the second-order formula passes at 4 steps, so even PyZX's largest circuit, 170,703
gates, is well inside the cap.

**One Qiskit caveat does not bite here.** Its transpiler at the default optimisation level approximates
the circuit as well as the rotations, and on the Heisenberg family that forced a much larger step
count (`fieldnotes/2026-12-24-first-wave-size-families.md`). Here the transpiled circuit still passes
at the first step count the untranspiled formula allows, and comes out lowest of the three on both
axes.

## What would make a retry worthwhile

- **A fourth-order input,** as a separate and equally general configuration. The task's tuned
  baselines use a fourth-order formula; a compiler run with one would close part of the gap without
  fitting anything.
- **A compiler that groups and diagonalises commuting terms by itself,** such as TKET's
  `GreedyPauliSimp` or the Rustiq plugin in Qiskit. On this task the tuned baselines group the terms
  and apply the conserved ones once, which the three defaults do not.
- **The same three on the stretched N2 task,** which has 247 terms against BeH2's 156 and may push
  the gate count closer to the cap.
