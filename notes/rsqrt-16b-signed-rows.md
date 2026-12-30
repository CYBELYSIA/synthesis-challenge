# Signed residual rows for `arithmetic.rsqrt-16b`

The circuit evaluates a fixed-point reciprocal square root. It uses 180 ANDs at AND-depth 20 and 167 ancillas. The main saving comes from choosing the signs of powers of two inside each row. Once the signs have been read, every partial row bit is affine in a residual bit and a lookup bit.

## Task and normalization

Write $X$ for the unsigned input on 16 wires and $Y$ for the unsigned result on 16 wires. Both registers are little endian. In the physical variable $x=X/2^{14}$ the target is $2^{16}/\sqrt{x}$. Equivalently, on the 49,151 integers from 16,385 to 65,535 the required bound is

$$
\left|Y-\frac{2^{23}}{\sqrt X}\right|\le 1.
$$

The width limit is 8,192 qubits. The input must be restored and all ancillas cleared on every one of the 65,536 input words. In particular, $X=16384$ is outside the error test and inside the workspace test.

Put $T=2^{46}$ and $q=\lfloor\sqrt{\lfloor T/X\rfloor}\rfloor$. The integer square root bracket gives

$$
Xq^2\le T<X(q+1)^2.
$$

Equality on the left would make $X$ a power of two with even exponent. No such input is strictly between the endpoints. It follows that the output choices are exactly $q$ and $q+1$, clipped to the unsigned range. A convenient integer interval for a sum with three guard bits is

$$
L_X=8q,\qquad H_X=8\min(2^{16},q+2)-1.
$$

Every $S$ in this interval gives an admissible $Y=\lfloor S/8\rfloor$. The fit uses the whole interval at each input. A rounding convention that prescribes just one output would remove some of that freedom.

## Method and provenance

The construction builds on the piecewise approximation in `baseline-arith-rsqrt-16b-ahammad-mult`. The partition, signed rows and wire schedule were chosen for this task. The arithmetic uses the complemented coordinate $z=65535-X$ and its bits $r_i$. The function increases with $z$. Write the domain in increasing $z$ order, from zero to 49,150. One more position completes the last dyadic block.

### A signed row without a multiplier

For each low bit choose a fixed mask $M_i$. A cell selects a sign word $Q_i$ whose set positions lie in $M_i$. The row is $Q_i$ when $r_i=0$ and its complement within $M_i$ when $r_i=1$. As an integer this gives

$$
R_i=Q_i\mathbin{\mathrm{xor}}(r_iM_i)
   =Q_i+r_i(M_i-2Q_i).
$$

Indeed $M_i-Q_i$ selects exactly the remaining powers of two in the mask. Each active column of the row is the XOR of $r_i$ with one sign bit. The lookup pays for the signs once per address.

Use nine residual bits. For $0\le i\le8$ the masks are $M_i=2^{i+4}-1$. An 11-bit cell parameter $t$ supplies all signs via

$$
d_i=2\left\lfloor\frac{t}{2^{8-i}}\right\rfloor+1,\qquad Q_i=\frac{M_i-d_i}{2}.
$$

Each $d_i$ is odd and lies between 1 and $M_i$. The signs are complemented slices of the same word. For example, $t=257$ gives $d_0=3$ and $d_8=515$. The two corresponding sign words are 6 and 1,790.

The stored intercept $A$ includes the correction for the constant parts of the rows. The full sum is

$$
S=A+\sum_i R_i.
$$

For a fixed choice of signs on a cell $C$, form the integer endpoints

$$
a_C=\max_{z\in C}\left(L_X-\sum_iR_i\right),\qquad
b_C=\min_{z\in C}\left(H_X-\sum_iR_i\right).
$$

The signs work precisely when $a_C\le b_C$. Take $A=\lfloor(a_C+b_C)/2\rfloor$. For the fit only, the padding position $z=49151$ has interval $[0,2^{19}-1]$. Bits that are constant on a smaller cell still contribute their row values in these equations.

### Lookup on the admissible addresses

The top two bits of $z$ range over $00,01,10$. Their product vanishes throughout the domain. Any monomial containing both can be omitted. This makes an explicit choice of extension to the unused quarter of the input space. The single excluded endpoint belongs to the last retained block and needs no equality detector.

Let $u=\lfloor z/2^{10}\rfloor$. Use one monomial for each mask $m$ from 0 to 47, taking the product over the selected bits of $u$. The empty product is one. On these addresses the indicator for $u=k$ is

