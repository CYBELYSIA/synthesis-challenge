# Signed rows with parity corrections for `arithmetic.arcsin-16b`

The large change in the target near the origin favors very short intervals there.
Farther out, the same error allowance lets the circuit use intervals thousands of inputs wide.
It handles both with one signed addition tree.
A parity of two local digits supplies a quadratic correction without a separate circuit for squaring the local argument.

The circuit uses 232 ANDs at AND-depth 23 with 197 ancillas.
Its lookup pairs adjacent cells, and a binary polynomial product aligns the local digits across different cell sizes.

## Task and normalization

Both registers contain 16 unsigned bits in little-endian order.
For every integer $0\le Z<65536$ the required output satisfies

$$
|Y-F(Z)|\le1,\qquad F(Z)=\frac{2^{17}}{\pi}\arcsin\left(e^{-Z/8192}\right).
$$

The input must be restored and every ancillary wire cleared.
The task allows 8,192 logical qubits and 1,000,000 operations.
At the origin $F(0)=65536$, so the only allowed output is 65535.
At positive inputs the allowed integers are the floor and ceiling of $F(Z)$.

Let $\ell_Z$ and $u_Z$ be the least and greatest allowed integers in the output range.
For an internal sum $V$ the exact interval corresponding to three guard bits is

$$
8\ell_Z\le V\le8(u_Z+1)-1.
$$

Taking the floor after division by eight accounts for the entire rounding step.

## Method and provenance

The slope search builds on the piecewise approximation in `baseline-arith-arcsin-16b-ahammad-shift-searched-1`.
The pairing takes up sibling sharing from `baseline-arith-arcsin-16b-combined`.
Here the fit uses integer weights on individual digits and on parities, including the digits close to a cell boundary.
The table entries, binary polynomial alignment and reversible schedule are specific to this task.

### Two cells per interval

An interval of length $2^{h+1}$ starts at a multiple $B$ of that length.
The bit at position $h$ selects one of its two cells of length $2^h$.
Let $x=Z\bmod2^h$ and write $r_0,\ldots,r_{10}$ for the bits of $x$ from most significant to least, padded with zeros on the right.
Thus $r_i=0$ for $i\ge h$.

Each cell has an intercept $A$, a slope index $0\le t<2048$ and an even curvature index $0\le c\le30$.
Define the weights

$$
d_i=2\lfloor t/2^i\rfloor+1,\qquad e_{ij}=2\lfloor c/2^{i+j}\rfloor+1.
$$

Use all eleven single digits and the six pairs $0\le i<j$ with $i+j\le4$.
The sum before dropping the guard bits is

$$
V=A-\sum_i d_i r_i-\sum_{i<j,\ i+j\le4}e_{ij}(r_i\oplus r_j).
$$

Since $r_i\oplus r_j=r_i+r_j-2r_ir_j$, the second sum changes the linear terms and introduces positive cross terms in $V$.
The exact interval test uses these digit weights directly. It needs no smoothness assumption on the function.

### Aligning the digits

View the low twelve input bits as coefficients of a polynomial $P(z)$ over $\mathbb F_2$, low bit first.
Let $P_B(z)$ be the corresponding polynomial of the interval start and $D(z)=z^{11-h}$.
The product $(P+P_B)D$ has degree at most eleven because all bits above $h$ agree with the interval start.
Its coefficient at degree eleven is the selector. The next eleven coefficients in descending order are the $r_i$.

Compute the product separately modulo $z^2$, $z^2+1$, $z^2+z+1$, $z^3+z+1$ and $z^3+z^2+1$.
These polynomials are pairwise coprime and their degrees sum to twelve.
The residue of $P_BD$ in each component is a fixed linear combination of interval indicators.
Consequently only the products of the residues of $P$ and $D$ need ANDs.
The component modulo $z^2+1$ just swaps two coefficients when $11-h$ is odd.
The other components use diagonal products and one product of two pairwise parities per off-diagonal pair.
The five counts are 3, 1, 3, 6 and 6.
Binary elimination on the residue map recovers the twelve aligned bits using XORs alone.

### Signed rows and carries

For an odd weight $d$ and a row of width $w$ with $M=2^w-1\ge d$, put $Q=(M+d)/2$.
For a Boolean digit $v$, bitwise complementation gives

