# Pauli orbit sampling for `block-encoding.h4-chain-sto3g-8q-delta1e-2`

## Shift on the electron sector

The construction starts from the alias-sampled linear combination of Pauli strings in `baseline-be-h4-chain-8q-pauli-lcu`. It fits the shift and sampling weights for this Hamiltonian.

Let $N$ be the number operator, $n=4$ the target electron number and $E(X)$ the spin-summed one-body operator of the real symmetric orbital matrix $X$. With $f(N)=f_0+\lambda N$ and one-body constant $\kappa$, the declaration adds

$$
(N-n)(E(X)+\kappa+\lambda)+c,\qquad c=f_0+n\lambda.
$$

On the target sector this is the scalar $c$. The matrix is invariant under reversal of the orbitals. Under the normalized trace on Fock space, each mode occupation has variance $1/4$ and distinct occupations have zero covariance. The identity coefficient of the shift is therefore $c+\operatorname{tr}(X)/2$. For the stored binary64 data, $\kappa+\operatorname{tr}(X)=-1/18014398509481984$ and $c+\operatorname{tr}(X)/2=-63711685142873/36028797018963968$ Ha. The full-space check includes this identity term.

## Normalization bounds

Let $H_+$ be the Hermitian part of the stored target. Take two unit vectors in the 4-electron sector. The shift cancels in the difference of their Rayleigh quotients. The signal block $B$ of a unitary is a contraction. Thus half the separation of the two quotients for $H_+$, less 0.01 Ha, is a lower bound for $\alpha$.

To reproduce the test, index the occupation basis by all 70 masks of population four. Diagonalize the compression of $H_+$ to this space. Round the two extreme unit eigenvectors componentwise to multiples of $2^{-58}$ and evaluate both Rayleigh quotients as rationals, dividing by the squared lengths after rounding. One quotient is at most −1.834909635217 Ha and the other is at least 1.082441401689 Ha. This gives $\alpha\ge 1.44867551845$ Ha and a gap of at most 2.00154056489 Ha. These inequalities require only trial vectors.

A second bound applies when the Pauli coefficient one-norm of $\alpha B$ is at most $\alpha$, as for a signed average of Pauli words. Write $D=2^{8}$ and use the normalized trace pairing $\operatorname{tr}(U^\dagger V)/D$. In the real symmetric word basis $X^x Z^z$ with even $x\cdot z$, let $b$ denote the coefficients of $H_+$ and $A$ the coefficient matrix of the nonconstant shifts. Use the number operator and $(N-n)E(X)$ with a basis of all real symmetric $X$ consisting of diagonal units and symmetric pairs of off-diagonal units. Delete the identity component from each column. This gives 11 independent directions. The choice $X=\mathrm{Id}$ includes the quadratic number direction up to a linear term.

For a real symmetric witness $W$ with coefficient vector $y$, impose $y_{00}=0$, $A^\top y=0$ and $|y_i|\le1$. The pairing with any permitted shift vanishes. The pairing with $\alpha B$ is at most its coefficient one-norm in magnitude. The full-space operator error contributes at most 0.01 Ha times the normalized trace norm. Consequently

$$
\alpha\ge\operatorname{tr}(WH_+)/D - 0.01\,\lVert W\rVert_*/D .
$$

The normalized pairing is at least 3.441849735723 Ha and the normalized trace norm is at most 6.2561909972. Hence $\alpha\ge 3.37928782575$ Ha, within 0.07092825759 Ha of the circuit normalization.

### Reproducing the trace bound

Take the 8,320 real symmetric words $X^x Z^z$ with even flip count in each spin class, including the identity. Write $W(y)$ for their linear combination. Use the zero identity entry for $b$ and for the columns of $A$, extending the other entries by zero where necessary. Let $P$ be Euclidean projection onto the subspace $A^\top y=0$, $y_{00}=0$. Use numerical values in Ha.

Initialize $u,v,a,r$ at zero. For 3,500 iterations compute

$$
x=P((u-a+v-r+2500b)/2),\quad p=1.6x-0.6u+a,\quad q=1.6x-0.6v+r.
$$

Set $u$ to the entrywise clipping of $p$ to $[-1,1]$. Partition the occupation masks by the parities of the even- and odd-mode populations, in that order. Order the four parity pairs lexicographically and the masks within each pair by increasing integer value. In each block of $W(q)$, replace every eigenvalue $\lambda$ by $\operatorname{sgn}(\lambda)\max(0,|\lambda|-25)$. For the resulting matrix $M$, set each entry of $v$ to $\operatorname{tr}(U^\top M)/D$ for its word $U$. Update $a=p-u$ and $r=q-v$.

