"""Magnesium-24 with USDB as a block-encoding task: the instance, its checks and cost estimates.

    python spikes/nuclear_shell_be.py USDB_MSNT census     1-norms by M-block, against Table 3 of arXiv:2607.21563
    python spikes/nuclear_shell_be.py USDB_MSNT spectrum   lowest levels of Z = N = 4 at M = 0, 1, 2, 4
    python spikes/nuclear_shell_be.py USDB_MSNT pauli      Jordan-Wigner terms, the Pauli 1-norm and cost estimates

For fieldnotes/2026-12-27-nuclear-shell-block-encoding-pilot.md. Not trusted code: nothing in verify/ imports it.
USDB_MSNT is the m-scheme file github.com/SotaYoshida/nuqulib @ b60375c, `tests/interaction_file/usdb.msnt` (MIT
licence), not committed here; its SHA-256 is checked. Modes 0-11 are protons and 12-23 neutrons, in the file's order,
and Jordan-Wigner puts mode k on qubit k.

    H = sum_p e_p n_p + s sum_{(ab) <= (cd)} V_abcd (a+_a a+_b a_d a_c + h.c. off the diagonal),  s = (18/24)^0.3
"""

import collections
import hashlib
import itertools
import math
import sys

import numpy as np
from scipy.sparse import csr_matrix
from scipy.sparse.linalg import LinearOperator, eigsh

SHA256 = "8b880547df3374c95e76693e93d7cb553836e4518647f9fc0adc84e0c3ada27e"
A, Z, N = 24, 4, 4
SCALE = (18 / A) ** 0.3
TABLE3 = {0: (462.37, 592), 1: (339.17, 453), 2: (211.51, 261), 3: (90.72, 73), 4: (29.23, 16), 5: (3.96, 1)}
ONE_BODY_PAPER = 76.83
DELTA_E = 0.01  # MeV, the paper's target error


def load(path):
    raw = open(path, "rb").read()
    rows = [line.split() for line in raw.decode().splitlines() if line.strip() and not line.startswith("!")]
    spe = {int(r[0]) - 1: (int(r[5]), float(r[6])) for r in rows if len(r) == 7}  # mode: (2m, e)
    tb = [(int(a) - 1, int(b) - 1, int(c) - 1, int(d) - 1, float(v)) for a, b, c, d, _, v in (r for r in rows if len(r) == 6)]
    sha = hashlib.sha256(raw).hexdigest()
    assert sha == SHA256, f"not the pinned file: {sha}"
    return sha, spe, tb


def census(spe, tb):
    print(f"modes {len(spe)}, listed two-body elements {len(tb)}, nonzero {sum(1 for t in tb if t[4] != 0)}")
    print(f"one-body 1-norm sum |e_p| = {sum(abs(e) for _, e in spe.values()):.4f} (paper {ONE_BODY_PAPER})")
    by = collections.defaultdict(lambda: [0.0, 0])
    for a, b, c, d, v in tb:
        if v:
            M = (spe[a][0] + spe[b][0]) // 2
            by[M][0] += abs(v) * SCALE
            by[M][1] += 1
    print("M   file: sum|V| s, count      paper (per sign): sum, count")
    for M in sorted(by):
        p = TABLE3.get(abs(M))
        print(f"{M:+d}  {by[M][0]:9.3f} {by[M][1]:5d}      {p[0]:8.2f} {p[1]:5d}" if p else f"{M:+d} {by[M]}")
    total = sum(x[0] for x in by.values())
    print(f"two-body sum s|V| over the file's (ab)<=(cd): {total:.3f}; paper's Table 3, both signs: "
          f"{TABLE3[0][0] + 2 * sum(TABLE3[m][0] for m in range(1, 6)):.2f}")
    print(f"fermionic 1-norm, the paper's formula sum|e|/2 + sum|V|: "
          f"{sum(abs(e) for _, e in spe.values()) / 2 + total:.3f} MeV")


# ---- many-body: protons and neutrons as separate determinant spaces of 12 modes each

def dets(nmodes, k):
    return [sum(1 << i for i in c) for c in itertools.combinations(range(nmodes), k)]


def annihilate(state, i):
    if not state >> i & 1:
        return None, 0
    return state ^ (1 << i), (-1) ** bin(state & ((1 << i) - 1)).count("1")


def create(state, i):
    if state >> i & 1:
        return None, 0
    return state | (1 << i), (-1) ** bin(state & ((1 << i) - 1)).count("1")


def apply_word(state, word):
    """word: [(op, mode)] applied right to left, op 'c' create or 'a' annihilate."""
    sign = 1
    for op, i in reversed(word):
        state, s = (create if op == "c" else annihilate)(state, i)
        if state is None:
            return None, 0
        sign *= s
    return state, sign


def species_ops(basis, local):
    index = {s: j for j, s in enumerate(basis)}
    def matrix(terms):
        rows, cols, vals = [], [], []
        for coef, word in terms:
            for j, s in enumerate(basis):
                t, sg = apply_word(s, word)
                if t is not None:
                    rows.append(index[t]); cols.append(j); vals.append(sg * coef)
        return csr_matrix((vals, (rows, cols)), shape=(len(basis), len(basis)))
    return matrix


