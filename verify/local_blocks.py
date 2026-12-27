"""The dense check of the local blocks of a certified entry ("synthesis-formula 2", verify/certified.py).

A block has n system qubits, m ancillas (w = n + m <= 10), declared terms H_b = sum c P on its system qubits, and
Clifford+T gates. Its error is an upper bound, proven given IEEE round-to-nearest arithmetic and nothing of LAPACK's
accuracy, on

    min over phi of || S - e^{i phi} [V; 0] ||_2,    S = U_b P_b (K x N, K = 2^w, N = 2^n),  V = e^{-i H_b},

the distance of the block's clean-ancilla isometry from e^{-i H_b} tensor |0^m>. Rows j < N of S are those with every
ancilla in |0>; the rows below them are the leak, which no phase can cancel. Qubit q of the block is bit q of a row
index, and its system qubits are its qubits 0 .. n - 1.

Any one phase gives an upper bound, so how it is found needs no proof (choose_phase): the phase of tr(W^dag S_0) for
the computed W and the clean rows S_0 of S, the fix of issue 340, or the midpoint of the arc of the eigenphases of
W^dag S_0, whichever is better, refined by a short search. Every candidate is scored by the distance itself, never
through the Gram form 2 I - z M - (z M)^dag that verify.phase_invariant_isometry_error searches, which cancels to
about the error squared and so loses digits when the error is near 1e-8. With hats for what is computed,

    || S - zeta [V; 0] || <= ||D^||_2 + |D^ - (S^ - z [W^; 0])|_F + |S - S^|_F + |z| ||V - W^||_2 + | |z| - 1 |,

where zeta = z / |z| and D^ = S^ - z [W^; 0] as computed. Each term is bounded as follows; U is the unit roundoff and
gamma_k = k U / (1 - k U) (Higham, Accuracy and Stability of Numerical Algorithms, 2nd ed., sections 2.2 and 3.1).

1. The simulation, S^. The gates S, Sdg, X, Y, Z, CNOT and CZ map each basis row to another times a power of i, so
   they are exact in floating point, and runs of them are applied at once as one such map. H and T are not. H gives
   ((a + b) r^, (a - b) r^) and T gives the row b the parts ((x - y) r^, (x + y) r^), Tdg ((x + y) r^, (y - x) r^),
   with r^ the double nearest 1/sqrt 2: three roundings on each real part, so each complex entry is within
   gamma_3 / sqrt 2 times |a + b|, |a - b| or 2^(1/2) |b| of the exact gate applied to the computed rows, and
   summed over a column, within gamma_3 of the column's norm. With e_k the Frobenius distance after k such gates
   from the exact isometry, whose Frobenius norm is sqrt N, e_k <= e_{k-1} + gamma_3 (sqrt N + e_{k-1}), so after g
   of them e_g <= ((1 + gamma_3)^g - 1) sqrt N <= g gamma_3 e^{g gamma_3} sqrt N.
2. The exponential, W^. M^ is the matrix of H_b, built as verify/certified.py builds a window (_window_matrix), so
   ||H_b - M^|| <= h = 2 gamma_{2t+8} l1 for t terms of absolute sum l1 (an entry rounds once a string and once a
   chunk of strings). LAPACK gives Q and lambda; with
   r >= ||M^ Q - Q Lambda|| and o >= ||Q* Q - I|| < 1/2 proven as in _window_norm, Q = Q_u P with Q_u unitary and
   ||Q - Q_u|| <= ||P - I|| <= ||P^2 - I|| <= o. Then H' = Q_u Lambda Q_u* is Hermitian and
   ||H_b - H'|| <= h + ||M^ Q_u - Q_u Lambda|| <= h + r + (l1 + h + mu) o, mu = max |lambda|, and
   ||e^{-i H_b} - e^{-i H'}|| <= ||H_b - H'|| for Hermitian matrices. e^{-i lambda_j} is computed in decimal
   arithmetic to 60 digits (Taylor series after halving, then doubling) and rounded once, so each entry of the
   computed diagonal d^ is within 2 U of its exact value; then ||Q d^ Q* - Q_u d Q_u*|| <= 2 U (1 + o) + o (2 + o).
   W^ = fl((Q d^) Q*) is within (2 gamma_{N+4} + 2 gamma_2) |Q| |d^| |Q|^T of Q d^ Q*, entrywise (a complex product
   is within sqrt 2 gamma_2 of exact, and a complex dot product of length N within sqrt 2 gamma_{N+2} of exact,
   relative to the absolute values, in any order and with or without fused multiply-adds).
3. The difference. z [W^; 0] rounds by sqrt 2 gamma_2 |z| |W^| and the subtraction by U of its result, entrywise.
4. Its norm. ||D^||_2^2 = ||D^* D^||_2; the product is within 2 gamma_{K+4} |D^|^T |D^| of the computed G^, and the
   norm of G^ is proven as in _window_norm, by its eigendecomposition and a residual and orthogonality check, or else
   taken as its Frobenius norm. The Frobenius norm of D^ is a bound too, and the lesser is taken.
5. |z| is within | |z|^2 - 1 | of 1, and |z|^2 is computed within 4 U.

Every Frobenius norm of a computed array is inflated by gamma_{size+4} for its own rounding. The terms that bound
rounding (all but ||D^||_2) are doubled, for the rounding of their own arithmetic, and the total is inflated by
1 + 16 U. Underflow is covered by BLOCK_FLOOR, added to every block's error: an entry or a product below 1e-150 changes
no norm here by more than 1e-140, and every rounded operation's absolute error is otherwise at most 2^-1074.

If a check fails (LAPACK fails, or Q is not close to orthonormal), the block's error is infinite, and the entry fails.
"""

