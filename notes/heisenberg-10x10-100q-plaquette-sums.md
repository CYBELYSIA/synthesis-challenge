# Two plaquette layouts for the disordered Heisenberg grid

The task `lattice-evolution.heisenberg-10x10-100q-t0.4-eps1e-3` asks for evolution on an open square grid for time $0.4$. The circuit uses 4,297,020 T gates at T-depth 92,690 on 100 system qubits and 50 clean ancillas.
The suite certifies phase-invariant spectral error at most $0.000997890213$ on the whole input space.

Relative to `baseline-heisenberg-10x10-100q-o4-certified`, the count falls by 76.57% and the depth by 75.86%. The baseline uses no ancillas. Here each complete square uses two, so all 25 squares of the larger layout fit in one layer.

## Exchange layouts and conserved fields

Number the sites $10r+c$ for $0\le r,c<10$. For nearest neighbours let $J_{ij}=X_iX_j+Y_iY_j+Z_iZ_j$.
The Hamiltonian has 180 such bonds of unit strength and the 100 terms of $F=\sum_j h_j Z_j$ in the task.
Use $A$ for horizontal bonds starting in an even column and vertical bonds starting in an even row. Put the remaining bonds in $B$.

Layout $A$ consists of the 25 unit squares with even upper-left coordinates. Layout $B$ consists of 16 squares with odd upper-left coordinates, 16 isolated edges on the boundary and four isolated corners.
Every component is disjoint from the others in its own layout. Together the squares cover 164 bonds.
The exchange terms on adjacent edges within a square can fail to commute. Their full sum defines one local exponential.

The identity $J_{ij}=2\,\mathrm{SWAP}_{ij}-I$ implies $[J_{ij},Z_i+Z_j]=0$.
Hence the total magnetization $M_Z$ commutes with both layouts and the field.
Separate $\mu M_Z$ with $\mu=\sum_j h_j/100$ and use the residual field in the splitting.
Add the separated rotation to the last field pulse of the step. This retains relative phases between magnetization sectors.

There are also 25 and 36 independent component sums in the two layouts.
A diagonal linear field commutes with an exchange edge precisely when the two endpoint coefficients agree, as seen on $01$ and $10$.
This proves both dimension counts, including the four free coordinates in $B$.

Consider two field pulses separated by one exchange layout. On any component let $l_j,r_j$ denote the left and right field angles.
Adding $w$ to every $l_j$ there and subtracting $w$ from every $r_j$ leaves the ideal product unchanged.
Use one of the current $r_j$ as $w$, chosen to minimize the sum of squares of all resulting coefficients in that component.
Moving from right to left eliminates one entry per component at each interior exchange.
The twelve field pulses then contain 859 nonzero entries instead of 1,200. The certificate uses the shifted factors themselves.

## Splitting and search

This construction starts from the alternating sweeps of `baseline-heisenberg-10x10-100q-o4-certified`.
It changes the generators, coefficients, number of steps and rotation circuits. The parameters are specific to this grid and field.

Alternate $A,F,B$ and $B,F,A$ in twelve passes, merging equal generators at every turn.
For the first six pass lengths $x_i$, indexed from zero, put $P_i=\sum_{j<i} x_j$. Reflect the six lengths for the return path.
The fitted fourth-order conditions are

$$
\sum_i x_i=\tfrac12,\qquad \sum_i x_i^3=0,\qquad
\sum_i(-1)^i x_i^2(2P_i+x_i-1)=0.
$$

In the formal logarithm of a pass, reversing the ordering flips the quadratic term and preserves the linear and cubic terms.
At degree three the intrinsic cubic term has the second sum as its multiplier up to a common factor.
The bracket of the linear and quadratic terms has the third sum as its multiplier up to sign and normalization.
Time symmetry removes the even degrees. The stored binary coefficients are checked by the full commutator recurrence.

The numerical search used seed 2026123003 and half-lengths five, six and seven.
At each length 140,000 initial rows fed a cubic completion of the moment conditions.
For ranking, 20,000 rows with small fourth-power sums and a random 9,000 of the other retained rows were used.
The comparison covered axis groups, bond matchings and both orientations of the square layouts, with 696,000 trial scores in total.
Compressed Pauli norms guided the ranking. Constrained least squares and sequential quadratic programming refined the surviving times.
Equating $x_0=x_2$ and $x_3=x_5$ reduces the square library from seven definitions to five.
The resulting path has seven $A$, six $B$ and twelve field factors.

