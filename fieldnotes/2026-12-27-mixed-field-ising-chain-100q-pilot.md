---
title: "Mixed-field Ising chain at 100 qubits, t = 50, under the certified bound: pilot (criteria fixed before measuring)"
date: 2026-12-27
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

## Question

The 2026 arXiv scan ranked this second among the tasks the board has not proposed. Sun et al., "Quantum-classical crossover in fault-tolerant quantum dynamics simulation" (arXiv:2607.16116), give a fault-tolerant crossover estimate for mixed-field Ising dynamics, with the model, size and time all stated. Does their 100-site open chain at t = n / 2 = 50 make a task checked by the bound of `verify/certified.py`, with the patch norm of PR 392, at the board's epsilon = 1e-3 on the full space?

## What the paper states (read on arxiv.org, HTML of v1)

- **Hamiltonian, Eq. S14 (Supplementary S1.2.1):** H = h_x sum_{j=1}^{N} X_j + h_z sum_{j=1}^{N} Z_j + J sum_{j=1}^{N-1} X_j X_{j+1}. The paper splits it as A = h_x sum X_j + J sum X_j X_{j+1} and B = h_z sum Z_j. This is the only explicit formula for the model in the paper.
- **Parameters (Sec. IV):** "Ising coupling J = 1 and transverse and longitudinal fields h_x = 0.8 and h_z = 0.9, respectively", on "a chain of n sites with open boundary conditions". In Eq. S14 the h_x field is along the coupling, so the main text's names "transverse" and "longitudinal" do not match Eq. S14. The pilot takes Eq. S14 as written.
- **Time (Sec. IV):** "The target evolution time is set to t = n/2 for 1D systems". Table 1 also lists t = n.
- **Formula:** fourth-order product formula; "one fourth-order Trotter step needs about 15n rotation gates" (S1.3).
- **Error target:** an additive error epsilon on an observable's expectation value, with 0.1 and 0.01 in Table 1 (and 10^-3 in the supplementary tables). It is not the spectral norm on the full space. The paper states no T-count of its own for this chain.

## Go/no-go criteria, fixed before any measurement

This section is committed on its own, before the model is built in code or anything is computed on it.

### The instance

- **Model:** Eq. S14 with N = 100, J = 1, h_x = 0.8, h_z = 0.9, open boundaries. Site j of the paper is qubit j - 1. Terms in the file: the 99 couplings X_j X_{j+1}, then the 100 X fields, then the 100 Z fields, 299 terms, lambda_1 = 269.
- **Time and error:** t = 50 and epsilon = 1e-3 in the phase-invariant spectral norm on the full space, the board's rule for the evolution tracks (issue 303). Uncontrolled.
- **The check:** `verify/certified.py` as on `main` at fc317ec, with `"patch_windows": {"shape": "chain", "width": 8}` as on the other 1D tasks at 100 qubits, and their cap of 120,000,000 units of work. Expansion order 6, `CERTIFIED_EXPANSION`, as for every 1D task.
- **Groups:** two, by Pauli letter: A (the couplings and the X fields), then B (the Z fields), the paper's own split and `baselines.split_terms(..., "pauli-type")`.

### Criteria

1. **Sound.** The builder reproduces Eq. S14 term by term at 8 qubits against a dense matrix built directly from the formula, and the bound is above the exact formula error at 8 qubits for Suzuki 4 and BM4.
2. **Room.** Suzuki 4 and BM4 each take at most 80% of the cap, 96,000,000 units, in `certify()` (patch norm included), in the order A, B and in the order B, A.
3. **Baselines.** `tune_certified` of `baselines/baselines.py`, with Suzuki 4 and with BM4, gives formulas that pass `certified.structure()` and `certified.certify()` under the cap with a certified error of at most 0.98 epsilon, every rotation a real gridsynth word.
4. **Steps.** Each of those baselines has at least 100 steps, so that one whole step is at most 1% of its T-count.
5. **Within the verifier's limits.** Steps at most `MAX_STEPS` = 1,000,000, and one `certify()` of a baseline under 10 minutes on this machine.

**Verdict rule.** Go at t = 50 if 1 to 5 all hold. If 2, 3 or 5 fails at t = 50, the same criteria are judged at t = sqrt(n) = 10, the paper's 2D time and the fallback the scan names, and a go there is a go at t = 10. Otherwise no-go.

### Reported next to them, not criteria

- The rows of the bound with and without the patch norm, so the patch norm's gain on this model is on record.
- Rotations a step against the paper's "about 15n".
- The figures at t = 100 (the paper's t = n), work being independent of t.
- Distinct angles a step: equal coefficients make word reuse trivial, as on the Ising lattice task.

### Budget

Heavy commands under the shared lock, one at a time; anything over 10 minutes through the queue.
