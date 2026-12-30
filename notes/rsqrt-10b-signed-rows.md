# Signed residual rows for `arithmetic.rsqrt-10b`

The circuit evaluates a fixed-point reciprocal square root. It uses 52 ANDs at AND-depth 13 and 43 ancillas. The main saving comes from choosing the signs of powers of two inside each row. Once the signs have been read, every partial row bit is affine in a residual bit and a lookup bit.

## Task and normalization

Write $X$ for the unsigned input on 16 wires and $Y$ for the unsigned result on 10 wires. Both registers are little endian. In the physical variable $x=X/2^{14}$ the target is $2^{10}/\sqrt{x}$. Equivalently, on the 49,151 integers from 16,385 to 65,535 the required bound is

$$
\left|Y-\frac{2^{17}}{\sqrt X}\right|\le 1.
$$

The width limit is 8,192 qubits. The input must be restored and all ancillas cleared on every one of the 65,536 input words. In particular, $X=16384$ is outside the error test and inside the workspace test.

Put $T=2^{34}$ and $q=\lfloor\sqrt{\lfloor T/X\rfloor}\rfloor$. The integer square root bracket gives

$$
Xq^2\le T<X(q+1)^2.
$$

Equality on the left would make $X$ a power of two with even exponent. No such input is strictly between the endpoints. It follows that the output choices are exactly $q$ and $q+1$, clipped to the unsigned range. A convenient integer interval for a sum with three guard bits is

$$
L_X=8q,\qquad H_X=8\min(2^{10},q+2)-1.
$$

Every $S$ in this interval gives an admissible $Y=\lfloor S/8\rfloor$. The fit uses the whole interval at each input. A rounding convention that prescribes just one output would remove some of that freedom.

## Method and provenance

The construction builds on the piecewise approximation in `baseline-arith-rsqrt-10b-ahammad-shift-searched`. The partition, signed rows and wire schedule were chosen for this task. The arithmetic uses the complemented coordinate $z=65535-X$ and its bits $r_i$. The function increases with $z$. Write the domain in increasing $z$ order, from zero to 49,150. One more position completes the last dyadic block.

### A signed row without a multiplier

For each low bit choose a fixed mask $M_i$. A cell selects a sign word $Q_i$ whose set positions lie in $M_i$. The row is $Q_i$ when $r_i=0$ and its complement within $M_i$ when $r_i=1$. As an integer this gives

$$
R_i=Q_i\mathbin{\mathrm{xor}}(r_iM_i)
   =Q_i+r_i(M_i-2Q_i).
$$

Indeed $M_i-Q_i$ selects exactly the remaining powers of two in the mask. Each active column of the row is the XOR of $r_i$ with one sign bit. The lookup pays for the signs once per address.

Use eleven residual bits with masks in order from bit 0 to bit 10 given by

$$
(M_0,\ldots,M_{10})=(0,0,0,2,2,6,14,30,62,127,253).
$$

The first three input bits disappear from the approximation. A sign choice can still give different increments to the two rows of mask 2. For example, the first cell uses $Q_{10}=109$ and $M_{10}=253$, so the high residual bit contributes an increment of 35.

The stored intercept $A$ includes the correction for the constant parts of the rows. The full sum is

$$
S=A+\sum_i R_i.
$$

For a fixed choice of signs on a cell $C$, form the integer endpoints

$$
a_C=\max_{z\in C}\left(L_X-\sum_iR_i\right),\qquad
b_C=\min_{z\in C}\left(H_X-\sum_iR_i\right).
$$

The signs work precisely when $a_C\le b_C$. Take $A=\lfloor(a_C+b_C)/2\rfloor$. For the fit only, the padding position $z=49151$ has interval $[0,2^{13}-1]$. Bits that are constant on a smaller cell still contribute their row values in these equations.

### Lookup on the admissible addresses

