---
title: "NMR spin Hamiltonian at 1 T, a second look: the no-go on criterion (f) stands as measured, but (f) is a bar of the pilot, not of the repository. Recommended: a go with an ancilla cap of 0"
date: 2026-12-30
author: "@MathysRennela"
agent_model: "Claude Opus 5.5"
agent_harness: "Claude Code"
---

**Correction, 2026-12-30.** The coefficients here are H/h in kHz, not H in units of 2π × 1 kHz: the builder divides each shift and coupling in Hz by 1,000, with no factor of 2π. The verifier evolves e^{−iHt}, so a time t in this note is t/(2π) ms of physical time: t = 7.3 at 1 T is about 1.16 ms. No figure changes, since the terms and t are exactly the ones measured. The task's description and the board were corrected when the 1 T task was added (#591).

## Question

`fieldnotes/2026-12-29-nmr-spins-low-field.md` found the ten-spin model of anti-3,5-difluoroheptane a no-go at 1 T on criterion (f) alone, and said the verdict there hangs on one circuit added after the first run was read. This note asks three things. Does that circuit hold up? Was adding it a fair test? And does the repository's own guidance require (f) for admitting a task? It also builds the one layout the earlier note left out: exact pair blocks together with paired rotations.

Nothing under `suite/`, `verify/`, `baselines/` or `submissions/` changes, and no task is built.

## The deciding circuit, rebuilt

`NMR_B0=1.0 python spikes/nmr_spins.py one size-2 pair 3 <ancillas> 3.6803672593993616e-05`, second order with groups by size and paired rotations, 3 steps, at the precision the tuner chose with two ancillas:

| Ancillas | T-count | T-depth | Error | Passes `verify.verify_circuit` |
|---:|---:|---:|---:|---|
| 0 | 7,372 | 2,334 | 9.819e-4 | yes |
| 2 | 7,372 | 2,270 | 9.655e-4 | yes |

Both agree with the committed run in `spikes/repilots_426/nmr_1.0T.txt` figure for figure. The output of this run is in `spikes/repilots_426/nmr_1.0T_second_look.txt`.

## Was the added circuit a fair test?

Yes. Comparing at one precision is the comparison that isolates the ancillas. At a given precision the two circuits use the same rotations, so they have the same T-count. The ancillas only share parities. The tuner's 60 fewer T gates with two ancillas came from where its precision search stopped, not from the ancillas.

One detail decides how the ancilla axis reads under `CONTRIBUTING.md`. The tuner of `baselines/baselines.py` keeps only circuits whose error is at most 0.98 ε (`MAX_ERROR_OVER_EPSILON`), here 9.8e-4. The circuit without ancillas has 9.819e-4: it passes the verifier, but it is not a baseline the tuner would seed.

- **As baselines,** the 0-ancilla circuit is the one with 7,432 T, and two ancillas beat it by 60 T, 0.8%.
- **As entries,** anyone can file the 7,372-T circuit without ancillas, and the gain is gone.

A gain that exists only inside the tuner's safety margin is not a reason to keep the ancilla axis. So the measured no-go on (f) stands. The one real effect of the ancillas is on T-depth: 2,270 against 2,334 at an equal T-count. The ancilla circuit stays on the three-figure frontier, but single rotations without ancillas reach a T-depth of 1,952. That fails (f) as the pilot wrote it.

## Exact pair blocks with paired rotations

The builder in `spikes/nmr_spins.py` already accepts the formula `pair-2` with the layout `pair`: exact blocks for the two outer CH₂ pairs, and the other groups as layers of paired rotations. No code changed. It was tuned through the queue at 1 T:

| Formula and layout | Ancillas | Steps | T-count | T-depth | Error |
|---|---:|---:|---:|---:|---:|
| Exact pair blocks, pair, tuned without ancillas | 0 | 3 | 11,172 | 4,326 | 9.661e-4 |
| the same, same precision | 1 or 2 | 3 | 11,172 | 3,972 | 9.417e-4 |
| Exact pair blocks, pair, tuned with 2 ancillas | 2 | 3 | 11,172 | 3,972 | 9.417e-4 |
| for comparison: 2nd order, size, pair | 0 | 3 | 7,372 | 2,334 | 9.819e-4 |

All rows passed `verify.verify_circuit`. Tuned with two ancillas, the tuner stops at the same precision as without them. The combination costs 52% more T than paired rotations without blocks, and its best T-depth, 3,972, is twice that of single rotations.

The census in `spikes/repilots_426/nmr_1.0T.txt` shows why no layout can rescue the blocks. With exact rotations, three steps of the pair-block formula have an error of 4.872e-4, the same in four digits as the plain groups in file order. The blocks remove no error that matters, and they take 322 rotations against 268. The error at 1 T is in the couplings between the pairs and the rest, not within the pairs.

