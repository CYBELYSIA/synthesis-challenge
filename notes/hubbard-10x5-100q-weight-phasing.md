# Weight phasing on a $10\times5$ Hubbard lattice

The task `lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3` asks for evolution to time $0.97$ on 100 qubits with phase-invariant spectral error at most $10^{-3}$.
The open grid has 50 sites.
A step may declare 20,000 Pauli terms, the work budget is 60,000,000 and at most 50 clean ancillas may be used.

Relative to `hubbard-10x5-100q-fitted-splitting`, the T-count falls from 14,233,440 to 5,061,257 (64.44%) and the T-depth from 1,309,152 to 318,325 (75.68%).
This uses 40 ancillas in place of zero. The change trades width for a shorter evolution.

## Charge, lattice axes and local phases

Index the sites by $s=5r+c$ and the modes by $2s+\sigma$, with spin $\sigma=0,1$.
Drop the common scalar 50.
Write $D=\sum_s Z_{2s}Z_{2s+1}$ and $F=-\sum_q Z_q=2N-100\,\mathrm{Id}$, where $N$ counts occupied modes.
For a hopping edge $a<b$ put $S_{ab}=\prod_{a<j<b}Z_j$. Its contribution is

$$
-\tfrac12 S_{ab}(X_a X_b+Y_a Y_b).
$$

The half-sum of endpoint products interchanges $01$ and $10$ and annihilates $00$ and $11$.
The sum $Z_a+Z_b$ vanishes on the exchanged subspace.
The other $Z$ operators commute with the exchange, as does the intervening string.
Thus $F$ commutes with every complete edge and with $D$.
Apply its full rotation once at the end of each step, retaining relative phases between particle numbers.

Let $T_i^{(m)}$ connect $j$ and $j+1$ with amplitude $-1$ for $0\le j<m-1$ and $j\bmod 2=i$.
For the original row-pair partition and either spin, horizontal and vertical hopping matrices are $A_i=\mathrm{Id}_{10}\otimes T_i^{(5)}$ and $B_j=T_j^{(10)}\otimes\mathrm{Id}_5$.
Their products in either order are $T_j^{(10)}\otimes T_i^{(5)}$.
On a plaquette the two orders give the same diagonal path weight.
The canonical anticommutation relations give

$$
[a_p^\dagger a_q,a_u^\dagger a_v]=\delta_{qu}a_p^\dagger a_v-\delta_{pv}a_u^\dagger a_q .
$$

Consequently $[d\Gamma(A),d\Gamma(B)]=d\Gamma(AB-BA)$ for $d\Gamma(A)=\sum_{pq}A_{pq}a_p^\dagger a_q$.
Denote the corresponding many-body terms by $h_i,v_j$.
After summing both spins the four commutators $[h_i,v_j]$ vanish on the entire Fock space.
The individual Pauli strings need not commute across axes.

### A finer vertical partition

Write $\gamma_q=(\prod_{k<q}Z_k)X_q$ and $\eta_q=(\prod_{k<q}Z_k)Y_q$.
For a vertical edge $a<b$ the $X$ and $Y$ strings are $-i\eta_a\gamma_b$ and $i\gamma_a\eta_b$ respectively.
Send an $X$ string in column $c$ to $V_{c\bmod2}$ and a $Y$ string to the other colour.
Each colour pairs disjoint Majorana modes, so its strings commute.

For a horizontal matching $h$, let $u,v$ be the upper and lower endpoints of one vertical edge and $u',v'$ their horizontal partners.
The commutators with $h$ send $\gamma_u$ to $i\eta_{u'}$ and $\eta_u$ to $-i\gamma_{u'}$, and likewise at the other endpoints.
Hence $[h,-i\eta_u\gamma_v]=-\gamma_{u'}\gamma_v+\eta_u\eta_{v'}$ and $[h,i\gamma_{u'}\eta_{v'}]$ is its negative.
Unmatched columns contribute zero. This proves $[h_i,V_j]=0$ also for the new colours. Each $V_j$ alone fails to conserve charge.
The field was separated from the full Hamiltonian before making the partition.