The top two bits of $z$ range over $00,01,10$. Their product vanishes throughout the domain. Any monomial containing both can be omitted. This makes an explicit choice of extension to the unused quarter of the input space. The single excluded endpoint belongs to the last retained block and needs no equality detector.

Let $u=\lfloor z/2^{11}\rfloor$. Use one monomial for each mask $m$ from 0 to 23, taking the product over the selected bits of $u$. The empty product is one. On these addresses the indicator for $u=k$ is

$$
e_k=\bigoplus_{m\supseteq k} p_m,
$$

where containment refers to sets of bit positions and $p_m$ is the monomial. At address $u$, the nonzero terms are all masks between $k$ and $u$ under containment. Their number is odd precisely when $k=u$. A split of an indicator $e$ on bit $r_j$ uses one product $d=e r_j$ and returns children $e\oplus d,d$.

Start with 24 blocks of length 2,048. Split blocks 22 and 23 on $r_{10}$. There are 22 cells of length 2,048 and four of length 1,024. The lookup XORs the cell indicators for which a requested bit is set. With these signs, ten cells have a unique feasible intercept. The other sixteen admit between two and four consecutive values.

### Column addition and cleanup

The untruncated sum on valid inputs lies in $[4096,8191]$. The leading output bit is therefore one. Compute the remaining bits with addition modulo $2^{12}$ and discard the three guard columns after taking their carries. This leaves the low 9 bits of $Y$. The leading one is placed on its own wire.

For three bits $a,b,c$, send the parity to the current column and a majority bit to the next. One AND suffices because

$$
\operatorname{maj}(a,b,c)=a\oplus((a\oplus b)\land(a\oplus c)).
$$

The integer weight is the parity plus twice the majority. Feeding a zero as the third bit also covers a column of height two. Columns above the last row need only the high part of $A$ and the remaining carry.

At column $j=9$ a single carry $c$ meets $A_j$. The bit there is $A_j\oplus c$. For each $j<h<12$ the output at column $h$ is

$$
A_h\oplus\left(c\land\prod_{k=j}^{h-1} A_k\right).
$$

The product of consecutive intercept bits is itself an address function. Looking it up makes the last two carry products parallel. The lookup and the column arithmetic use 20 and 32 ANDs, respectively.

Each forward layer prepares its affine controls by reversible binary elimination. The ANDs in the layer have disjoint controls and targets. Undoing the control changes restores the previous basis. Independent controls can occupy existing wires, while dependent controls use temporary copies.

Use the last available product in each reduced answer as its output pivot. Visit the products in reverse order. A pivot receives the lower terms of the answer by XOR. Every other product is erased by `AND_UNC` with its two controls reconstructed. Those controls depend only on earlier products, which are still present. The same reasoning applies to every extension of the table outside the domain. Finally undo the elimination between answer rows. The reverse sweep contains no further ANDs.

## Discrete bounds and comparison

### Minimum cell count for this family

Fix the masks above. To test a block, pair entries whose residual strings differ only in the highest varying bit $i$. Let $[l_0,h_0]$ and $[l_1,h_1]$ be the two current intervals for each pair. If the increment is $d$, the common lower-bit part must lie in

$$
[\max(l_0,l_1-d),\min(h_0,h_1-d)].
$$

Intersect the necessary bounds $l_1-h_0\le d\le h_1-l_0$ across all pairs. For each surviving $d=M_i-2Q_i$ with $Q_i$ a submask of $M_i$, replace every pair by the displayed interval and recurse on bit $i-1$. An unconstrained integer intercept makes a single remaining nonempty interval sufficient. The test is exact because each recursive step imposes the same increment on every pair. Leave the padding point unconstrained for this lower bound.

For the block starting at $z=45056$, the first intersection is $[193,199]$ and leaves 197 and 195. For the block starting at $z=47104$ it is $[233,239]$ and leaves 237 and 235. Trying all surviving increments gives 26 and 11 nonterminal tests respectively, counting each root once. Every branch ends at an empty choice. Both blocks must split. The four halves and the other 22 blocks all have feasible intercepts. Thus 26 cells suffice and are necessary.

