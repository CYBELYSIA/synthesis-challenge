# Biased residue windows for `arithmetic.mod-mul-12b`

A constant multiplier can reduce the partial products before it adds them.
Here the input bits fall into three disjoint sets.
A choice of offsets leaves exactly one threshold to test after the addition.
The high bit of the sum supplies that test, so the circuit can release most of the lookup workspace before correcting the low word.

The resulting circuit uses 58 ANDs at AND-depth 19 with 24 ancillas.
The four-bit window baseline uses 228 ANDs at depth 228 with 40 ancillas.

## Task and normalization

Let $m=4093$ and $B=2^{12}=4096$.
Both the input $X$ and the output $Y$ are unsigned, little-endian 12-bit registers.
For $0\le X<m$ the output must be the least nonnegative residue of $1337X$ modulo $m$.
The input and the workspace must be restored for all $B$ possible inputs.
The task allows 8,192 logical qubits and 1,000,000 operations.

For the ordinary integer product put

$$
U=8X-X,\qquad V=64U+U,\qquad P=256U-V.
$$

This gives $P=7\cdot191X=1337X$.
On the domain the upper endpoint is $5{,}471{,}004$, attained at $X=4092$.
Writing $P=B P_h+P_l$ with $0\le P_l<B$ gives the representative $R_1=P_l+3P_h$ because $B\equiv3\pmod m$.
Even on the full 12-bit cube, $P_h\le1336$ and $0\le R_1<2m$.

For any integer $R$ in $[0,2m)$ the bit $b=\lfloor(R+3)/B\rfloor$ equals the indicator of $R\ge m$.
Consequently

$$
(R+3b)\bmod B=R-mb=R\bmod m.
$$

The same rule applies both to $R_1$ and to the representative obtained by folding the three windows separately.
The circuit uses the latter, so it never needs a 23-bit product register.

## Method and provenance

The starting point is the lookup and addition strategy of `baseline-arith-mod-mul-12b-win4`.
Here the bit sets can be nonconsecutive, and the three lookup words have different offsets.
All Boolean product bases and the two carry schedules were chosen for this instance.

For a mask $M$ let $X_M$ retain just those bits of $X$ at which $M$ has a one.
Use the least nonnegative residues

$$
L=(1337X_{271}+976)\bmod m,\quad
H=(1337X_{1712}+2694)\bmod m,\quad
E=(1337X_{2112}+426)\bmod m.
$$

The masks partition the input bits, and the offsets sum to $4096$.
The first two windows take 32 values each.
Their ranges are $[445,3650]$ and $[328,3950]$, with both endpoints attained.
Write $x_i$ for input bit $i$. With $a=1\oplus x_6$ and $b'=1\oplus x_{11}$, the remaining word is $E=385a+41b'$.
Only the bit at weight two needs a product, namely $ab'$.

Let $S=L+H+E$ and $R=S-3$.
Independence of the three sets gives $773\le S\le8026$.
Thus $770\le R\le8023<2m$ and $R\equiv P\pmod m$.
For example, at $X=0$ the sum is 4096 and $R=m$, while $R_1=0$.
The threshold bits of these two representatives can differ, but each correction returns zero.

Write $r$ for the low 12 bits of $S$ and $d=1\oplus S_{12}$.
If $d=0$ the output is $r$.
If $d=1$ the output is $r-3$.
In this branch $r=S\ge773$, so subtraction stays within the register.

### Carry rows

A column containing bits $x,y,w$ gives parity $x\oplus y\oplus w$ and a carry

$$
\operatorname{maj}(x,y,w)=x\oplus((x\oplus y)(x\oplus w)).
$$

The first pass starts with $u_0=0$.
In columns $0,1,3,5,7,8$ use $w_i=E_i$ and put $t_i=u_i$.
In all other columns use $w_i=u_i$ and put $t_i=0$.
The decision depends only on the column number.
Form $s_i=L_i\oplus H_i\oplus w_i$ and $u_{i+1}=\operatorname{maj}(L_i,H_i,w_i)$.
Summing the column identities gives $S=s+t+B u_{12}$.

Let $c_0=0$ and $p_i=s_i\oplus t_i$.
The second pass has $c_{i+1}=s_i\oplus p_i(s_i\oplus c_i)$ and $r_i=p_i\oplus c_i$.
In particular $c_1=0$.
The high bit is $u_{12}\oplus c_{12}$ since the two top carries cannot both be one.
The last three $t_i$ vanish, so the short prefix tree uses

$$
c_{11}=c_9(p_9p_{10}),\qquad c_{12}=c_9(p_9p_{10}p_{11}).
$$

It prepares the two parenthesized products in advance and clears them after their last uses.
The two final carries can then be computed in the same AND layer.

### Conditional subtraction

