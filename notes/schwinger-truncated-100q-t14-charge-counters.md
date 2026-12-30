# Completing the exchange in the truncated Schwinger chain

The task `lattice-evolution.schwinger-truncated-100q-t14-eps1e-3` asks for time 14 on 100 system qubits within phase-invariant spectral error $10^{-3}$. The circuit uses 226 steps and 50 clean ancillas. The error bound holds on the full space.

Relative to `baseline-schwinger-truncated-100q-t14-bm4-certified`, the T-count falls from 94,619,936 to 52,106,560 (44.93%) and the T-depth from 1,804,448 to 934,284 (48.22%).
This trades 50 extra wires for the reductions in count and depth.

## Exchange and charge

There are 99 nearest-neighbour hopping pairs, 100 single Z terms and 242 ZZ terms.
For every hopping pair $i,j$ add $Z_iZ_j/4$ to its generator and subtract the same term from the diagonal part.
Include the central bond 49,50, whose original ZZ coefficient was zero.
Write $O,E$ for the sums of completed pairs starting at odd and even indices respectively and $D$ for the adjusted diagonal.

The three strings on one pair commute and the pairs in each matching are disjoint.
For the swap operator $S$,

$$
XX+YY+ZZ=2S-\mathrm{Id}.
$$

Apply a CNOT from 0 to 1, a Hadamard on 0, the same CNOT and an X on 1, in that order.
In this frame $XX,YY,ZZ$ become $Z_0,Z_1,-Z_0Z_1$. Their sum has value 1 except at 11, where it is $-3$.
Computing the product bit, phasing it at twice the common coefficient and reversing the computation implements the exponential up to one scalar.

Let $Q=\sum_i Z_i$. The exchange preserves the sum of the two bits, so $[Q,O]=[Q,E]=[Q,D]=0$.
Although the original field has zero mean, moving charge between factors is useful.
In each diagonal factor before the centre use $D-0.295Q$ and in its reflected partner use $D+0.295Q$.
The two times are equal. The two charge rotations can therefore pass through every ideal factor and cancel.
Each shifted diagonal factor has 76 nonzero single-site fields. The verifier charges any rounding of this cancellation on the written data.

## Four layers for the diagonal

On the left half, for $0\le j<24$ let $(x,y,z,t)=(2j,2j+1,2j+2,2j+3)$.
Put $k=36j$. In units of $1/800$ define

$$
u=673-k,\qquad v=655-k,\qquad w=855-k,\qquad b=837-k.
$$

The five edges belonging to this cell are

$$
u Z_x Z_y+b(Z_x+Z_y)Z_t+w Z_xZ_z+v Z_yZ_z.
$$

The right half has exactly the same weights after replacing every wire $i$ by $99-i$.
Three central edges remain. Their numerators are $-191,-200,-191$ on 48,49 through 50,51 in order.
These edges and the two sets of 24 cells account for all 243 adjusted ZZ terms.

On $(x,y,t)$ split off the equal triangle of weight $b$.
The sum of its three signs is $4e-1$, where $e$ tests equality of all three bits. The residual edge has weight $u-b=-164$.
Two words suffice, one for equality and one for the parity of $x,y$. The dependence on $j$ is confined to the first word.
On $(x,y,z)$ form both parities against $z$ and apply the two unequal weights in parallel.

For a signed field coefficient $c$, three equal fields have energy $c(3-2h)$, where $h$ is the number of set bits.
Parity $p$ and majority $m$ satisfy $h=p+2m$. Phase them at $c$ and $2c$, respectively.
The phase calculation includes all garbage wires and reverses the complete computation after the words.

Use two layers for cells of even index and two for cells of odd index.
The triangle uses the second site of the next cell and the star uses the first.
This leaves the opposite site available for its field in each layer. The resulting four layers include all field blocks.

## Search and provenance

The starting point was the odd, even and diagonal splitting of the long-time baseline.
The six initial sweep weights came from `schwinger-truncated-100q-fitted-splitting` on the shorter-time task.
The completed exchanges and the shifted diagonal were evaluated for this Hamiltonian.

The search compared fourth- and sixth-order compositions. For example, the seven-stage symmetric sixth-order composition of second-order sweeps on the original three groups in the order $O,E,D$ required over 400 million units of work at expansion cutoff 6.
The budget is 120 million. The selected fourth-order fit uses cutoff 5, so the first surviving row is accumulated before its norm is taken.