The bound concerns the stated coefficient family, guard precision and dyadic partitions of the specified initial blocks. Changing the masks, encoding or type of approximation can change this minimum. The global minimum over arithmetic circuits remains open.

### Dimension of the lookup

The 26 cell indicators have disjoint nonempty support and hence span a space of dimension 26 over the binary field. Among affine input forms, only the constant and the five coarse bits can be combined to give functions constant on every cell. Each other bit varies independently inside the first block. XOR and complementation preserve the available linear span with the constant included. An AND can add at most one dimension. A decoder making all indicators available therefore needs at least $26-6=20$ ANDs. The 18 nonlinear coarse monomials and two split products attain this count.

### Baseline comparison

The triples below give AND-count, AND-depth and ancillas, in that order. The existing points are the significance frontier in suite 0.18.0.

- `baseline-arith-rsqrt-10b-ahammad-shift-searched` — 84, 23, 106.
- `baseline-arith-rsqrt-10b-ahammad-mult-1` — 85, 22, 119.
- `baseline-arith-rsqrt-10b-ahammad-mult-2` — 89, 21, 109.
- `baseline-arith-rsqrt-10b-lookup` — 176, 15, 216.
- This circuit — 52, 13, 43.

Relative to `baseline-arith-rsqrt-10b-ahammad-shift-searched`, AND-count falls from 84 to 52 (38.10%), AND-depth from 23 to 13 (43.48%) and ancillas from 106 to 43 (59.43%). For each listed baseline triple $o$ and the new triple $n$, every coordinate satisfies both $21n_i<20o_i$ and $20n_i\le19o_i$. The arithmetic significance test at 5% accepts all three axes. The comparison counts the entire reversible circuit, including the synchronization of wires at each CNOT and `AND_UNC`.

### Local verification

The circuit has 3,386 operations on 69 logical qubits. It contains 52 ANDs, 43 measured erasures, 3,286 CNOTs and 5 single-bit flips.
The numbers of ANDs by successive layer are `9 9 8 10 6 2 1 1 1 1 1 1 2`.
Depth counts a new layer for an AND and synchronizes all participating wires at the maximum incoming layer for a CNOT or measured erasure.

The verifier restores every input and clears all 43 ancillas on all 65,536 words. It checks every forward target for zero and every erasure target for the specified product.
The largest absolute error is 0.9976499910940705 at $X=18184$, where $Y=971$. A separate 384-bit evaluation over the domain gives the same worst input.

An independent integer check uses the two margins

$$
T-X(Y-1)^2,\qquad X(Y+1)^2-T.
$$

Their minima are 132,409 at $X=27879$ and 83,072 at $X=18184$, respectively. Both are positive.
The result equals $q$ on 24,638 inputs and $q+1$ on 24,513. The output ranges from 512 to 1,023.

## Reproduction

Use Synthesis Challenge at `78d1658dabbfbcd851786ec4942703a7c42bf7bc`, suite 0.18.0.
The envelope `submissions/rsqrt-10b-signed-rows/submission.json` pins the 37,055-byte ASCII circuit to SHA-256 `f01dbff0a634fafc71c152c80b5c0c38e2e7a1d002caea7a6b9398fe1b11cef9`.