For comparison, a symmetric composition of seven second-order steps gave 29 factors.
Its exchange-layout expansion already cost 181,802,488 work units through degree four, above the 159,000,000 cap.
The corresponding three-axis trial cost 185,577,038. These exclusions apply to those paths. The twelve-pass Blanes–Moan trial on the exchange layouts required 30 steps for the unshifted formula-only score at cutoff four.

## The local spectrum

Take a square in cyclic order $0,1,2,3$ and call the sum of its four exchanges $K$.
It equals $(\boldsymbol{\sigma}_0+\boldsymbol{\sigma}_2)\cdot(\boldsymbol{\sigma}_1+\boldsymbol{\sigma}_3)$.
A singlet on either diagonal gives zero. The two triplets couple to total spin zero, one or two.
Thus $K$ has eigenvalues $-8,-4,0,4$ of multiplicities $1,3,7,5$ respectively.

For an isolated edge the Bell transform is a CNOT from 0 to 1 followed by a Hadamard on 0.
The singlet has label $11$. Compute its indicator into the ancilla, apply the word for $e^{-2iuZ}$ there and undo the computation.
The singlet gains $e^{4iu}$ relative to the triplet, as required for coefficient $u$ on each Pauli term.

For the square, label the wires $x,d,y,v,p,c$ in order. Initially $p=c=0$.
The following description gives the encoding before the two phase words. Gates are in execution order.
Use the Bell transform followed by X on both outputs on each of $(x,y)$ and $(d,v)$.
XOR $x$ into $d$ and $y$ into $v$. The pair $(d,v)$ records the difference of the two Bell labels.

Two versions of a controlled toggle are useful. With controls $a,b$ and target $t$, start with H then T on $t$.
XOR $a$ and $b$ into $t$ in that order. XOR $t$ into $a$ and then into $b$.
Apply $T^\dagger$ to $a,b$ and T to $t$, then undo the last two XORs in reverse order.
For a temporary AND finish with H then S on $t$. For a shear XOR $a$ then $b$ into $t$ again and finish with H.

On a Hadamard path bit $r$ the phase exponent in eighth roots is

$$
r+(r\oplus a\oplus b)-(r\oplus a)-(r\oplus b)=4rab-2ab.
$$

The shear toggles by $ab$ and contributes $i^{-ab}$. The AND version gives the exact product on a zero target.
On a live target its basis permutation is still the toggle. Its relative phases matter when a subsequent operation mixes paths.

Apply $S^\dagger_y S_x$, flip $d$, shear $(d,y)$ into $x$, restore $d$ and apply $S^\dagger_x$.
Shear $(v,x)$ into $y$ and apply $S^\dagger_y$.
In these coordinates $K/4$ preserves $(d,v)$. For nonzero difference it exchanges the two labels with $y=1$ and vanishes on the others.
For zero difference it has entries $-1$ between every two distinct nonzero $(x,y)$ labels and zero elsewhere.
These signs include the phases of both shears.

Apply H to $x$ controlled by $y$, then XOR $y$ into $x$. Write $s$ for this new $x$.
For nonzero difference the eigenvalue of $K/4$ is $(2s-1)y$.
For zero difference and $s=0$ it is $y$. For zero difference and $s=1$ the remaining matrix in $y$ order is

$$
\begin{pmatrix}0&-\sqrt2\\-\sqrt2&-1\end{pmatrix}
=-\tfrac12 I+\tfrac32 V^\dagger ZV,\qquad
V=\frac1{\sqrt3}\begin{pmatrix}\sqrt2&-1\\1&\sqrt2\end{pmatrix}.
$$

Compute $p=[d=v=0]$ by flipping both controls around a temporary AND.
Set $c=ps$ by another AND, replace $x$ by $e=1\oplus s\oplus p$ and undo the computation of $p$.
Now compute $p=cy$ and XOR $p$ into $y$. On the active pair $c=1$, this transfers $y$ to $p$.

Apply the axis word on $p$. A temporary AND with controls $p,c$ toggles $y$, which was cleared on the active pair.
For $c=0$ the ideal phase predicates are independent of $p$, so the unused rotation cancels under the inverse encoder.
XOR $c$ into $y$ to obtain $f$, then toggle $c$ by $fe$ to obtain $g$.
The phases from toggles on live targets after the axis word cancel around the ideal diagonal operation.

