# Parallel carries for a mixed-field Ising chain

The task `lattice-evolution.ising-mixed-chain-100q-t50-eps1e-3` asks for evolution to time 50 on 100 qubits with phase-invariant spectral error at most $10^{-3}$. The circuit uses 276 identical steps. Each contains 25 factors and 896 placements drawn from 19 local circuits.

Relative to `baseline-ising-mixed-chain-100q-bm4-certified`, the T-count falls from 219,926,720 to 60,057,600 (72.69%) and the T-depth from 72,233,200 to 1,311,000 (98.19%). This uses 50 clean ancillas in place of zero.

## Two commuting groups

Number the sites from 0 to 99. Up to the irrelevant scalar, the Hamiltonian is $A+B$ with

$$
A=\sum_{j=0}^{98}X_jX_{j+1}+0.8\sum_{j=0}^{99}X_j,
\qquad B=0.9\sum_{j=0}^{99}Z_j.
$$

All 199 strings in $A$ commute, including bonds sharing a site. The 100 strings in $B$ also commute. The two fields exclude a nonzero uniform conserved Z field. The construction uses the entire Hilbert space. The coefficient convention is $e^{-icP}$ for a single Pauli string $P$. The rightmost operator acts first in matrix products.

A step starts and ends with $B$. Each factor has a signed time $50h/276$.
The 13 times through the centre appear below. Reflect the first 12 to complete the step. The suite charges the rounding of the written coefficients. It expands the defect to cutoff 8, including rows below the intended order of the splitting.

## Counting five fields

In the Z basis, five equal terms have energy $c(5-2w)$ for Hamming weight $w$. For X terms change basis by a Hadamard on every input and reverse that frame at the end.
Let $P$ denote binary parity and $M$ the majority of three bits.
For inputs $a,b,c_0,d,e$ define

$$
p=P(a,b,c_0),\quad m=M(a,b,c_0),\quad
r=P(p,d,e),\quad n=M(p,d,e).
$$

Twice applying the three-bit sum identity gives $w=r+2m+2n$. One word of angle $c$ on $r$ and the same word of angle $2c$ on each of $m,n$ give the target in the ideal limit. Keeping the carries separate allows all three words to run at once. The Boolean computation is then reversed.

The elementary product changes $t$ to $t\oplus xy$ while preserving the controls $x,y$, with a basis-dependent phase.
In its Hadamard path sum the four signed exponents, in eighth turns, obey

$$
z+(z\oplus x\oplus y)-(z\oplus x)-(z\oplus y)=4xyz-2xy.
$$

The first term on the right implements the desired controlled toggle after the second Hadamard. The phase is harmless for an ideal diagonal operation between the computation and its adjoint. For an approximate word the leakage is part of the full isometry error.

In the two-ancilla version a full adder on $a,b,c_0$ puts $p$ on the third wire and $m$ on the first clean wire. A second full adder on $d,e,p$ leaves $r$ in place of $p$ and $n$ on the second clean wire. Each full adder uses one product, costing four T gates. Including the adjoint, the two adders cost 16 T gates outside the words.

The one-ancilla version first writes $p$ in place of $c_0$ and $r$ on the clean wire. Replace $d,e$ by $D=d\oplus p,E=e\oplus p$ and toggle $p$ by $DE$. This leaves $n$. The saved parity gives $p=r\oplus D\oplus E$, so the old $D$ wire can recover $p$ and then $c_0$ by adding $a,b$. A second in-place majority computes $m$. This also costs 16 T gates including reversal.

