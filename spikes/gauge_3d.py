"""Are two 3+1D lattice gauge theories ready to be tasks under the certified bound?

    uv run --frozen --group dev python spikes/gauge_3d.py census
    uv run --frozen --group dev python spikes/gauge_3d.py check-su2 --moments 8000 --vectors 24
    uv run --frozen --group dev python spikes/gauge_3d.py exact
    uv run --frozen --group dev python spikes/gauge_3d.py work --model z2 --order 4 bm4
    uv run --frozen --group dev python spikes/gauge_3d.py tune --model z2 --order 4

For fieldnotes/2026-12-27-gauge-3d-pilot.md. Not trusted code: nothing in verify/ imports it.

SU(2), j_max = 1/2, on the hyperhoneycomb lattice with fixed boundary conditions, as Li and Yao
(arXiv:2610.36608) write it in Pauli operators: the independent plaquette qubits of their Table 1, the link
parities O of their equation (17), the electric term (15), and the magnetic term (18) with the controls (19)
expanded by (20). Plaquettes that are products of others follow (9), (10) and (12); a beta plaquette at z = 0
is its own qubit, as Table 1 says, and elsewhere b(x, y, z) a(x - 1, y, z). The Z side of a derived plaquette
follows the same relation as its X side, as the paper says below (17). A plaquette term is kept when every
independent qubit of its defining product exists; a link of a cell outside the lattice is in j = 0.

Z2 gauge theory with Ising matter, as Borla et al. (arXiv:2612.25299) write it after Gauss's law, their (1):
H = -J_s sum_s A_s - J_p sum_p B_p - sum_links (h_E Z + h_M X), on a periodic Lx x Ly x Lz cubic lattice, or an
open one for the soundness check.

- census:    qubits, terms after merging, weights and lambda_1 t of each instance, and of smaller SU(2) lattices.
- check-su2: the 2 x 3 x 3 SU(2) lattice against the figures the paper reports for it (criterion R).
- exact:     the bound against the exact error on lattices of at most 12 qubits (criterion S).
- work:      units of work of the bound, and the fewest steps for epsilon / 2 and 0.98 epsilon (criterion W).
- tune:      baselines.tune_certified with real gridsynth words, checked again by structure() and certify().
"""

import argparse
import contextlib
import functools
import itertools
import math
import os
import pathlib
import sys
import time
from unittest import mock

import numpy as np