The energy in units of four is $f-2g$. On the active pair this gives $1$ and $-2$ in the rotated basis.
The two simultaneous words target $e^{+2iuZ}$ on wire 2 and $e^{-4iuZ}$ on wire 5. Finish with the full inverse encoder.
The dense check includes imperfect axis words, all relative phases and any residual ancilla amplitude.

The Boolean phase identity is `Exchange.relativePhase` in `certificates/spin-exchange`.
The related single-axis four-edge reduction is `Lattice.plaquetteFourCollapse` in `certificates/lattice-cohomology`.
Both are at `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68`.
The noncommuting twelve-term calculation above uses the full square matrix.

## Rotation choices and error budget

The axis search matched forward images of $(-\sqrt8/3,0,1/3)$ with backward images of the Z axis on the Bloch sphere.
It used a 23-T suffix, total lengths 33 through 53 and 3,221,223,936 prefix evaluations. Final axis words cost 37 or 46 T gates.
For phase words the candidates came from `pygridsynth` 2.0.0 with seed zero, allowing global phase.
Short-angle comparisons used the projective operator distance. The final choice used the assembled block errors for the local gates.

The finite menu had 867 decisions and 1,157 alternatives. Each definition shared a decision across all its placements.
For error accounting round each per-use local charge upward in units of $10^{-14}$ before multiplying by its repetition count.
The step budget was 433,434,191 units and the choices used 433,397,019.
With $U=137438953472$ and $\lambda=2188728$, the sum of the stage minima of $Ut+\lambda e$ was 23,663,124,030,919,272.
Subtracting the priced budget, dividing by $U$ and rounding up gives 165,270 T gates, attained in this search menu.
This comparison concerns the sampled alternatives only. The final words and placements below fix the result independently of the search.

The unmodified verifier charges 0.0008852071448540152 to the cutoff-four formula, 6.081377505932339e-05 to the direct words and 5.186929282440948e-05 to the blocks.
The certified total is 0.0009978902127377482. The largest single block charge is 1.2352341396068846e-08.
The commutator expansion uses 149,825,435 work units and the block checks use 8,592,858. Their sum is 158,418,293.
There are 4,399 declared terms per step against the cap of 20,000.

A separate integer recurrence on the stored binary inputs and a 256-bit local replay gave an independent upper bound of 0.000997870323.
The local replay used exact cyclotomic matrices, checked all 20,672 entries of the eight Gram matrices and retained leakage rows for the 92 clean-input columns.
Complex interval exponentials at 320 bits checked a common phase per local isometry. The suite figures above determine acceptance.

## Discrete bounds

Rescale the stored generator times uniformly by $26/r$ without rounding them again.
Each nonnegative degree-$m$ contribution to the accumulated formula score scales by $(26/r)^m$.
The integer recurrence gives a formula-only score above 0.00103556 at 25 steps and below 0.000885208 at 26.
Thus 26 is the first passing integer for that expansion score. This test excludes word and block costs.

With fixed supports and durations let $n_q(u)$ count the items in a factor using wire $q$ at depth at least $u$.
Each such item requires a different layer on that wire. Summing $\max_q n_q(u)$ over positive integer thresholds bounds the factor depth from below.
All items of each factor fit in one layer here. The bounds sum to 3,565 per step and 92,690 overall.

Fix also the two-wire gates and the one-wire operations between successive interactions on each wire, up to scalar phase.
The least common denominator exponent in powers of $\sqrt2$ of each Pauli transfer matrix grows by at most one per T or inverse T.
Cliffords permute signed axes. Summing these exponents for the 883 distinct segments with multiplicity gives 4,297,020, equal to the circuit count.

A second bound permits independent resynthesis of every occurrence of each ideal local target by measurement-free Clifford+T with clean ancillas.
Charge the sum of the projective isometry errors. For each direct phase use the two computational basis states.
For a bond use the all-zero state and the singlet. For a square use the all-zero state and a singlet on corners 0 and 2 with the other spins zero.
These stabilizer eigenstates have a relative eigenangle of magnitude $2|u|$ for a direct phase and $4|u|$ for either exchange target.
All magnitudes lie between $1.51\times10^{-5}$ and $0.020$ radians.

Suppose a circuit of cost $t$ moves either extended input off its ray. Some signed stabilizer has output expectation $a<1$.
Pauli conjugation gives $a=b/(\sqrt2)^t$ for some $b\in\mathbb Z[\sqrt2]$.
The conjugate embedding negates the T rotation entries involving $1/\sqrt2$ and still acts by unitary conjugations.
The conjugate of $a$ therefore lies in $[-1,1]$. The nonzero integer norm of the numerator of $1-a$ gives $1-a\ge 2^{-t-1}$.
The error $\delta$ bounds the failed-test amplitude, hence $\delta^2\ge(1-a)/2$.

