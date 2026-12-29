---
title: "Two pilots from the 2026 arXiv scan: the multi-flavour Gross-Neveu model, and dephasing as a channel task"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Questions

Issue 370 lists Gross-Neveu and Thirring models as "not searched" and leaves open-system (Lindblad) evolution out because it "needs a channel check". A scan of 2026 arXiv papers for missed tracks and tasks named both as candidates, and the maintainer approved a pilot of each.

- **GN. The multi-flavour Gross-Neveu model** of Bakalov, Getelina, Jha, Kemper and Liu (arXiv:2602.22313), whose real-time dynamics Chowdhury, Choi, Kong and Yu ran past 100 qubits (arXiv:2605.05479). Is it ready to be a pair of tasks: a small one checked exactly, and one at 100 qubits checked by the bound of `verify/certified.py`? The Thirring model, the same paper's other model, adds a flavour-exchange term and is not piloted here.
- **DE. Dephasing as a mixed-unitary channel task.** Wang and Santos (arXiv:2601.06298) simulate unital Lindbladians by sampling unitaries, without ancillas. For pure dephasing, a factor e^{tau D} is exactly a mixture of Pauli Z's, so it costs no T gate, and suite 0.9.0 already checks mixtures in half the diamond norm. The risk the scan names: the dephasing costs nothing, so the T-count stays in the Hamiltonian, and the ranking may be the unitary task's. Does it?

The bar is issue 370's: the instance is sound, sourced and reproducible; rounding to whole steps stays out of the ranking; baselines fit the caps with room for other methods. That our own baselines rank nothing new is not a reason for a no-go.

## Criteria, fixed before any measurement

This section was committed alone, with the script `spikes/gn_dephasing.py`, before anything below it was computed. Known by then:

- **From arXiv:2602.22313,** read on arxiv.org on 2026-12-27: the lattice Hamiltonian, Eqs. 6, 7 and 9, H = H_k + H_m + H_FF with H_FF = -g sum_n [sum_f (n_{n,f,0} - n_{n,f,1})]^2, open ends, a = 1, 2 N_f qubits a site, m = 0.5 and g = 0.2 in most of its Table 1, and a count of 5 N_f L + 2 L N_f^2 - 4 N_f Pauli terms. It gives no qubit order inside a site, and runs no real-time evolution. arXiv:2605.05479's abstract and the part of its text I could read give no numerical m, g or time.
- **From the script's census:** at N_f = 2 and L = 2 (8 qubits) the closed-form Pauli strings have 28 terms, the paper's count, and equal the operator built from fermion matrices as the paper writes it to 1.3e-15; the spectral rule gives t = 0.51 there. At L = 3 (12 qubits) and L = 25 (100 qubits) the closed form has 46 and 442 terms, the paper's counts; nothing else about them was computed.
- Nothing about dephasing was computed.

**GN, the small tasks.** Two instances, both at N_f = 2, m = 0.5, g = 0.2, uncontrolled, epsilon = 1e-3, at the spectral rule's time: L = 2 on 8 qubits with up to 4 ancillas, and L = 3 on 12 qubits with none (12 is the board's width cap). The caps are those of the existing task of the same total width: 400,000 gates, and 5,500 dense ops for the 8-qubit one (the 2 x 2 Hubbard task), 730 for the 12-qubit one (the stretched N2 task at 2 ancillas). Tuning is `tune` of `spikes/bosonic_task.py`, and every circuit counted passes `verify.verify_circuit` at 0.98 epsilon. Builds compared: the board's second-order baseline variants (`trotter2-gridsynth`, `-grouped`, and `-parity` with ancillas), and the kit's S2 and S4 with plain, paired and Hamming-weight layers.

