# Charge splitting on the 100-qubit honeycomb Hubbard lattice

The task `lattice-evolution.hubbard-honeycomb-100q-t0.97-eps1e-3` asks for time $0.97$ evolution on 50 sites with two spin modes per site.
The tolerance is $10^{-3}$ in phase-invariant spectral norm.
The limits are 50 clean ancillas, 20,000 declared terms per step and 60,000,000 units of verification work.

The reference `hubbard-honeycomb-100q-fitted-splitting` uses 7,299,600 T gates at depth 479,200 without ancillas.
The circuit below reduces these figures to 2,925,008 and 129,856, decreases of 59.93% and 72.90%, using 50 ancillas.

## Charge conservation, splitting and local phases

Index a site by $s=5r+c$, with $0\le r<10$ and $0\le c<5$. Its qubits are $2s$ and $2s+1$. After removing the scalar 50, write the on-site interaction as $D+F$ with

$$
D=\sum_s Z_{2s} Z_{2s+1},\qquad F=-\sum_q Z_q=2N-100\,\mathrm{Id},
$$

where $N$ counts occupied modes.
Each spin contributes one hopping term for each lattice edge $a<b$ in mode coordinates,

$$
-\tfrac12\left(\prod_{a<k<b}Z_k\right)(X_aX_b+Y_aY_b).
$$

The half-sum of endpoint products interchanges $01$ and $10$ and annihilates equal bits.
Since $Z_a+Z_b$ vanishes on the exchanged pair, the edge commutes with $F$.
All intermediate $Z$ operators are spectators.
Also $[D,F]=0$. Collect the linear field at the end of each step, once for all 100 modes.
This keeps phases between different particle numbers, so the argument holds on the full Fock space.

Partition short edges by the parity of $r+c$ at the left endpoint into $x,y$.
The long edges $z$ run down from even $r+c$ with $r<9$.
The open lattice has 20, 20 and 23 spatial edges in the three colours, giving 80, 80 and 92 Pauli terms.
An axis exchange shortcut fails here.
From site 1 a horizontal hop to 0 followed by a vertical hop to 5 exists, whereas site 1 has no downward edge.

### Choosing the factors

Alternate $y,x,D,z$ with its reverse for 12 passes.
Merge neighbours in the same colour at the turns and append $F$. This gives 38 factors per step. The long colour appears six times. An internal position would require twelve occurrences.

The starting half-sequence of shares was `[0.08137657743147567, 0.12437797211170408, 0.24875594422340816, -0.3276444101017001, 0.24875594422340816, 0.12437797211170408]`.
The repeated values reduce the number of short-bond templates.
The final fit adjusted 13 coefficients in a nine-dimensional space preserving the four group totals and the palindrome before rounding.
The final coefficients below determine the circuit. The starting shares alone give different words.

The verifier uses expansion cutoff five.
The rescaled rows of degrees two and three are about 0.01006 and 0.03519, so retaining the lower rows matters.
No exact fourth-order cancellation is assumed.

### Local phases and the error budget

For a short bond, order its four modes by site and then by spin.
The operator $\mathrm{CZ}_{1,2}$ sends $X_2$ to $Z_1X_2$ and $X_1$ to $X_1Z_2$ by conjugation.
It has the same effect on $Y$.
This removes the intermediate signs for both spins at once.
For either pair of endpoints define $C=\mathrm{CNOT}_{0\to1}$ and $Q=(\mathrm{Id}\otimes X)C(H\otimes\mathrm{Id})C$.
The unnormalized identities `Hopping.columnNorm` and `Hopping.cliffordHoppingSum` for $\sqrt2 Q$ give

$$
Q^\dagger (Z_0+Z_1) Q=X_0 X_1+Y_0 Y_1.
$$

Put $z(a)=1-2a$. For three bits take $p=a\oplus b\oplus c$ and $m=\lfloor(a+b+c)/2\rfloor$.
The identity `Hopping.triplePhase` gives $z(a)+z(b)+z(c)=z(p)+2z(m)$.
Apply it to three of the four diagonal bits, rotate the fourth directly and uncompute.
A bond now uses three rotations and eight T gates for the adder and its inverse.
Each short colour has 20 disjoint bonds. The field uses 33 triples and one remaining mode. All 50 terms in a $D$ factor use direct words.

### Search and alternatives

All 24 permutations at each even pass count from 4 through 32 and cutoffs 4, 5 and 6 gave 4,320 work estimates across four field treatments.
These were inclusion in every interaction, a separate final factor, placement in the last interaction, and omission for a work estimate only.
Omission changes the relative phases between particle numbers.