$$
e_k=\bigoplus_{m\supseteq k} p_m,
$$

where containment refers to sets of bit positions and $p_m$ is the monomial. At address $u$, the nonzero terms are all masks between $k$ and $u$ under containment. Their number is odd precisely when $k=u$. A split of an indicator $e$ on bit $r_j$ uses one product $d=e r_j$ and returns children $e\oplus d,d$.

First divide the coordinate into 96 blocks of length 512 and refine where necessary. The result has 56 cells of length 512, 65 of length 256 and 30 of length 128. Set aside $s=r_9$. For each of the 48 values of $u$, superimpose the subdivisions for $s=0$ and $s=1$. Whenever either side requires a finer cell, split on $r_8$ and then, if necessary, on $r_7$. A coarse side keeps its old values throughout the finer cells. There are 22 splits on $r_8$ and nine on $r_7$, giving 79 common cells.

For a requested bit, XOR the common indicators for which its $s=0$ value is one to get $f_0$, and similarly obtain $f_1$. The answer is $f_0\oplus s(f_0\oplus f_1)$. Gaussian elimination on the differences lets a single product with $s$ serve several bits. This also applies to the propagation flags for the high columns.

### Column addition and cleanup

The untruncated sum on valid inputs lies in $[262146,524272]$. The leading output bit is therefore one. Compute the remaining bits with addition modulo $2^{18}$ and discard the three guard columns after taking their carries. This leaves the low 15 bits of $Y$. The leading one is placed on its own wire.

For three bits $a,b,c$, send the parity to the current column and a majority bit to the next. One AND suffices because

$$
\operatorname{maj}(a,b,c)=a\oplus((a\oplus b)\land(a\oplus c)).
$$

The integer weight is the parity plus twice the majority. Feeding a zero as the third bit also covers a column of height two. Columns above the last row need only the high part of $A$ and the remaining carry.

At column $j=13$ a single carry $c$ meets $A_j$. The bit there is $A_j\oplus c$. For each $j<h<18$ the output at column $h$ is

$$
A_h\oplus\left(c\land\prod_{k=j}^{h-1} A_k\right).
$$

The product of consecutive intercept bits is itself an address function. Looking it up makes the last four carry products parallel. The lookup and the column arithmetic use 102 and 78 ANDs, respectively.

Each forward layer prepares its affine controls by reversible binary elimination. The ANDs in the layer have disjoint controls and targets. Undoing the control changes restores the previous basis. Independent controls can occupy existing wires, while dependent controls use temporary copies.

Use the last available product in each reduced answer as its output pivot. Visit the products in reverse order. A pivot receives the lower terms of the answer by XOR. Every other product is erased by `AND_UNC` with its two controls reconstructed. Those controls depend only on earlier products, which are still present. The same reasoning applies to every extension of the table outside the domain. Finally undo the elimination between answer rows. The reverse sweep contains no further ANDs.

## Discrete bounds and comparison

### Minimum cell count for this family

Fix the masks and allow all 2,048 slope parameters for each candidate block. An unrestricted integer intercept is permitted. Omit the padding point for the lower bound. For a block of length $2^h$ compare every pair of inputs separated by $2^{h-1}$ in the same block. Writing $L_0,H_0$ for the bounds in the first half and $L_1,H_1$ for their partners, any admissible slope must satisfy

$$
\max(L_1-H_0)\le d_{h-1}\le\min(H_1-L_0).
$$

For every surviving index, perform the full intercept intersection over the block. The test is exact since subtraction of the rows leaves just the one free integer $A$. For example, on the 512 positions beginning at $z=25600$ the difference interval is $[1081,1095]$. All eight surviving indices have empty full intersections.

Visit each of the 96 initial blocks and split exactly those for which no index works. There are 40 such blocks of length 512 and 15 of length 256. Of these 55 failures, 29 already have an empty difference interval. The 55 tests together leave 212 indices for the full check, counting an index separately in each block. The 206 tested blocks include 151 feasible leaves. Each failed block requires at least one split and the leaves give a matching construction.

The bound concerns the stated coefficient family, guard precision and dyadic partitions of the specified initial blocks. Changing the masks, encoding or type of approximation can change this minimum. The global minimum over arithmetic circuits remains open.

### Dimension of the lookup

The 79 common indicators are linearly independent. On a coarse block with no refinement all ten lower bits vary freely, so the affine input forms constant on every common cell span only the constant and six coarse bits. An AND can add at most one dimension. The full common indicator space costs at least $79-7=72$ ANDs. The 41 nonlinear monomials and 31 splits attain this number.

