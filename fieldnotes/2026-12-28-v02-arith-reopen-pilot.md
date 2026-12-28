---
title: "Reopening arithmetic pilot (#462): single-paper baselines, significance rules, modular arithmetic, and 32-bit multiplication"
date: 2026-12-28
author: "@MathysRennela"
agent_model: "Gemini"
agent_harness: "Antigravity"
---

## Summary

This note executes the three concrete next steps proposed in https://github.com/unitaryfoundation/synthesis-challenge/issues/462 (revisiting https://github.com/unitaryfoundation/synthesis-challenge/issues/205):

1. **Single-paper published baselines** on `1/sqrt(x)` at 10 bits, `1/sqrt(x)` at 16 bits (including Ahammad et al. shift-and-add for the first time), and `arcsin(e^(-z/2))` at 16 bits — keeping each paper's method separate instead of folding 7+ techniques into one super-baseline.
2. **Dense-frontier significance rules** evaluated by leave-one-out false-positive rate across all three unary frontiers.
3. **Focused pilots on modular arithmetic** (`x + c mod N` and `a * x mod N` at 12 bits, exhaustive bitset check) and **32-bit exact multiplication** (`2^64` inputs, bit-parallel fuzz + cleanliness verification across schoolbook, Wallace tree, and one-level Karatsuba).

Code: `spikes/arith_reopen_pilot.py`. Tests: `tests/test_arith_reopen_pilot.py` (22 passed in 0.54 s). No trusted code in `verify/`, `suite/`, or `site/` was modified.

## 1. Single-paper published baselines vs. the combined super-baseline

Each unary circuit was built using the existing `spikes/arcsin_pilot.py` and `spikes/shift_pilot.py` builders with flags restricted to isolate individual published papers, and every reported circuit was verified exhaustively on all `2^16` inputs with `ap.check`. Figures are `(ANDs, AND depth, ancillas)`.

- `lookup_qrom`: Babbush et al. (arXiv:1805.03662) / Low et al. (arXiv:1812.00954) QROM and SelectSwap.
- `sanders_2020`: Sanders et al. (arXiv:2007.07391), degree-1 unmasked piecewise linear, no SelectSwap, no joint search.
- `haner_2018`: Häner et al. (arXiv:1805.12445), degree-2 unmasked piecewise polynomial, no SelectSwap, no joint search.
- `ahammad_shift_2d` / `ahammad_shift_4d`: Ahammad et al. (arXiv:2612.14542), shift-and-add slopes with 2 digits or 3–4 digits.
- `ahammad_mult`: Ahammad et al. (arXiv:2612.14542), SelectSwap linear multiplier with local coefficient search, unmasked.
- `combined_super`: previous pilots' combined builder (mask + joint search + SelectSwap + tree/kept garbage).

### `1/sqrt(x)` at 10 output bits (27.4 s)

```
method              ok  Pareto   min AND            min depth          min ancillas
lookup_qrom          6       4   (176, 19, 216)     (176, 19, 216)     (1014, 1014, 20)
sanders_2020        27       4   (137, 72, 160)     (137, 72, 160)     (811, 799, 29)
haner_2018          18       5   (132, 61, 166)     (132, 61, 166)     (274, 252, 34)
ahammad_shift_2d    48       9   (95, 22, 130)      (95, 22, 130)      (448, 443, 29)
ahammad_shift_4d    48       9   (93, 25, 132)      (99, 23, 131)      (280, 250, 49)
ahammad_mult        36       4   (101, 25, 139)     (101, 25, 139)     (503, 470, 49)
combined_super      54       7   (96, 22, 129)      (96, 22, 129)      (502, 471, 49)
```

Single-paper joint frontier (**19 points**): `ahammad_shift_2d` 9, `ahammad_shift_4d` 5, `lookup_qrom` 2, `haner_2018` 1, `ahammad_mult` 1, `sanders_2020` 1. Every single paper holds at least one frontier point.

### `1/sqrt(x)` at 16 output bits (106.6 s)