- **GN-a, the instance.** The closed-form strings equal the fermion-matrix operator within 1e-12 at L = 2 and 3, and their number is the paper's count. m and g are the paper's; the qubit order inside a site and the time are ours, and say so.
- **GN-b, steps.** The verified circuit with the lowest T-count takes at least 3 steps. A miss here is reported as in `fieldnotes/2026-12-26-beh2-10q-pilot.md`: since suite 0.7.0 admitted that task anyway, it does not by itself make a no-go, but the task's text must then say what it ranks.
- **GN-c, room.** The heaviest of the board's baseline variants that pass takes at most half the gate cap and half the dense-op cap.
- **GN-d, levers.** At least two methods each lower the lowest verified T-count of the plain baseline by at least 5%, one of them at an unchanged step count.
- **GN-e, ancillas (8 qubits only).** Some circuit with ancillas has a lower T-count or T-depth than every circuit without. If none does, the 12-qubit instance is preferred, and the 8-qubit one is not proposed.

Verdict for the small tasks: go if GN-a, GN-c and GN-d hold, with GN-b as above; the 12-qubit instance is proposed if it passes, else the 8-qubit one if GN-e also holds.

**GN, the 100-qubit task.** L = 25, N_f = 2, the same m and g, at the 12-qubit task's time (as the Schwinger task first took its small member's). Groups: the hops in greedy colours of commuting strings, in the file's order, then every Z and ZZ term. Expansion order 4, as for the board's Schwinger and 2D tasks; if order 6 fits the cap, the note says so and uses it. The criteria are C2 to C6 of `fieldnotes/2026-12-26-issue-370-reevaluation.md`: Suzuki 4 and BM4 pass through `tune_certified`, `structure()` and `certify()` within 0.98 epsilon; the heavier takes at most 50% of the cap (60,000,000 units, or 120,000,000 with patch windows of width 8 along the qubit order, as the 1D tasks have since suite 0.11.0; 50% to 100% qualifies the go); each takes at least 20 steps; the verifier's allowance on each word, summed, is at most 0.1% of epsilon; a formula file is at most 2,000,000 bytes and is checked in at most 120 s. Go if GN-a and all of these hold.

**DE, dephasing.** The board's 4-qubit Heisenberg chain (`lattice-evolution.heisenberg-chain-4q-t0.4-eps1e-3`, its committed field, t = 0.4) with L(rho) = -i[H, rho] + gamma sum_j (Z_j rho Z_j - rho), at gamma = 0.1 and 0.5 (our choice: neither paper gives an instance; 0.5 makes gamma t = 0.2), target e^{tL}. Four qubits, and not the eight the scan suggested, because half the diamond norm is computed exactly by an SDP (Watrous, arXiv:1207.5726) whose size grows as 4^n; the SDP is first checked against the closed form for pairs of unitaries.

A formula is the board's product formula over the even bonds, the odd bonds and the field, with the dephasing as a fourth group, placed first or last in the ramp. Its dephasing factors are exact mixtures. The unitary task's formula is the same without them. For each of S2 and S4: r_U, the fewest steps for the unitary formula to be within 0.49 epsilon of e^{-iHt}, and r_C, the fewest for the channel formula to be within 0.49 epsilon of e^{tL}, both in half the diamond norm with exact rotations (the other half of 0.98 epsilon is left to the words). T-counts are the estimate of `spikes/relevance_scale.py` on the rotations, labelled as estimates.

- **DE-a, the collapse question.** Does the channel task rank differently? Yes if, at either gamma, (i) the cheaper formula's estimated T-count for the channel differs from its own for the unitary task by at least 10%, or (ii) S2 and S4 swap order between the two tasks. If neither, the ranking has collapsed to the unitary one.
- **DE-b, the old circuit.** Reported, not judged: the unitary task's circuit at r_U with the dephasing put in, and the bare unitary circuit, each against e^{tL}.
- **DE-c, cost of the change.** Reported: what trusted code a channel target needs.

Verdict: go if DE-a says yes; it is then qualified by DE-c, since the suite change needs a channel target in `verify/`, which no pilot here builds. No-go if the ranking collapses.

Every figure is from the script; the title of this note will be rewritten once the verdicts are known, and nothing else above this line changes after the first commit.

## Status, 2026-12-29