Round the last $x$ to multiples of $2^{-40}$, apply $P$ in rational arithmetic and divide by the larger of one and the maximum absolute entry. Check the coefficient constraints and trace pairing exactly. For each block write $W_{\rm block}=V\operatorname{diag}(e)V^\top+R$ using trial eigenpairs rounded to multiples of $2^{-50}$. Bound the trace norm by $\sum_i |e_i|\lVert V_i\rVert_2^2+8\lVert R\rVert_F$. Evaluate the residuals as rationals and round square roots upward. Sum over the four blocks and divide by $D$. Only the resulting inequalities enter the certificate, so convergence of the iteration is unnecessary.

## Sampling and signs

The 32 addresses assign positive probability to 24 distinct orbits. The uniform coin has 4 bits. Four additional uniform bits act on the selected row. Write each operator in the real convention $(-1)^p X^x Z^z$. Modes of the two spins alternate. All mask additions below are XORs.

1. For each spin class independently, add the part of $x$ in that class to $z$. The phase exponent increases by half the number of flips in that class.
2. Let $S$ exchange adjacent spin partners. Replace $(x,z)$ by $(Sx,Sz+x)$. Add the number of sites with both modes flipped to the phase exponent.
3. Let $R$ reverse the complete mode order. Replace $(x,z)$ by $(Rx,R(z+x))$. Add half the total number of flips to the phase exponent.

Both spin flip counts are even. For physical flags $s_0,s_1,s_2,s_3$, enable the two spin twists, the exchange and the full reversal with $s_0,s_1,s_2\oplus s_3,s_3$, respectively. Thus the last physical flag reverses the orbital order within each spin. Its phase counts pairs of flipped modes in different spatial orbitals. This bijective change of the four flags preserves their uniform distribution.

## Boolean synthesis

The code packs the eight X bits below the eight Z bits. Eleven rows have zero keep threshold. The alternate points to the same row at addresses 11, 21 and 30, so these rows retain positive probability. Independent products of affine forms extend the span of the address bits and the constant. The forward lookup adds 1, 1, 2, 6, 4 products in successive layers.

For address $i$, let $b_i$ be the primary code and $j$ its alternate address. The lookup supplies the keep threshold, $b_i$ and $\Delta_i=b_i\oplus b_j$. The comparison flag selects the alternate if the unsigned coin is at least the threshold. Products of this flag with a basis of differences suffice. The sign is a quadratic Boolean function of the computed wires at the phase gates. Controlled Z gates give the bilinear terms, and paired controls before and after a bit flip can supply a linear term. The controlled action on a system basis state is the signed X mask times the Z mask. The rightmost mask acts first. Reversing the computation clears the work bits before the terminal Hadamards.

The forward AND counts are 14 for the lookup, 4 for comparison, 9 for selection and 2, 3, 7, 6 for the successive symmetries. The 45 forward products and their 45 inverses each cost four T gates.

To check the lookup directly, start the work bits at zero and evaluate the gates preceding the first comparison on every address. Record each new AND output before any later change of basis. The address bits, constant and recorded columns span the output bits of the lookup. Row reduction gives rank 20 for these columns and the same rank after appending the 36 specified outputs.

## Fixed-table bounds

Let $r_d$ be the binary rank of the vectors of output coefficients at monomials of degree at least $d$ in the algebraic normal form of the lookup. For degrees 2 through 5 these ranks are 13, 13, 6, 1. Number the binary AND gates from one, allowing free affine operations. Gate $j$ has degree at most $j+1$. Substituting earlier gates in reverse order increases each monomial's degree by at most one per substitution after reduction to square-free form. Hence only gates from $d-1$ onward can contribute to $r_d$, giving $m\ge r_d+d-2$ for $r_d>0$. The fixed lookup requires at least 14 products. The forward lookup attains this bound.

If the selection flag is supplied later as an independent input and both values are required at every address, the rank of the rows $\Delta_i\oplus\Delta_0$ is 9. Taking the difference between the two flag values eliminates every wire independent of the flag. The flag contributes a constant and each additional AND contributes at most one dimension modulo constants. Selection thus attains its separate lower bound in this two-stage model.

Reversible changes of basis expose independent affine controls on existing wires. A network of CNOT and X gates restores the previous basis after each use. The comparator similarly restores the threshold register. This reduces the number of temporary wires without changing the table.

The two CNOT updates $(a,b)\mapsto(a\oplus g,b\oplus f)$ with unchanged controls $g,f$ and the restoration of $a,b$ are checked in `github.com/copull-ai/proofs @ 9a291e56413e` (`certificates/block-encoding`).

## Address bound for symmetry averages