ROOT = pathlib.Path(os.environ.get("SYNTH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
sys.path[:0] = [str(ROOT), str(ROOT / "spikes"), str(ROOT / "verify"), str(ROOT / "baselines")]
from verify import certified  # noqa: E402
import baselines  # noqa: E402
from honeycomb_hubbard import EPS, MAX_TERMS, MAX_WORK, bound_at, distinct_angles, estimated_t, fewest_steps, peak_mb  # noqa: E402

EXPANSION = 4
SU2_G = 0.3
SU2_T = 0.4
Z2 = {"Js": 1.0, "Jp": 0.5, "hE": 0.3, "hM": 0.3}
Z2_T = 1.6
GROUPING = "gauge-groups"


# --- Pauli algebra on bit masks ---

def mul_diag(f, g):
    """Product of two diagonal operators {z mask: coefficient}."""
    out = {}
    for a, ca in f.items():
        for b, cb in g.items():
            out[a ^ b] = out.get(a ^ b, 0) + ca * cb
    return out


def letters(n, x, z, coefficient):
    """X^x Z^z * coefficient, with X and Z commuting, as a Pauli string over n qubits and a real coefficient.

    On a qubit with both, X Z = -i Y; their number m is even, so the product is (-i)^m Y... = (-1)^(m/2) Y...."""
    m = bin(x & z).count("1")
    if m % 2:
        raise ValueError("an X part and a Z part that anticommute")
    c = coefficient * (-1) ** (m // 2)
    s = []
    for q in range(n):
        bx, bz = (x >> q) & 1, (z >> q) & 1
        s.append("Y" if bx and bz else "X" if bx else "Z" if bz else "I")
    return "".join(s), c


# --- SU(2) on the hyperhoneycomb lattice ---

class SU2:
    """The lattice, its loops and its Hamiltonian.

    Every loop is a set of links (alpha, x, y, z), read off equation (17): a link of cell (x, y, z) is flipped by the
    a, b and c plaquettes that (17) lists for it, at any position, and d = a b c, alpha = a b, beta = b a(x - 1) as
    link sets, (9). A link is in the lattice when its cell is; a plaquette is in it when all its links are. The
    qubits are the plaquettes of Table 1, which this checks to lie in the lattice and to span every plaquette in it.
    A plaquette's X side is its decomposition over them, and the parity O of a link is Z on every qubit whose loop
    holds the link, which is what (17) says of a link in the bulk.
    """

    L17 = {1: [("b", 0, 0, 0), ("a", 0, 0, 0), ("b", 0, 1, 0), ("a", 0, 1, 0), ("c", 0, 0, 1), ("c", -1, 0, 1)],
           2: [("b", 0, 0, 0), ("b", 0, 1, 0), ("c", 0, 0, 0), ("c", -1, 0, 1)],
           3: [("a", 0, 0, 0), ("a", 0, 1, 0), ("c", 0, 0, 0), ("c", 0, 0, 1)],
           4: [("b", 0, 1, 0), ("a", 0, 1, 0), ("c", 0, 0, 1), ("c", -1, 0, 1), ("b", 0, 0, 1), ("a", -1, 0, 1)],
           5: [("b", 0, 0, 0), ("a", 0, 0, 0), ("b", 0, 0, 1), ("a", -1, 0, 1)],
           6: [("b", 0, 0, 0), ("a", -1, 0, 0), ("b", 0, 1, 0), ("a", -1, 1, 0), ("c", 0, 0, 0), ("c", -1, 0, 0)]}

    def __init__(self, nx, ny, nz, g=SU2_G):
        self.n_xyz, self.g = (nx, ny, nz), g
        self.links = {(al, x, y, z) for x, y, z in itertools.product(range(nx), range(ny), range(nz))
                      for al in range(1, 7)}
        self.qubits = [(kind, x, y, z) for x, y, z in itertools.product(range(nx), range(ny), range(nz))
                       for kind in "abcB" if self.independent(kind, x, y, z)]  # Figure 11's order
        self.n = len(self.qubits)
        self.plaquettes = [(kind, x, y, z) for x, y, z in itertools.product(range(nx), range(ny), range(nz))
                           for kind in "abcdAB" if self.inside(self.loop(kind, x, y, z))]
        gens = [self.loop(*q) for q in self.qubits]
        if not all(self.inside(gl) for gl in gens):
            raise ValueError("a qubit of Table 1 is not a plaquette of the lattice")
        self.solver = _GF2([_mask(gl, self.link_index) for gl in gens])
        if self.solver.rank != self.n:
            raise ValueError("the qubits of Table 1 are not independent")
        self.xmask = {}
        for p in self.plaquettes:
            m = self.solver.solve(_mask(self.loop(*p), self.link_index))
            if m is None:
                raise ValueError(f"plaquette {p} is not a product of the qubits of Table 1")
            self.xmask[p] = m
        self.omask = {l: 0 for l in self.links}
        for i, gl in enumerate(gens):
            for l in gl:
                self.omask[l] |= 1 << i

    @property
    def link_index(self):
        if not hasattr(self, "_li"):
            self._li = {l: i for i, l in enumerate(sorted(self.links))}
        return self._li

    def independent(self, kind, x, y, z):
        nx, ny, nz = self.n_xyz
        if kind == "a":
            return 0 <= x < nx - 1 and 1 <= y < ny and 1 <= z < nz
        if kind == "b":
            return 0 <= x < nx and 1 <= y < ny and 1 <= z < nz
        if kind == "c":
            return 0 <= x < nx - 1 and y == 0 and 1 <= z < nz
        return 1 <= x < nx and 1 <= y < ny and z == 0  # beta at z = 0

    @staticmethod
    @functools.lru_cache(maxsize=None)
    def loop(kind, x, y, z):
        if kind in "abc":
            out = set()
            for al, entries in SU2.L17.items():
                for k, dx, dy, dz in entries:
                    if k == kind:
                        out.add((al, x - dx, y - dy, z - dz))
            return frozenset(out)
        L = SU2.loop
        if kind == "d":
            return L("a", x, y, z) ^ L("b", x, y, z) ^ L("c", x, y, z)
        if kind == "A":
            return L("a", x, y, z) ^ L("b", x, y, z)
        if kind == "B":
            return L("b", x, y, z) ^ L("a", x - 1, y, z)
        raise ValueError(kind)

    def inside(self, links):
        return len(links) in (10, 12) and all(l in self.links for l in links)

    def link(self, alpha, x, y, z):
        """Z mask of O for a link; 0 (the identity, j = 0) for one outside the lattice."""
        return self.omask.get((alpha, x, y, z), 0)

    CONTROLS = {  # (19): the external links of each loop, as (link, dx, dy, dz)
        "a": [(5, 1, 1, -1), (2, 1, 0, 0), (2, 0, 0, 0), (4, 0, 0, 0), (6, 0, -1, 1), (5, 0, -1, 0), (2, 0, -1, 0),
              (2, 1, -1, 0), (4, 1, -1, -1), (1, 1, 0, -1)],
        "b": [(5, 0, 1, -1), (3, -1, 0, 0), (3, 0, 0, 0), (4, 0, 0, 0), (6, 0, -1, 1), (5, 0, -1, 0), (3, 0, -1, 0),
              (3, -1, -1, 0), (4, 0, -1, -1), (1, 0, 0, -1)],
        "c": [(5, 0, 1, -1), (3, -1, 0, 0), (1, 0, 0, 0), (2, 1, 0, 0), (5, 1, 1, -1), (5, 1, 0, -1), (3, 1, 0, -1),
              (6, 1, 0, -1), (2, 0, 0, -1), (5, 0, 0, -1)],
        "d": [(4, 0, -1, -1), (3, -1, -1, 0), (1, 0, -1, 0), (2, 1, -1, 0), (4, 1, -1, -1), (4, 1, 0, -1),
              (3, 1, 0, -1), (6, 1, 0, -1), (2, 0, 0, -1), (4, 0, 0, -1)],
        "A": [(5, 0, 1, -1), (3, -1, 0, 0), (1, 0, 0, 0), (2, 1, 0, 0), (5, 1, 1, -1), (1, 1, 0, -1), (4, 1, -1, -1),
              (2, 1, -1, 0), (1, 0, -1, 0), (3, -1, -1, 0), (4, 0, -1, -1), (1, 0, 0, -1)],
        "B": [(6, 0, 0, 0), (3, 0, 0, 0), (4, 0, 0, 0), (6, 0, -1, 1), (5, 0, -1, 0), (3, 0, -1, 0), (6, 0, -1, 0),
              (2, -1, -1, 0), (5, -1, -1, 0), (6, -1, -1, 1), (4, -1, 0, 0), (2, -1, 0, 0)],
    }
    WEIGHT = {"a": 1.0, "b": 1.0, "c": 1.0, "d": 1.0, "A": 2.5, "B": 2.5}

    def control(self, kind, x, y, z):
        """(-0.5)^c of the loop, (19) and (20), as {z mask: coefficient}."""
        a, b = 0.5 - 0.5j / math.sqrt(2), 0.5 + 0.5j / math.sqrt(2)
        f = {0: 1.0}
        for alpha, dx, dy, dz in self.CONTROLS[kind]:
            m = self.link(alpha, x + dx, y + dy, z + dz)
            if m:
                f = mul_diag(f, {m: a, 0: b})
            # O = +1 identically: the factor is a + b = 1
        return f

    def terms(self, merge=True):
        """{(x mask, z mask): coefficient}, (15) and (18), identity dropped, not yet as letters."""
        nx, ny, nz = self.n_xyz
        g2 = self.g ** 2
        out = {}

        def add(key, c):
            out[key] = out.get(key, 0) + c
        for x, y, z in itertools.product(range(nx), range(ny), range(nz)):
            for alpha in range(1, 7):  # electric: w * (1 - O) / 2
                m = self.link(alpha, x, y, z)
                if m:
                    w = 27 * g2 / 8 * (2 / 3 if alpha in (2, 3, 4, 5) else 1 / 6)
                    add((0, m), -w / 2)
        for p in self.plaquettes:
            xm = self.xmask[p]
            for zmask, c in self.control(*p).items():
                add((xm, zmask), -self.WEIGHT[p[0]] / (3 * g2) * c)
        return out

    def pauli_terms(self):
        """[[string, real coefficient]] and the largest imaginary part dropped."""
        terms, worst = [], 0.0
        for (xm, zm), c in self.terms().items():
            worst = max(worst, abs(complex(c).imag))
            s, cr = letters(self.n, xm, zm, complex(c).real)
            if abs(cr) > 0:
                terms.append([s, cr])
        return terms, worst


def _mask(links, index):
    return sum(1 << index[l] for l in links)


class _GF2:
    """Gaussian elimination over GF(2): which of the given vectors sum to a target."""

    def __init__(self, vectors):
        self.rows = {}  # pivot bit -> (vector, combination of the inputs)
        for i, v in enumerate(vectors):
            v, comb = self._reduce(v, 1 << i)
            if v:
                self.rows[v.bit_length() - 1] = (v, comb)
        self.rank = len(self.rows)

    def _reduce(self, v, comb):
        for p in sorted(self.rows, reverse=True):
            if v >> p & 1:
                rv, rc = self.rows[p]
                v, comb = v ^ rv, comb ^ rc
        return v, comb

    def solve(self, target):
        v, comb = self._reduce(target, 0)
        return None if v else comb


def su2_qubits(n):
    return 2 * (n - 1) ** 3 + 3 * (n - 1) ** 2


# --- Z2 with Ising matter on a cubic lattice ---

def z2_terms(L, periodic=True, Js=Z2["Js"], Jp=Z2["Jp"], hE=Z2["hE"], hM=Z2["hM"]):
    """[[string, coefficient]] grouped as [stars, plaquettes xy, xz, yz, Z field, X field], and the qubit count.

    Link (x, y, z, d) on qubit 3 * site + d with site = x + Lx (y + Ly z) when periodic; an open lattice keeps only
    the links inside it, numbered in the same order."""
    Lx, Ly, Lz = L
    links = {}
    for z, y, x in itertools.product(range(Lz), range(Ly), range(Lx)):
        for d in range(3):
            step = [x, y, z]
            step[d] += 1
            if not periodic and step[d] >= L[d]:
                continue
            links[(x, y, z, d)] = len(links)
    n = len(links)

    def lk(x, y, z, d):
        v = [x, y, z]
        if periodic:
            v = [v[i] % L[i] for i in range(3)]
        return links.get((*v, d))

    def string(qs, letter):
        qs = [q for q in qs if q is not None]
        s = ["I"] * n
        for q in qs:
            s[q] = "I" if s[q] == letter else letter  # a link met twice (L = 2 periodic) cancels
        return "".join(s)
    stars, plaq = [], [[], [], []]
    for z, y, x in itertools.product(range(Lz), range(Ly), range(Lx)):
        qs = []
        for d in range(3):
            back = [x, y, z]
            back[d] -= 1
            qs += [lk(x, y, z, d), lk(*back, d)] if periodic or back[d] >= 0 else [lk(x, y, z, d)]
        s = string(qs, "Z")
        if s.count("Z"):
            stars.append([s, -Js])
        for k, (d1, d2) in enumerate([(0, 1), (0, 2), (1, 2)]):
            e1, e2 = [x, y, z], [x, y, z]
            e1[d1] += 1
            e2[d2] += 1
            q = [lk(x, y, z, d1), lk(*e1, d2), lk(*e2, d1), lk(x, y, z, d2)]
            if None in q:
                continue
            s = string(q, "X")
            if s.count("X"):
                plaq[k].append([s, -Jp])
    fz = [[string([q], "Z"), -hE] for q in range(n)]
    fx = [[string([q], "X"), -hM] for q in range(n)]
    return [stars, *plaq, fz, fx], n


def z2_groups(groups):
    """Commuting groups for a product formula: stars with the Z field, plaquettes with the X field."""
    stars, pxy, pxz, pyz, fz, fx = groups
    return [stars + fz, pxy + pxz + pyz + fx]


# --- tasks in memory, in the shape of the bound task files ---

def task_of(terms, n, t, name):
    return {"id": f"lattice-evolution.{name}-{n}q-t{t:g}-eps1e-3", "model": name, "target_qubits": n,
            "system_qubits": n, "controlled": False, "check": "bound", "max_ancillas": 0, "max_terms": MAX_TERMS,
            "max_work": MAX_WORK, "t": t, "epsilon": EPS, "terms": terms,
            "lambda1_t": round(t * math.fsum(abs(c) for _, c in terms), 7)}


def z2_task(L=(4, 4, 2), periodic=True, t=Z2_T):
    groups, n = z2_terms(L, periodic)
    tk = task_of([term for g in groups for term in g], n, t, "z2-gauge-matter-" + "x".join(map(str, L)))
    tk["groups"] = [[p for p, _ in g] for g in z2_groups(groups)]
    return tk


def su2_task(nxyz=(4, 4, 4), t=SU2_T):
    lat = SU2(*nxyz)
    terms, _ = lat.pauli_terms()
    return task_of(terms, lat.n, t, "su2-hyperhoneycomb-" + "x".join(map(str, nxyz)))


def weights(terms):
    w = {}
    for p, _ in terms:
        k = len(p) - p.count("I")
        w[k] = w.get(k, 0) + 1
    return dict(sorted(w.items()))


# --- census ---

def census(sizes):
    for nxyz in sizes:
        t0 = time.perf_counter()
        lat = SU2(*nxyz)
        raw = lat.terms()
        terms, worst = lat.pauli_terms()
        electric = sum(1 for (xm, _), _ in raw.items() if xm == 0)
        lam = math.fsum(abs(c) for _, c in terms)
        print(f"SU(2) {'x'.join(map(str, nxyz))}: {lat.n} qubits (formula (14) at n = nx: "
              f"{su2_qubits(nxyz[0]) if len(set(nxyz)) == 1 else '-'}), {len(terms)} terms ({electric} diagonal), "
              f"largest imaginary part dropped {worst:.1e}, lambda_1 {lam:.4f}, lambda_1 t at t = {SU2_T}: "
              f"{lam * SU2_T:.4f}, weights {weights(terms)}, {time.perf_counter() - t0:.1f} s, peak {peak_mb():.0f} MB",
              flush=True)
    tk = z2_task()
    print(f"Z2 4x4x2 periodic: {tk['target_qubits']} qubits, {len(tk['terms'])} terms, weights {weights(tk['terms'])}, "
          f"lambda_1 t {tk['lambda1_t']}, groups of {[len(g) for g in tk['groups']]}", flush=True)


# --- R: the 2 x 3 x 3 lattice against the paper ---

def sparse_h(terms, n):
    """H as a scipy sparse matrix, bit q of a basis index for qubit q."""
    from scipy import sparse
    by_x = {}
    for p, c in terms:
        x = sum(1 << q for q, ch in enumerate(p) if ch in "XY")
        z = sum(1 << q for q, ch in enumerate(p) if ch in "ZY")
        by_x.setdefault(x, []).append((z, c * 1j ** bin(x & z).count("1")))
    d = 1 << n
    s = np.arange(d)
    rows, cols, vals = [], [], []
    for x, zs in by_x.items():
        coeffs = np.zeros(d, dtype=complex)
        for z, c in zs:
            coeffs[z] += c
        diag = fwht(coeffs)  # sum_z c_z (-1)^{z.s}
        rows.append(s ^ x)
        cols.append(s)
        vals.append(diag)
    H = sparse.csr_matrix((np.concatenate(vals), (np.concatenate(rows), np.concatenate(cols))), shape=(d, d))
    H.sum_duplicates()
    if abs(H - H.getH()).max() > 1e-9:
        raise ValueError("H is not Hermitian")
    return H


def fwht(a):
    a = a.copy()
    h = 1
    while h < len(a):
        a = a.reshape(-1, 2, h)
        a = np.concatenate([a[:, 0] + a[:, 1], a[:, 0] - a[:, 1]], axis=1).reshape(-1)
        h *= 2
    return a


def kpm_counts(H, lo, hi, moments, vectors, seed=2026):
    """Kernel polynomial estimate of the integrated density of states, Jackson kernel: a function N(E)."""
    d = H.shape[0]
    centre, half = (hi + lo) / 2, (hi - lo) / 2 * 1.01
    rng = np.random.default_rng(seed)
    V = rng.choice([-1.0, 1.0], size=(d, vectors))
    Hr = H.real.tocsr() if abs(H.imag).max() < 1e-12 else None
    if Hr is None:
        raise ValueError("expected a real H")
    A = lambda v: (Hr @ v - centre * v) / half  # noqa: E731
    mu = np.zeros(moments)
    v0, v1 = V, A(V)
    mu[0] = np.sum(V * v0) / (d * vectors)
    mu[1] = np.sum(V * v1) / (d * vectors)
    for m in range(2, moments):
        v0, v1 = v1, 2 * A(v1) - v0
        mu[m] = np.sum(V * v1) / (d * vectors)
    M = moments
    k = np.arange(M)
    g = ((M - k + 1) * np.cos(np.pi * k / (M + 1)) + np.sin(np.pi * k / (M + 1)) / np.tan(np.pi / (M + 1))) / (M + 1)
    c = mu * g

    def N(E):
        th = np.arccos(np.clip((E - centre) / half, -1, 1))
        # integral of the Chebyshev series of the density from -1 to x: (pi - th) c0 / pi - sum 2 c_m sin(m th) / (m pi)
        mm = k[1:]
        return d * ((np.pi - th) * c[0] - 2 * np.sum(c[1:] * np.sin(mm * th) / mm)) / np.pi
    return N


def check_su2(moments, vectors):
    from scipy.sparse.linalg import eigsh
    for nxyz, want in (((3, 3, 3), 28), ((4, 4, 4), 81)):
        print(f"qubits {'x'.join(map(str, nxyz))}: Table 1 gives {SU2(*nxyz).n}, formula (14) {su2_qubits(nxyz[0])}, "
              f"paper {want}", flush=True)
    lat = SU2(2, 3, 3)
    terms, worst = lat.pauli_terms()
    print(f"2x3x3: {lat.n} qubits, {len(terms)} terms, largest imaginary part dropped {worst:.1e}", flush=True)
    t0 = time.perf_counter()
    H = sparse_h(terms, lat.n)
    print(f"  sparse H: {H.nnz:,} nonzeros, {time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB", flush=True)
    Hr = H.real.tocsr()
    lo = eigsh(Hr, k=1, which="SA", return_eigenvectors=False, tol=1e-10)[0]
    hi = eigsh(Hr, k=1, which="LA", return_eigenvectors=False, tol=1e-10)[0]
    print(f"  spectrum [{lo:.4f}, {hi:.4f}], width {hi - lo:.4f} (paper: 80 bins of 1.58 = 126.4); "
          f"Tr H / d = {Hr.diagonal().sum() / Hr.shape[0]:.4f}", flush=True)
    t0 = time.perf_counter()
    N = kpm_counts(H, lo, hi, moments, vectors)
    d = H.shape[0]
    grid = np.linspace(lo, hi, 200001)
    Ng = np.array([N(e) for e in grid]) if False else None
    # quantiles by bisection on N
    def quantile(f):
        a, b = lo, hi
        for _ in range(60):
            m = (a + b) / 2
            a, b = (m, b) if N(m) < f * d else (a, m)
        return (a + b) / 2
    q40, q60 = quantile(0.4), quantile(0.6)
    count = N(6.0) - N(5.7)
    print(f"  KPM ({moments} moments, {vectors} vectors, {time.perf_counter() - t0:.0f} s): energies at 40% and 60% "
          f"{q40:.3f}, {q60:.3f} (paper [2.63, 9.09]); eigenvalues in [5.7, 6]: {count:.0f} (paper 615); "
          f"N(lo) {N(lo):.1f}, N(hi) {N(hi):.1f} of {d}", flush=True)
    del grid, Ng


# --- grouping for the bound ---

def su2_groups(tk):
    """Greedy commuting groups in file order: diagonal terms first, then each X mask's terms together."""
    diag = [(p, c) for p, c in tk["terms"] if set(p) <= {"I", "Z"}]
    by_x = {}
    for p, c in tk["terms"]:
        if set(p) <= {"I", "Z"}:
            continue
        key = "".join("X" if ch in "XY" else "I" for ch in p)
        by_x.setdefault(key, []).append((p, c))
    groups = [diag]
    for key, ts in by_x.items():  # colour X masks greedily into groups whose terms all commute
        for g in groups[1:]:
            if all(baselines._commute(a, b) for a, _ in ts for b, _ in g):
                g.extend(ts)
                break
        else:
            groups.append(list(ts))
    return groups


_split = baselines.split_terms


@contextlib.contextmanager
def patched(tk, expansion=EXPANSION, perm=None):
    def groups_of(terms):
        if "groups" in tk:
            where = {p: k for k, g in enumerate(tk["groups"]) for p in g}
            out = [[] for _ in tk["groups"]]
            for p, c in terms:
                out[where[p]].append((p, c))
            return [g for g in out if g]
        return su2_groups(dict(tk, terms=terms))

    def split_terms(terms, grouping):
        return groups_of(terms) if grouping == GROUPING else _split(terms, grouping)

    def certified_groups(task, grouping, middle):
        groups = split_terms([(p, float(c)) for p, c in task["terms"] if set(p) != {"I"}], grouping)
        return [groups[k] for k in perm]
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(baselines, "split_terms", split_terms))
        stack.enter_context(mock.patch.object(baselines, "CERTIFIED_EXPANSION", expansion))
        if perm is not None:
            stack.enter_context(mock.patch.object(baselines, "certified_groups", certified_groups))
        yield


def unit_rows(tk, order, middle, expansion, cap, perm=None):
    with patched(tk, expansion, perm):
        unit = baselines.certified_formula(tk, None, order=order, grouping=GROUPING, middle=middle, steps=1,
                                           precision=None)
    work = certified._Work(cap)
    rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                  certified.hamiltonian(tk), expansion, work)
    return unit, rows, work.done


def measure(tk, order, middle, expansion, cap, perm=None):
    t0 = time.perf_counter()
    label = f"{tk['id']} {order} middle {middle} perm {perm} expansion {expansion}"
    try:
        unit, rows, done = unit_rows(tk, order, middle, expansion, cap, perm)
    except certified.WorkCap:
        print(f"{label}: over {cap:,} units after {time.perf_counter() - t0:.0f} s", flush=True)
        return None
    r_half, r_full = fewest_steps(rows, EPS / 2), fewest_steps(rows, 0.98 * EPS)
    print(f"{label}: {len(unit.factors)} factors, {unit.terms()} rotations a step, work {done:,} "
          f"({done / MAX_WORK:.1%} of the cap), {time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB; "
          f"steps for bound <= eps/2: {r_half} (T estimate {estimated_t(r_half * unit.terms()):.3g}), "
          f"<= 0.98 eps: {r_full}; rows {[f'{r:.3g}' for r in rows]}", flush=True)
    return done, r_half, r_full


def model_task(model):
    return z2_task() if model == "z2" else su2_task()


def work(model, orders, middles, expansion, cap, perms):
    tk = model_task(model)
    print(f"{tk['id']}: {len(tk['terms'])} terms, lambda_1 t = {tk['lambda1_t']}", flush=True)
    for order in orders:
        for middle in middles if not perms else ():
            measure(tk, order, middle, expansion, cap)
        for perm in perms:
            measure(tk, order, 0, expansion, cap, perm)


def report(tk, formula, recipe, seconds):
    formula = certified.parse(certified.dumps(tk["id"], formula), "the tuned formula")["formula"]
    certified.structure(formula, tk)
    res = certified.resources(formula, tk["target_qubits"])
    head = (f"  {recipe['order']} middle {recipe['middle']}: steps {res['steps']}, precision "
            f"{recipe['rotation_precision']:.3e}, factors {res['factors']}, T {res['t_count']:,}, T-depth "
            f"{res['t_depth']:,}, rotations {res['rotations']:,}, distinct angles a step {distinct_angles(formula)}")
    try:
        cert = certified.certify(formula, tk)
    except certified.WorkCap:
        print(f"{head}, certify: over the cap of {tk['max_work']:,}; {seconds:.0f} s", flush=True)
        return
    print(f"{head}, certified {cert['certified_error']:.4e} (formula {cert['formula_bound']:.3e}, words "
          f"{cert['word_error']:.3e}), work {cert['work']:,} ({cert['work'] / MAX_WORK:.1%} of the cap), passed "
          f"{cert['certified_error'] <= 0.98 * EPS}; one step {100 / res['steps']:.2f}% of T; {seconds:.0f} s",
          flush=True)


def tune(model, orders, expansion, cap):
    tk = model_task(model)
    for order in orders:
        print(f"{tk['id']}: {len(tk['terms'])} terms, expansion {expansion}, formula {order}", flush=True)
        t0 = time.perf_counter()
        with patched(tk, expansion):
            best = baselines.tune_certified(dict(tk, max_work=cap), order, GROUPING, log=lambda m: print(m, flush=True))
        if not best:
            print("  no formula found", flush=True)
            continue
        report(tk, *best, time.perf_counter() - t0)


# --- S: the bound against the exact error on small lattices ---

def exact(orders, steps_list, expansion):
    from scipy.linalg import expm
    small = [("z2 open 2x2x2", z2_task((2, 2, 2), periodic=False, t=Z2_T)),
             ("su2 2x2x3", su2_task((2, 2, 3), t=SU2_T)), ("su2 3x2x2", su2_task((3, 2, 2), t=SU2_T))]
    for name, tk in small:
        n = tk["target_qubits"]
        H = sparse_h(tk["terms"], n).toarray()
        U = expm(-1j * H * tk["t"])
        print(f"{name}: {n} qubits, {len(tk['terms'])} terms, lambda_1 t {tk['lambda1_t']}", flush=True)
        for order in orders:
            with patched(tk, expansion):
                unit = baselines.certified_formula(tk, None, order=order, grouping=GROUPING, middle=1, steps=1,
                                                   precision=None)
            work = certified._Work(10 ** 10)
            rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                          certified.hamiltonian(tk), expansion, work)
            for r in steps_list:
                S = np.eye(2 ** n, dtype=complex)
                for f in unit.factors:  # factors of one step at the whole time, divided by r; the terms commute
                    for x, z, c, _ in f:
                        P = sparse_h([[_string(n, x, z), 1.0]], n)
                        S = math.cos(c / r) * S - 1j * math.sin(c / r) * (P @ S)
                step = np.linalg.matrix_power(S, r)
                err = phase_distance(step, U)
                b = bound_at(rows, r)
                print(f"  {order} r = {r}: exact {err:.3e}, bound {b:.3e}, ratio {b / err if err else float('inf'):.1f}, "
                      f"{'ok' if b >= err else 'VIOLATION'}", flush=True)