The Gross-Neveu runs were stopped on 2026-12-27 and did not return; this note was not completed with them. The remaining tunings and the 100-qubit bound runs are tracked in issue #422. The dephasing verdict below is final.

## Gross-Neveu (GN): not yet measured

One 8-qubit tuning finished before the rest was moved under the heavy lock: the board's `trotter2-gridsynth` baseline passes at 8 steps, T = 23,380, T-depth 11,284, error 9.25e-4, 59,651 gates (15% of the cap) and 671 dense ops (12% of 5,500). The other tunings at 8 and 12 qubits, the 12-qubit census and the 100-qubit bound are queued; this note will be completed when they return.

## Dephasing (DE): no-go, the ranking collapses to the unitary one

**One change of method, made after the criteria and before any dephasing figure:** cvxpy could not set up the SDP at 4 qubits (it asked for 2.2 TB while compiling the 256 x 256 Choi block). Half the diamond norm is instead taken from an input optimised by alternating maximisation (`half_diamond_search`), which is a lower bound at every iterate. It was checked against the SDP and the closed form before use: on 2 qubits it matches the SDP to within 3e-9 absolute on three unitary pairs and two channel pairs (the SDP itself matches the closed form to 1.5e-9), and on 4 qubits it is within 4e-6 relative of the closed form on two unitary pairs. Beside it, the script reports a lower bound from the maximally entangled input and an upper bound from the Jordan decomposition of the Choi matrix (a feasible point of the SDP's dual); they are a factor of 1.7 to 2.3 apart and bracket every searched value. Step counts below use the searched value; the brackets are in the results file.

`dephasing --formula S2|S4 --gamma 0.1|0.5 --where 0|3`, budget 0.49 epsilon for the formula. Rotations a step: 22 for S2, 86 for S4.

| formula | task | gamma | dephasing placed | fewest steps | T estimate |
|---|---|---:|---|---:|---:|
| S2 | unitary | - | - | 24 | 33,808 |
| S2 | channel | 0.1 | first | 24 | 33,808 |
| S2 | channel | 0.1 | last | 24 | 33,808 |
| S2 | channel | 0.5 | first | 24 | 33,808 |
| S2 | channel | 0.5 | last | 23 | 32,306 |
| S4 | unitary | - | - | 3 | 15,720 |
| S4 | channel | 0.1 | first or last | 3 | 15,720 |
| S4 | channel | 0.5 | first or last | 3 | 15,720 |

- **DE-a fails.** The cheaper formula, S4, takes 3 steps on both tasks at both rates, so its T estimate is the same; S2 differs by at most one step, 4.4%; and S4 stays ahead of S2 everywhere. The ranking is the unitary one.
- **Why, as far as these figures show:** the dephasing does not make the formula's error contract as the scan hoped. At equal steps the channel's error is within 10% of the unitary one for S2 (4.54e-4 against 4.73e-4 at 24 steps, gamma = 0.5), and for S4 it is larger, 1.36e-4 to 1.92e-4 against 1.24e-4 at 3 steps, since the dephasing is one more group that does not commute with the hops. Half the diamond norm is a worst case over inputs, which include states the dephasing leaves alone.
- **DE-b:** the unitary task's circuit with the dephasing put in is the channel formula at r_U, so it passes there too (for example 4.54e-4 for S2 at gamma = 0.5). The bare unitary circuit is far from e^{tL}: 0.146 at gamma = 0.1 and 0.521 at 0.5, so an entry must contain the dephasing; but the dephasing is free, and the rest is the unitary task's entry.
- **DE-c:** a suite change would need a channel target in `verify/` (e^{tL} as a superoperator, and a diamond-norm check of a circuit with mixtures against it, where `verify/mixtures.py` now bounds the distance to a unitary). That is new trusted code for a board that, by DE-a, ranks what the unitary board ranks.

What would make a retry worthwhile: an error measured on states rather than in the worst case (dephasing does contract coherences), amplitude damping or another non-unital channel whose factors are not free, or rates large enough that dissipation dominates (gamma t well above the 0.2 tried here).