Read a difference as a 79-bit column and include the all-ones vector in the elimination basis without cost, since $s$ is available. The rank modulo constants is 16 after the intercept fields, 27 after the sign fields and 30 after the four propagation flags. Taking the difference across $s$ annihilates every common indicator. Thus the 30 additional dimensions are independent of that space modulo the affine inputs. This gives a matching bound of 102 ANDs for a lookup exposing the full common indicator space and these fields.

### Baseline comparison

The triples below give AND-count, AND-depth and ancillas, in that order. The existing points are the significance frontier in suite 0.18.0.

- `baseline-arith-rsqrt-16b-ahammad-mult` — 252, 31, 312.
- `baseline-arith-rsqrt-16b-combined-2` — 285, 32, 289.
- This circuit — 180, 20, 167.

Relative to `baseline-arith-rsqrt-16b-ahammad-mult`, AND-count falls from 252 to 180 (28.57%), AND-depth from 31 to 20 (35.48%) and ancillas from 312 to 167 (46.47%). For each listed baseline triple $o$ and the new triple $n$, every coordinate satisfies both $21n_i<20o_i$ and $20n_i\le19o_i$. The arithmetic significance test at 5% accepts all three axes. The comparison counts the entire reversible circuit, including the synchronization of wires at each CNOT and `AND_UNC`.

### Local verification

The circuit has 25,652 operations on 199 logical qubits. It contains 180 ANDs, 165 measured erasures, 25,300 CNOTs and 7 single-bit flips. The numbers of ANDs by successive layer are `14 25 8 29 12 22 29 15 8 4 2 1 1 1 1 1 1 1 1 4`. Depth counts a new layer for an AND and synchronizes all participating wires at the maximum incoming layer for a CNOT or measured erasure.

The verifier restores every input and clears all 167 ancillas on all 65,536 words. It checks every forward target for zero and every erasure target for the specified product.
The largest absolute error is 0.9898051003763494 at $X=41982$, where $Y=40940$. A separate 384-bit evaluation over the domain gives the same worst input.

An independent integer check uses the two margins

$$
T-X(Y-1)^2,\qquad X(Y+1)^2-T.
$$

Their minima are 28,331,368 at $X=21126$ and 33,426,989 at $X=21237$, respectively. Both are positive.
The result equals $q$ on 23,855 inputs and $q+1$ on 25,296. The output ranges from 32,768 to 65,534.

## Reproduction

Use Synthesis Challenge at `78d1658dabbfbcd851786ec4942703a7c42bf7bc`, suite 0.18.0.
The envelope `submissions/rsqrt-16b-signed-rows/submission.json` pins the 305,050-byte ASCII circuit to SHA-256 `73b8d673e31be8c92790ffdd15c366d00cf943e5c140576ab3b14f0e3de8a8e5`.

1. Order the cells by increasing $z$, beginning at zero. Each cell of exponent $h$ occupies $2^h$ consecutive positions. Use the fixed parameters below in the stated order.

   Each decimal entry gives $h$ followed by the slope parameter $t$, separated by a slash. For each entry recover $Q_i$ from $t$, then use the midpoint of the feasible intercept interval.
   The first interval is $[258577,258581]$ and gives $A=258579$. The last is the singleton $516146$.

   - Cells 1 to 12 use `9/257 9/260 9/263 9/266 9/270 9/273 9/276 9/279 9/283 9/287 9/290 9/295`.
   - Cells 13 to 24 use `9/298 9/302 9/306 9/310 9/314 9/319 9/323 9/327 9/332 9/337 9/341 9/346`.
   - Cells 25 to 36 use `9/352 9/356 9/362 9/367 9/373 9/379 9/384 9/390 9/397 9/403 9/410 9/416`.
   - Cells 37 to 48 use `9/423 9/430 9/437 9/445 9/452 9/460 9/468 9/477 9/485 9/494 9/504 9/512`.
   - Cells 49 to 60 use `9/522 9/533 8/540 8/544 9/553 9/564 8/572 8/578 8/584 8/590 9/600 9/613`.
   - Cells 61 to 72 use `9/625 8/636 8/642 8/650 8/656 9/668 8/678 8/688 8/694 8/704 8/710 8/718`.
   - Cells 73 to 84 use `8/728 8/736 8/744 8/752 8/762 8/772 8/782 8/792 8/800 8/812 8/822 8/832`.
   - Cells 85 to 96 use `8/844 8/854 8/866 8/876 8/890 8/902 8/914 8/926 8/940 8/952 8/966 8/980`.
   - Cells 97 to 108 use `8/994 8/1008 8/1022 8/1040 8/1054 8/1072 8/1088 8/1104 8/1122 8/1140 8/1160 8/1178`.
   - Cells 109 to 120 use `8/1196 8/1216 8/1238 8/1258 7/1272 7/1284 8/1304 8/1326 8/1348 8/1374 8/1400 8/1424`.
   - Cells 121 to 132 use `8/1450 7/1468 7/1484 8/1508 8/1536 7/1556 7/1572 7/1588 7/1604 7/1620 7/1636 7/1652`.
   - Cells 133 to 144 use `7/1668 7/1688 7/1704 7/1724 7/1744 7/1760 7/1776 7/1796 7/1816 7/1836 7/1856 7/1876`.
   - Cells 145 to 151 use `7/1900 7/1920 7/1944 7/1964 7/1984 7/2008 7/2032`.

