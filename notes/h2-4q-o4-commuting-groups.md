# h2-4q-o4-commuting-groups

One step of the fourth-order Ostmeyer product formula over greedy commuting groups, with a single
rotation precision of 5e-5 shared by the whole circuit.

## Method

The 15 Pauli terms of `suite/tasks/molecular-evolution.h2-4q-uncontrolled-t1.5-eps1e-3.json` are
partitioned into greedy commuting groups by `research/kit/groups.py` (`partition`). The four-order
Ostmeyer ramps `O4` of `research/kit/formulas.py` are then applied once over those groups, and every
rotation is synthesised with `GridSynth` at precision 5e-5.

- T-count 3,644, T-depth 1,564, 0 ancillas, error 6.69e-4 (verifier receipt).

## Why it works

The H₂ Hamiltonian has a small spectral spread (`spectral_spread_t` about 3.09), so a single
fourth-order step already reaches ε = 1e-3: the formula error is below the budget and the remaining
slack absorbs the synthesised-rotation error at a coarse 5e-5 precision. A single step means only
one pass over the groups, so the rotation count is roughly a quarter of the two-step second-order
Trotter the baseline uses.

## Training regime

`instance_specific`: the formula (`O4`), the step count (1) and the precision (5e-5) were each kept
because they scored best on this task's own error, so the choice does not follow from a rule that
would apply unchanged to another Hamiltonian.
