# Step-count and rounding-sensitivity report

Generated from suite `0.17.0` by `research/step_sensitivity.py`.
Tasks and families are flagged as **rounding-sensitive** when a frontier or best-general formula entry has one whole step accounting for at least `5%` of its T-count (`steps <= 20`), or when a committed fieldnote documents a step-count cliff on that task.

Note: circuit-level submissions do not carry a `steps` header in `circuit.txt`; those are shown as `—`.

## Flagged rounding-sensitive frontiers

| Task / family | Frontier steps | Best general steps | Max step share | Cliff note |
| --- | --- | --- | --- | --- |
| `molecular-evolution.lih-8q-controlled-t0.63-eps1e-3` | `lih-parity-echo`: —, `lih-8q-orbrot-duhamel-mitm`: — | `lih-8q-qiskit-default`: — | — | one-step floor on controlled LiH ([note](fieldnotes/2026-12-24-baseline-headroom.md)) |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `heisenberg-chain-100q-bm4-local-blocks`: 7, `heisenberg-chain-100q-fitted-splitting`: 6 | `baseline-heisenberg-chain-100q-suzuki4-certified`: 12 | 16.7% | one whole step is ~1/6 to 1/7 of total T-count ([note](fieldnotes/2026-12-25-family-fitted-splitting-pilot.md)) |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `hubbard-chain-100q-bm4-local-blocks`: 9, `hubbard-chain-100q-fitted-splitting`: 7 | `baseline-hubbard-chain-100q-suzuki4-certified`: 16 | 14.3% | one step is 14.3% of T-count |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3` | `tfim-10x10-100q-fitted-splitting`: 8 | — | 12.5% | one step is 12.5% of T-count |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3` | `schwinger-truncated-100q-fitted-splitting`: 4 | — | 25.0% | one step is 25.0% of T-count |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3-mixed` | `baseline-heisenberg-chain-100q-bm4-certified-mixed`: 7 | — | 14.3% | one step is 14.3% of T-count |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3-mixed` | `baseline-hubbard-chain-100q-bm4-certified-mixed`: 9 | — | 11.1% | one step is 11.1% of T-count |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3-mixed` | `baseline-tfim-10x10-100q-suzuki4-certified-mixed`: 17 | — | 5.9% | one step is 5.9% of T-count |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3-mixed` | `baseline-schwinger-truncated-100q-bm4-certified-mixed`: 6 | — | 16.7% | one step is 16.7% of T-count |
| `lattice-evolution.heisenberg-chain-t0.4-eps1e-3` | `heisenberg-chain-family-fitted-splitting`: — | `heisenberg-chain-o4-paired-rotations`: — | — | whole-step counts decide rankings between 8q and 10q ([note](fieldnotes/2026-12-22-v02-size-scaling.md)) |
| `lattice-evolution.hubbard-chain-t0.97-eps1e-3` | `hubbard-chain-family-fitted-splitting`: —, `baseline-hubbard-chain-bm4-even-odd-hopping-parallel`: — | `hubbard-chain-o4-paired-rotations`: — | — | whole-step counts decide rankings between 8q and 10q ([note](fieldnotes/2026-12-22-v02-size-scaling.md)) |

## All formula-step entries on task and family frontiers

| Task / family | Entry | Role | Steps | Order | T-count | T / step | 1 step share |
| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `heisenberg-chain-100q-bm4-local-blocks` | frontier | 7 | 6 | 838,320 | 119,760.0 | 14.3% |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `heisenberg-chain-100q-fitted-splitting` | frontier | 6 | 6 | 1,567,248 | 261,208.0 | 16.7% |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3` | `baseline-heisenberg-chain-100q-suzuki4-certified` | best general | 12 | 6 | 2,558,232 | 213,186.0 | 8.3% |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `hubbard-chain-100q-bm4-local-blocks` | frontier | 9 | 6 | 1,125,990 | 125,110.0 | 11.1% |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `hubbard-chain-100q-fitted-splitting` | frontier | 7 | 6 | 1,438,248 | 205,464.0 | 14.3% |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3` | `baseline-hubbard-chain-100q-suzuki4-certified` | best general | 16 | 6 | 3,018,176 | 188,636.0 | 6.2% |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3` | `ring100-parallel-singlets` | frontier | 4240 | 6 | 731,255,840 | 172,466.0 | 0.0% |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3` | `ring100-paired-singlets` | frontier | 4240 | 6 | 946,117,840 | 223,141.0 | 0.0% |
| `lattice-evolution.ising-mixed-chain-100q-t50-eps1e-3` | `baseline-ising-mixed-chain-100q-bm4-certified` | frontier | 1160 | 6 | 219,926,720 | 189,592.0 | 0.1% |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3` | `tfim-10x10-100q-fitted-splitting` | frontier | 8 | 7 | 1,053,760 | 131,720.0 | 12.5% |
| `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3` | `hubbard-10x5-100q-fitted-splitting` | frontier | 39 | 4 | 14,233,440 | 364,960.0 | 2.6% |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3` | `schwinger-truncated-100q-fitted-splitting` | frontier | 4 | 4 | 1,271,872 | 317,968.0 | 25.0% |
| `lattice-evolution.schwinger-truncated-100q-t14-eps1e-3` | `baseline-schwinger-truncated-100q-t14-bm4-certified` | frontier | 248 | 5 | 94,619,936 | 381,532.0 | 0.4% |
| `lattice-evolution.hubbard-honeycomb-100q-t0.97-eps1e-3` | `hubbard-honeycomb-100q-fitted-splitting` | frontier | 25 | 4 | 7,299,600 | 291,984.0 | 4.0% |
| `lattice-evolution.heisenberg-6x6-36q-t0.4-eps1e-3` | `heisenberg-6x6-36q-fitted-splitting` | frontier | 23 | 4 | 3,242,172 | 140,964.0 | 4.3% |
| `lattice-evolution.heisenberg-10x10-100q-t0.4-eps1e-3` | `baseline-heisenberg-10x10-100q-o4-certified` | frontier | 48 | 4 | 18,336,096 | 382,002.0 | 2.1% |
| `lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3-mixed` | `baseline-heisenberg-chain-100q-bm4-certified-mixed` | frontier | 7 | 6 | 858,102 | 122,586.0 | 14.3% |
| `lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3-mixed` | `baseline-hubbard-chain-100q-bm4-certified-mixed` | frontier | 9 | 6 | 1,045,368 | 116,152.0 | 11.1% |
| `lattice-evolution.heisenberg-ring-100q-t100-eps1e-3-mixed` | `baseline-heisenberg-ring-100q-suzuki4-11216-steps-certified-mixed` | frontier | 11216 | 6 | 1,715,532,064 | 152,954.0 | 0.0% |
| `lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3-mixed` | `baseline-tfim-10x10-100q-suzuki4-certified-mixed` | frontier | 17 | 6 | 1,064,200 | 62,600.0 | 5.9% |
| `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3-mixed` | `baseline-hubbard-10x5-100q-suzuki4-certified-mixed` | frontier | 53 | 4 | 9,306,800 | 175,600.0 | 1.9% |
| `lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3-mixed` | `baseline-schwinger-truncated-100q-bm4-certified-mixed` | frontier | 6 | 4 | 918,888 | 153,148.0 | 16.7% |
