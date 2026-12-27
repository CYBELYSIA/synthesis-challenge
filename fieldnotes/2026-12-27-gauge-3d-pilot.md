---
title: "3+1D lattice gauge theories under the certified bound: SU(2) at 81 qubits and Z2 with matter at 96 qubits"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

Item 6 of the 2026 arXiv scan names two three-dimensional lattice gauge theories at sizes the certified bound of `verify/certified.py` covers. Is either ready to be proposed as a task?

- **SU(2), pure gauge, minimal truncation j_max = 1/2,** on the hyperhoneycomb lattice of Li and Yao (arXiv:2610.36608). The paper writes the gauge-singlet Hamiltonian in Pauli operators but publishes no term list, so the board would build the expansion itself.
- **Z2 gauge theory with Ising matter** on a periodic 4 x 4 x 2 cubic lattice of matter sites, 96 link qubits, as Borla et al. (arXiv:2612.25299) run it on hardware.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before the expansion is written or anything is computed. Known by then, from reading the two papers: the SU(2) qubit count 2(n-1)^3 + 3(n-1)^2, its electric term of Z strings on 4 or 6 qubits, and its magnetic term, an X string on 1 to 3 plaquette qubits times a control (-0.5)^c, where c counts the excited external links of the loop, 10 or 12 of them. Expanded in Pauli strings that control has up to 2^9 or 2^11 strings per loop, so the term cap is expected to be the first obstacle. The Z2 model has 32 six-body stars, 96 four-body plaquettes and 96 one-body X and Z fields, 320 terms.

### The instances

