# Singlet phases on parallel wires

Each exchange factor has 50 disjoint bonds. I use a separate indicator for each bond, so all 50 phase rotations can run at once. The same 50 auxiliary qubits are reused in the next factor.

## The exchange block

On a bond, XX + YY + ZZ has eigenvalue −3 on the singlet and +1 on the three triplets. A CNOT followed by a Hadamard on its control sends the singlet to 11. For an exchange coefficient u the required phase is therefore exp(4iu) on 11, up to a common phase.

For Bell bits x and y and an auxiliary bit a, I apply a Hadamard to a and use four signed T gates on linear parities. The net exponent in units of π/4 is

    a − (x XOR a) − (y XOR a) + (x XOR y XOR a) = 4xya − 2xy.

A second Hadamard therefore writes xy into an initially zero wire, with a phase depending on xy. I apply the phase word on this wire and then the adjoint of the indicator computation. The extra phase cancels for the ideal rotation. The verifier charges for the full implemented block, including leakage.

## Product and error budget

The groups E and O contain the even and odd bonds, and F contains the one-site fields. I alternate forward E, O, F sweeps with reverse F, O, E sweeps, combining adjacent equal groups. My splitting parameters come from the fourth-order S6 row of Table 2 in [Blanes and Moan](https://doi.org/10.1016/S0377-0427%2801%2900492-7). From the six interleaved coefficients a1, b1, a2, b2, a3, b3, subtract the preceding sweep weight from each coefficient, starting at zero. Append the reversed six weights. Each step has 25 factors. I used pygridsynth for the one-qubit words.

For an ideal step S(s) with all angles scaled by s, write S′(s) = −iG(s)S(s). Unitary invariance and integration bound the one-step error by the integral of the norm of G(s) − tH/4240. The challenge verifier expands G through degree six, bounds the retained rows on overlapping ring windows, and bounds the remainder using commutators. The certificate uses the angles in the file. It does not assume exact order conditions for rounded coefficients.

Telescoping over all 4,240 steps and over the individual gates gives these verifier contributions rounded upward to units of 10⁻¹⁵.

| Contribution | Units |
|---|---:|
| Product formula | 751722290775 |
| On-site words | 43993307525 |
| Exchange blocks | 63672915897 |
| Sum | 859388514197 |

The sum is below 10¹² units, the tolerance of 0.001. Auxiliary inputs, when present, begin in zero. The step uses 172,466 T gates at T-depth 2,765 on 150 logical qubits.
