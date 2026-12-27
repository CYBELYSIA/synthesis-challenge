---
title: "Issue 317, pilot 4: T-count rewriters on the frontier circuits. Merging rotations takes 4 to 40 T gates off three frontier entries; TODD-type optimisers find almost nothing to remove and would need over 1,000 ancillas"
date: 2026-12-26
author: "@MathysRennela"
task: "molecular-evolution.h4-chain-8q-uncontrolled-t0.62-eps1e-3, molecular-evolution.n2-stretched-10q-uncontrolled-t0.64-eps1e-3, lattice-evolution.heisenberg-10q-uncontrolled-t0.11-eps1e-3, lattice-evolution.hubbard-2x2-8q-uncontrolled-t0.26-eps1e-3, lattice-evolution.hubbard-1x4-8q-controlled-t0.28-eps1e-3, molecular-evolution.lih-8q-controlled-t0.63-eps1e-3, molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

The third item of https://github.com/unitaryfoundation/synthesis-challenge/issues/317 asks to run the T-count and T-depth rewriters it lists on the current frontier circuits. How much could a rewriter that keeps the unitary take off them, and does any rewrite move a frontier?

The rewriters, each checked against its arXiv or DOI page on 2026-12-26:

- "Lower T-count with faster algorithms", Vandaele, Quantum 9, 1860 (2025), DOI 10.22331/q-2025-09-16-1860 (arXiv:2407.08695): TOHPE and FastTODD, faster successors of TODD. Public Rust code: https://github.com/VivienVandaele/quantum-circuit-optimization at commit 231e6fe9f92d5bb1ebf7459c2a9233f5e74d148e, which also holds FastTMerge (arXiv:2407.07846). Its README says it gadgetises every internal Hadamard before TOHPE or FastTODD.
- "Nontrivial multi-product commutation relation toward reducing T-count in sequential Pauli-based computation", Mori, Hakoshima and Fujii, arXiv:2509.20052 (the MCR compiler). No code found.
- "Exhaustive Search for Quantum Circuit Optimization using ZX Calculus", Fischbach, Talbot and Bouvry, arXiv:2503.10983. Its abstract says it is integrated in PyZX and Qiskit; no code was found.
- "Reinforcement Learning Based Quantum Circuit Optimization via ZX-Calculus", Riu et al., arXiv:2312.11597. It optimises two-qubit gate counts.
- "PHOENIX", Yang et al., arXiv:2504.03529. It optimises CNOT counts and two-qubit depth for VQA programs, not T gates.
- "Heterogeneous phase grids in the ZX-calculus", Cho, Cheng and Li, arXiv:2512.00682: merge phase rotations before rounding them to a grid.

## What was measured, and why it bounds these rewriters

No criteria were committed before this census: it is a measurement of room, run first. A rewritten circuit is judged by the rule of pilots 1 to 3 (`fieldnotes/2026-12-25-ncf-and-controlled-halving-pilots.md`): a go needs a passing receipt (G1) that no entry matches or beats on all three axes (G2).

Every frontier circuit of the seven scored tasks of 8 to 10 qubits was read as a sequence of Clifford gates and T gates (`spikes/issue317_rewriters.py census`), at `main` commit cbced6e. Three counts follow, each exact for the circuit:

- **Folded:** read as a phase polynomial over path variables (an H gives its qubit a new variable), the parities that carry an odd coefficient. Phase folding (Amy, Maslov and Mosca, arXiv:1303.2042) reaches this count.
- **Merged:** with every Clifford pushed to the end, each T gate is a π/8 rotation about a Pauli; a rotation merges into an earlier one about the same Pauli when every rotation between commutes with it (Zhang and Chen, arXiv:1903.12456). This is greedy, and it does not push on the Clifford a merge leaves behind, so an optimal merging pass (FastTMerge, ZX phase teleportation) can only do as well or better.
- **Dependent parities:** folded minus the GF(2) rank of the folded parities. TODD, TOHPE and FastTODD remove a parity only through a vector in the null space of an extended parity matrix that contains the parity matrix itself. With independent parities that null space is trivial, so this count is the most they can see in the circuit's phase polynomial. They work on Hadamard-free pieces, which only lowers it.
- **Internal H:** H gates with a T gate on their qubit before and after them. TOHPE and FastTODD gadgetise each with one ancilla, so this is the number of ancillas such a run would hold.