def _string(n, x, z):
    return "".join("Y" if (x >> q) & 1 and (z >> q) & 1 else "X" if (x >> q) & 1 else "Z" if (z >> q) & 1 else "I"
                   for q in range(n))


def phase_distance(A, B):
    """min over phases of the spectral norm of A - e^{i phi} B."""
    W = B.conj().T @ A
    ev = np.linalg.eigvals(W)
    ang = np.angle(ev)
    best = math.inf
    for phi in np.concatenate([ang, ang + 1e-9]):
        best = min(best, np.max(np.abs(ev - np.exp(1j * phi))))
    # the optimum lies between eigenphases; a fine scan of the arc between the extremes
    for phi in np.linspace(-math.pi, math.pi, 20001):
        best = min(best, np.max(np.abs(ev - np.exp(1j * phi))))
    return float(best)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["census", "check-su2", "exact", "work", "tune"])
    ap.add_argument("--model", choices=["z2", "su2"], default="z2")
    ap.add_argument("--order", nargs="+", default=["4"])
    ap.add_argument("--middle", type=int, nargs="+", default=[1])
    ap.add_argument("--perm", nargs="+", default=[])
    ap.add_argument("--expansion", type=int, default=EXPANSION)
    ap.add_argument("--cap", type=int, default=4 * MAX_WORK)
    ap.add_argument("--moments", type=int, default=2000)
    ap.add_argument("--vectors", type=int, default=8)
    ap.add_argument("--steps", type=int, nargs="+", default=[1, 2, 4, 8])
    ap.add_argument("--sizes", nargs="+", default=["2x3x3", "3x3x3", "4x4x4"])
    a = ap.parse_args()
    orders = [int(o) if o.isdigit() else o for o in a.order]
    if a.command == "census":
        census([tuple(int(v) for v in s.split("x")) for s in a.sizes])
    elif a.command == "check-su2":
        check_su2(a.moments, a.vectors)
    elif a.command == "exact":
        exact(orders, a.steps, a.expansion)
    elif a.command == "work":
        work(a.model, orders, a.middle, a.expansion, a.cap, [[int(c) for c in p] for p in a.perm])
    else:
        tune(a.model, orders, a.expansion, a.cap)


if __name__ == "__main__":
    main()