$$
Q\mathbin{\mathrm{xor}}(Mv)=Q-dv.
$$

Apply this rule to each digit or pair parity.
The last two single digits have weight one whenever they can be nonzero.
They each use a one-bit row with $Q=1$ even where the digit vanishes.
The intercept field is $J=(A-\sum Q)\bmod 2^{19}$, using the actual row words.
Adding $J$ and the seventeen rows modulo $2^{19}$ therefore gives $V$ throughout the verified range.

A column reduces three bits $a,b,c'$ to their parity and the carry $a\oplus((a\oplus b)(a\oplus c'))$.
The same identity with a zero third input handles two bits.
The tree reaches column 14 with just one incoming carry.
For $15\le j\le18$ an extra field indicates whether bits 14 through $j-1$ of $J$ are all one.
Multiplying these four flags by the incoming carry in parallel gives the last four carries.

## Search and alternatives

Start with sixteen aligned intervals of length 4096.
Split an interval into equal halves exactly when at least one of its two cells fails every coefficient choice.
At height zero the local argument is zero, so fix $t=c=0$.
For a proposed pair $(t,c)$ write $V=A+R_x$. The feasible intercept interval is nonempty exactly when

$$
\max_x(8\ell_Z-R_x)\le\min_x(8(u_Z+1)-1-R_x).
$$

For a fixed $c$, compare the two points in each cell that differ only in $r_0$.
Subtract the known parity contributions first, so that the difference between the two remaining expressions is $2t+1$.
Intersecting the resulting bounds on $t$ eliminates 2,403 of 3,424 nontrivial cell and curvature tests.
An integer scan then checks 6,813 slope candidates.
The search visits 140 intervals, splits 62 and retains 78. Their 156 cells admit 19,544 triples in total.

A separate comparison used piecewise linear rows and three, five or six guard bits.
The three-bit trial used 304 ANDs at depth 21 with 293 ancillas.
With five guard bits a linear trial used 316 ANDs at depth 23 with 305 ancillas.
The parity fit pays for six more rows to reduce the size of the decoder.
A preliminary parity fit with the full row widths and less sharing between coefficient fields used 248 ANDs at depth 23 with 235 ancillas.

For each interval the two cell words are selected jointly to reduce the affine dimension of their XOR differences.
First try parity constraints on one or two word bits and retain ones that leave a choice for every interval.
Then test further linear forms after fixing representative differences in intervals with few choices.
This deterministic search stopped when the last restricted basis offered no further reduction.
The final data below fix all choices. A separate seed of 81 ordered deletions in the comparison of shared interval tests.

## Error budget

The untruncated sum ranges from 116 to 524,282, entirely inside nineteen bits.
Direct integer evaluation of every selected row gives the same output as the reversible gate list at every address.
At 256-bit precision a separate interval evaluation used $65536-(2^{17}/\pi)\arctan\sqrt{\exp(Z/4096)-1}$ for positive $Z$.
Each interval lies strictly between consecutive integers. The closest approach to an integer occurs at $Z=61831$ and exceeds $0.00000625824846$.
The two forms of the target agree on the allowed integer bands.

On positive inputs the circuit chooses the floor 32,286 times and the ceiling 33,249 times.
The largest positive-input error is $0.999638296046592\ldots$ at $Z=640$, where $Y=49257$.
The unique maximum over the entire domain is one at $Z=0$.

## Discrete bounds

For the fixed two-cell family, each failed intercept test for all choices forces a split. The sixteen roots and 62 forced splits therefore require at least 78 leaves, attained here.
For a second bound, take the binary matrix with one row per address and columns consisting of the constant, the sixteen input bits, the 78 indicators, the twelve aligned digits including the selector, and the 38 selected fields described below.
The first seventeen columns have rank 17. Adding the indicators gives rank 90 and the full matrix has rank 129.
An AND adds at most one dimension to the span of all wire values seen so far. Affine gates and valid cleanups add none.
The bound for exposing these fields, even at different times, is therefore 112 ANDs. The circuit uses 126 through selection.