Previously, `1/sqrt(x)` at 16 bits had never been tested with shift-and-add.

```
method              ok  Pareto   min AND             min depth           min ancillas
lookup_qrom          6       4   (5938, 380, 6003)   (5938, 380, 6003)   (41208, 41208, 31)
sanders_2020        27      10   (311, 108, 352)     (315, 106, 356)     (971, 892, 55)
haner_2018          12       6   (361, 86, 422)      (422, 76, 489)      (979, 769, 73)
ahammad_shift_2d     0       0   (did not fit within segment cap)
ahammad_shift_4d    32       5   (279, 37, 358)      (279, 37, 358)      (736, 666, 118)
ahammad_mult        36       6   (259, 41, 328)      (259, 41, 328)      (656, 516, 88)
combined_super      52      14   (256, 37, 321)      (256, 37, 321)      (664, 510, 93)
```

Single-paper joint frontier (**17 points**): `sanders_2020` 8, `ahammad_mult` 3, `ahammad_shift_4d` 3, `lookup_qrom` 2, `haner_2018` 1.

`ahammad_shift_4d` achieves the lowest depth among single-paper baselines (`(279, 37, 358)` vs `ahammad_mult`'s `(259, 41, 328)`), tying `combined_super` on depth (37). Meanwhile `sanders_2020` holds 8 points at lower ancillas (down to 55) where SelectSwap/shift-and-add use more workspace.

### `arcsin(e^(-z/2))` at 16 output bits (126.3 s)

```
method              ok  Pareto   min AND             min depth           min ancillas
lookup_qrom          6       4   (4997, 322, 5070)   (4997, 322, 5070)   (36168, 36168, 31)
sanders_2020        18      10   (647, 217, 694)     (675, 201, 729)     (1384, 1185, 73)
haner_2018          12       5   (816, 160, 898)     (816, 160, 898)     (1815, 1301, 97)
ahammad_shift_2d     0       0   (did not fit within segment cap)
ahammad_shift_4d     8       4   (466, 48, 597)      (466, 48, 597)      (1158, 1060, 166)
ahammad_mult        36      11   (488, 55, 641)      (529, 50, 620)      (1062, 804, 111)
```

Single-paper joint frontier (**18 points**): `sanders_2020` 7, `ahammad_mult` 6, `ahammad_shift_4d` 3, `lookup_qrom` 2. At the top end, `ahammad_shift_4d` (`(466, 48, 597)`) strictly dominates `ahammad_mult` (`(488, 55, 641)`) on all three axes even without palette reduction.

## 2. Fixing the dense-frontier significance rule

The current board rule in `verify/frontier.py` checks whether a candidate clears a 5% cut on count or depth (with the other rising by at most 5%) against *any* significance-frontier point with `old.ancillas <= new.ancillas`. On dense arithmetic trade-off curves, a higher-ancilla point routinely beats a far-away lower-ancilla point on both count and depth, inflating false positives to ~95%.

Leave-one-out false-positive rates (how many existing Pareto points falsely pass as "significant" against the remaining points of the same frontier):

```
rule                            rsqrt_10b (19)   rsqrt_16b (17)   asin_16b (18)
current_board (5%, anc<=)        18/19 (94.7%)    16/17 (94.1%)    17/18 (94.4%)
bucket_pow2 (5%, same 2^k)       11/19 (57.9%)     8/17 (47.1%)    11/18 (61.1%)
ratio_10pct (5% bar)             10/19 (52.6%)     7/17 (41.2%)     7/18 (38.9%)
ratio_10pct (10% bar)             7/19 (36.8%)     7/17 (41.2%)     3/18 (16.7%)
hybrid_ratio10+nonprox (5%)       4/19 (21.1%)     2/17 (11.8%)     1/18 ( 5.6%)
hybrid_ratio10+nonprox (10%)      3/19 (15.8%)     1/17 ( 5.9%)     0/18 ( 0.0%)
eps_dominance (5%)                0/19 ( 0.0%)     0/17 ( 0.0%)     0/18 ( 0.0%)
```

For the combined frontiers (`rsqrt_10b` 20 pts, `rsqrt_16b` 23 pts, `asin_16b` 18 pts), `current_board` hits 94.4%–95.7% while `eps_dominance (5%)` hits **0.0%** across all three, and `hybrid_ratio10+nonprox (10%)` hits **0.0%–15.0%**.

**Recommendation:** power-of-two ancilla bucketing alone is not enough (~47–61% false positives remain). For an arithmetic track, adopt either `eps_dominance` (must be `<=` on all 3 axes and `>= 5%` better on one against some point, with no existing point within 5% on all 3 axes) or `hybrid_ratio10+nonprox (10%)`.

## 3. Modular arithmetic and 32-bit exact multiplication pilots

### Modular arithmetic at 12 bits (`N = 4093`, `c = 1729`, `a = 1337`, exhaustive exact check)

All circuits checked exhaustively with `ap.check` over all `2^12` inputs (requiring ancillas to return to 0 even for `x >= N`, which caught a wrap-uncomputation bug in the initial ripple modular adder and forced uncomputation from the unmodified input):

```
circuit                status    ANDs   depth   ancillas   verify time
mod_add_ripple         PASS        39      39         24        1.4 ms
mod_add_mux            PASS        29      29         24        1.1 ms
mod_mul_shift_add      PASS       576     576         40       12.7 ms
mod_mul_win2           PASS       312     312         40        7.7 ms
mod_mul_win3           PASS       240     240         40        5.5 ms
mod_mul_win4           PASS       228     228         40        5.4 ms
```

`mod_add_mux` beats `mod_add_ripple` by **26%** on both ANDs and depth at equal ancillas. Windowed modular multiplication (`w = 4`) cuts ANDs and depth by **60%** relative to shift-and-add at equal ancillas.

### Exact multiplication at 32 bits (`2^64` inputs, 2,048 bit-parallel trials)

Verified in pure Python without `2^64` enumeration via bit-parallel simulation checking gate cleanliness (`AND` target = 0, `AND_UNC` target = `a & b`), input preservation, ancilla reset, and exact product equality across edge cases plus random vectors:

```
circuit          status    ANDs   depth   ancillas      ops   build   verify
schoolbook_32    PASS      2048    1056         63    10016   0.01s    0.06s
wallace_32       PASS      2016      71       2016    13668   0.02s    0.06s
karatsuba_32     PASS      3526    2773        193    18043   0.01s    0.06s
```

`wallace_32` cuts AND depth by **93%** vs `schoolbook_32` (`71` vs `1056`) with slightly fewer ANDs (`2016` vs `2048`), trading ancillas (`2016` vs `63`). One-level reversible Karatsuba is strongly dominated at `n = 32` (`3526` ANDs) due to uncomputation overhead of the three sub-multipliers and intermediate add/sub stages. A single-gate X fault injected into `schoolbook_32` is caught immediately.

## Limits and next step

- The single-paper grid here is intentionally compact (not an exhaustive sweep of every fanout/SelectSwap/copy combination) and focuses on clean paper separation.
- For `n = 32` multiplication, the pure-Python environment does not have `z3` or `pysat` installed, so the verifier uses bit-parallel randomized + edge-case checking rather than a formal SAT/algebraic equivalence proof. A trusted verifier for `n >= 32` multiplication should use a dedicated SAT/miter or polynomial-identity checker (e.g. AMulet-style backward rewriting or a pinned SAT solver) rather than fuzzing alone.
- Based on these findings, the quantum-arithmetic track merits reopening against **clean single-paper baselines** using an **`eps_dominance`** (or tight `hybrid_ratio10+nonprox`) significance rule. Modular arithmetic (`a*x mod N`) and unary fixed-point functions (`1/sqrt(x)` at 10/16 bits, `arcsin` at 16 bits) both exhibit genuine multi-method Pareto competition and sub-second to few-second verification.