import decimal
import math

U = 2.0 ** -53
SAFETY = 2.0
BLOCK_FLOOR = 1e-140  # absolute, on every block's error, for underflow
_R = math.sqrt(0.5)  # r^, within U of 1/sqrt 2
_EXACT = ("S", "Sdg", "X", "Y", "Z", "CNOT", "CZ")

# Units of work of a block, on the scale of verify/certified.py's: one unit takes no longer than one of the
# expansion (calibration/calibrate_caps.py measures both). A gate costs BLOCK_GATE for the fixed cost of its array
# operations, and an H or T one unit more per BLOCK_PLACE entries of the K x N arrays it rewrites; the dense algebra
# one unit per BLOCK_FLOPS of the N^3 and K N^2 its products and eigenvalue problems take, and the decimal exponential
# BLOCK_PHASE units per eigenvalue.
# The first constants (8, 8, 64, 64) gave the blocks 353,600 to 425,992 units/s on the pinned runner, against about
# 1,000,000 for the expansion (calibrate-caps run 52039667952), so each is now four times as costly.
BLOCK_GATE = 32
BLOCK_PLACE = 2
BLOCK_FLOPS = 16
BLOCK_PHASE = 256


def _gamma(k):
    return k * U / (1 - k * U)


def block_cost(blk):
    """The units of work of one block's check, counted before it is computed."""
    K, N = 1 << (blk.n + blk.m), 1 << blk.n
    slow = sum(1 for g in blk.gates if g[0] in ("H", "T", "Tdg"))
    return (len(blk.gates) * BLOCK_GATE + slow * (4 * K * N) // BLOCK_PLACE
            + (12 * N ** 3 + 6 * K * N * N + (SEARCH_STEPS + 4) * (22 * N ** 3 + 8 * K * N * N)) // BLOCK_FLOPS
            + (SEARCH_STEPS + 20) * K * N // BLOCK_PLACE
            + N * BLOCK_PHASE + len(blk.terms) * N // BLOCK_PLACE + 1)


def _fro(np, A):
    """An upper bound on the Frobenius norm of the stored array A."""
    return float(np.sqrt(np.sum(np.abs(A) ** 2))) * (1 + _gamma(A.size + 4))


def simulate(np, n, m, gates):
    """The computed isometry S^ as (real, imaginary) K x N arrays, and the number of H and T gates it took."""
    K, N = 1 << (n + m), 1 << n
    re, im = np.zeros((K, N)), np.zeros((K, N))
    re[np.arange(N), np.arange(N)] = 1.0
    rows = np.arange(K, dtype=np.int64)
    perm, power = rows.copy(), np.zeros(K, dtype=np.int64)  # pending exact map: row j -> i^power[j] at row perm[j]
    pending, slow = False, 0

    def bit(q, j):
        return (j >> q) & 1

    for g in gates:
        name = g[0]
        if name in _EXACT:
            q = g[1]
            if name == "X":
                perm = perm ^ (1 << q)
            elif name == "Y":  # Y|0> = i|1>, Y|1> = -i|0>
                power = power + 1 + 2 * bit(q, perm)
                perm = perm ^ (1 << q)
            elif name == "Z":
                power = power + 2 * bit(q, perm)
            elif name == "S":
                power = power + bit(q, perm)
            elif name == "Sdg":
                power = power + 3 * bit(q, perm)
            elif name == "CNOT":
                perm = perm ^ (bit(q, perm) << g[2])
            else:  # CZ
                power = power + 2 * (bit(q, perm) & bit(g[2], perm))
            pending = True
            continue
        if pending:
            re, im = _apply_map(np, re, im, perm, power)
            perm, power, pending = rows.copy(), np.zeros(K, dtype=np.int64), False
        slow += 1
        q = g[1]
        hi = rows[bit(q, rows) == 1]
        if name == "H":
            lo = hi ^ (1 << q)
            for part in (re, im):
                a, b = part[lo], part[hi]
                part[lo] = (a + b) * _R
                part[hi] = (a - b) * _R
        else:
            x, y = re[hi], im[hi]
            if name == "T":
                re[hi], im[hi] = (x - y) * _R, (x + y) * _R
            else:  # Tdg
                re[hi], im[hi] = (x + y) * _R, (y - x) * _R
    if pending:
        re, im = _apply_map(np, re, im, perm, power)
    return re, im, slow


def _apply_map(np, re, im, perm, power):
    """Row j goes to row perm[j], times i^power[j]: exact, a choice and a sign of each part."""
    k = (power % 4)[:, None]
    new_re = np.where(k == 0, re, np.where(k == 1, -im, np.where(k == 2, -re, im)))
    new_im = np.where(k == 0, im, np.where(k == 1, re, np.where(k == 2, -im, -re)))
    out_re, out_im = np.empty_like(re), np.empty_like(im)
    out_re[perm], out_im[perm] = new_re, new_im
    return out_re, out_im


def unit_phase(lam):
    """e^{-i lam} for a double |lam| <= 64, each part within U of its absolute value plus 1e-50 of exact."""
    with decimal.localcontext() as ctx:
        ctx.prec = 60
        y, halvings = decimal.Decimal(lam), 0
        while abs(y) > decimal.Decimal("0.5"):
            y /= 2
            halvings += 1
        c, s = decimal.Decimal(1), decimal.Decimal(0)
        term, k = decimal.Decimal(1), 0
        tiny = decimal.Decimal("1e-62")
        while True:  # cos y + i sin y = sum (i y)^k / k!, |y| <= 1/2
            k += 1
            term = term * y / k
            if k % 4 == 1:
                s += term
            elif k % 4 == 2:
                c -= term
            elif k % 4 == 3:
                s -= term
            else:
                c += term
            if abs(term) < tiny:
                break
        for _ in range(halvings):
            c, s = c * c - s * s, 2 * c * s
        return complex(float(c), -float(s))


def _proven_norm(np, M):
    """A proven upper bound on the spectral norm of the stored square matrix M (see _window_norm, steps 2 to 4)."""
    frob = _fro(np, M)
    try:
        lam, Q = np.linalg.eigh(M)
    except np.linalg.LinAlgError:
        return frob
    N = M.shape[0]
    mu = float(np.max(np.abs(lam)))
    g = 2 * _gamma(N + 4) * (1 + _gamma(N + 4))
    aQ = np.abs(Q)
    r = _fro(np, M @ Q - Q * lam) + _fro(np, g * (np.abs(M) @ aQ + aQ * np.abs(lam)))
    o = _fro(np, Q.conj().T @ Q - np.eye(N)) + _fro(np, g * (aQ.T @ aQ) + U * np.eye(N))
    if not (math.isfinite(mu) and math.isfinite(r) and o < 0.5):
        return frob
    return min(frob, (math.sqrt(1 + o) * mu + r) / math.sqrt(1 - o) * (1 + 16 * U))


SEARCH_STEPS = 24  # golden-section steps of the phase search


def choose_phase(np, S, W):
    """A unit complex z for which ||S - z [W; 0]||_2 is small. Any z gives an upper bound; this only makes it tight.

    The candidates are the phase of tr(W^dag S_0), which weights every state alike, and the midpoint of the shortest
    arc that holds the eigenphases of W^dag S_0, which balances the worst two, as verify.phase_invariant_isometry_error
    starts from; the better is refined by a golden-section search of the direct norm, never of the Gram form.
    """
    N = W.shape[0]
    Wz = np.zeros_like(S)

    def err(phi):
        Wz[:N] = complex(math.cos(phi), math.sin(phi)) * W
        try:
            v = float(np.linalg.norm(S - Wz, ord=2))
        except np.linalg.LinAlgError:
            return math.inf
        return v if math.isfinite(v) else math.inf
    M = W.conj().T @ S[:N]
    tr = complex(np.trace(M))
    cands = [math.atan2(tr.imag, tr.real)] if abs(tr) > 0 and math.isfinite(abs(tr)) else [0.0]
    try:
        mu = np.linalg.eigvals(M)
        mu = mu[np.abs(mu) > 0.5]
    except np.linalg.LinAlgError:
        mu = np.zeros(0)
    if mu.size:
        ph = np.sort(np.mod(np.angle(mu), 2.0 * math.pi))
        gaps = np.diff(np.concatenate([ph, [ph[0] + 2.0 * math.pi]]))
        j = int(np.argmax(gaps))
        cands.append(math.remainder(float(ph[(j + 1) % ph.size]) + 0.5 * (2.0 * math.pi - float(gaps[j])),
                                    2.0 * math.pi))
    scored = [(err(phi), phi) for phi in cands]
    best, phi = min(scored)
    if math.isfinite(best):
        lo, hi = phi - 2 * best - 1e-9, phi + 2 * best + 1e-9
        k = (math.sqrt(5) - 1) / 2
        a, b = hi - k * (hi - lo), lo + k * (hi - lo)
        fa, fb = err(a), err(b)
        for _ in range(SEARCH_STEPS):
            if fa < fb:
                hi, b, fb = b, a, fa
                a = hi - k * (hi - lo)
                fa = err(a)
            else:
                lo, a, fa = a, b, fb
                b = lo + k * (hi - lo)
                fb = err(b)
        for v, p in ((fa, a), (fb, b)):
            if v < best:
                best, phi = v, p
    return complex(math.cos(phi), math.sin(phi))


def block_error(np, blk):
    """A proven upper bound on the block's error; see the module's docstring. math.inf if a check fails."""
    import certified
    n, m = blk.n, blk.m
    K, N = 1 << (n + m), 1 << n
    # 1. The simulation.
    re, im, slow = simulate(np, n, m, blk.gates)
    g3 = _gamma(3)
    s_e = slow * g3 * math.exp(slow * g3) * math.sqrt(N)
    # 2. The exponential.
    strings = [(x, z, c) for x, z, c in blk.terms]
    l1 = math.fsum(abs(c) for _, _, c in strings) * (1 + 4 * U)
    h = 2 * _gamma(2 * len(strings) + 8) * l1  # an entry may round up to once a string and once a chunk
    Mh = certified._window_matrix(np, strings, list(range(n)))
    try:
        lam, Q = np.linalg.eigh(Mh)
    except np.linalg.LinAlgError:
        return math.inf
    mu = float(np.max(np.abs(lam)))
    gN = 2 * _gamma(N + 4) * (1 + _gamma(N + 4))
    aQ = np.abs(Q)
    r = _fro(np, Mh @ Q - Q * lam) + _fro(np, gN * (np.abs(Mh) @ aQ + aQ * np.abs(lam)))
    o = _fro(np, Q.conj().T @ Q - np.eye(N)) + _fro(np, gN * (aQ.T @ aQ) + U * np.eye(N))
    if not (math.isfinite(mu) and math.isfinite(r) and o < 0.5):
        return math.inf
    d = np.array([unit_phase(float(v)) for v in lam])
    W = (Q * d) @ Q.conj().T
    w_round = _fro(np, (gN + 2 * _gamma(2)) * ((aQ * np.abs(d)) @ aQ.T))
    v_e = (h + r + (l1 + h + mu) * o) + 2 * U * (1 + o) + o * (2 + o) + w_round
    # 3. The phase and the difference.
    S = re + 1j * im
    z = choose_phase(np, S, W)
    zz = z.real * z.real + z.imag * z.imag
    z_e = abs(zz - 1.0) + 4 * U
    Wz = np.zeros_like(S)
    Wz[:N] = z * W
    D = S - Wz
    aW = np.zeros((K, N))
    aW[:N] = np.abs(W)
    d_e = _fro(np, 2 * _gamma(2) * (1 + z_e) * aW) + _fro(np, _gamma(1) * np.abs(D))
    # 4. Its norm.
    aD = np.abs(D)
    gK = 2 * _gamma(K + 4) * (1 + _gamma(K + 4))
    G = D.conj().T @ D
    spectral = math.sqrt((_proven_norm(np, G) + _fro(np, gK * (aD.T @ aD))) * (1 + 2 * U)) * (1 + 2 * U)
    norm = min(spectral, _fro(np, D))
    total = (norm + SAFETY * (d_e + s_e + (1 + z_e) * v_e + z_e)) * (1 + 16 * U) + BLOCK_FLOOR
    return total if math.isfinite(total) else math.inf


def block_errors(blocks):
    """Each block's proven error, with numpy's OpenBLAS held to one thread (verify/certified.py, _OneThread)."""
    import numpy as np
    import certified
    with certified._OneThread():
        return [block_error(np, blk) for blk in blocks]