There is also a small certificate for the difference rank under the ten chosen parity constraints.
For a difference word $D'$ attach the constant as the low bit, giving $1+2D'$.
After filtering the cell pairs by those constraints, 28 intervals have a unique difference and their augmented rows span dimension 26.
The three parity masks `582218029,524288,1073741824` annihilate these rows.
On every remaining choice in zero-based intervals 9, 30 and 35 they respectively give the triples $(1,0,0),(1,1,0),(1,0,1)$.
Thus the augmented rank is at least 29. The ten independent constraints on 39 columns give the reverse bound.
The affine difference dimension is exactly 28 under these conditions.

For a bound independent of this architecture, retain the top eleven output bits and form their multilinear coefficients at masks of weight at least twelve by XOR over submasks.
These 2,517 rows include 2,001 ambiguous addresses as formal input values to the transform. Give each such address its own column in the transform and set its provisional output to zero.
The ambiguity columns have binary rank 1,724. Appending the eleven transformed bits raises the rank by ten, which survives every choice of the unknown values.
After $i$ ANDs the product of $\ell$ wire values has degree at most $i+\ell$. Expand through the last AND, using idempotence to replace its result at most once by two controls, and induct on $i$.
The first ten ANDs therefore cannot contribute at degree twelve. The rank requires at least ten more, giving 20 ANDs.
The top two bits are fixed on every submask of 61439 and have XOR one there. This mask has weight fifteen, so degree doubling requires AND-depth at least four. The global optimum remains open.

## Comparison and local verification

The split decoder, alignment, selection and addition use 79, 19, 28 and 106 ANDs respectively. The file also has 216 measured cleanups, 54,758 CNOTs and 623 X gates.
The resource triple is $(232,23,197)$ in the order AND-count, AND-depth and ancillas, against $(409,44,495)$ for the searched shift baseline and $(435,40,519)$ for the combined baseline.
The weighted column identity and the local measured AND cleanup identity are proved in `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68` (`certificates/epfl-mig`, `Columns.mergeColumn`, and `certificates/quantum-kernels`, `Eighth.clean_and`). The interval fit and complete circuit are checked separately.

## Reproduction

1. Read the following records in order, starting at address zero and advancing by $2^{h+1}$ per record. Each record has one hexadecimal digit for $h$, then nine hexadecimal digits per cell in increasing address order. Each cell encodes $2^{15}A+16t+c/2$.
   `03fffd00003f5d40000 03f19a00003ee5b8000 13eba226503e7101fe0 13e3321bd03dfcc98e0`
   `13dcbc16c03d9e89560 23d746a6e23d27422d2 23ce1c1ff03ca249df0 33c669b6683bfa2b118`
   `33b97f2d423b3ddaa13 43ae9dcccf3a50dc56d 439c653fa839472bb08 438d0db77438625b4a4`
   `437f92b1d237958af72 537369596c36843531c 535ddccdc7354294987 534af945d434241c274`
   `5339f6bfc4332003d14 532a5d3ad232301b8d0 631be9ec2d30e6465dc 6301a760892f597dbd8`
   `62ea1b57d62df23d416 62d4a0d0c42ca874dd4 62c0ce4b352b768c8a4 62ae51c6522a585c442`
   `629cfcc252294b54092 628ca5bee1284cabd30 727d2475fa26e68f07a 7260596bb8252e4e739`
   `7245fa632723994df95 722da5dc262222158f6 721702560420c40d334 7201d950b51f7c4ce44`
   `71edf84bf21e47a49d2 71db40c7c31d24845e3 71c98c43f31c10fc243 71b8c7c0821b0b43ef2`
   `81a8d4f94b199aaf3ab 818b346e7917d686999 817035e51816394e0e8 8157775ce614bdcd926`
   `8140b6d596136055246 812bb9cf17121d5cc25 81184ec94510f244694 81064fc4040fdccc1a4`
   `80f597bf440edad3d14 80e6083af30dea9b8e3 80d78b36f30d0ae3513 80ca09b3420c3a03193`
   `80bd6dafe30b772ae53 80b1a6acd10ac0e2b43 90a6a2526b09c56cd2a 9092b24839089ab4399`
   `908135bf580794b3b68 8071de1c5106e541b60 806ae61a70067949990 90645eb0f605e3dadf5`
   `90587fab250531aa874 904e0b25f40494c2394 9044d6a164040a79f64 903cb81d72039089bb2`
   `9035949a02032539873 902f4316d302c671591 9029b69442027301302 9024cd11d20229110b0`
   `9020780fb101e810ec1 901ca60dd001aeb8d10 a0194817c50164f94f5 a013b21284011621054`
   `a00f550e6300d8a0cc2 a00bf08b3200a8a89e2 a0094d88b10083607b1 b0073e0cc6005a389f4`
   `b0046507c30036e0603 b002ad84c20021583a2 b0019f02d1001458231 b000fd01b1000c78151`
   `b0009c01000007a00d0 b0005f80900004b0070`
