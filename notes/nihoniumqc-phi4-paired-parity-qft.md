# Parallel split operator with paired equal-angle parity rotations

## Approach

Start from the official `baseline-phi4-2x4-8q-split-operator` baseline
and the equal-rotation primitive in `spikes/paired_rotations.py`,
as discussed in `fieldnotes/2026-12-25-bosonic-phi4-pilot.md`.
The 8-qubit task consists of two 4-qubit sites. Alternate the diagonal
potential and the Fourier-conjugated diagonal kinetic operator using
second-order symmetric splitting. Merge pending diagonal phases before
each Hadamard as in the baseline, but align the two disjoint site Fourier
transforms layer by layer so equal phases are available together.

For two distinct nonidentity Z strings P and Q the binary parity vectors
are independent over GF(2). A reversible CNOT frame maps them to two
single-qubit Z operators. In this frame equal-magnitude rotations
exp(-i a (Z1 +/- Z2)/2) vanish on one parity subspace and become one
controlled rotation on the other. Use the upstream axis-word
construction V, CZ, V^dagger and CNOT, with the parity computation and
uncomputation, then undo the frame. The selected axis is
(cos(a), -sin(a), 0). This requires no ancillas.
Keep a pairing only when its raw T-count is smaller than that of two
separate gridsynth words, then apply the upstream peephole simplification.
The construction preserves the exact product formula before synthesis.

## What was searched

The pinned task and two official baselines were read at source commit
e18804bec3fc6a16ddd8fa8a0a2f14cfbd532198 (suite 0.17.0). Compared
serial disjoint and serial unrestricted pairing, parallel unpaired
layout, and parallel unrestricted pairing. At 12 steps tried precisions
6.4511711817355885e-06 and 1e-05 on the paired parallel layout. Candidate
selection used the trusted verifier and a 0.98 epsilon headroom rule.
No angles, splitting coefficients or word choices were fitted to the
target unitary. Pairing is determined by the rotation angles and the
synthesized gate counts; precision is tuned against error. Training
regime: general. No random seeds.

## Dead ends

Serial layout with pairing at 12 steps and 6.4511711817355885e-06
passed with 36,808 T gates and T-depth 27,282 (1.49% T-count gain).
Parallel pairing at this same precision failed with error 0.001024489
even though the ideal formula error was 0.000943058196946. This is a
discrete synthesis effect: the looser precision 1e-05 happened to
produce a better aggregate unitary. Precision is not guaranteed to
behave monotonically. The unpaired parallel layout at the baseline
precision passed with 37,366 T gates and T-depth 20,805, a different
tradeoff.

## Tools and compute

Python 3.12.16, NumPy 2.4.6, SciPy 1.17.1, mpmath 1.3.0,
pygridsynth 2.0.0; single-threaded BLAS on x86_64 Linux.
The two paired-parallel candidates took on the order of minutes
including single-qubit word searches. GPT-6.2 via ChatGPT helped
implement and verify the circuit. No CI result is claimed.

## Reproduction

Task: lattice-evolution.phi4-2x4-8q-uncontrolled-t0.081-eps1e-3.

Source code is currently unpublished. The pinned upstream
`baselines/bosonic.py` supplies _split_parts, _qft_ops and _cp_terms;
`baselines/baselines.py` supplies suzuki_schedule, pauli_gadget,
GridSynth, _axis_word, _inverse_word and peephole_circuit.
Exact settings: order 2; 12 steps; time 0.081; potential first and
last; no ancillas; direct rotation precision 1e-05; axis tolerance
1e-05 (scale 1.0); parallel transform layout; unrestricted pairing.
Both 4-qubit site transforms are zipped layer by layer, beginning
with the inverse transform for each kinetic block, followed by
momentum diagonal phases and forward transforms. Before each pair
of Hadamards, flush only pending strings touching either qubit,
and flush all pending phases at the end. Each pending coefficient c
becomes angle math.remainder(2*c, 2*pi), sorted by Pauli string.
Discard coefficients at or below 1e-15. Group by abs(angle) rounded
to 12 decimal places; choose first available partner with equal
magnitude to 1e-12. Skip pairing exact pi/4 multiples and pairs
whose synthesized T count does not improve. When a frame is needed,
choose the largest support index of P; clear its other support
indices with CNOTs. Update Q by those CNOTs and choose the largest
remaining support index outside P's pivot as Q's pivot. Clear Q's
other support indices with CNOTs. Apply the upstream parity-controlled
axis primitive in that frame and reverse the frame. Axis words use
the deterministic upstream AxisWords routine and its default search
limits. Unpaired angles use the upstream GridSynth wrapper, pinned
pygridsynth 2.0.0. Then use the upstream peephole pass.
No seeds; every angle follows from the pinned task and schedule.

With the accompanying unpublished Python script, from the pinned
upstream checkout:


## Results and tradeoffs

The official numerical verifier returned passed: 23,570 T gates,
T-depth 21,205, 0 ancillas, achieved error 0.0009439761902476834.
The numerical margin was 7.265017725087031e-10.
There were 313 pairs and 212 direct rotations (no axis word failures),
67,689 total gates and 870 dense ops, below the caps.
Against the verified split-operator baseline (37,366 T, T-depth 27,372),
this is 36.92% less T-count and 22.53% less T-depth, without ancillas.
The paired circuit has more two-qubit gates (3,000 vs 1,696) and
slightly higher T-depth than the unpaired parallel variant (20,805).
These are verifier results, not a claim of CI acceptance.

The later 13-step unrestricted pairing test with precision
6.4511711817355885e-06 passed (26,388 T, T-depth 23,743, error
approximately 0.0008033), but was dominated by the selected 12-step
paired circuit and is not proposed for filing.