Set $A=h_1+V_1$, $B=D$, $C=h_0+V_0$. Alternate $ABC$ and $CBA$, merging equal neighbours at the turns.
The first nine shares are `[0.052375172704221734, 0.08255426553443564, 0.06368021794421154, 0.13239749218441987, -0.19497356256266268, 0.14061314209732872, 0.06023434280764611, 0.0909016443797684, 0.0722172849106307]`.
Append their reverse.
Read mask 290502 from the least significant bit, one bit per pair.
Emit the horizontal factor first for zero and the vertical factor first for one.
The step has 57 factors including the field.
Keeping the two axes in separate factors satisfies the commuting-terms rule.

### Local phases and choice of words

On the four modes of adjacent sites, conjugating by $\mathrm{CZ}_{1,2}$ removes both intervening $Z$ operators.
For either endpoint pair let $C=\mathrm{CNOT}_{0\to1}$ and $Q=(\mathrm{Id}\otimes X)C(H\otimes\mathrm{Id})C$.
The identities `Hopping.columnNorm` and `Hopping.cliffordHoppingSum` use $\sqrt 2 Q$ and yield $Q^\dagger(Z_0+Z_1)Q=X_0X_1+Y_0Y_1$.

Write $z(a)=1-2a$. For three bits take $p=a\oplus b\oplus c$ and $m=\lfloor(a+b+c)/2\rfloor$.
Then $z(a)+z(b)+z(c)=z(p)+2z(m)$ by `Hopping.triplePhase`.
Three of the four diagonal bits use these two rotations. The fourth bit $d$ retains its own rotation. The adder and its inverse cost eight T gates in all.

In the two-ancilla version a further bit records $w=p\oplus d$.
The unrotated data bits are $A=a\oplus c$ and $B=b\oplus c$.
Since $p\oplus m=A\lor B$, fixing $(A,B,w)$ leaves just two complementary triples on $(p,m,d)$.
Each single-bit flip leaves the code in a different orthogonal subspace.

To see the effect on the norm, remove each ideal rotation and normalize the residual word to determinant one, choosing the sign near the identity.
Call its upper left entry $\alpha_j$.
Compress the tensor product of the three residuals to a complementary pair.
The compression has the form $\left(\begin{smallmatrix}u&-\bar v\\v&\bar u\end{smallmatrix}\right)$ since three off-diagonal entries change sign under conjugation.
Its Hermitian part is $\Re(u)\mathrm{Id}$, where $u$ multiplies three entries chosen from $\alpha_j,\bar\alpha_j$.
For a common phase $\theta$, the mean eigenvalue of the Hermitian part becomes $\Re(u)\cos\theta$.
For positive real parts, phase zero maximizes the least eigenvalue in every pair.
All eight triples occur.
Thus for $\sum_j|\arg\alpha_j|<\pi/2$ the squared isometry distance, including leakage, is $2-2\prod_j|\alpha_j|\cos(\sum_j|\arg\alpha_j|)$.
The identity explains the effect of this extra bit.
The final bound uses the dense check of the whole block.

### Search and alternatives

An earlier 17-step row-pair schedule used 5,529,454 T gates at depth 606,475.
Assigning opposite row parities to the two spins reduces the maximum overlap to 12.
The final search varied the splitting coefficients, the order inside each pair, the partition of the long strings and the rotation words.
A test at 265 T gates and depth 91 gave block bounds of $3.049\times10^{-9}$ with one ancilla, $2.717\times10^{-9}$ with a copy of $d$, and $2.576\times10^{-9}$ with $w$, all rounded up.
The last choice costs 1,537,409 units of work for that angle, versus 862,465 with one ancilla.

A narrow search in the Clifford+T coefficient ring supplemented 40 settings of pygridsynth 2.0.0 with seed 23.
For a half-list $x$ with prefixes $P_j=\sum_{k<j}x_k$, the fit imposed $\sum x_j=1/2$, $\sum x_j^3=0$ and $\sum(-1)^j x_j^2(2P_j+x_j-1)=0$, starting at index zero.
Six merged hopping angles were chosen near short diagonal words on the two grids of the phase-insensitive synthesis.
Solving the three constraints for the remaining degrees of freedom preserved the order conditions to numerical tolerance.
The verifier evaluates the actual rounded coefficients.
The circuit specifies every word exactly. The 40 groups contained 1,768 word or block options.
Each vertical group shares a word across a layer, with separate prices for layers of eight and nine.
A Lagrange price for error bounds the cost of each unfinished sequence from below.
The final dynamic program uses integer costs and dyadic errors.
For each partial T-count and number of two-ancilla hopping templates, keep the least accumulated error in units of $2^{-128}$.
Across 130 choices, allowing at most six such templates and 2024610187669739684704500781753491 units per step, the minimum was 297,721 T gates per step.
This minimum is conditional on the finite menu, multiplicities and budget.
The field uses 33 three-bit adders and one direct word. Each $D$ factor uses 50 direct words.