## Does the repository require (f)?

No. The pilot's verdict rule (`fieldnotes/2026-12-27-nmr-spins-pilot.md`) reads:

> A go needs (a) to (e), and (f). If (f) fails only on ancillas while pair blocks pass, the verdict is a go with a recommended ancilla cap of 0.

The demand that pair blocks pay was this pilot's own. Strong coupling was what made the molecule a candidate. `CONTRIBUTING.md` asks something narrower, under "Seed the baselines":

> **Check that ancillas matter.** If the task allows ancillas, at least one baseline should use them and stay on the frontier, with fewer T gates or less T-depth than the best baseline without them. If none does, find out why before the task is frozen: a cap of 0, or one that no known method can use, leaves that axis idle.

The remedy it gives for idle ancillas is a cap of 0, not a refusal. It asks nothing of any feature of a particular model. On judging methods, its pilot guardrails say:

> Judge a track by whether distinct methods compete on the Pareto frontier, not whether a short follow-up search beats a freshly maxed-out super-baseline.

The earlier pilots followed the same rule. The BeH₂ pilot's verdict was "(f) or a reasoned cap of 0" (`fieldnotes/2026-12-26-beh2-10q-pilot.md`). The bosonic pilot met its ancilla criterion "only by a recommendation of a cap of 0" (`fieldnotes/2026-12-26-bosonic-longer-time-pilot.md`). Several scored tasks in `suite/suite.json` have no ancilla axis at all: `heisenberg-10q`, `heisenberg-6x6-36q` and `driven-heisenberg-chain-8q` have a cap of 0. `phi4-2x4-8q` allows 4 ancillas, and its local frontier has only one entry, with none.

## What 1 T has, judged on its merits

- **(a) to (d) hold:** the source, the time of 7.3 ms by the spectral rule, exactly 3 steps for the cheapest circuit, and 43% of the tightest dense-op cap.
- **Methods compete on the frontier.** Paired rotations lead on T-count, 7,372 T at a T-depth of 2,334. Single rotations lead on T-depth, 1,952 at 12,488 T. Gadgets in file order trail both, at 13,296 T and a T-depth of 4,100. That is a trade-off between two layouts, the kind the guardrail asks for.
- **(e) is narrow.** Single layers take 6.1% off the gadgets, against the 5% asked. Paired rotations take 44.6%.
- **No new lever.** Grouping, paired rotations and parity layouts are ranked already on H₄, N₂ and BeH₂. By the test of `fieldnotes/2026-12-25-task-admission-test.md`, the task fails T1, "a new lever". It passes T2 strongly: the instance is published, with its coupling table, by Burov and Javerzac (arXiv:2612.24107). That note allows a task admitted "for T2 alone, as a task for a new audience", and says it then counts against the limit on new boards. It would be the board's first NMR Hamiltonian and its first real spin system from spectroscopy.
- **Untried methods could still add a lever.** No interaction-picture or multirate formula, and no searched group order at three steps, was measured. At 1 T the offsets are 12 times weaker than at 11.75 T, so their head start over the couplings is smaller. This decides nothing.

## Recommendation

**A go at 1 T, with an ancilla cap of 0, as a task for a new audience.** I recommend not building it until the maintainer decides. The reasons:

1. Every criterion that `CONTRIBUTING.md` asks of a task holds. The ancillas are idle, and the guidance answers that with a cap of 0.
2. The pair blocks fail for a reason that is measured and physical, not a tuning gap: they remove no error at this field. The note on the task should say so, so that nobody files them expecting a gain.
3. The pre-registered verdict of the pilot is still no-go, and this recommendation departs from it after measuring. The departure rests on the repository's guidance, which is the bar for admission, and not on any new figure. Every figure here only confirms the earlier note.

Against a go: (e) passes by 1.1 points, the task ranks no lever that another board lacks, and the one reason to pick this molecule, exact pair blocks, does not pay. If the board's limit on new tasks is tight, this is the candidate to hold.

## How to check this

- **The deciding circuits, about a minute each:** `NMR_B0=1.0 python spikes/nmr_spins.py one size-2 pair 3 0 3.6803672593993616e-05`, and the same with `2` for `0`.
- **The combined layout, 15 to 30 minutes each:** `NMR_B0=1.0 python spikes/nmr_spins.py tune pair-2 pair 0`, and `... tune pair-2 pair 2`.
- Set `NMR_RESULTS` to a file of your own: by default the script appends to `spikes/nmr_spins_results.txt`.

## What would make a retry worthwhile

- An interaction-picture or multirate formula that beats paired rotations at 1 T. That would be the new lever the task lacks.
- The time-dependent form of the problem, which issue 454 names as its long-term home.