A first screen used 49,152 starts for palindromic three-group schedules with five to eight diagonal stages and seed 120301.
A second screen with seed 120302 tested 479,912 starts with variable group order. Reduced Pauli spaces and sampled norms ranked the candidates.
The final fit kept twelve alternating sweeps in forward and reverse order. Joining like neighbours gives 25 factors.
A least-squares projection imposed the two oriented cubic moments after normalizing the totals. A constrained minimization balanced the fourth row against the terminal remainder.
For the selected binary64 times an exact rational expansion gives maximum discrepancy below $1.7\times10^{-16}$ from $1/k!$ over all three-letter-alphabet words of lengths $1\le k\le4$ before the charge shifts.

The word search used 261 absolute angles. For each angle $c$, `pygridsynth` 2.0.0 synthesized $2c$ up to phase with seed 23 at 55 decimal digits.
The 13 tolerances were geometrically spaced from $1.3\times10^{-10}$ to $1.4\times10^{-8}$.
Inverse words implement negative angles. A screen on phase and leakage retained candidates for dense scoring.
The last pass shortened the deepest triangle words in selected layers and reallocated the remaining error.

A finite table with 3,052 options for 201 definitions used error units of $2^{-65}$.
Round each local error upward before multiplying by the number of placements in a step. The integer budget was 41,770,369,689,273.
For option $j$ of definition $i$ let $t_{ij},e_{ij}$ include that multiplicity.
At $\lambda=4852262/2^{54}$ the ceiling of $\sum_i\min_j(t_{ij}+\lambda e_{ij})-\lambda B$ is 230,559 for this budget $B$.
The finite dynamic program attained 230,560 by retaining the least error at each reachable T-count. This comparison is confined to the screened table.

## Error accounting

The formula uses 4,743 declared terms per step against a limit of 20,000. It has no direct words.
For each local definition the suite checks the entire clean-input isometry against the exponential of its declared generator.
Errors on nonzero work registers enter this norm. A separate phase per definition is sufficient since the product of those phases is a global scalar.

The formula charge is 0.0007439254805785521 and the local charge is 0.0002558520262378821.
The largest individual block charge is below $1.863\times10^{-9}$. The total certified error is 0.0009997775068164342.
The expansion costs 96,342,263 units of work and the dense checks 20,897,707, for a total of 117,239,970.

An independent calculation used integer Pauli propagation and exact eighth-root arithmetic on 2,160 local columns.
For the 1,404 clean columns it enclosed the comparison at high precision, retaining the leakage rows.
The independent upper bounds are below 0.000743925117 for the formula and 0.000255664522 for the blocks, giving a total below 0.000999589638.

## Discrete bounds

The completed exchange has two energies and the three-bit field has four. At the selected angles their phases within each block are distinct.
A scheme computing binary labels and applying one diagonal phase per label bit therefore needs at least one and two such bits respectively. Both counts are attained.

For another restricted bound, retain the two-wire gates and fix each intervening single-wire segment up to phase.
In the real three-axis Pauli representation take the least common exponent $k$ of $\sqrt2$ in the denominators over $\mathbb Z[\sqrt2]$.
Cliffords permute signed axes. Each T gate or inverse T increases the exponent by at most one.
The sum of these exponents over 4,211,962 nonempty segments with multiplicities is 52,106,560, equal to the T-count.

For each positive integer threshold $u$ count on each wire the items of depth at least $u$ in a factor.
The maximum over wires lower-bounds the number of layers at least that deep.
Sum over thresholds and factors and multiply by 226. For the selected supports, ancillary assignments and item depths this gives 932,476 against 934,284 achieved.
The exchange factors alone account for depth 404,992. The global optimum remains open.

