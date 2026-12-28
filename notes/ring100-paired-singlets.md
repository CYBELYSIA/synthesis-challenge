# Two bonds, three balanced phases

A factor has 50 disjoint bonds. I pair consecutive bonds in this list, including the wraparound bond in the odd layer. This makes 25 disjoint four-qubit blocks. No extra qubits are used.

## The exchange block

On a bond, XX + YY + ZZ has eigenvalue −3 on the singlet and +1 on the three triplets. A CNOT followed by a Hadamard on its control sends the singlet to 11. For an exchange coefficient u the required phase is therefore exp(4iu) on 11, up to a common phase.

Let a, b and c, d be the two pairs of bits after this change of basis. The three predicates below each have eight ones on the sixteen inputs.

- The first is d.
- The second is a if b is set, and c otherwise.
- The third is b if c is set, and the complement of d otherwise.

Their ordinary sum is d + ab + (1−b)c + cb + (1−c)(1−d) = 1 + ab + cd. Giving each predicate the phase exp(4iu) thus realizes both bond phases up to a global scalar.

I compute the second predicate on the c wire by toggling c by b times (a XOR c), retaining d. These two wires can receive their phases in parallel. After reversing that computation I toggle d by c times (b XOR d), then by c and then by 1. This gives the third predicate. I apply its phase, uncompute, and reverse both Bell transforms. Each controlled toggle of a product is relative-phase Toffoli. Its extra diagonal phases cancel because the computation and its adjoint surround a diagonal operation in the ideal block. The check uses the complete synthesized block.

## Product and error budget

The groups E and O contain the even and odd bonds, and F contains the one-site fields. I alternate forward E, O, F sweeps with reverse F, O, E sweeps, combining adjacent equal groups. My splitting parameters come from the fourth-order S6 row of Table 2 in [Blanes and Moan](https://doi.org/10.1016/S0377-0427%2801%2900492-7). From the six interleaved coefficients a1, b1, a2, b2, a3, b3, subtract the preceding sweep weight from each coefficient, starting at zero. Append the reversed six weights. Each step has 25 factors. I used pygridsynth for the one-qubit words.

For an ideal step S(s) with all angles scaled by s, write S′(s) = −iG(s)S(s). Unitary invariance and integration bound the one-step error by the integral of the norm of G(s) − tH/4240. The challenge verifier expands G through degree six, bounds the retained rows on overlapping ring windows, and bounds the remainder using commutators. The certificate uses the angles in the file. It does not assume exact order conditions for rounded coefficients.

Telescoping over all 4,240 steps and over the individual gates gives these verifier contributions rounded upward to units of 10⁻¹⁵.

| Contribution | Units |
|---|---:|
| Product formula | 751722290775 |
| On-site words | 43993307525 |
| Exchange blocks | 84876429718 |
| Sum | 880592028018 |

The sum is below 10¹² units, the tolerance of 0.001. Auxiliary inputs, when present, begin in zero. The step uses 223,141 T gates at T-depth 4,868 on 100 logical qubits.