2. Reconstruct the intervals and rows as above. Use the low 18 bits of $A$ for the intercept columns. The guard bits are at positions 0 through 2.
3. Represent an affine form by an integer bit set. Index 0 is the constant and indices 1 through 16 are the original input bits in increasing order. Index $i+1$ together with the constant gives $r_i$. Allocate product indices in creation order starting at 17.
4. To multiply two forms, expand off both constants first and keep their affine correction. Zero and repeated factors simplify immediately. For distinct nonzero linear parts $a,b$, sort the three masks $a,b,a\oplus b$ as unsigned integers. Use the first two as the ordered product key and reuse a previous key. When this changes the pair, XOR the factor common to the old and new pairs into the result, using $x^2=x$.
5. Construct monomials in increasing mask order. Split their sorted list of positions after the first $\lfloor d/2\rfloor$ entries for degree $d\ge2$. Multiply the two already available submonomials. Visit coarse addresses in increasing order and split recursively, visiting the zero child first.
6. Request intercept bits in ascending column order, then sign bits in ascending column order and increasing row index within a column. Only request set positions of each mask. For each difference, remove a constant term by XORing the selector into the base answer. Reduce the remaining mask at its highest index while a pivot is present, adding the corresponding selector product to the answer each time. For a nonzero remainder, store it and its selector product at the highest index and add that product to the answer.
7. Start each column with its intercept bit, then its row bits, then incoming carries in creation order. Process columns from low to high. Remove zero forms on entry and record the column parity where needed. While at least two terms remain, append zero for a pair, then stably sort by increasing product depth and increasing population count of the form. Compress the first three using the majority formula in that order and put their parity first. At column 13 use the high carry rule, requesting the flags in order of increasing $h$.
8. Keep the ancestors of the output forms. Order products by depth, breaking ties by creation order, and renumber consecutively from 17. Depth is one plus the larger operand depth, with affine combinations taking the maximum depth of their terms. Physical wires use the positive indices minus one.
9. For each layer reserve consecutive product targets and scan operand pairs from left to right. Pivot each operand on its greatest unused nonconstant index. Add the remaining terms to that wire in increasing index order, using X for the constant. In every subsequent operand containing that pivot, XOR in the same remaining terms. When no pivot is available, copy the form to the next temporary wire after the layer targets. Emit the layer and reverse its preparation. The next layer starts immediately after the current product targets.
10. Reduce outputs from low to high against previous pivots in insertion order. Use the greatest remaining product index, allocating a fresh wire after the products for a purely affine result. During the reverse sweep add each pivot remainder in increasing index order. For an erasure, prepare that one pair by the same pivot rule, erase, then reverse the preparation. Undo the recorded output row additions in reverse order.
11. Use `synthesis-arithmetic 1` with inputs `0..15` and outputs `171 179 183 184 185 186 187 188 189 190 191 192 193 194 195 196`. Write one space between tokens and one LF after every line. The choices above are fixed and require no random seed.

From the repository root with the entry present, run the offline verifier in the locked environment.

```sh
export SYNTH_BLOB_OFFLINE=1
uv run --frozen --no-dev --python 3.12 python -B verify/verify.py submissions/rsqrt-16b-signed-rows
```

The expected resource triple is $(180,20,167)$. The artifact digest in the verification result must match the one above.

The column addition identity and the integer square root bounds are proved in `github.com/copull-ai/proofs @ 630c1c4320202f2bc55de98368ee5420284cdb68` (`certificates/epfl-mig`, `mergeColumn` and `bracket`).