def hamiltonian_parts(spe, tb):
    bp, bn = dets(12, Z), dets(12, N)
    mp, mn = species_ops(bp, 0), species_ops(bn, 12)
    terms = {"p": [], "n": []}
    for q, (m2, e) in spe.items():
        terms["p" if q < 12 else "n"].append((e, [("c", q % 12), ("a", q % 12)]))
    pn = collections.defaultdict(float)  # (a, c, b, d) -> coefficient of (a+_a a_c)(a+_b a_d)
    for a, b, c, d, v in tb:
        if not v:
            continue
        v *= SCALE
        pairs = [((a, b), (c, d))] + ([((c, d), (a, b))] if (a, b) != (c, d) else [])
        for (x, y), (z, w) in pairs:
            if y < 12:
                terms["p"].append((v, [("c", x), ("c", y), ("a", w), ("a", z)]))
            elif x >= 12:
                terms["n"].append((v, [("c", x - 12), ("c", y - 12), ("a", w - 12), ("a", z - 12)]))
            else:  # x, z protons, y, w neutrons: a+_x a+_y a_w a_z = (a+_x a_z)(a+_y a_w)
                pn[(x, z, y - 12, w - 12)] += v
    Hp, Hn = mp(terms["p"]), mn(terms["n"])
    Op = {(x, z): mp([(1.0, [("c", x), ("a", z)])]) for x in range(12) for z in range(12)}
    W = collections.defaultdict(lambda: csr_matrix((len(bn), len(bn))))
    for (x, z, y, w), v in pn.items():
        W[(x, z)] = W[(x, z)] + v * mn([(1.0, [("c", y), ("a", w)])])
    Mp = np.array([sum(spe[i][0] for i in range(12) if s >> i & 1) for s in bp]) // 2
    Mn = np.array([sum(spe[12 + i][0] for i in range(12) if s >> i & 1) for s in bn]) // 2
    return Hp, Hn, Op, dict(W), Mp, Mn


def spectrum(spe, tb):
    Hp, Hn, Op, W, Mp, Mn = hamiltonian_parts(spe, tb)
    n_p, n_n = Hp.shape[0], Hn.shape[0]
    lows = {}
    for M in (0, 1, 2, 4):
        mask = (Mp[:, None] + Mn[None, :]) == M
        def mv(v, mask=mask):
            X = v.reshape(n_p, n_n) * mask
            Y = Hp @ X + (Hn @ X.T).T
            for key, Wk in W.items():
                Y = Y + Op[key] @ (Wk @ X.T).T
            return (Y * mask).ravel()
        dim = int(mask.sum())
        op = LinearOperator((n_p * n_n, n_p * n_n), matvec=mv, dtype=float)
        rng = np.random.default_rng(1)
        v0 = (rng.standard_normal((n_p, n_n)) * mask).ravel()
        vals = eigsh(op, k=3, which="SA", v0=v0, tol=1e-9, return_eigenvectors=False)
        lows[M] = sorted(vals)
        print(f"M = {M}: dimension {dim}, lowest {', '.join(f'{x:.4f}' for x in lows[M])} MeV", flush=True)
    g = lows[0][0]
    print(f"ground {g:.4f}; lowest M=1 {lows[1][0] - g:+.4f}; lowest M=2 {lows[2][0] - g:.4f} (2+ measured 1.369); "
          f"lowest M=4 {lows[4][0] - g:.4f} (4+ measured 4.123) MeV above the ground state")


# ---- Jordan-Wigner Pauli terms: a Pauli string is (x mask, z mask), with a complex coefficient

def jw(op, i):
    """a+_i or a_i as {(x, z): coef}: Z_0...Z_{i-1} (X -/+ iY)/2, with Y = i X Z."""
    zs = (1 << i) - 1
    y = -1j if op == "c" else 1j  # (X - iY)/2 for a creation operator
    # X_i -> (x=1, z=0); Y_i = i X_i Z_i -> (x=1, z=1) with phase i
    return {(1 << i, zs): 0.5, (1 << i, zs | (1 << i)): 0.5 * y * 1j}


def pmul(p, q):
    """(x1, z1) (x2, z2) with X^x Z^z ordering: phase (-1)^{popcount(z1 & x2)}."""
    (x1, z1), (x2, z2) = p, q
    return (x1 ^ x2, z1 ^ z2), (-1) ** bin(z1 & x2).count("1")


def word_paulis(word):
    out = {(0, 0): 1.0}
    for op, i in word:
        new = collections.defaultdict(complex)
        for p, c in out.items():
            for q, d in jw(op, i).items():
                r, s = pmul(p, q)
                new[r] += c * d * s
        out = new
    return out


