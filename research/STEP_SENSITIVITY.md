# Step-count and rounding-sensitivity report

Generated from suite `0.18.0` by `research/step_sensitivity.py`.
Tasks and families are flagged as **rounding-sensitive** when a frontier or best-general formula entry has `steps <= 20` (one whole step is at least 5% of T-count) and its certified formula bound at `steps - 1` is within `1.5ε` (meaning one rounding or modest improvement can drop a whole step), or when a committed fieldnote documents a step-count cliff on that task.

Notes:
- `Bound(r-1) / ε` is the formula's certified commutator bound when rescaled to `steps - 1`, computed directly by `verify/certified.py` (excluding word/block error). Values below `1.00` mean the formula bound alone already passes at `steps - 1` (e.g. tightened by patch windows or limited by word error).
- `Expansion order` is the commutator bound's expansion order from the formula header, not the product formula's order.
- Circuit-level submissions do not carry a `steps` header in `circuit.txt`; those are shown as `—`.

## Flagged rounding-sensitive frontiers

| Task / family | Frontier steps | Best general steps | Min Bound(r-1) / ε | Cliff note |
| --- | --- | --- | ---: | --- |
| `molecular-evolution.lih-8q-controlled-t0.63-eps1e-3` | `lih-parity-echo`: —, `lih-8q-orbrot-duhamel-mitm`: — | `lih-8q-qiskit-default`: — | — | one-step floor on controlled LiH ([note](fieldnotes/2026-12-24-baseline-headroom.md)) |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `heisenberg-chain-100q-bm4-local-blocks`: 7, `heisenberg-chain-100q-fitted-splitting`: 6 | `baseline-heisenberg-chain-100q-suzuki4-certified`: 12 | 0.25 | one whole step is ~1/6 to 1/7 of total T-count ([note](fieldnotes/2026-12-25-family-fitted-splitting-pilot.md)) |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `hubbard-chain-100q-bm4-local-blocks`: 9, `hubbard-chain-100q-fitted-splitting`: 7 | `baseline-hubbard-chain-100q-suzuki4-certified`: 16 | 0.27 | formula bound at steps - 1 is 0.27ε |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3` | `tfim-10x10-100q-fitted-splitting`: 8 | — | 1.10 | formula bound at steps - 1 is 1.10ε |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3-mixed` | `baseline-heisenberg-chain-100q-bm4-certified-mixed`: 7 | — | 0.33 | formula bound at steps - 1 is 0.33ε |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3-mixed` | `baseline-hubbard-chain-100q-bm4-certified-mixed`: 9 | — | 0.52 | formula bound at steps - 1 is 0.52ε |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3-mixed` | `baseline-tfim-10x10-100q-suzuki4-certified-mixed`: 17 | — | 1.03 | formula bound at steps - 1 is 1.03ε |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3-mixed` | `baseline-schwinger-truncated-100q-bm4-certified-mixed`: 6 | — | 0.94 | formula bound at steps - 1 is 0.94ε |
| `lattice-evolution.heisenberg-chain-t0.4-eps1e-3` | `heisenberg-chain-family-fitted-splitting`: — | `heisenberg-chain-o4-paired-rotations`: — | — | whole-step counts decide rankings between 8q and 10q ([note](fieldnotes/2026-12-22-v02-size-scaling.md)) |
| `lattice-evolution.hubbard-chain-t0.97-eps1e-3` | `hubbard-chain-family-fitted-splitting`: —, `baseline-hubbard-chain-bm4-even-odd-hopping-parallel`: — | `hubbard-chain-o4-paired-rotations`: — | — | whole-step counts decide rankings between 8q and 10q ([note](fieldnotes/2026-12-22-v02-size-scaling.md)) |

## All formula-step entries on task and family frontiers

| Task / family | Entry | Role | Steps | Expansion order | T-count | T / step | Bound(r-1) / ε |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `heisenberg-chain-100q-bm4-local-blocks` | frontier | 7 | 6 | 838,320 | 119,760.0 | 0.38 |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `heisenberg-chain-100q-fitted-splitting` | frontier | 6 | 6 | 1,567,248 | 261,208.0 | 0.66 |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `baseline-heisenberg-chain-100q-suzuki4-certified` | best general | 12 | 6 | 2,558,232 | 213,186.0 | 0.25 |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `hubbard-chain-100q-bm4-local-blocks` | frontier | 9 | 6 | 1,125,990 | 125,110.0 | 0.44 |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `hubbard-chain-100q-fitted-splitting` | frontier | 7 | 6 | 1,438,248 | 205,464.0 | 0.96 |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `baseline-hubbard-chain-100q-suzuki4-certified` | best general | 16 | 6 | 3,018,176 | 188,636.0 | 0.27 |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3` | `ring100-parallel-singlets` | frontier | 4240 | 6 | 731,255,840 | 172,466.0 | 0.75 |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3` | `ring100-paired-singlets` | frontier | 4240 | 6 | 946,117,840 | 223,141.0 | 0.75 |
| `lattice-evolution.ising-mixed-chain-100q-t50-eps1e-3` | `baseline-ising-mixed-chain-100q-bm4-certified` | frontier | 1160 | 6 | 219,926,720 | 189,592.0 | 0.38 |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3` | `tfim-10x10-100q-fitted-splitting` | frontier | 8 | 7 | 1,053,760 | 131,720.0 | 1.10 |
| `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3` | `hubbard-10x5-100q-fitted-splitting` | frontier | 39 | 4 | 14,233,440 | 364,960.0 | 0.83 |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3` | `schwinger-truncated-100q-fitted-splitting` | frontier | 4 | 4 | 1,271,872 | 317,968.0 | 2.76 |
| `lattice-evolution.schwinger-truncated-100q-t14-eps1e-3` | `baseline-schwinger-truncated-100q-t14-bm4-certified` | frontier | 248 | 5 | 94,619,936 | 381,532.0 | 0.84 |
| `lattice-evolution.hubbard-honeycomb-100q-t0.97-eps1e-3` | `hubbard-honeycomb-100q-fitted-splitting` | frontier | 25 | 4 | 7,299,600 | 291,984.0 | 0.86 |
| `lattice-evolution.heisenberg-6x6-36q-t0.4-eps1e-3` | `heisenberg-6x6-36q-fitted-splitting` | frontier | 23 | 4 | 3,242,172 | 140,964.0 | 0.96 |
| `lattice-evolution.heisenberg-10x10-100q-t0.4-eps1e-3` | `baseline-heisenberg-10x10-100q-o4-certified` | frontier | 48 | 4 | 18,336,096 | 382,002.0 | 0.89 |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3-mixed` | `baseline-heisenberg-chain-100q-bm4-certified-mixed` | frontier | 7 | 6 | 858,102 | 122,586.0 | 0.33 |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3-mixed` | `baseline-hubbard-chain-100q-bm4-certified-mixed` | frontier | 9 | 6 | 1,045,368 | 116,152.0 | 0.52 |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3-mixed` | `baseline-heisenberg-ring-100q-suzuki4-11216-steps-certified-mixed` | frontier | 11216 | 6 | 1,715,532,064 | 152,954.0 | 0.14 |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3-mixed` | `baseline-tfim-10x10-100q-suzuki4-certified-mixed` | frontier | 17 | 6 | 1,064,200 | 62,600.0 | 1.03 |
| `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3-mixed` | `baseline-hubbard-10x5-100q-suzuki4-certified-mixed` | frontier | 53 | 4 | 9,306,800 | 175,600.0 | 0.89 |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3-mixed` | `baseline-schwinger-truncated-100q-bm4-certified-mixed` | frontier | 6 | 4 | 918,888 | 153,148.0 | 0.94 |