Let $f_j$ be the bit that toggles $r_j$.
The low two positions give $f_0=d$ and $f_1=dr_0$.
For $j\ge2$ the toggle is the borrow into position $j$, present exactly when $d=1$ and $r\bmod 2^j<3$.
Hence $f_2=d\oplus f_1r_1$ and $f_{j+1}=f_j(1\oplus r_j)$ for $j\ge2$.

Among the 1,733 words with $d=1$ the minimum of $r\bmod2048$ is 11.
This finite minimum follows by taking the 32 values of each large window and the four values of $E$, retaining sums below $4096$.
It makes $f_{11}$ identically zero.
The only long steps in the borrow tree advance from 2 to 5 and from 5 to 8, each by a product of three complemented digits.

After the updates $Y_j=r_j\oplus f_j$ one has $f_{j+1}=f_jY_j$ for $j\ge2$.
These controls clear the borrow bits in descending order even where the forward computation used a longer prefix.
The analogous relation for bit two is $f_2\oplus d=f_1(1\oplus Y_1)$.
Only the low digit $r_0$ must still be reconstructed to clear $f_1$ and turn $d$ into $Y_0$.

## Search and alternatives

The search enumerated 8,316 unordered choices of two five-bit masks and a two-bit remainder, with the smaller five-bit mask first.
For each mask, sort its unbiased residues cyclically and try cutting the circle at each gap.
Starting at a residue $v$ gives an offset $-v$ modulo $m$ and a span equal to the complementary arc length.
Drop a partition if the sum of its three shortest spans reaches $2m$.
For any remaining triple of cuts, let $q$ be the sum of the three starting residues reduced modulo $m$.
Keep the triple if the sum of the chosen spans plus $q$ is less than $2m$.
This leaves 388 cut triples.

Distribute $q$ between the first two offsets in all nonnegative integer splits, then add three to the second offset.
This generated 36,561 candidates.
For each large table the score uses the smallest rank of a Boolean difference table modulo constants over nonzero address directions.
For the small table add the number of active bit positions and its rank modulo affine inputs.
Break ties first by the sum of the two large ranks modulo affine inputs, then by the sum of their difference ranks, masks and offsets.
The selected cuts give offsets $(531,2366,426)$ before distributing $q=770$.

The next step sought products of affine forms inside the span of each table and its input bits.
At each depth, fix one parity of one or two available bits and solve linear equations for a second parity whose product lies in that span.
Keep independent products and stop when they span the required fields.
There is no random seed.
The fixed data below remove any dependence on the choice of bases in the search.

A serial schedule on these windows used 52 ANDs at depth 25.
A separate six-bit partition experiment screened 1,890,966 pairs of masks and offsets by binary ranks.
One such circuit used 47 ANDs at depth 27 with 37 ancillas.
The submitted schedule spends six products on prefixes to shorten the two carry paths, with a change of workspace between them.

## Error budget

All coefficients, ranges and comparisons are integral.
The sum and both correction rules agree with direct integer reduction on all 4,096 words.
For inputs 4093, 4094 and 4095 the circuit returns 0, 1337 and 2674 respectively.
These three outputs are outside the accuracy requirement but participate in every check of the reversible computation.

## Discrete bounds

Consider the span over $\mathbb F_2$ of the constant function, the input bits and every wire value attained during a computation.
An AND can enlarge this span by at most one dimension.
An X or CNOT stays in the span, and a valid `AND_UNC` replaces a product by zero.
Consequently the rank increase required by a prescribed set of fields is a lower bound even if they are available at different times.

For a reproducible rank calculation, use one row per $X$ and start each row with a one followed by its twelve input bits.
Appending the bits of $L,H,E$ in turn gives rank increases of 8, 18 and 19 relative to the starting rank 13.
These are cumulative, and the lookup attains 19.
Append $u_1,\ldots,u_{12}$, $c_1,\ldots,c_{12}$ and the twelve output bits to obtain an increase of 52.
Appending the two carry prefix products and the four borrow prefix products specified below gives 58.
The ranks agree on the legal inputs and on the whole cube.
Thus the gap is six for the specified carry representation and zero if those six intermediate products are also required.

A separate bound applies to arbitrary implementations.
Use multilinear polynomials in the twelve Boolean inputs.
After $i$ ANDs the product of any $\ell$ current wire values has degree at most $i+\ell$.
Indeed, expand all affine operations after the last AND and collapse repeated occurrences of its result by idempotence.
Replacing this product by its two controls increases the factor count by at most one and removes one AND from consideration.
This proves the assertion by induction, including any valid cleanup that sets its target to zero.

For a mask $D$, XOR the required 12-bit outputs over all submasks of $D$ to obtain its vector of polynomial coefficients.
The masks `2047,3071,3583,3839,3967,4031,4063,4079,4087,4091,1023,1535` each have weight at least ten, and all their submasks lie in the domain.
They give `72,1037,3555,117,1515,2545,807,580,382,3770,949,1053`, of binary rank twelve.
The first eight ANDs contribute nothing to these coefficients, and twelve more are necessary for the rank.
This proves a lower bound of 20 ANDs. Degree at least ten requires AND-depth at least four since each layer can at most double the degree.
The global optimum remains open.