| Entry | T-count | Folded | Merged | Dependent | Internal H | Ancilla cap |
|---|---:|---:|---:|---:|---:|---:|
| `submissions/hubbard-2x2-8q-ffft-hamming-weight/` | 1,144 | 1,144 | 1,144 | 50 | 1,129 | 4 |
| `submissions/hubbard-2x2-8q-ffft-splitting-word-choice/` | 1,568 | 1,568 | 1,568 | 5 | 1,605 | 4 |
| `submissions/hubbard-1x4-8q-dst-hamming-weight/` | 2,324 | 2,324 | 2,324 | 23 | 2,639 | 3 |
| `submissions/hubbard-1x4-8q-dst-splitting-mitm/` | 2,520 | 2,520 | 2,520 | 4 | 2,751 | 3 |
| `submissions/heisenberg-10q-parity-blocks-word-choice/` | 2,952 | 2,948 | 2,948 | 2 | 3,207 | 0 |
| `submissions/h4-chain-8q-fitted-angles-word-choice/` | 27,298 | 27,298 | 27,258 | 2 | 29,621 | 4 |
| `submissions/lih-8q-orbrot-duhamel-mitm/` | 7,082 | 7,082 | 7,082 | 0 | 7,676 | 3 |
| `submissions/n2-stretched-10q-fitted-multirate-pairs/` | 17,384 | 17,384 | 17,376 | 6 | 19,743 | 2 |
| `submissions/baseline-beh2-stretched-10q-layered-pairs/` | 10,456 | 10,456 | 10,444 | 1 | 11,776 | 2 |
| `submissions/baseline-beh2-stretched-10q-layered-pairs-2-ancillas/` | 10,456 | 10,456 | 10,456 | 0 | 11,760 | 2 |

`spikes/issue317_rewriters.py census --json` writes every row, the four other BeH₂ baselines included; `tests/test_issue317_passes.py` checks on random circuits that the folding and the merging keep the unitary and give the counts above.

## Results

**TODD, TOHPE and FastTODD: no-go without running them.** On every frontier circuit but one the folded parities are independent up to at most 6; the Hubbard entries with Hamming-weight phasing leave 50 and 23, from the parities of their adders, which is where such an optimiser could act at all. Gadgetising, which TOHPE and FastTODD do before they optimise, would hold 1,129 to 29,621 ancillas against caps of 0 to 4. So they cannot be run as published on any of these circuits, and run on the Hadamard-free pieces alone they see at most the dependent parities. The Rust code was not built: this machine has no Rust toolchain, and the counts above settle the question without it.

**Merging: three small frontier moves.** Merging rotations about one Pauli removes 4 T gates from the Heisenberg frontier, 40 from the H₄ frontier and 8 from the N₂ frontier; phase folding removes the same 4 on Heisenberg and none elsewhere. A merged circuit keeps every gate but the T gates it drops or turns into S, so its T-depth cannot rise and its error is that of the entry. `spikes/issue317_rewriters.py fold <entry id> --how merge` writes it. The receipts of `cli/synth.py new ... --dry-run`:

| Circuit | T-count | T-depth | Ancillas | Error | Dry run |
|---|---:|---:|---:|---:|---|
| H₄ frontier, merged | 27,258 | 5,240 | 0 | 9.978e-4 | passed, board-advancing |
| H₄ frontier as filed | 27,298 | 5,247 | 0 | | |
| N₂ frontier, merged | 17,376 | 5,206 | 0 | 6.844e-4 | passed, board-advancing |
| N₂ frontier as filed | 17,384 | 5,212 | 0 | | |
| Heisenberg 10q frontier, merged | 2,948 | 505 | 0 | 9.809e-4 | passed, board-advancing |
| Heisenberg 10q frontier as filed | 2,952 | 507 | 0 | | |

These are 0.14%, 0.15% and 0.05% of the T-count (Heisenberg, H₄, N₂), far under the 5% significance bar of `suite/suite.json`, and each is the frontier entry with one pass on top. They are prepared as entries, not filed: each would be the first with the `t-optimization` tag on its task, which only the maintainer files.

**The other rewriters.** The ZX searches (arXiv:2503.10983, arXiv:2312.11597) change T-count only through phase-gadget fusion and teleportation, which is merging, so the merged column bounds what they can find in these circuits short of a rewrite that changes the Paulis themselves. MCR (arXiv:2509.20052) is such a rewrite, and no code for it was found; it was not run. PHOENIX targets CNOTs and two-qubit depth, which the board does not rank. Merging before rounding to several grids (arXiv:2512.00682) is the kit's `phases.fold` followed by synthesis, measured in `fieldnotes/2026-12-25-kit-absent-families.md`; its exactness gain needs folded angles that land on a multiple of π/4, which the Hamiltonian angles of these tasks never do.

**Why so little.** Nearly every T gate of these circuits sits inside a single-qubit word that is already T-optimal, with an H between each two T gates of a word. A rotation about the Pauli of one T gate meets, on its way back, the rotations of the rest of its word and of the words on neighbouring qubits, which almost never all commute with it. (Almost every Pauli occurs more than once in a circuit, the same word recurring in each factor, so the merges are blocked by what lies between, not by a lack of partners.) `fieldnotes/2026-12-21-first-wave-summary.md` found the same for ZX phase teleportation on circuits of gridsynth words: 0 to 26 T gates.

## What would make a retry worthwhile

- A rewriter that changes words, not only merges them: a merged pair that leaves an S could be folded into the neighbouring word and the word re-searched, as the word-choice entries do.
- A TODD-type pass on the arithmetic parts only, the adders of Hamming-weight phasing and the AND ladders of `research/kit/groupexp.py`, where the parities are dependent.
- The MCR compiler, once its code is public, on the Heisenberg frontier, whose circuit holds no ancillas and few Clifford layers between words.