- **SU(2):** the n x n x n hyperhoneycomb lattice with fixed boundary conditions at n = 4, 81 qubits, g = 0.3 (the paper's ergodic coupling). H is equations (15) to (20) of the paper as printed: the independent qubits of its Table 1, the link parities of equation (17), the controls of equation (19) expanded with equation (20), and equation (12) for the type-c plaquettes at y > 0. Plaquettes and links outside the lattice are absent. Qubits in the order of the caption of its Figure 11: cells lexicographic in (x, y, z), then a, b, c, beta within a cell. Equal strings are merged, nothing is truncated, and the identity is dropped. Time t = 0.4, the time borrowed by the Heisenberg lattice and the Ising lattice, and epsilon = 1e-3.
- **Z2:** H = -J_s sum A_s - J_p sum B_p - sum (h_E Z + h_M X), equation (1) of the paper, A_s the product of Z over the six links at a vertex and B_p the product of X over the four links of a plaquette, on the periodic 4 x 4 x 2 lattice, at J_s = 1, J_p = 0.5, h_E = h_M = 0.3, the couplings of the paper's Figure 2 quench. Link (x, y, z, d) for d = x, y, z directions on qubit 3 (16 z + 4 y + x) + d. Time t = 1.6, the paper's four steps of 0.4, and epsilon = 1e-3.

The instances and times are not moved after measuring. A longer or shorter time, or a smaller lattice, is reported as a follow-up only.

### Criteria

- **R, the expansion is the paper's (SU(2) only).** On the 2 x 3 x 3 lattice at g = 0.3 the builder gives 16 qubits, real coefficients (imaginary parts below 1e-12 after merging), and the figures the paper reports for that lattice:
  - the spectral width within 1.6 of 126.4, which is 80 bins of 1.58 in the caption of its Figure 7 (an inference: the bins may not span the spectrum exactly);
  - the energies at 40% and 60% of the spectrum within 0.05 of 2.63 and 9.09, the "central 20%" of its Figure 8;
  - 615 eigenvalues in [5.7, 6] (its Figure 9), within 5%, by a kernel polynomial estimate if a full diagonalization does not fit in memory.
  The qubit counts 28 and 81 of the formula at n = 3 and 4 are also checked. A failure of R is a no-go for SU(2): the board could not claim the paper's Hamiltonian.
- **N, the term cap.** At most 20,000 terms after merging. Over the cap is a no-go for that instance. The largest lattice that fits is reported for information.
- **S, the bound is sound here.** On a lattice of the same model at 12 qubits or fewer (SU(2) 2 x 2 x 3 or 3 x 2 x 2, 9 qubits; Z2 an open 2 x 2 x 2 cube, 12 links), the bound is at least the exact error for Suzuki 4 and BM4 at several step counts. One violation is a no-go.
- **W, two formulas fit with room.** Suzuki 4 and BM4 baselines with real gridsynth words pass `structure()` and `certify()` at no more than 0.98 epsilon and at most 80% of the 60,000,000 units of work each (the report's rule), in at least one grouping. If only one fits, the verdict is go with a caution; if neither fits, no-go.
- **B, whole steps stay out of the ranking.** One step is at most a tenth of each baseline's T-count, so at least 10 steps.
- **E, a source.** The instance is the paper's (lattice, couplings) and is read at the source. The time is borrowed for SU(2) and is the hardware run's for Z2; the task would say so.

**Verdict rule,** per instance: go if R (SU(2) only), N, S, W and B hold. Whether the baselines rank anything new is reported and decides nothing.

### Reported next to them, not criteria

- Term weights, lambda_1 t, distinct angles a step.
- For SU(2), the term count at n = 3 (28 qubits) and the share of terms the controls add.

### Budget

A shared machine with about 5 GB free: heavy runs one at a time under the shared lock, and anything over ten minutes through the queue.

The section above is unchanged since that commit. Everything below was written after the measurements.

## Verdict

- **SU(2), 4 x 4 x 4, 81 qubits: no-go on N, the term cap.** The expansion has 82,992 terms, 4.1 times the cap of 20,000. Criterion R was not measured (see below), and N fails whatever R gives.
- **Z2 with matter, 4 x 4 x 2, 96 qubits: provisional go.** N holds (320 terms), and W and B hold on untuned formulas: Suzuki 4 and BM4 need 9% to 11% of the work cap and 27 to 57 steps. S (soundness on 12 qubits) and the tuned baselines with real words were queued and had not run when this note was written, so the go is conditional on them.

The spike is `spikes/gauge_3d.py`, tested in `tests/test_gauge_3d.py`. Nothing under `suite/`, `verify/` or `baselines/` changed. The bound is `verify/certified.py` at fc317ec.

## SU(2): the expansion

The geometry is read off equation (17) of the paper alone. Each link's list of plaquettes there gives every a, b and c loop as a set of links, and d, alpha and beta follow from (9). Checked (`tests/test_gauge_3d.py`):

- every a, b, c and d loop has 10 links and every alpha and beta loop 12, as (5) says;
- equations (10) and (12) hold as identities of link sets;
- the external links of (19) never lie on their own loop;
- with fixed boundaries, the plaquettes inside the lattice span exactly the qubits of Table 1, and those qubits are all inside and independent: 5, 9, 16, 28 and 81 qubits at 2 x 2 x 2, 2 x 2 x 3, 2 x 3 x 3, 3 x 3 x 3 and 4 x 4 x 4, matching (14);
- after expanding the controls (20) every coefficient is real (largest imaginary part 0), as it must be since an even number of external links is excited round any loop.

A first reading, with the Z side of the derived type-c plaquettes taken by the same relation as the X side, gave Z strings that anticommute with their own plaquette; that reading is wrong, and the construction above replaces it. The parity of a link is Z on every qubit whose loop holds it.

| lattice | qubits | terms | diagonal | lambda_1 t at t = 0.4 | heaviest string |
|---|---:|---:|---:|---:|---:|
| 2 x 2 x 3 | 9 | 488 | 24 | 62.2 | 8 |
| 2 x 3 x 3 | 16 | 3,221 | 45 | 190.5 | 13 |
| 3 x 3 x 3 | 28 | 15,249 | 81 | 491.2 | 15 |
| 4 x 4 x 4 | 81 | 82,992 | 240 | 1,878.2 | 21 |

Almost all terms come from the controls: a loop with k excited-link parities in its control expands into up to 2^(k-1) strings (512 for a 10-link loop in the bulk, 2,048 for a 12-link loop). At 81 qubits the median string weighs about 10.

**R was not run.** The check on 2 x 3 x 3 (spectral width against 126.4, energies at 40% and 60% against 2.63 and 9.09, 615 eigenvalues in [5.7, 6]) needs a kernel polynomial estimate on 65,536 states, a heavy job that was queued behind the shared lock. It would tell whether the expansion is the paper's, which matters for any later SU(2) task, not for this verdict.

## Z2: the bound

Two groups: every Z term (32 stars, 96 fields) and every X term (96 plaquettes, 96 fields). Stars and plaquettes share 0 or 2 links, so only the fields fail to commute with them. Expansion order 4, untuned formulas with exact rotations (`work --model z2`), both orders of the two groups:

| formula | Z group | factors | rotations a step | work | of the cap | steps, bound <= eps/2 | steps, <= 0.98 eps | T estimate |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Suzuki 4 | outer | 11 | 1,728 | 5,240,512 | 8.7% | 57 | 48 | 8.5e6 |
| Suzuki 4 | inner | 11 | 1,792 | 5,380,448 | 9.0% | 55 | 47 | 8.5e6 |
| BM4 | outer | 13 | 2,048 | 6,460,288 | 10.8% | 32 | 28 | 5.6e6 |
| BM4 | inner | 13 | 2,112 | 6,600,224 | 11.0% | 32 | 27 | 5.8e6 |

- **W:** both formulas at about a tenth of the cap, far under the 80% rule, so much longer formulas fit too. Expansion order 6 did not finish within two minutes and was not measured.
- **B:** at least 27 steps, so one step is at most 3.7% of the T-count.
- **For information:** each factor has two angles (stars and Z field, or plaquettes and X field), so word reuse is trivial, as on the Ising lattice; the task ranks the formula, the step count and the precision on terms of weight 4 and 6. lambda_1 t = 220.16.

## What is still to run

All queued as one job, `nq` 147 (`run_all.sh` in `synthesis-challenge-archive/pilots-scan-five/gauge3d/`, output in its `out/`):

- the work table above, again under the lock;
- the Suzuki 4 and BM4 baselines with real gridsynth words, seeded with `baselines/baselines.py --certified` on the suite branch;
- S: `exact --order 4 bm4 --steps 4 16 64` on the open Z2 2 x 2 x 2 cube (12 qubits) and SU(2) 2 x 2 x 3 and 3 x 2 x 2 (9 qubits);
- R: `check-su2 --moments 8000 --vectors 24`.

On tiny lattices (SU(2) 2 x 2 x 2, Z2 open 2 x 2 x 1) the bound was 10 to 150 times the exact error for both formulas at 1, 4 and 16 steps, with no violation; that is a smoke test, not criterion S.

## What this does not show

- That the board's SU(2) expansion is the paper's Hamiltonian (R).
- Any tuned T-count, or a certified baseline.
- Whether a contributor can do better than the formula, steps and precision on Z2.

## What would make a retry worthwhile

- **SU(2):** a term format that takes a diagonal control times an X string as one term, so that a loop costs one entry, not up to 2,048; or a smaller lattice (3 x 3 x 3, 28 qubits, 15,249 terms, inside the cap), which is under the 36 qubits of the smallest bound task and has lambda_1 t = 491 at t = 0.4.
- **Z2:** the queued checks, then a suite pull request.