1. Order the cells by increasing $z$, beginning at zero. Each cell of exponent $h$ occupies $2^h$ consecutive positions. Use the fixed parameters below in the stated order.

   Each entry below gives $A$ followed by a decimal word packing the $Q_i$, separated by a slash. Take $h=11$ for the first 22 entries and $h=10$ for the last four.
   Read the packed word from its least significant end with field widths $(0,0,0,2,2,3,4,5,6,7,8)$, respectively. A zero width denotes zero.

   - Cells 1 to 2 use `3884/58751349536 3951/58751345440`.
   - Cells 3 to 4 use `4022/58210280224 4096/58210280224`.
   - Cells 5 to 6 use `4174/56595473184 4257/56595473184`.
   - Cells 7 to 8 use `4344/56054407968 4436/56054276896`.
   - Cells 9 to 10 use `4535/54439469856 4640/53898404640`.
   - Cells 11 to 12 use `4753/52283597600 4874/51742532384`.
   - Cells 13 to 14 use `5003/50127589920 5144/47971717920`.
   - Cells 15 to 16 use `5294/47426458144 5460/45270454816`.
   - Cells 17 to 18 use `5642/43118772768 5842/39347962400`.
   - Cells 19 to 20 use `6063/36650893856 6310/32880079104`.
   - Cells 21 to 22 use `6590/28027138304 6910/22100451584`.
   - Cells 23 to 24 use `7302/67510528 7248/50728960`.
   - Cells 25 to 26 use `7715/29495296 7697/8388608`.

2. Reconstruct the intervals and rows as above. Use the low 12 bits of $A$ for the intercept columns. The guard bits are at positions 0 through 2.
3. Represent an affine form by an integer bit set. Index 0 is the constant and indices 1 through 16 are the original input bits in increasing order. Index $i+1$ together with the constant gives $r_i$. Allocate product indices in creation order starting at 17.
4. To multiply two forms, expand off both constants first and keep their affine correction. Zero and repeated factors simplify immediately. For distinct nonzero linear parts $a,b$, sort the three masks $a,b,a\oplus b$ as unsigned integers. Use the first two as the ordered product key and reuse a previous key. When this changes the pair, XOR the factor common to the old and new pairs into the result, using $x^2=x$.
5. Construct monomials in increasing mask order. Split their sorted list of positions after the first $\lfloor d/2\rfloor$ entries for degree $d\ge2$. Multiply the two already available submonomials. Visit coarse addresses in increasing order and split recursively, visiting the zero child first.
6. Request intercept bits in ascending column order, then sign bits in ascending column order and increasing row index within a column. Only request set positions of each mask. Each lookup is the XOR of the selected indicators.
7. Start each column with its intercept bit, then its row bits, then incoming carries in creation order. Process columns from low to high. Remove zero forms on entry and record the column parity where needed. While at least two terms remain, append zero for a pair, then stably sort by increasing product depth and increasing population count of the form. Compress the first three using the majority formula in that order and put their parity first. At column 9 use the high carry rule, requesting the flags in order of increasing $h$.
8. Keep the ancestors of the output forms. Order products by depth, breaking ties by creation order, and renumber consecutively from 17. Depth is one plus the larger operand depth, with affine combinations taking the maximum depth of their terms. Physical wires use the positive indices minus one.
9. For each layer reserve consecutive product targets and scan operand pairs from left to right. Pivot each operand on its greatest unused nonconstant index. Add the remaining terms to that wire in increasing index order, using X for the constant. In every subsequent operand containing that pivot, XOR in the same remaining terms. When no pivot is available, copy the form to the next temporary wire after the layer targets. Emit the layer and reverse its preparation. The next layer starts immediately after the current product targets.
10. Reduce outputs from low to high against previous pivots in insertion order. Use the greatest remaining product index, allocating a fresh wire after the products for a purely affine result. During the reverse sweep add each pivot remainder in increasing index order. For an erasure, prepare that one pair by the same pivot rule, erase, then reverse the preparation. Undo the recorded output row additions in reverse order.
11. Use `synthesis-arithmetic 1` with inputs `0..15` and outputs `58 60 61 62 63 64 65 66 67 68`. Write one space between tokens and one LF after every line. The choices above are fixed and require no random seed.

From the repository root with the entry present, run the offline verifier in the locked environment.

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py submissions/rsqrt-10b-signed-rows
```

The expected resource triple is $(52,13,43)$. The artifact digest in the verification result must match the one above.

The column addition identity and the integer square root bounds are proved in `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68` (`certificates/epfl-mig`, `mergeColumn` and `bracket`).