Suppose each selected row contributes a uniform average of the sixteen signed images described above, and all alternates are rows of the same table. At least 17 nonidentity orbits are necessary at a full-space operator error of 0.01 Ha, even with arbitrary real weights, normalization and permitted shifts. This excludes a four-bit address in this model. The construction uses 24 occupied orbits, seven above the bound.

Take the real symmetric part and average over independent quarter-turn phase rotations of the two spin classes, spin exchange and fermionic reversal. These maps contract the operator norm. The phase averages eliminate odd flip counts in either spin class. Reversal projects a real symmetric shift matrix onto its centrosymmetric part. Its six independent entries, the centered number operator and a free identity span the remaining shifts. A quadratic number term is already included. This projection allows the original shift matrix to vary without any reversal constraint.

Form all $X^x Z^z$ with even $x\cdot z$ and even flip count in each spin class. Omit the identity. Group the signed images and discard averages that vanish. Orient each orbit by giving its lexicographically least mask pair positive sign. There are 755 nonzero directions. For orbit $j$, let $T_j$ be the signed average over its $s_j$ distinct terms. The averages are orthogonal with normalized squared Frobenius norms $1/s_j$.

For the unshifted $H_+$, compute $a_j=\sum_P s(P)b_P$ over the distinct words of each orbit, where $s(P)$ is its orientation sign. Order the orbits by decreasing absolute value of this sum. Exactly 50 values satisfy $|a_j|>10^{-6}$ Ha. Call these the interior orbits. They contain every nonconstant projected shift direction. The approximation $H_0=\sum_{j\ {\rm interior}}a_j T_j$ differs from the stored target by less than $7.1\times10^{-15}$ Ha in coefficient one-norm, including the discarded skew part. It suffices to exclude error $\eta=0.010000001$ Ha for $H_0$.

For each subset of up to 16 interior orbits, include all eight shift directions in its span. Discard dependent orbit columns and identify equal spans by rational row reduction. Let $h$ be the minimum squared residual in the normalized Frobenius norm $\lVert \cdot\rVert_F/\sqrt D$. In orbit coordinates this is least squares with weights $1/s_j$ and unit weight on the identity. The calculation separates by the least flip mask in each orbit, since each nonconstant shift column is supported in a single such class. Combine the class minima subject to the budget of 16 columns. Requiring $h\le\eta^2$ leaves 1, 80, 1,994 and 27,514 spans with 13, 14, 15 and 16 independent orbit columns, respectively.

For a positive definite test matrix $\rho$ of trace one, minimize $\operatorname{tr}(R^\top R\rho)$ over the possible residuals on a span. This minimum bounds the squared operator error from below. It is the Gram determinant with $H_0$ appended divided by the Gram determinant without it, using the pairing $\operatorname{tr}(U^\top V\rho)$.

Construct ten tests, normalizing each by its trace. The first two are $\mathrm{Id}+1000\Pi_{N=4}$ and $\mathrm{Id}+100\Pi_{N_\uparrow=N_\downarrow=2}$. For the other eight, sort the 29,589 interior spans by increasing $h$ and take the first eight. There is no tie among the first nine. For each, take the normalized Frobenius projection residual of $H_0$, multiply each individual real Pauli coefficient by 4096 and round to the nearest integer. Apply this rounding to each word before grouping. Write $Z$ for the resulting matrix. Use $\mathrm{Id}+Z^4$. Before normalization the ten traces are

    70256 3856 235983104 257040640 242295040
    338022656 338022656 453120256 484012288 593289472

The numbers of interior spans surviving successive comparisons with $\eta^2$ are 1,457, 570, 182, 21, 12, 10, 10, 10, 7 and 0.

For an extension by exterior orbits, start again with every interior span of size below 16. Pad to 16 with distinct exterior directions, allowing zero weights. This gives 79,410,730 extensions. For each test let $R$ be its minimizing interior residual and $m=\operatorname{tr}(R^\top R\rho)$. Orthogonality in normalized Frobenius norm restricts the added weights to $\sum_j c_j^2/s_j\le\eta^2-h$. The weighted normal equations eliminate the linear term in any change of the interior fit. Dropping the nonnegative quadratic term and applying Cauchy–Schwarz gives the necessary condition

$$
\max(0,m-\eta^2)^2\le
4(\eta^2-h)\sum_{j\ {\rm added}}s_j\,\operatorname{tr}(R^\top T_j\rho)^2 .
$$

Just one extension survives the ten tests. Its exterior orbit has least mask pair $(5,136)$ in decimal. Recomputing the fourth Gram minimum on the enlarged span gives an error exceeding 0.01246664162205 Ha after taking the square root. All comparisons use rational arithmetic. The allowance for replacing the stored target by $H_0$ leaves the bound strictly above 0.01 Ha.