## Discrete bounds

### Layout

In the row-pair partition each of ten successive starts has two strings.
The 20 intervals share both central qubits. This gives a 20-layer lower bound within that partition.
For the new colours each start $q=0,\ldots,89$ contributes just one interval $[q,q+10]$ per colour.
At qubit 10 there are 11 intervals per colour, forcing at least 11 layers.
Across any two colours there are 22 intervals at that point, so no partition into two colours can lower the larger of the two requirements below 11.
Process starts by $q\bmod 11$, in increasing order within each residue. Each residue is disjoint. The first 11 starts force all 11 layers.
Two layers have nine strings each and the other nine have eight.

The resource rule charges each layer its largest T-depth.
For each positive integer $u$, let $n_q(u)$ count supports on qubit $q$ whose depths are at least $u$.
At least $\max_q n_q(u)$ layers have depth at least $u$.
Summing over $u$ gives a lower bound even for unequal word lengths.
Here the 19 vertical factors use 209 layers per step.
Summing the weighted bound over every factor and all 17 steps gives 318,325, attained by the file order.
The gap is zero for this fixed set of items, supports and factor boundaries.

### Step count for frozen times

For a fixed step, let $c_m$ be the exact Pauli coefficient one-norms in the recurrence of `verify/certified.py`, including the sum of separate remainder norms at $p$.
Recover each factor time by dividing the stored coefficient by its signed Hamiltonian coefficient.
Treat the binary64 inputs as rationals and multiply each time by the step count.
Use the exact value of the task's binary64 time for the target.
When all times are divided by a positive integer $s$, row $m$ scales by $s^{-(m+1)}$.
The resulting formula-only score over $s$ steps is

$$
B(s)=(1+10^{-9})\sum_{m=0}^p\frac{c_m}{(m+1)s^m}.
$$

Nonnegative rows make the score nonincreasing.
The threshold is bracketed by $B(16)>0.00114284$ and $B(17)<0.00089675$ for $p=4$.
Freeze the times and the field position and permute the other 5 labels over all 120 assignments, retaining each generator's coefficients.
Before block costs, 120 pass the work and term limits.
Of these 16 tie at the minimum of 17 steps for $B(s)\le10^{-3}$. The selected assignment is one of them.
The 16 tied assignments all use 209 long-string layers per step.
For comparison, take the 12-pass `bm4` schedule in `baselines.suzuki_schedule` at time 0.97 with one step and the original on-site group.
Apply the same test to its merged binary64 times at $p=4$.
52 of 120 orders fit the formula work limit and the least threshold is 32 steps.
This screen omits floating-point allowances, word errors and block errors.
It bounds the step count required by this score, with no claim of a lower bound on the physical approximation error.

### Information in a count

The unsplit interaction on $k$ sites has eigenvalue $4j-k$ when $j$ sites are doubly occupied, by `Hopping.charge` after subtracting one per site.
Every $j=0,\ldots,k$ occurs.
Histories with different counts are distinguished by a common continuation with no further double occupancy.
Storing the count suffices.
The exact counting problem therefore has $k+1$ reachable states and needs $\lceil\log_2(k+1)\rceil$ bits.
The same reasoning applies to the count of odd parities for $D$, or the weight of independent diagonal bits.

In a compute, phase and uncompute construction, $m$ binary phase predicates produce at most $2^m$ phases up to one scalar.
For distinct phases this requires two rotations for three bits and three for four bits.
If arbitrary diagonal Clifford phases are free, the count requires distinct classes modulo those phases.
It gives no general T-count bound for approximate circuits or resonant angles.

The temporary AND uses the Boolean phase identity `Exchange.relativePhase`.
The number-sector identity `Encoding.sectorShiftInvariant` in `certificates/block-encoding` assumes a number eigenvector.
The full-space charge argument above has no such hypothesis.
The circuit-specific error and resource figures come from the suite.

