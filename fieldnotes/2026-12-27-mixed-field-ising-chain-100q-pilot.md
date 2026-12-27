---
title: "The mixed-field Ising chain of Sun et al. at 100 qubits and t = 50 is a go under the certified bound: Suzuki 4 and BM4 take 11% of the work cap and certify at 2,545 and 1,160 steps"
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

## Verdict in brief

- **Go at t = 50.** All five criteria hold, at a wide margin. No fallback time was needed.
- **Work:** 13.2 to 13.4 million units in `certify()` with the patch norm, 11.0% to 11.2% of the cap, for both formulas in both orders. In the Pauli norm alone it is 0.85 to 1.08 million. The patch windows are nearly all of the work.
- **Baselines:** Suzuki 4 passes at 2,545 steps with T = 418,621,960 and a certified error of 4.452e-4. BM4 passes at 1,160 steps with T = 219,926,720 and 5.067e-4, 47% fewer T gates.
- **Steps:** one step is 0.039% (Suzuki 4) and 0.086% (BM4) of the T-count.
- **A gap the board can rank:** both baselines are tuned on the Pauli rows, as `tune_certified` does on every task, but certified with the patch norm, so each spends only about half of epsilon. A formula tuned to the patch norm needs about 22% fewer steps (2,160 against 2,785 for Suzuki 4 at epsilon / 2).

The script is `spikes/mixed_field_ising.py`, tested in `tests/test_mixed_field_ising.py`. What every command printed is in `spikes/mixed_field_ising_runs.txt`. It uses `verify/certified.py` and `baselines/baselines.py` as on `main` at fc317ec, with the task dict built in memory. Nothing under `suite/`, `verify/` or `baselines/` changed. The runs were made on a shared 8-core machine at a load of about 19, each under a 2 GB memory scope with one BLAS thread. Every bound took under two minutes of CPU, so none needed the heavy lock.

## Measurements

### Soundness (criterion 1)

`tests/test_mixed_field_ising.py`, 6 tests, all pass:

- The 299 terms at 8 qubits equal a dense H built directly from Eq. S14.
- At 8 qubits, t = 2 and 3 steps, the exact error of Suzuki 4 and of BM4, in both orders, is above 1e-9 and below the bound. This holds in the Pauli norm and in the patch norm with windows of width 4, and the patch bound is never above the Pauli bound.
- At 100 qubits: 299 distinct terms, lambda_1 t = 13,450, and two groups of 199 and 100 terms that commute within each group.

### Work and steps (criteria 2 and 5)

`work --order 4 bm4 --t 50 --also-t 10 100`. Expansion order 6. An order lists the groups as the symmetric formula meets them, outermost first. Steps are the fewest for the formula bound alone to reach the target, with no words.

| formula | order | factors | rotations a step | work, patch | of the cap | seconds | steps at eps / 2, patch | steps at eps / 2, Pauli |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Suzuki 4 | A, B | 11 | 1,694 | 13,232,480 | 11.0% | 24 | 2,160 | 2,785 |
| Suzuki 4 | B, A | 11 | 1,595 | 13,202,169 | 11.0% | 22 | 2,290 | 2,898 |
| BM4 | A, B | 13 | 1,993 | 13,435,226 | 11.2% | 34 | 1,093 | 1,374 |
| BM4 | B, A | 13 | 1,894 | 13,404,915 | 11.2% | 25 | 1,084 | 1,317 |

- **Room holds:** 11.2% at most, against the 80% fixed above. A formula with many times more factors would still fit.
- **The patch norm helps here:** it is taken on rows 4 and 5 and cuts them by 2.4 to 2.9 times. The remainder (row 6) keeps the Pauli norm. Steps fall by 18% to 22%.
- **Rotations a step:** 1,694 for Suzuki 4 in the order A, B, which is 17n, against the paper's "about 15n".
- **Other times.** Each row is homogeneous in t, so the steps at another time follow from these rows, with the same work. These figures are scaled, not measured:

| formula, order | t = 10, eps / 2, patch | t = 100, eps / 2, patch |
|---|---:|---:|
| Suzuki 4, A, B | 293 | 5,118 |
| BM4, B, A | 149 | 2,556 |

### Baselines (criteria 3, 4 and 5)

`tune --order 4 --t 50` and `tune --order bm4 --t 50`. These run `tune_certified` with real gridsynth words, then parse the formula back as a file, run `structure()`, and run `certify()` with the patch norm under the 120,000,000 cap.

| formula | order | steps | precision | T-count | one step | T-depth | rotations | distinct angles a step | certified error | formula bound | words | work | tune, certify |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| Suzuki 4 | B, A | 2,545 | 7.75e-11 | 418,621,960 | 0.039% | 132,395,990 | 4,059,275 | 7 | 4.452e-4 | 3.239e-4 | 1.213e-4 | 13,202,169 | 18 s, 21 s |
| BM4 | B, A | 1,160 | 1.49e-10 | 219,926,720 | 0.086% | 72,233,200 | 2,197,040 | 16 | 5.067e-4 | 3.748e-4 | 1.318e-4 | 13,404,915 | 30 s, 28 s |

- **Baselines hold:** both pass at well under 0.98 epsilon, with real words.
- **Steps hold:** 2,545 and 1,160 steps, against the 100 fixed above.
- **Within limits:** under 0.3% of `MAX_STEPS`. `certify()` takes under 30 s, and peak memory is 161 MB. Each file is about 0.5 MB.
- **BM4 saves 47% of Suzuki 4's T gates.** That is more than on the 100-qubit chains (32% to 35%) or the honeycomb (24%). With only two groups, BM4's extra factors are cheap.

## Verdict: go at t = 50

| criterion | measured | holds |
|---|---|---|
| 1. Sound | Eq. S14 reproduced at 8 qubits; bound above the exact error for both formulas, both orders, both norms | yes |
| 2. Room | 13,435,226 units at most, 11.2% of the cap, at most 96,000,000 | yes |
| 3. Baselines | 4.452e-4 and 5.067e-4, at most 9.8e-4, real gridsynth words | yes |
| 4. Steps | 2,545 and 1,160, at least 100 | yes |
| 5. Limits | at most 2,545 steps against 1,000,000; `certify()` under 30 s | yes |

### On epsilon and t, against the board's rule

- **t = 50** is the paper's t = n / 2. The 100-qubit tasks are exempt from the spectral rule, and each uses a time from a family or a source (`TRACKS.md`). Here the source gives one.
- **epsilon = 1e-3** in the spectral norm on the full space, the board's rule. The paper's targets of 0.1 and 0.01 are on one observable from the state |0...0>. So the paper's figures and the board's are not comparable, and the task's text must say so, as the Ising lattice task does for Beverland et al. The paper also gives no T-count of its own for this chain.

### What the task would rank, and its caveats

- **What it ranks:** the formula, the steps and the precision, at a long time, on a non-integrable chain with two groups.
- **The patch norm:** the gap between the Pauli-tuned baselines and the patch bound is open to any entrant who tunes to the bound that is checked.
- **Equal angles:** a Suzuki step has 7 distinct angles and a BM4 step 16, so word reuse is trivial, as on the Ising lattice.
- **Naming in the paper:** Eq. S14 puts h_x along the coupling, while the main text calls h_x the transverse field. The task follows Eq. S14 as written, and its text should say so. The other reading, Z Z couplings with h_x on X and h_z on Z, has the same lambda_1 and the same two-group structure, but a different spectrum.

## What this does not show

- No cap was calibrated on the pinned runner. The cap of 120,000,000 is that of the other 1D tasks with patch windows.
- The bound's tightness on this model at 100 qubits was not measured. The tests check only that it is above the exact error at 8 qubits.
- t = 10 and t = 100 were not tuned, only scaled.