## Coin width for the declared parameters

Fix the declared shift and binary64 normalization, five uniform address bits and the sixteen equiprobable symmetries. With at most three coin bits, the signed weights lie on the grid $\alpha/256$. Partition all 256 diagonal Z masks, including zero, by spin exchange and complete reversal. There are 4, 18 and 54 orbits of size 1, 2 and 4, respectively. Allow an arbitrary integer $k_O$ on each orbit $O$, with coefficient $\alpha k_O/(256|O|)$ on every mask of the orbit.

Let $e_z$ be the difference from the shifted target coefficient. The mean square of the diagonal requires $\sum_z e_z^2\le t^2$ for the relaxed tolerance $t=0.01000001$ Ha. Start with the integer nearest to $256/\alpha$ times the sum of each orbit's target coefficients. Enumerate deviations in either direction until their excess squared cost exceeds the remaining budget. This leaves 320 assignments. Requiring $|\sum_z (-1)^{z\cdot u}e_z|\le t$ at occupation mask $u=60$ leaves 56, and $u=255$ excludes all of them. Thus the four coin bits attain the minimum under these assumptions.

## Baseline comparison

The three baselines are from suite 0.17.0 at revision `1bd33d7c735e`. Each line gives the normalization times the T-count per use (rounded to two decimal places), T-depth and logical qubits.

- `baseline-be-h4-chain-8q-pauli-lcu` — 79,267.93, 5,227, 78.
- `baseline-be-h4-chain-8q-df-reflected` — 36,649.64, 2,311, 159.
- `baseline-be-h4-chain-8q-df-plain` — 130,960.90, 6,244, 163.
- This circuit — 1,242.08, 30, 74.

This circuit reduces all three ranked quantities relative to each of the three baselines.

## Reproduction

The complete gate list is `submissions/h4-chain-pauli-orbits/circuit.txt` for `block-encoding.h4-chain-sto3g-8q-delta1e-2`. The declaration fixes the shift and normalization. Read rows from left to right, then top to bottom, starting at address zero. Each row gives the sign, the hexadecimal X and Z masks, the decimal alternate address and the decimal keep threshold. Mask bit zero is the first system wire. The block register starts with 5 address wires followed by 4 coin wires. Each of these two registers is ordered most significant bit first. The last four block wires are the flags in order from $s_0$ to $s_3$. The 4-bit coin retains the primary row strictly below its threshold and otherwise selects the alternate. Use the transformations in “Sampling and signs” with controls $s_0,s_1,s_2\oplus s_3,s_3$ in that order.

    +0/3/21/12 -82/ff/18/1 +a0/e2/7/2 +5/0/7/1
    +82/fe/7/4 +0/24/18/1 +0/14/0/0 -5/2/17/4
    -28/3c/7/1 -88/d8/18/2 -0/21/18/10 +0/c/11/0
    -5/27/7/0 +0/5/18/4 +1e/c/7/1 -8d/fa/18/0
    +27/1e/7/1 +11/e/0/11 -14/8/7/5 +a0/e1/30/2
    -36/14/13/1 +0/6/21/0 +5/a/0/0 +22/18/7/3
    +3c/30/7/2 -0/22/7/10 -f/6/7/3 -5a/74/11/0
    -82/ee/7/0 +33/30/17/0 -0/4/30/0 +28/90/18/0

The rows above retain the original masks. Before forming the joint lookup, replace the unused primary code at a zero threshold by its alternate code. This leaves every selected mask unchanged.

For a direct check, enumerate all 8,192 assignments to the address, coin and symmetry flags. Compare the signed masks with the action of the gates between the initial and terminal Hadamards. On every assignment the address, coin and flags are restored and all 53 work qubits return to zero. The final Hadamards form the signal block by averaging over these assignments.

Run the suite verifier from the repository root with this submission committed on the indicated base.

    python3 verify/verify_changed.py --root . --base 1bd33d7c735e71f37d973987d31b33cf86fee9b1 --heavy include

## Verification

The circuit uses 360 T gates per use at T-depth 30 on 74 logical qubits (8 system, 13 block and 53 work). The normalization is 3.4502160833351296 Ha and its product with the T-count per use is 1242.0777900006467. The 90 AND gadgets include the inverse operations. The suite 0.17.0 verifier certifies a full-space operator error of at most 0.009917432735 Ha at a tolerance of 0.01 Ha. The multiprecision recheck passes.

The circuit has no phase-gradient register. The verifier reports zero leakage in that field. The independent enumeration checks exact restoration of the work qubits on every branch.
