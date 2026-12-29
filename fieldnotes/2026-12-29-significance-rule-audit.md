---
title: "Leave-one-out significance rule audit across all real suite 0.17.0 frontiers"
date: 2026-12-29
author: "@MathysRennela"
agent_model: "Gemini"
agent_harness: "Antigravity"
---

## Summary

Following `fieldnotes/2026-12-28-v02-arith-reopen-pilot.md` and issue #524, this note runs a leave-one-out false-positive audit across **all real task and family frontiers** in suite `0.17.0` (13 targets with Pareto frontier size ≥ 2, 31 frontier points total) using `research/audit_significance_rules.py`.

Even without an arithmetic track, the current board rule (`verify/frontier.py`: 5% cut on count or depth against any existing point with `old.ancillas <= new.ancillas`) produces **16/31 (51.6%)** leave-one-out false positives across real frontiers — including **5/7 (71.4%)** on `molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3`.

- `ratio_10pct_5` and `hybrid_ratio10_nonprox_5` cut the rate to **1/31 (3.2%)**.
- `eps_dominance_5` cuts the rate to **0/31 (0.0%)**.

No change to `verify/frontier.py` or `suite/suite.json` is made in this PR so that historical levels under suite `<= 0.17.0` remain unchanged pending a maintainer decision on the suite `0.18.0` bump.

## Audit results (`research/audit_significance_rules.py`)

Each frontier point is held out in turn and tested against the remaining points of its own contemporaneous Pareto frontier. Any held-out point that clears the rule is counted as a leave-one-out false positive.

### Aggregate leave-one-out false-positive rate

| Rule | False positives | Total frontier points | Rate |
| --- | ---: | ---: | ---: |
| `current_board_5` | 16 | 31 | 51.6% |
| `bucket_pow2_5` | 4 | 31 | 12.9% |
| `ratio_10pct_5` | 1 | 31 | 3.2% |
| `ratio_10pct_10` | 2 | 31 | 6.5% |
| `hybrid_ratio10_nonprox_5` | 1 | 31 | 3.2% |
| `hybrid_ratio10_nonprox_10` | 2 | 31 | 6.5% |
| `eps_dominance_5` | 0 | 31 | 0.0% |

### Per-target breakdown

| Target | |F| | `current_board_5` | `bucket_pow2_5` | `ratio_10pct_5` | `hybrid_10_5` | `hybrid_10_10` | `eps_dominance_5` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3` | 7 | 5/7 | 3/7 | 0/7 | 0/7 | 1/7 | 0/7 |
| `block-encoding.h4-chain-sto3g-8q-delta1e-2` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `block-encoding.h8-chain-sto3g-16q-delta1e-2` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.hubbard-1x4-8q-controlled-t0.28-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.hubbard-2x2-8q-uncontrolled-t0.26-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.hubbard-chain-couplings-t0.97-eps1e-3` | 2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `lattice-evolution.hubbard-chain-t0.97-eps1e-3` | 2 | 1/2 | 1/2 | 1/2 | 1/2 | 1/2 | 0/2 |
| `molecular-evolution.h4-chain-8q-uncontrolled-t0.62-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `molecular-evolution.lih-8q-controlled-t0.63-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |
| `molecular-evolution.n2-stretched-10q-uncontrolled-t0.64-eps1e-3` | 2 | 1/2 | 0/2 | 0/2 | 0/2 | 0/2 | 0/2 |

Why `current_board_5` inflates records: whenever a frontier holds a low-ancilla point `A` and a higher-ancilla point `B` that trades extra workspace for lower count/depth (for example 0 vs 4 ancillas on H₄, or 6 vs 7 ancillas on BeH₂), `B` clears a 5% cut against `A` even though `A` and `B` represent incomparable trade-offs.

## Trade-off analysis

- **`current_board_5`:** catches every genuine gain, including those that spend extra ancillas, but misclassifies almost every higher-ancilla frontier point (51.6% here, ~94–95% on dense arithmetic curves) as a significant record against a lower-ancilla point.
- **`bucket_pow2_5`:** reduces the real-frontier rate to 12.9%, but still leaks 3/7 on `beh2-stretched-10q` and ~47–61% on dense arithmetic curves because wide power-of-two buckets still contain steep trade-offs.
- **`ratio_10pct_5` / `hybrid_ratio10_nonprox_5`:** drops the real-frontier rate to 3.2% (only 1/2 on `hubbard-chain-t0.97-eps1e-3`, where two 0-ancilla points trade depth for count). The non-proximity clause rejects tiny near-duplicate steps around dense curves.
- **`eps_dominance_5`:** eliminates all false positives on both real suite `0.17.0` frontiers (0/31) and dense arithmetic frontiers (0/54). The cost is stricter detection of **depth-vs-count** trade-offs at equal ancillas: a point that cuts T-count by 30% while raising T-depth by 1% is still Pareto-advancing, but would not be labeled "significant" under strict `eps_dominance_5`.

## Proposed versioned migration (suite `0.18.0`)

1. **Do not retroactively rewrite historical levels.** Every entry merged under suite `<= 0.17.0` keeps its recorded level and witness under rule `v1` (`current_board_5`).
2. **Introduce a versioned significance rule field** in `suite/suite.json` (e.g. `"significance_rule": "eps_dominance_5"` or `"hybrid_ratio10_nonprox_5"`) starting at suite `0.18.0`.
3. **Replay by rule version:** `verify/frontier.py` dispatches on the rule version recorded at merge time, so historical entries keep `v1` badges while new `0.18.0+` entries are judged under `v2`.
4. **Recommendation:** adopt **`eps_dominance_5`** (with a documented note that Pareto trade-offs spending ancillas or raising depth still advance the frontier and earn board-advancing status, even when not marked significant). If maintainers prefer to keep count-for-depth trade-offs eligible for significance at fixed ancillas, **`hybrid_ratio10_nonprox_5`** is the runner-up (3.2% false positives on real frontiers, 5.6–21.1% on dense arithmetic curves).

## Reproduction

```bash
uv run --frozen python research/audit_significance_rules.py
uv run --frozen python research/audit_significance_rules.py --json
uv run --frozen python -m pytest tests/test_audit_significance_rules.py -v
```