### Final coefficients

The following numbers are the signed Pauli coefficients in one step.
The two axes in each hopping pair have the same coefficient.
For blocks 0 through 9, in order, these are
`-0.0014942328683263258`, `-0.0038494575026911076`, `-0.004171983793361404`, `-0.005593981730140366`, `0.0017852584784381037`,
`0.0015508708191580571`, `-0.005730060598759576`, `-0.0043118208109350605`, `-0.0046536871003437395` and `-0.004120633315488929`.
The first nine $D$ factors use
`0.0029884657366526517`, `0.004710449268729563`, `0.003633518317993247`, `0.007554445142287487`, `-0.011124962099163693`,
`0.00802322046084758`, `0.0034369007366715724`, `0.0051867408851985495` and `0.004120633315488929`.
The next nine repeat these in reverse order.
The coefficient on each field term is `-0.057058823529411766`.

The main 64-bit numerical sweep screened 5,562,368 parameter and order combinations in about 84 seconds on one Tesla T4.
Local CPU calculations checked the retained points and fitted the discrete words.
The offline check used Python 3.12.3, NumPy 2.4.6 and SciPy 1.17.1.
The entry records the model and harness in `provenance`.

## Reproduction

Use Synthesis Challenge at `78d1658dabbfbcd851786ec4942703a7c42bf7bc`, suite 0.18.0. The entry is `submissions/hubbard-10x5-100q-weight-phasing/submission.json`. Its `artifact.sha256` pins the 672,099-byte ASCII file `circuit.txt` in the same directory.

1. Use `synthesis-formula 2` with 17 steps and expansion cutoff 4. Read the 11 block definitions on lines 5 through 69 of `circuit.txt`, counting lines from one and blocks from zero. Blocks 0, 2, 3, 4, 6 and 7 use two ancillas per bond. Blocks 1, 5, 8 and 9 use one. Block 10 acts on three field modes and one ancilla.
2. Alternate 19 hopping pairs with 18 $D$ factors. The horizontal block indices run from 0 to 9 and back to 0 with a single 9. Use $h_1,V_1$ for even pair indices starting at zero and $h_0,V_0$ for odd ones, with order given by mask 290502. Place each horizontal block on the 20 bonds of its colour in increasing order of the left site, assigning consecutive ancillas from 100. Order vertical starts first by residue modulo 11 and then by value. List the 50 on-site pairs in site order.
3. For the ten vertical coefficients in block order, take the rotation words from the last column of lines 92, 234, 397, 581, 744, 907, 1049, 1212, 1396 and 1538, respectively. For $D$ use lines 183, 346, 509, 672, 835, 998, 1161, 1324 and 1487. Reuse each word for every occurrence of its coefficient in that group. Lowercase s and t are inverse gates. Read each local `gates` line from left to right with the listed wire indices.
4. End with the word for `Z99` on line 3117 and the 33 placements of block 10 on successive triples starting at 0, using ancillas 100 through 132. This gives 57 factors, 2,611 direct terms and 413 placements. The word search used seed 23. The stored choices fix all rotations and require no random draws.

For an offline check in the locked environment, run the following from the repository root.

```sh
export SYNTH_BLOB_OFFLINE=1
entry=submissions/hubbard-10x5-100q-weight-phasing/submission.json
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py "$(dirname "$entry")"
```

The expected SHA-256 of `circuit.txt` is `05f22a2ec0e452b438d26c8fe22fe985e9e4713abcdaf2e41b0d7750bd54aa7a`.

## Verification

The 17 steps use 5,061,257 T gates at T-depth 318,325 on 140 logical qubits (100 system qubits and 40 ancillas). Each step declares 4,230 terms. The formula costs 46,256,716 units of work and the 11 block definitions cost 11,921,655, for a total of 58,178,371.

The formula, direct words and local blocks contribute 0.0008967534918655212, 7.497504069029985e-05 and 2.6167885638558423e-05 to the bound. The unmodified verifier certifies a phase-invariant spectral error of at most 0.0009978964181943796, rounded upward to $0.000997896419\le 0.001$. Optimality over general circuits remains open.

The hopping and adder identities and the phase identity for a temporary AND are proved in `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68` (`certificates/fermion-hopping` and `certificates/spin-exchange`).