The local [hopping identity](https://github.com/copull-ai/proofs/blob/630c1c4320202f2bc55de98368ee5420284cdb68/certificates/fermion-hopping/proof/FermionHopping.lean#L87) uses the source normalization.
The [three-bit identity](https://github.com/copull-ai/proofs/blob/630c1c4320202f2bc55de98368ee5420284cdb68/certificates/lattice-cohomology/proof/LatticeCohomology.lean#L16) supplies the weight relation.
The resource and error figures refer to the submitted circuit and the suite checks.

## Final coefficients

The following signed multipliers $h$ include the central factor. Reflect the first twelve entries to complete the sequence, reversing the sign of the charge shift only.

1. `O 0.07701846463847559`
2. `E 0.07701846463847559`
3. `D 0.2121224576385381`
4. `E 0.1351039930000625`
5. `O 0.47070357735385027`
6. `E 0.33559958435378767`
7. `D -0.03867230968223412`
8. `E -0.37427189403602185`
9. `O -0.15564142098890535`
10. `E 0.21863047304711647`
11. `D 0.326549852043696`
12. `E 0.10791937899657958`
13. `O 0.21583875799315916`

## Reproduction

1. Use `synthesis-formula 2` with this task, `steps 226` and `order 5`. Compute $s=h(14/226)$, rounding the division and product separately in binary64. For every integer numerator $a$ below use $(a/800)s$ in the same convention. For an exchange the coefficient is $s/4$ on each of ZZ, XX and YY in that order.

2. Create definitions in order of first use and reuse identical definitions. Each row gives the type, inclusive block indices and one-based gate lines in `circuit.txt`. Within a range the last number is the line stride. A singleton has just its gate line. The selected word sequences are the middle portions of those lines after removing the initial frame and its adjoint.

   - `swap 0 9`
   - `tri 1-12 14-69 5`
   - `zz 13 72`
   - `field 14 77`
   - `star 15-26 81-125 4`
   - `zz 27 128`
   - `field 28-29 133-138 5`
   - `tri 30-41 143-198 5`
   - `z 42-43 201-204 3`
   - `star 44-55 208-252 4`
   - `z 56-57 255-258 3`
   - `swap 58-60 263-273 5`
   - `tri 61-72 278-333 5`
   - `zz 73 336`
   - `field 74 341`
   - `star 75-86 345-389 4`
   - `zz 87 392`
   - `field 88-89 397-402 5`
   - `tri 90-101 407-462 5`
   - `z 102-103 465-468 3`
   - `star 104-115 472-516 4`
   - `z 116-117 519-522 3`
   - `swap 118-120 527-537 5`
   - `tri 121-132 542-597 5`
   - `zz 133 600`
   - `field 134 605`
   - `star 135-146 609-653 4`
   - `zz 147 656`
   - `field 148-149 661-666 5`
   - `tri 150-161 671-726 5`
   - `z 162-163 729-732 3`
   - `star 164-175 736-780 4`
   - `z 176-177 783-786 3`
   - `swap 178-179 791-796 5`
   - `field 180-182 801-811 5`
   - `z 183-186 814-823 3`
   - `field 187-189 828-838 5`
   - `z 190-193 841-850 3`
   - `field 194-196 855-865 5`
   - `z 197-200 868-877 3`

3. Let $C(a,b)$ denote a CNOT from $a$ to $b$. For a product $P(a,b,k)$ the execution order is $H_k,T_k,C(a,k),C(b,k),C(k,a),C(k,b),T_a^\dagger,T_b^\dagger,T_k,C(k,b),C(k,a),H_k,S_k$. Each frame below is followed by the words in the stated wire order and the exact adjoint of the frame.

4. For an exchange use two sites and one clean wire. Append $P(0,1,2)$ to the four-gate Bell frame above and phase wire 2. Place the block on successive nearest-neighbour pairs starting at the indicated parity, in increasing order.

5. For a triangle on three sites and one clean wire use $C(0,1),C(0,2),X_1,X_2,P(1,2,3),X_1$. Phase wires 3 and 1 in order, at numerators $-2b,u-b$. Declare ZZ pairs 01, 02, 12 with numerators $u,b,b$. For a star on three sites use $C(2,0),C(2,1)$, phase 0 then 1, and declare 02 then 12 at $w,v$.

6. For a field triple use $C(2,0),C(2,1),P(0,1,3),C(2,3),C(0,2),C(1,2)$ with a clean wire 3. Phase 2 then 3. Declare the three Z terms in wire order. A singleton Z uses only its word on 0. A single ZZ uses $C(0,1)$ as frame and phases 1. Neither singleton uses an ancilla.

7. In each diagonal factor put the triangle in layer $2(j\bmod2)$ and the star in the next layer. Within a layer visit cells in increasing order, left before reflected. Append the central edge 49,50 to layer 0 and 48,49 then 51,50 to layer 1.

8. The left field numerators are 24 copies of $(236,-182)$ followed by $(218,-200)$. The right list is the negated reverse. Subtract 236 before the centre and add 236 after it. Ignore zeros. Visit wires $q$ in increasing order, collecting by layer and signed numerator in order of first occurrence. For $i=\min(q,99-q)$ the layer is $2((\lfloor i/2\rfloor+1)\bmod2)+(i\bmod2)$. Append triples in encounter order and then singletons for any remainder.

9. Emit layers 0 through 3 in order. Allocate ancillary wires cyclically from 100 through 149, carrying the cursor between factors. Use canonical gate tokens and spacing, the shortest round-trip decimal spelling used by Python 3.12 and a final LF.

Use Synthesis Challenge 0.18.0 at `61a82e5cf142bfcbcf48d0fe18e0c730c7437761` with the entry in place.
The circuit contains 460,790 bytes and has SHA-256 `a19ad532658a11e593a5c230af4e634a2b61cd83598fabd58b19b95ed89f785a`.

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py \
  submissions/schwinger-truncated-100q-t14-charge-counters
```

The offline check reports 52,106,560 T gates, T-depth 934,284, 50 ancillas and 117,239,970 units of work.