These encodings have different leakage costs and different verification costs. Both were scored at their actual widths.
The local [five-bit identity](https://github.com/copull-ai/proofs/blob/630c1c4320202f2bc55de98368ee5420284cdb68/certificates/lattice-cohomology/proof/LatticeCohomology.lean#L20) and [relative-phase identity](https://github.com/copull-ai/proofs/blob/630c1c4320202f2bc55de98368ee5420284cdb68/certificates/spin-exchange/proof/SpinExchange.lean#L13) give the Boolean relations used here.
The related [clean AND](https://github.com/copull-ai/proofs/blob/630c1c4320202f2bc55de98368ee5420284cdb68/certificates/quantum-kernels/proof/QuantumKernels.lean#L2414) has its own measurement and feedback rules. The submitted circuit uses only unitary gates.

## Counting bonds

For four consecutive sites in the X eigenbasis, apply CNOTs from $j+1$ to $j$ in increasing order for local $j=0,1,2$. The low three wires now hold the three domain walls. The fourth retains its input bit. Every choice of the three differences and the endpoint has exactly one preimage.

The energy is $c(3-2w)$, with $w$ the weight of the differences. A single full adder gives parity and majority. The two words run together and the adder and change of basis are reversed. This costs eight T gates in addition to the words.
Split the 99 bonds into 33 consecutive triples. The triples beginning at multiples of six are disjoint, as are the remaining triples.

## Search and alternatives

The reference entry uses 1,160 steps. The new fit starts from the same split by axis.
A sixth-order control used the Blanes–Moan coefficients in [Ostmeyer, equation (53)](https://arxiv.org/pdf/2211.02691#page=15).
At 335 steps its formula charge alone exceeded 0.00121 with cutoff 8. The symmetric eighth-order composition in equation (55) had a larger terminal bound at comparable cost.

For each of 9 through 16 occurrences of $A$ in an alternating palindrome, the search generated 24,576 starts in binary64, using seed 120301. The starts mix random perturbations of composed sweeps and independent draws projected onto unit totals.
For chronological signed times $a_i,b_i$ of the two groups, including zeros for the unused group, put $u_i=\sum_{j\le i}a_j$ and $v_i=\sum_{j\le i}b_j$.
The fit imposed the following conditions in both orientations.

$$
\sum_i b_i u_i^2=1/3,\qquad
\sum_i b_i u_i^4=1/5,
$$

$$
\sum_i b_i u_i^3(2-2v_i+b_i)=1/10,\qquad
\sum_i b_i u_i^2\sum_{j\ge i}a_j(1-v_j)=1/60.
$$

Forty regularized least-squares updates retained 113,200 of 196,608 starts at maximum residual below $2\times10^{-10}$ and maximum stage magnitude below 1.07.
The ranking propagated Pauli commutators on reduced linear spaces and used a factor 0.34 on rows 6 and 7 as an estimate of the window reduction. Up to twelve separated candidates per length were refined by constrained minimization, with up to 100 iterations and a final projection. The full expansion and actual window norms decided the shortlist.
An exact rational expansion of the unscaled binary64 stage times gives maximum deviation below $4.5\times10^{-16}$ from $1/k!$ over all two-letter words of lengths $1\le k\le6$.

The rotation search used `pygridsynth` 2.0.0 at 55 decimal digits with seed 23.
For each absolute angle $c$, the synthesis angle was $2c$. The first two tolerance lists had 21 and 31 geometrically spaced values from $1.3\times10^{-10}$ to $1.4\times10^{-8}$ with a free phase.
An additional list at the opposite sign used 15 values from $2.6\times10^{-10}$ to $4.2\times10^{-9}$ with fixed phase, followed by inversion.
Candidates were simplified and rescored in execution order. The stored words below determine the result independently of a search rerun.

Seven independent bits have eight possible weights, but the dense check alone costs at least 326,402,049 work units for seven system and three ancillary wires.
Seven adjacent bonds would need eight system wires, and the eight-plus-two check costs at least 1,629,028,353 units. Both exceed 120,000,000 even before adding gates. The five-site and three-bond choices fit the budget.

## Error accounting

The suite computes a commutator bound for one step. Rows below the cutoff are added before taking norms. The terminal terms are bounded separately. Width-eight windows tighten rows 6 and 7 on the open chain. The work is 6,925,503 for the Pauli expansion, 12,546,178 for the windows and 97,990,579 for the dense blocks.

The formula charge is 0.0007694712873846036. The block charge is 0.00023029853148573504. There are no direct words. The total is 0.0009997698188703387 and the largest individual block charge is below $2.003\times10^{-9}$.
Each block check compares its isometry on clean inputs with the exponential of its declared generator, including amplitudes on nonzero work registers.

An independent calculation used integer Pauli propagation, rational enclosures for the 186 windows and all 1,664 local columns over the eighth-root ring.
For the 512 clean columns it enclosed the comparison at high precision, retaining the leakage rows. The resulting formula and local bounds are below 0.000769469952 and 0.000229754359 respectively. The suite figures above determine acceptance.

## Discrete bounds

Five bits realize six weights and three differences realize four. Each prefix count can be distinguished by continuing with zeros.
All the phases at a given block are distinct. A computation that labels them by binary phase predicates needs at least three and two predicates respectively, attained here.

For a separate bound, fix the ideal local targets and the number of placements.
Allow an arbitrary unitary Clifford+T circuit per placement with any number of zero ancillas and sum its individual phase-invariant isometry errors.
Give the placements the full 0.001 budget, even before paying for the formula.

Choose two stabilizer eigenstates whose weights differ by one, and extend them by the zero ancillas.
If both rays return exactly, each phase is an eighth root of unity.
Indeed a stabilizer basis change makes the phase a matrix entry with numerator in $\mathbb Z[\omega]$, $\omega=e^{i\pi/4}$, and denominator $(\sqrt2)^k$.
For numerator $a+b\omega+c\omega^2+d\omega^3$ of unit normalized modulus, the sum of the four squares is $2^k$ and $ab+bc+cd-ad=0$.
When $k>0$, reduction modulo two forces $a,c$ and $b,d$ to have matching parities. The numerator is divisible by $\sqrt2$, so reduction leaves a single signed basis unit.
The ideal relative angle has magnitude $2|c|$ with $0.0048<|c|<0.069$ for every block coefficient. Even its nearest eighth turn requires error greater than 0.001 at a common phase.

If one ray changes, some signed stabilizer generator has final expectation $s<1$.
With $t$ T gates, backward Pauli propagation puts $s$ in $\mathbb Z[\sqrt2]/(\sqrt2)^t$. The conjugate embedding also gives a unitary circuit, so $|s'|\le1$.
The nonzero algebraic norm of the numerator of $1-s$ gives $1-s\ge 2^{-t-1}$. The failed projection has probability $(1-s)/2\le\delta^2$ for local error $\delta$.
Thus $\delta\ge2^{-(t+2)/2}$.

With $\lambda=648060519$, the discrete convex function $t+\lambda 2^{-(t+2)/2}$ has minimum $54+\lambda 2^{-28}$ at $t=54$ by the two adjacent differences.
Consequently the 247,296 placements cost at least

$$
\left\lceil247296(54+\lambda 2^{-28})-\lambda/1000\right\rceil=13302949
$$

T gates in this model. This allows different approximants even at repeated occurrences.

A stricter bound keeps every two-wire gate and fixes each intervening single-wire segment up to phase.
For the real $3\times3$ Pauli action let $k$ be the least common denominator exponent in powers of $\sqrt2$.
Cliffords permute signed axes and a T or inverse T increases the exponent by at most one.
The sum of the exponents over 5,911,920 nonempty segments, evaluated on 45 distinct words with multiplicities, is 60,057,600. This matches the T-count.

For each integer depth $u\ge1$ in a factor, count on each wire the items of depth at least $u$ that use that wire.
The maximum count over wires lower-bounds the number of layers of depth at least $u$.
Summing over thresholds and factors and multiplying by 276 gives 1,311,000 for the fixed supports, ancillary assignments and item depths, with equality.
These restrictions leave the global optimum open.

## Final coefficients and allocation

The following list gives $h$ in factor order through the centre, starting with the Z field. Each decimal is converted to the nearest binary64 value.

1. `0.05084513769417644`
2. `0.15060916519908976`
3. `0.20540940846815536`
4. `0.193992239851813`
5. `-0.09994745037336454`
6. `-0.04823824219794996`
7. `0.41847760544273294`
8. `0.03323340253409745`
9. `-0.09846317071214093`
10. `-0.092580182183215`
11. `-0.11857162530042588`
12. `0.2629836167961649`
13. `0.28450018956173323`

A finite allocation used 774 options in 19 groups. One option fixes the block at every occurrence of a group.
A group pays its T-count and error at every placement and its layer depth once per layer. At most ten field definitions may use two ancillas.
For each option round the individual block error upward in units of $2^{-65}$ before multiplying by its multiplicity. The per-step integer budget is 30,788,513,122,056.
A dynamic program minimized the sum of per-step T-count and T-depth on this menu. It retained the least error at fixed price and number of two-ancilla definitions.
The selected value is $217600+4750=222350$. The Lagrangian lower bound on this search table is 222,336, using error price $3001915/2^{53}$ and resource price $291156955135949968/2^{53}$.
The optimization concerns only the screened table. The following data suffice to rebuild the circuit independently.

## Reproduction

1. Use `synthesis-formula 2`, the stated task, `steps 276` and `order 8`. For each successive $h$ form $s=h(50/276)$, rounding the division and product separately in binary64. Multiply by 0.9 for Z and 0.8 for X. Use $s$ itself for XX. Keep the signs and spell numbers with the shortest round-trip decimal representation used by Python 3.12.

2. Create definitions in order of first use. Each Z factor contributes a field definition. Each X factor contributes a field followed by a bond definition. Mirror positions use the same definitions. Below, each line lists block index, axis, system and auxiliary widths, one-based gate line in `circuit.txt`, lengths of the two selected words in gates and the resulting T-count and T-depth.

   - `0 Z 5+2 11 233 232 295 99`
   - `1 X 5+2 18 225 233 288 98`
   - `2 XX 4+1 23 206 229 181 94`
   - `3 Z 5+2 30 208 224 284 98`
   - `4 X 5+2 37 226 218 284 98`
   - `5 XX 4+1 42 237 233 190 97`
   - `6 Z 5+2 49 220 231 287 97`
   - `7 X 5+2 56 225 220 279 97`
   - `8 XX 4+1 61 234 221 189 96`
   - `9 Z 5+2 68 239 244 297 101`
   - `10 X 5+1 75 237 231 293 99`
   - `11 XX 4+1 80 201 240 183 97`
   - `12 Z 5+2 87 220 230 291 99`
   - `13 X 5+1 94 227 231 289 100`
   - `14 XX 4+1 99 235 221 189 97`
   - `15 Z 5+2 106 219 224 281 95`
   - `16 X 5+2 113 223 215 279 95`
   - `17 XX 4+1 118 223 225 188 94`
   - `18 Z 5+1 125 235 233 290 98`

3. To read the selected words, remove the initial computation and its exact adjoint suffix from the indicated gate line. The first length gives the low-bit word and the second gives the first carry word. A five-site circuit repeats that carry word once more. Keep the tokens as written, including adjacent cancelling Cliffords.

4. In the following gate lists, $C(i,j)$ denotes a CNOT from $i$ to $j$. For a product $D(x,y,t)$ use $H_t,T_t,C(x,t),C(y,t),C(t,x),C(t,y),T_x^\dagger,T_y^\dagger,T_t,C(t,y),C(t,x),H_t,S_t$ in order. Define $M(a,b,c)$ as $C(c,a),C(c,b),D(a,b,c)$. Define $F(a,b,c,k)$ as $C(c,a),C(c,b),D(a,b,k),C(c,k),C(a,c),C(b,c)$.

5. Start every X or XX block with Hadamards on all system wires in increasing order. For five plus two use $F(0,1,2,5),F(3,4,2,6)$ and read the words on wires $(2,5,6)$. For five plus one use $C(0,2),C(1,2),C(2,5),C(3,5),C(4,5),M(3,4,2),C(5,3),C(4,3),C(0,3),C(1,3),M(0,1,3)$ and read the words on $(5,3,2)$. For bonds use $C(1,0),C(2,1),C(3,2),F(0,1,2,4)$ and read the words on $(2,4)$. Reverse the full initial computation with gates adjointed.

6. Declare X or Z on local wires 0 through 4 for a field, or XX on successive pairs 01, 12, 23 for a bond, in that order. Write placements on increasing consecutive system wires. Field starts are 0 to 95 in steps of five. Bond starts are 0 to 96 in steps of six followed by 3 to 93 in steps of six. Assign every requested ancillary wire in file order, cycling continuously from 100 through 149 without resetting between factors. Use the suite's canonical spacing and a final LF.

Use Synthesis Challenge 0.18.0 at `61a82e5cf142bfcbcf48d0fe18e0c730c7437761` with the entry in place.
The circuit contains 90,277 bytes and has SHA-256 `1044c5186e0499f79fa6b77e17da9d78b00c93f78899fbee94d30900d2000450`.

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py \
  submissions/ising-mixed-chain-100q-hamming-splitting
```

The offline check reports 60,057,600 T gates, T-depth 1,311,000, 50 ancillas and 117,462,260 units of work.