A Tesla T4 evaluated 4,097,280 numerical candidates over the 24 orders, even pass counts 8 through 16 and three cutoffs with seed 20261230.
A CPU checked all 360 winning row vectors and their controls.
The lowest estimated 12-pass count at cutoff five was 14.87 for $z,x,y,D$ at a formula budget of $0.00084$.
Its 15-step trial with two-spin bonds split by spin needed depth 174,555.
Cutoff six already cost at least 239,079,602 work units for 12 passes with the field last.
The earlier 10-pass order $D,y,x,z$ with a common word precision of $8.5\times10^{-9}$ needed 19 steps, 3,266,461 T gates and depth 138,833.
With six short-bond coefficients and a uniform choice of field adder, the 16-step schedule used 3,049,184 T gates and depth 135,584.
The final field uses a second ancilla to copy the low bit in 17 of the 33 triples before rotating and uncomputing.
The other 16 triples use one ancilla each. This uses all 50.

The search compared words near each nominal rotation, including inverses, with pygridsynth 2.0.0.
Neighbouring targets at spacing $6\times10^{-9}$ and half-grid offsets used seeds 0 and 1.
The final search used two sets of 83 points around each of twelve absolute angles.
A second pool used 40 logarithmically spaced precisions from $9\times10^{-10}$ through $1.8\times10^{-7}$ with seeds 0, 1 and 2.
On a grid of $2.5\times10^{-10}$ radians, 200 starts per multiplier (seed 301230) minimized a first-order estimate of T cost plus a price for error.
The three prices were $6\times10^8$, $7.8\times10^8$ and $10^9$ T per unit error.
The last gave the selected coefficients.
For the same field rotation words, copying the parity makes the two single-flip errors orthogonal.
Their measured block error drops from $1.764\times10^{-8}$ to $1.6275\times10^{-8}$.
This comparison keeps all four parity and carry states.
A dense check of each shortlisted block includes the leakage rows of its clean-input isometry.
The error of the complete block enters the allocation once per placement.
For 16 groups the retained menu contained 462 alternatives.
At each total T-count keep the least summed error, weighting each choice by its multiplicity in one step.
Using $2^{-85}$ units for the measured binary64 errors, the budget was 371531369063240957952 units.
The minimum in this menu is 182,813 T gates per step, with 371051051007255243392 units spent.
The allocation set aside $0.0008442382272778016$ for the formula and capped the total at $0.0009979$.
The selected combination also fits the work cap.
This finite comparison leaves the optimum over other synthesis menus open.

## Discrete bounds

### Long strings and depth

A long string has interval $[a,a+10]$ including both endpoints.
Since the row width is odd, $5r+c$ is even exactly when $r+c$ is even.
The allowed starts are therefore 0 or 1 modulo 4, with one $X$ and one $Y$ string at each start.
At most six such starts occur in any 11 consecutive integers. The starts $0,1,4,5,8,9$ all cover qubit 9.
Pairwise intersecting intervals contain the largest left endpoint, so the clique number is exactly 12.
The support rule separates the 12 members.
This argument includes overlaps between neighbouring row pairs.

The resource rule charges each layer its largest T-depth.
For each positive integer $u$, let $n_q(u)$ count supports on qubit $q$ whose depths are at least $u$.
At least $\max_q n_q(u)$ layers have depth at least $u$.
Summing over $u$ gives a lower bound even for unequal word lengths.
Here the 6 vertical factors use 72 layers per step.
Summing the weighted bound over every factor and all 16 steps gives 129,856, attained by the file order.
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
The threshold is bracketed by $B(15)>0.00112422$ and $B(16)<0.00084422$ for $p=5$.
Freeze the times and the field position and permute the other 4 labels over all 24 assignments, retaining each generator's coefficients.
Before block costs, 12 pass the work and term limits.
Of these 12, 4 tie at the minimum of 15 steps for $B(s)\le10^{-3}$.

The four assignments reaching 15 steps each cost at least 58,383,168 units before block checks.
All four require eight distinct short-bond coefficients.
Here each short bond uses one template with four system qubits, one ancilla and four declared terms.
Different coefficients require different declarations.
Even with no gates, substituting $K=32,N=16$ in `local_blocks.block_cost` gives 293,921 units per template.
Consequently these four assignments need at least $58{,}383{,}168+8\cdot293{,}921=60{,}734{,}536$ units, above the cap.

