"""Criteria S and R of fieldnotes/2026-12-30-syk-dot-chain-36q-order2.md: the bound expanded to order 2 against the
exact error on chains of 2 spin-SYK dots.

    uv run --frozen --group dev python spikes/syk_dots_order2.py sound --p 4 5 6
    uv run --frozen --group dev python spikes/syk_dots_order2.py rank --p 6 --grouping halves --order 2 4 bm4

sound: the order-2 bound and the exact error at 1, 2, 4 and 8 steps, for both groupings.
rank:  the fewest steps that reach epsilon / 2 by the exact error and by the order-2 bound, and the rotations they
       take (steps times rotations a step).

The instance, the groupings and the formulas are those of spikes/syk_dots.py. The exact error is the operator norm
of S^r - e^{-iHt}, with S built densely rotation by rotation, as syk_dots.exact_error does up to 10 qubits; here the
dense route is used up to 12 qubits, with the norm taken by ARPACK (scipy's svds) above 10. Not trusted code.
"""

import argparse
import itertools
import math
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "spikes"), str(ROOT / "verify"), str(ROOT / "baselines")]
import syk_dots as sd  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402
from honeycomb_hubbard import EPS, bound_at, fewest_steps  # noqa: E402

EXPANSION = 2
SOUND_STEPS = (1, 2, 4, 8)
ORDER_OF = {2: 2, 4: 4, "bm4": 4}


class Exact:
    """The exact error of one formula on one small chain, for any number of steps, memoized."""

    def __init__(self, tk, grouping, order):
        self.tk, self.grouping, self.order = tk, grouping, order
        n = tk["target_qubits"]
        self.n, self.idx = n, np.arange(1 << n)
        w, V = np.linalg.eigh(hamiltonian_matrix(n, [(s, float(c)) for s, c in tk["terms"]]))
        self.w, self.V = w, V
        self.memo = {}

    def unit(self, steps):
        with sd.patched(self.tk, self.grouping):
            return sd.baselines.certified_formula(self.tk, None, order=self.order, grouping=self.grouping, middle=0,
                                                  steps=steps, precision=None)

    def __call__(self, steps):
        if steps not in self.memo:
            S = np.eye(1 << self.n, dtype=complex)
            for factor in self.unit(steps).factors:
                for x, z, c, _ in factor:
                    S = sd._apply_rotation(S, x, z, c, self.n, self.idx)
            D = np.linalg.matrix_power(S, steps) - (self.V * np.exp(-1j * self.tk["t"] * self.w)) @ self.V.conj().T
            del S
            if self.n > 10:
                from scipy.sparse.linalg import svds
                self.memo[steps] = float(svds(D, k=1, tol=1e-10, return_singular_vectors=False, random_state=0)[0])
            else:
                self.memo[steps] = float(np.linalg.norm(D, 2))
        return self.memo[steps]


def fewest_exact(ex, target, k):
    """The fewest steps r with exact error <= target, assuming the error falls past its first step below target.
    Each guess scales the last error by r^-k, the formula's order; the answer is checked at r and r - 1."""
    r = 1
    while True:
        e = ex(r)
        if e > target:
            r = max(r + 1, math.ceil(r * (e / target) ** (1 / k)))
            continue
        while r > 1 and ex(r - 1) <= target:
            r -= 1
        return r


def bound_rows(tk, grouping, order):
    unit, rows, done = sd.unit_rows(tk, order, grouping, expansion=EXPANSION, cap=10 ** 12, windows=False)
    return unit, rows, done


def sound(sizes, t):
    for p in sizes:
        tk = sd.task(p, 2, t)
        for g, order in itertools.product(sd.GROUPINGS, (2, 4, "bm4")):
            t0 = time.perf_counter()
            _, rows, _ = bound_rows(tk, g, order)
            ex = Exact(tk, g, order)
            for r in SOUND_STEPS:
                err, b = ex(r), bound_at(rows, r)
                print(f"S p={p} q=2 ({2 * p}q) {g} order {order} expansion {EXPANSION} steps {r}: exact {err:.4e}, "
                      f"bound {b:.4e}, ratio {b / err:.3g} {'ok' if b >= err else 'VIOLATION'}", flush=True)
            print(f"  ({time.perf_counter() - t0:.0f} s)", flush=True)


def rank(sizes, t, groupings, orders):
    target = EPS / 2
    for p, g, order in itertools.product(sizes, groupings, orders):
        tk = sd.task(p, 2, t)
        t0 = time.perf_counter()
        unit, rows, _ = bound_rows(tk, g, order)
        per = unit.terms()
        r_bound = fewest_steps(rows, target)
        ex = Exact(tk, g, order)
        r_exact = fewest_exact(ex, target, ORDER_OF[order])
        print(f"R p={p} q=2 ({2 * p}q) {g} order {order}: {per:,} rotations a step; exact: {r_exact} steps "
              f"({r_exact * per:,} rotations, error {ex(r_exact):.4e}, at {r_exact - 1} steps "
              f"{ex(r_exact - 1) if r_exact > 1 else float('nan'):.4e}); order-2 bound: {r_bound} steps "
              f"({r_bound * per:,} rotations, bound {bound_at(rows, r_bound):.4e}); ratio of steps {r_bound / r_exact:.3g}; "
              f"exact evaluations {sorted(ex.memo)}; {time.perf_counter() - t0:.0f} s", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("cmd", choices=["sound", "rank"])
    ap.add_argument("--p", nargs="+", type=int, default=[4, 5, 6])
    ap.add_argument("--t", type=float, default=sd.T)
    ap.add_argument("--grouping", nargs="+", default=list(sd.GROUPINGS))
    ap.add_argument("--order", nargs="+", type=sd._order, default=[2, 4, "bm4"])
    a = ap.parse_args()
    if a.cmd == "sound":
        sound(a.p, a.t)
    else:
        rank(a.p, a.t, a.grouping, a.order)


if __name__ == "__main__":
    main()