## Comparison and local verification

Relative to `baseline-arith-mod-mul-12b-win4` the reductions are 74.56% in AND-count, 91.67% in AND-depth and 40.00% in ancillas.
The shift-and-add baseline uses 576 ANDs at depth 576 with 40 ancillas.
The first stage uses 44 ANDs across 13 layers and the second uses 14 across six.
The complete file contains 58 ANDs, 46 measured cleanups, 1,883 CNOTs and 150 X gates.

The weighted column identity and the local measured AND cleanup identity are proved in `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68` (`certificates/epfl-mig`, `Columns.mergeColumn`, and `certificates/quantum-kernels`, `Eighth.clean_and`).
The window data and the cleanup conditions of this particular gate sequence are checked by exhaustive evaluation.

## Reproduction

The following choices specify the circuit independently of the search. All mask values are decimal.

1. For $L$ order the input positions as `8,3,2,1,0`, and for $H$ use `10,9,7,5,4`. In each list bit zero of a local mask selects the first entry. Each pair selects two parities of the current list. Append their product to that list.
2. The eight pairs for $L$ are `(6,10) (6,18) (10,18) (32,64) (3,44) (3,73) (3,145) (17,544)`. The ten pairs for $H$ are `(1,2) (4,8) (6,18) (16,35) (32,200) (11,140) (33,1088) (8,291) (18,1538) (25,11276)`. Express each bit of the specified residue as the unique affine combination of its resulting list by binary elimination on all 32 addresses.
3. Number the input forms 1 through 12, and label the constant by 0. Assign consecutive logical indices to the products for $L$, then $H$, then $ab'$, then the first carry row in increasing order. In each majority take the parity of the first and second arguments and that of the first and third as controls, then XOR the first argument into the product.
4. Form $c_2$ through $c_{10}$ in order, using controls $p_i,s_i\oplus c_i$ and offset $s_i$. Append $p_9p_{10}$, its product with $p_{11}$, then the products of $c_9$ with those two prefixes. The first stage retains $d,r_1,\ldots,r_{11}$ and the eight products indexed `13,15,17,19,20,21,23,26` needed to form and erase $r_0$.
5. The second stage numbers the surviving wires afresh in increasing physical order. Form $f_1$ with controls $d,r_0$ and $f_2$ with controls $f_1,r_1$ and offset $d$. Take $f_3$ through $f_{10}$ in order. Immediately before $f_5$ and $f_8$ form the prefix products of the first two and then all three complemented digits in the corresponding interval $[2,5)$ or $[5,8)$. In each step use the earlier borrow as the first control.
6. In both stages use the highest logical product of each retained form as its pivot, in the stated order. A product becomes available one layer after its latest control, with the offset applied once available. At each layer assign targets in increasing logical order to the lowest free wires. Use physical input wires 0 through 11. In the second stage the surviving list precedes free wires in increasing order.
7. For each layer expose both controls of each product in order. Replace the highest numbered unused component of a parity by that parity and substitute the change in later controls. If all components are occupied as controls, use the next free wire. Apply any constant X first, then CNOTs by increasing wire number. Emit the ANDs in order, reverse the control preparation, then add offsets in product order.
8. Finalize a product at the earliest layer after its last use, including uses in finalizations. A pivot receives its remaining affine terms. For any other product undo the offset, expose its original controls, issue `AND_UNC` and reverse the exposure. Resolve simultaneous finalizations by decreasing logical index. The first stage ends at operation 1,942.
9. XOR the ten retained borrow bits into their destinations in increasing order. Undo the borrows as above, complementing $Y_1$ temporarily when clearing $f_2$. Clear $f_1$ using $d,r_0$, XOR $r_0$ into $d$ and erase the eight retained products in reverse order. The physical output order is `33 32 42 45 47 18 29 24 27 31 23 28`.
10. Use the `synthesis-arithmetic 1` grammar, the task ID above, 48 qubits, input `0..11`, the listed outputs and the `ops` marker. Use one space between tokens and one LF after each line, including the last.

Use Synthesis Challenge 0.18.0 at `61a82e5cf142bfcbcf48d0fe18e0c730c7437761` with the entry in place.
The circuit contains 22,121 bytes and has SHA-256 `63868171656807c7c6a6e4671b428d1fb8f416e7a9db2ae1fa70e07a8188f93c`.

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py \
  submissions/mod-mul-12b-mersenne-folding
```

The expected result is 58 ANDs at AND-depth 19 with 24 ancillas, zero error on 4,093 domain inputs and clean workspace on all 4,096 inputs.