2. Use single row widths `12,11,10,9,8,7,6,5,4,1,1` and pair widths $6-i-j$ in lexicographic pair order. Pack $J,t,c/2$ and the four flags for positions 15 through 18 in increasing order from the low bit, with widths `19,11,4,4`. For the XOR difference of the two words, the following hexadecimal masks and required parities fix the ten search constraints.
3. The mask and parity pairs are `(400004000,0) (200000000,0) (100000000,0) (402,0) (201,0) (3000060000,0) (1025e3c155,1) (89e34507b,0) (af6868ed,1) (67afc92f,0)`. To check the difference certificate, enumerate all feasible triples separately in each cell and retain pairs satisfying these binary dot products.
4. Represent each affine form by a bit set with the constant at zero, inputs at 1 through 16 in increasing order and products numbered by creation order. For high nibble values 0 through 15, XOR the monomials of all supersets in increasing mask order. Generate each monomial once on demand, splitting its ordered bit positions after the first half rounded down, lower part first.
5. Visit nibble intervals in order, descending left before right. At a split on input bit $j$, the left indicator normally multiplies the parent indicator by the complemented bit. XOR the left indicator with the parent for the right child. For $j=6,10$ use the grandparent and the test for the specified preceding bit followed by zero. Obtain the test for one then zero by XOR of the two-zero test with the complemented bit $j$.
6. On the all-zero prefix, override the splits at 6 and 3. Multiply the indicator above bit 9 by the zero test on bits 6 through 9, and the indicator above bit 5 by the zero test on bits 3 through 5, respectively. Cache each zero test at first use, splitting at the midpoint rounded down and taking the lower range first.
7. For the five moduli in the stated order, take diagonal products in ascending index order, then off-diagonal pairs in lexicographic order. For the swap multiply the high coefficient of the shift residue by the XOR of the two input coefficients. Add the known start residues and invert the stacked binary residue map in increasing degree order.
8. Process the 38 fields from low to high. XOR the relevant interval indicators for each half, and reduce the difference after removing its constant by the highest available product or input index. At a new leading index, store the reduced form and multiply it by the selector. XOR the selected differences, including the selector for a removed constant, into the left fields.
9. In each column repeatedly merge the earliest three nonzero forms, breaking ties by population count and then by mask value. Pad a final pair with zero. Use the two parities in the carry identity as controls in the displayed order and add the first bit to the product. Drop zero forms, pass carries in creation order and discard the three low sum bits.
10. Reduce outputs low bit first by prior rows at their highest product index. Retain the remaining highest product as a pivot. A product enters one layer after its latest control, with its offset applied once available. In a layer assign targets by logical index to the lowest free wires. Expose both controls of each product in order, replacing the highest unused physical component of each parity and substituting in later controls. Use the next free wire if no such component remains.
11. Apply any constant X first, then CNOTs in increasing wire order. Issue the layer of ANDs, reverse the exposure, then add offsets in product order. Finalize products at their earliest last use including dependent finalizations, in decreasing index order within a layer. Add remaining terms to each pivot. Otherwise undo the offset, expose the controls, apply `AND_UNC` and reverse the exposure. Reverse the output row operations last.
12. Use `synthesis-arithmetic 1` with the task ID above, 229 qubits, input `0..15`, output `212 223 150 152 142 148 154 156 158 160 189 190 53 100 103 107` and the `ops` marker. Use one space between tokens and one LF after each line, including the last.

Use Synthesis Challenge 0.18.0 at `61a82e5cf142bfcbcf48d0fe18e0c730c7437761` with the entry in place.
The circuit contains 671,939 bytes and has SHA-256 `f70046bbad5b2ddfb911274470f1b334da63c75e23a49881ba6f81d2cd13026a`.

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py \
  submissions/arcsin-16b-signed-rows
```

The expected result is 232 ANDs at AND-depth 23 with 197 ancillas, maximum error one at the origin and clean workspace on all 65,536 inputs.