The chosen assignment reaches 16 steps and uniquely minimizes formula work.
Thus 16 is the least threshold compatible with this template restriction and the work limit.
For comparison, take the 12-pass `bm4` schedule in `baselines.suzuki_schedule` at time 0.97 with one step and the original on-site group.
Apply the same test to its merged binary64 times at $p=4$.
24 of 24 orders fit the formula work limit and the least threshold is 26 steps.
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

The final fit uses 13 distinct signed Pauli coefficients per step before the field.
The short bonds use blocks 0 through 5 with coefficients
`-0.002466716003391606`, `-0.00377012827963603`, `-0.011310515588908089`, `-0.00754049705927206`, `0.009931716681207785` and `0.002391230121935724`.
In order of first appearance, the four $D$ coefficients are
`0.004933557256783212`, `0.00754046255927206`, `0.01508064686854412` and `-0.01986327611241557`.
Index these from zero. The first six $D$ factors use indices $0,1,2,3,2,1$.
The first three long-bond factors use `-0.006236872283027635`, `0.002391084871935724` and `-0.01131046258890809`.
Complete the $D$ and long-bond sequences by appending their respective reverses.
The coefficient on each field term is `-0.060625`.

The offline check used Python 3.12.3, NumPy 2.4.6 and SciPy 1.17.1.
The entry records the model and harness in `provenance`.

## Reproduction

Use Synthesis Challenge at `78d1658dabbfbcd851786ec4942703a7c42bf7bc`, suite 0.18.0. The entry is `submissions/hubbard-honeycomb-100q-charge-splitting/submission.json`. Its `artifact.sha256` pins the 301,366-byte ASCII file `circuit.txt` in the same directory.

1. Use `synthesis-formula 2` with 16 steps and expansion cutoff 5. Read the eight block definitions on lines 5 through 50 of `circuit.txt`, counting lines from one and blocks from zero. Blocks 0 through 5 each use four system qubits and one ancilla. Blocks 6 and 7 each act on three field modes, with two ancillas and one ancilla respectively.
2. Alternate $y,x,D,z$ with its reverse for 12 passes and merge at the turns. The 19 short-bond factors use blocks $0,0,1,2,3,4,5,3,1,3,1,3,5,4,3,2,1,0,0$ in order. Place each on the 20 bonds of its colour in increasing order of the left site, using ancillas 100 through 119. List $D$ in site order. For $z$ take start residues $0,1,4,5,8,9$ modulo 12 in that order. Within each residue list all $X$ strings and then all $Y$ strings, each in increasing order of start.
3. For the four final $D$ coefficients in order of first appearance, use the complete rotation words in the last column of lines 94, 238, 352 and 496. For the three final $z$ coefficients use lines 145, 403 and 661. Reuse each word for every occurrence of its coefficient in that group. Lowercase s and t are inverse gates. Read each local `gates` line from left to right with the listed wire indices.
4. End with the word for `Z99` on line 1621 and the 33 successive triples starting at 0. Use block 6 for the first 17 with ancillas 100 through 133 in consecutive pairs and block 7 for the last 16 with ancillas 134 through 149. This gives 38 factors, 1,153 direct terms and 413 placements. The search used seeds 20261230 and 301230 and word seeds 0, 1 and 2. The stored choices fix all rotations and require no random draws.

For an offline check in the locked environment, run the following from the repository root.

```sh
export SYNTH_BLOB_OFFLINE=1
entry=submissions/hubbard-honeycomb-100q-charge-splitting/submission.json
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py "$(dirname "$entry")"
```

The expected SHA-256 of `circuit.txt` is `81a47f0b1168f7628c12c6050b15ff780bcd45898da8c43d77dc2b4dc5ff5ca7`.

## Verification

The 16 steps use 2,925,008 T gates at T-depth 129,856 on 150 logical qubits (100 system qubits and 50 ancillas). Each step declares 2,772 terms. The formula costs 54,745,478 units of work and the eight block definitions cost 5,145,888, for a total of 59,891,366.

The formula, direct words and local blocks contribute 0.0008442201221535756, 4.404391623054724e-05 and 0.00010941920159976591 to the bound. The unmodified verifier certifies a phase-invariant spectral error of at most 0.0009976832399838887, rounded upward to $0.000997683240\le 0.001$. Optimality over general circuits remains open.

The hopping and adder identities and the phase identity for a temporary AND are proved in `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68` (`certificates/fermion-hopping` and `certificates/spin-exchange`).