def pauli(spe, tb):
    H = collections.defaultdict(complex)
    for q, (_, e) in spe.items():
        for p, c in word_paulis([("c", q), ("a", q)]).items():
            H[p] += e * c
    for a, b, c, d, v in tb:
        if not v:
            continue
        v *= SCALE
        words = [[("c", a), ("c", b), ("a", d), ("a", c)]]
        if (a, b) != (c, d):
            words.append([("c", c), ("c", d), ("a", b), ("a", a)])
        for w in words:
            for p, cf in word_paulis(w).items():
                H[p] += v * cf
    H = {p: c for p, c in H.items() if abs(c) > 1e-12}
    assert max(abs(c.imag) for c in H.values()) < 1e-10, "H is not real in the Pauli basis"
    ident = H.pop((0, 0), 0).real
    L = len(H)
    lam = sum(abs(c) for c in H.values())
    weights = [bin(x | z).count("1") for x, z in H]
    print(f"Pauli terms {L} besides the identity ({ident:.4f}); Pauli 1-norm alpha_P = {lam:.3f} MeV; "
          f"weight max {max(weights)}, median {sorted(weights)[L // 2]}")
    return L, lam, weights


def estimates(L, lam, weights, spe, tb):
    """alpha x T per use. Unitary uncomputation throughout (no measurement), T per Toffoli or AND = 4 each way."""
    mu = math.ceil(math.log2(lam / 0.01 * 2))  # keep bits for alias sampling, rounding error under ~delta/2
    bits = math.ceil(math.log2(L))
    select = 4 * (L - 1)                     # unary iteration over L controlled Paulis (Babbush et al. 2018)
    qrom = 4 * (L - 1)                       # alias-sampling QROM, out (alt index + keep value) via unary iteration
    prep = qrom + 8 * mu + 8 * bits          # plus the keep comparison and the uniform superposition, rough
    unprep = prep                            # without measurement the unprepare costs as much again
    T = select + prep + unprep
    print(f"Pauli LCU: L = {L}, mu = {mu}: T per use ~ {T:,} (SELECT {select:,}, PREPARE {prep:,} twice); "
          f"alpha x T = {lam * T:.3e} MeV")
    # the paper: walk steps for QPE at Delta E, ~ pi lambda / (2 Delta E); Toffolis per step = total / steps
    for label, tof in (("whole H, Table 1(a) best", 1.07e9), ("M-blocks, all, Table 1(a)", 9.52e8)):
        for x in (0.5, 0.9):
            aT = tof * 4 * 2 * DELTA_E * math.sqrt(x) / math.pi
            print(f"paper {label}, x = {x}: alpha x T per use ~ {aT:.3e} MeV at 4 T a Toffoli; "
                  f"x2 for unitary uncomputation {2 * aT:.3e}; ratio Pauli / paper {lam * T / (2 * aT):.2f}")
    # a fermionic-operator LCU of the paper's kind: d one- and two-body elements, SELECT of O(N) per term
    d = len(spe) + sum(1 for t in tb if t[4])
    lam_f = sum(abs(e) for _, e in spe.values()) / 2 + sum(abs(t[4]) * SCALE for t in tb if t[4])
    n = 24
    T_f = 4 * (d - 1) * 2 + 4 * 4 * n * 2 + 8 * mu  # QROM out and back, four SwapUps of N Toffolis each way, keep test
    print(f"fermionic LCU: d = {d}, lambda_F = {lam_f:.3f}: T per use ~ {T_f:,}; alpha x T = {lam_f * T_f:.3e} MeV; "
          f"Pauli / fermionic = {lam * T / (lam_f * T_f):.2f}")
    # operations in the track's gate-list grammar, where AND and AND_UNC are one operation each. Per leaf of a
    # unary iteration: AND, AND_UNC and two CNOTs, plus the payload: a controlled Pauli of weight w (one controlled
    # gate a qubit, S and Sdg around each Y), or a QROM word, half its bits set on average.
    y_extra = 0  # bounded below by 0: Y letters add up to two S gates each, ignored here
    sel_ops = sum(w + 4 for w in weights) + y_extra
    word = bits + mu + 1
    prep_ops = L * (4 + word / 2) + 20 * (mu + bits)
    print(f"operations, Pauli LCU: SELECT ~{sel_ops:,.0f}, PREPARE ~{prep_ops:,.0f} each way, total "
          f"~{sel_ops + 2 * prep_ops:,.0f} against the grammar's 1,000,000")
    word_f = 4 * math.ceil(math.log2(12)) + 2 + mu + 1
    f_ops = 2 * d * (4 + word_f / 2) + 2 * 4 * 24 * 4 + 20 * mu
    print(f"operations, fermionic LCU: ~{f_ops:,.0f}; qubits ~{24 + 2 * (4 * 4 + 2) + 2 * mu + 4 * 4 + 4}")


def main():
    path, cmd = sys.argv[1], sys.argv[2]
    sha, spe, tb = load(path)
    print(f"file SHA-256 {sha}")
    if cmd == "census":
        census(spe, tb)
    elif cmd == "spectrum":
        spectrum(spe, tb)
    elif cmd == "pauli":
        L, lam, weights = pauli(spe, tb)
        estimates(L, lam, weights, spe, tb)


if __name__ == "__main__":
    main()