If both rays return exactly, both scalar phases are eighth roots of unity.
Indeed, writing such an overlap as $\sum_{j=0}^3 a_j e^{ij\pi/4}/(\sqrt2)^k$ with integers $a_j$, the squared norm gives $\sum a_j^2=2^k$ and zero irrational part.
For $k\ge3$ reduction modulo eight forces all four integers even. At $k=2$ four odd unit entries give a nonzero irrational part.
At $k=1$ the two nonzero entries must be two powers apart. The remaining possibilities all yield eighth roots.
The relative phase gap then forces $\delta\ge4.82\times10^{-6}$ by the chord bound $\sin x\ge 2x/\pi$ on $[0,\pi/2]$.

In both cases $t+81007565\delta\ge50.4142135$. In the first case check $2^{t+2}(50.4142135-t)^2\le81007565^2$ for the integers 0 through 50.
Summing over 31,876 occurrences and allowing 0.001 total error gives at least 1,525,996 T gates after rounding up.
This bound fixes the local targets and the additive error model. The global optimum remains open.

## Final coefficients

The first six normalized lengths are $0.20768651367431715$, $-0.2874132262532801$, $0.20768651367431715$, $0.11725331621142294$, $0.13753356648179993$, $0.11725331621142294$.
Use binary64 arithmetic. Multiply each merged length by $0.4$ before dividing by 26. For fields do the shifts before division.
The mean after rounding the sum and dividing by 100 is $-0.043919169999999993$.
Use $(h_j-\mu)$ times the pulse time before division by 26 and add $0.4\mu$ only at the last field pulse before the component shifts.
Break ties in the squared norm by the first site in component order. Skip zero entries and emit the others by increasing site.

## Reproduction

The following choices refer to `submissions/heisenberg-10x10-100q-plaquette-sums/circuit.txt`. File lines and gate positions after the word `gates` are one-based. Wires and block indices start at zero.

1. Order squares by upper-left site and their corners clockwise from that site. In $B$ follow with horizontal edges by increasing first site, then vertical edges by increasing first site. Include isolated corners only during field shifts.
2. Allocate consecutive ancillas cyclically from 100 through 149, starting at 100 and carrying the pointer between factors. Give squares two wires and edges one. Index block definitions by first occurrence.
3. For the controlled H use `sHtHS` on the target, CZ, then `sHTHS`. Lowercase `s` and `t` denote inverses. Cancel adjacent inverse pairs on their common wires across disjoint operations, first in the encoder and then in the complete sandwich.
4. Square blocks 0, 1, 3, 5 and 7 have gate lists on lines 18, 32, 51, 70 and 89. In that order the axis words occupy positions 108–222, 108–195, 108–222, 108–222 and 108–222.
5. The corresponding first phase words occupy 250–449, 223–413, 250–461, 250–453 and 250–463. The second words occupy 450–665, 414–619, 462–672, 454–652 and 464–684. To recover the words before cancellation append `HS` to the second word of blocks 0, 1 and 5.
6. Edge blocks 2, 4 and 6 have their phase words on lines 37, 56 and 75 at positions 14–217, 16–227 and 14–214. For blocks 2 and 6 restore `sH` at the front and `S` at the end before cancellation.
7. The twelve lists of direct words are the final tokens on lines 117–216, 251–314, 342–416, 451–514, 542–616, 651–714, 742–816, 851–914, 942–1016, 1051–1114, 1142–1216 and 1251–1314.
8. Use `synthesis-formula 2` with 26 steps and order 4. Each step uses 271 square placements, 96 edge placements and 859 single-site rotations. Their T-counts are 84,784, 8,704 and 71,782 respectively.

The canonical circuit has 243,424 bytes and SHA-256 `c46d7a5f2a8c2d56a2b302e738046aba28053382840f1512e0189fd00c44bc0c`.
With the submission in place in suite 0.18.0 at `61a82e5cf142bfcbcf48d0fe18e0c730c7437761`, run

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py \
  submissions/heisenberg-10x10-100q-plaquette-sums
```

The expected result is 4,297,020 T gates, T-depth 92,690, 50 ancillas and certified error below $10^{-3}$.
