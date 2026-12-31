"""Is a chain of spin-SYK dots ready to be a task under the certified bound?

    uv run --frozen --group dev python spikes/syk_dots.py census --size 8 5
    uv run --frozen --group dev python spikes/syk_dots.py work --size 6 6 --grouping halves --order 2 4 bm4
    uv run --frozen --group dev python spikes/syk_dots.py work --size 6 6 --grouping greedy --order 4 --windows 10
    uv run --frozen --group dev python spikes/syk_dots.py tune --size 6 6 --grouping greedy --order 4
    uv run --frozen --group dev python spikes/syk_dots.py prefix --size 6 6 --grouping halves --order 2 --factors 30 40
    uv run --frozen --group dev python spikes/syk_dots.py work --size 6 6 --grouping halves --order 2 4 bm4 --expansion 2
    uv run --frozen --group dev python spikes/syk_dots.py exact --p 4 --order 2 4

For fieldnotes/2026-12-27-syk-dot-chain-pilot.md. Not trusted code: nothing in verify/ imports it.

The model is equations (1) to (3) of Dey, Carreras and Patra (arXiv:2611.03207):

    H = sum_x (J sqrt(6) / p^(3/2)) sum_{i<j<k<l in dot x} sum_{mu in {X,Y}^4} J_x,ijkl,mu s^mu1_i s^mu2_j s^mu3_k s^mu4_l
        + K sum_{x=0}^{q-2} Z_{(x+1)p-1} Z_{(x+1)p},

dot x on qubits xp .. xp + p - 1, J_x,ijkl,mu standard normals drawn by numpy's default_rng([2611, N, 1]) dot by
dot, quadruplets in lexicographic order, mu in the order of itertools.product("XY", repeat=4), each coefficient
rounded to six decimals. J = 1, K = 2.

Groupings: "halves", the paper's circuit: the 8 strings of a quadruplet with an even number of Y, and the 8 with
an odd number, each across every dot, then the links; "greedy": every term, largest |c| first, into the first group
it commutes with entirely. The bound and the tuning are verify/certified.py and baselines/baselines.py as they
stand; the grouping and the expansion order are patched in for the length of a call, as in
spikes/honeycomb_hubbard.py, whose helpers this reuses.

- census: terms, lambda_1 t, groups of each grouping, rotations a step of each formula.
- prefix: units of work of the bound over the first m factors of one step.
- work:   units of work of one step's bound, and the fewest steps for epsilon / 2 and 0.98 epsilon.
- tune:   baselines with real gridsynth words, checked again by structure() and certify() under the cap.
- exact:  the bound against the exact error on 2 dots of p = 4, 5, 6, by dense matrices.
"""

import argparse
import contextlib
import itertools
import math
import pathlib
import sys
import time
from unittest import mock

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "spikes"), str(ROOT / "verify"), str(ROOT / "baselines")]
from verify import certified  # noqa: E402
import baselines  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402
from honeycomb_hubbard import (EPS, MAX_TERMS, MAX_WORK, bound_at, distinct_angles, estimated_t,  # noqa: E402
                               fewest_steps, peak_mb)

J, K = 1.0, 2.0
EXPANSION = 4
T = 0.4
FALLBACK_T = 0.1
GROUPINGS = ("halves", "greedy")


def seed(n):
    return [2611, n, 1]


def dot_terms(p, q, j=J, k=K, rng_seed=None):
    """[[pauli, coefficient]] of the chain, in the pinned order: the dots' strings as drawn, then the links."""
    n = p * q
    rng = np.random.default_rng(seed(n) if rng_seed is None else rng_seed)
    scale = j * math.sqrt(6.0) / p ** 1.5
    terms = []
    for x in range(q):
        quads = list(itertools.combinations(range(x * p, x * p + p), 4))
        mus = list(itertools.product("XY", repeat=4))
        draws = rng.standard_normal(len(quads) * len(mus))
        for (quad, mu), g in zip(itertools.product(quads, mus), draws):
            s = ["I"] * n
            for qb, letter in zip(quad, mu):
                s[qb] = letter
            terms.append(["".join(s), round(scale * float(g), 6)])
    for x in range(q - 1):
        s = ["I"] * n
        s[(x + 1) * p - 1] = s[(x + 1) * p] = "Z"
        terms.append(["".join(s), k])
    return terms


def task(p, q, t=T, windows=None):
    terms = dot_terms(p, q)
    n = p * q
    tk = {"id": f"lattice-evolution.syk-dots-{p}x{q}-{n}q-t{t}-eps1e-3", "model": "syk_dot_chain",
          "target_qubits": n, "system_qubits": n, "controlled": False, "check": "bound", "max_ancillas": 0,
          "max_terms": MAX_TERMS, "max_work": MAX_WORK, "t": t, "epsilon": EPS, "terms": terms,
          "lambda1_t": round(t * math.fsum(abs(c) for _, c in terms), 7), "p": p, "q": q}
    if windows:
        tk["patch_windows"] = {"shape": "chain", "width": windows}
    return tk


def _support(pauli):
    return tuple(i for i, ch in enumerate(pauli) if ch != "I")


def groups_of(terms, grouping, p):
    if grouping == "halves":
        keyed = {}
        links = []
        for s, c in terms:
            sup = _support(s)
            if all(s[i] == "Z" for i in sup):
                links.append((s, c))
                continue
            local = tuple(i % p for i in sup)
            parity = sum(s[i] == "Y" for i in sup) % 2
            keyed.setdefault((local, parity), []).append((s, c))
        return [keyed[k] for k in sorted(keyed)] + ([links] if links else [])
    if grouping == "greedy":
        out = []  # [(terms, {qubit: [(x, z)]})]
        for s, c in sorted(terms, key=lambda t: -abs(t[1])):
            x, z = baselines._mask(s)
            for g, at in out:
                if not any(certified._anticommute(x, z, *o) for o in certified._touching(at, x, z)):
                    g.append((s, c))
                    for qb in _support(s):
                        at.setdefault(qb, []).append((x, z))
                    break
            else:
                at = {}
                for qb in _support(s):
                    at.setdefault(qb, []).append((x, z))
                out.append(([(s, c)], at))
        return [g for g, _ in out]
    raise ValueError(grouping)


_split = baselines.split_terms


@contextlib.contextmanager
def patched(tk, grouping, expansion=EXPANSION):
    cache = {}

    def split_terms(terms, g):
        if g not in GROUPINGS:
            return _split(terms, g)
        key = (g, len(terms))
        if key not in cache:
            cache[key] = groups_of(terms, g, tk["p"])
        # A fresh list each call: baselines.certified_groups moves the middle group in place, so handing out the
        # cached list let one call's order leak into the next and the formula written out differ from the one
        # whose bound was judged.
        return list(cache[key])
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(baselines, "split_terms", split_terms))
        stack.enter_context(mock.patch.object(baselines, "CERTIFIED_EXPANSION", expansion))
        yield


def unit_rows(tk, order, grouping, middle=0, expansion=EXPANSION, cap=MAX_WORK, windows=True):
    with patched(tk, grouping, expansion):
        unit = baselines.certified_formula(tk, None, order=order, grouping=grouping, middle=middle, steps=1,
                                           precision=None)
    work = certified._Work(cap)
    rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                  certified.hamiltonian(tk), expansion, work,
                                  certified.patch_windows(tk) if windows else None)
    return unit, rows, work.done


def _order(text):
    return int(text) if text.isdigit() else text


def census(p, q, t):
    tk = task(p, q, t)
    print(f"(p, q) = ({p}, {q}), {tk['target_qubits']} qubits: {len(tk['terms'])} terms, lambda_1 t = "
          f"{tk['lambda1_t']}, first coefficients {[c for _, c in tk['terms'][:3]]}")
    for g in GROUPINGS:
        groups = groups_of([(s, float(c)) for s, c in tk["terms"]], g, p)
        sizes = sorted(len(x) for x in groups)
        print(f"  {g}: {len(groups)} groups, sizes {sizes[0]} to {sizes[-1]}")
        with patched(tk, g):
            for order in (2, 4, "bm4"):
                unit = baselines.certified_formula(tk, None, order=order, grouping=g, middle=0, steps=1,
                                                   precision=None)
                print(f"    order {order}: {len(unit.factors)} factors, {unit.terms():,} rotations a step "
                      f"({'within' if unit.terms() <= MAX_TERMS else 'over'} the term cap of {MAX_TERMS:,})")


def work(p, q, t, groupings, orders, windows, cap, middles, expansions=(EXPANSION,)):
    for g, order, w, e in itertools.product(groupings, orders, windows, expansions):
        tk = task(p, q, t, w or None)
        for middle in middles:
            t0 = time.perf_counter()
            label = f"({p},{q}) t={t} {g} order {order} expansion {e} middle {middle} windows {w or 'none'}"
            try:
                unit, rows, done = unit_rows(tk, order, g, middle, expansion=e, cap=cap)
            except certified.WorkCap:
                print(f"{label}: over {cap:,} units after {time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB",
                      flush=True)
                continue
            r_half, r_full = fewest_steps(rows, EPS / 2), fewest_steps(rows, 0.98 * EPS)
            print(f"{label}: {len(unit.factors)} factors, {unit.terms():,} rotations a step, work {done:,} "
                  f"({done / MAX_WORK:.1%} of the cap), {time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB; "
                  f"steps for eps/2: {r_half} (T estimate {estimated_t(r_half * unit.terms()):.4g}), "
                  f"0.98 eps: {r_full}; rows {[f'{r:.3g}' for r in rows]}", flush=True)


def prefix(p, q, t, grouping, order, counts, expansion=EXPANSION):
    """The work of the bound over the first m factors of one step. The count only grows with m, so a prefix over
    the cap shows the whole step is over it; and it reads strings, not values, so it does not depend on t."""
    tk = task(p, q, t)
    with patched(tk, grouping, expansion):
        unit = baselines.certified_formula(tk, None, order=order, grouping=grouping, middle=0, steps=1,
                                           precision=None)
    H, facs = certified.hamiltonian(tk), [{(x, z): c for x, z, c, _ in f} for f in unit.factors]
    for m in counts:
        w, t0 = certified._Work(10 ** 12), time.perf_counter()
        certified.formula_rows(facs[:m], H, expansion, w)
        print(f"({p},{q}) t={t} {grouping} order {order}: first {m} of {len(facs)} factors: work {w.done:,} in "
              f"{time.perf_counter() - t0:.0f} s", flush=True)


def tune(p, q, t, grouping, order, windows, expansion=EXPANSION):
    tk = task(p, q, t, windows or None)
    t0 = time.perf_counter()
    with patched(tk, grouping, expansion):
        if windows:  # tune_certified expands without windows; give it the task's own rows
            real = certified.formula_rows
            stack = mock.patch.object(certified, "formula_rows",
                                      lambda f, H, o, w, windows=None: real(f, H, o, w, certified.patch_windows(tk)))
        else:
            stack = contextlib.nullcontext()
        with stack:
            best = baselines.tune_certified(tk, order, grouping, log=lambda s: print(s, flush=True))
    if best is None:
        print(f"({p},{q}) {grouping} {order} expansion {expansion}: no formula found")
        return
    formula, recipe = best
    formula = certified.parse(certified.dumps(tk["id"], formula), "the tuned formula")["formula"]
    certified.structure(formula, tk)
    res = certified.resources(formula, tk["target_qubits"])
    head = (f"({p},{q}) t={t} {grouping} order {order} expansion {expansion} windows {windows or 'none'}: "
            f"steps {res['steps']}, middle {recipe['middle']}, precision {recipe['rotation_precision']:.3e}, "
            f"factors {res['factors']}, T {res['t_count']:,}, T-depth {res['t_depth']:,}, "
            f"rotations {res['rotations']:,}, distinct angles a step {distinct_angles(formula)}")
    try:
        cert = certified.certify(formula, tk)
    except certified.WorkCap:
        print(f"{head}, certify: over the cap; {time.perf_counter() - t0:.0f} s", flush=True)
        return
    print(f"{head}, certified {cert['certified_error']:.4e} (formula {cert['formula_bound']:.3e}, words "
          f"{cert['word_error']:.3e}), work {cert['work']:,} ({cert['work'] / MAX_WORK:.1%}); "
          f"{time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB", flush=True)


def _apply_rotation(S, x, z, c, n, idx):
    """e^{-i c P} S for the string (x, z) of certified (qubit q on bit q of the masks), in hamiltonian_matrix's
    big-endian basis (qubit 0 the most significant bit of an index)."""
    xm = sum(1 << (n - 1 - q) for q in range(n) if x >> q & 1)
    zm = sum(1 << (n - 1 - q) for q in range(n) if z >> q & 1)
    y = (x & z).bit_count()
    src = idx ^ xm  # P|j> = i^y (-1)^{|j & zm|} |j ^ xm>, so row i of P S is that phase at j = i ^ xm times row j of S
    sign = 1 - 2 * (np.bitwise_count(src & zm).astype(np.int64) & 1)
    phase = (1j ** y) * sign
    return math.cos(c) * S - 1j * math.sin(c) * (phase[:, None] * S[src])


def exact_error(tk, grouping, order, steps):
    """||S^steps - e^{-iHt}|| from dense matrices, with exact rotations and no phase minimised, as the 6 x 6 pilot.
    The terms of a factor commute, so the factor is the product of its rotations, applied one by one."""
    n = tk["target_qubits"]
    with patched(tk, grouping):
        unit = baselines.certified_formula(tk, None, order=order, grouping=grouping, middle=0, steps=steps,
                                           precision=None)
    if n > 10:
        return _operator_error(tk, unit, steps)
    idx = np.arange(1 << n)
    S = np.eye(1 << n, dtype=complex)
    for factor in unit.factors:
        for x, z, c, _ in factor:
            S = _apply_rotation(S, x, z, c, n, idx)
    w, V = np.linalg.eigh(hamiltonian_matrix(n, [(s, float(c)) for s, c in tk["terms"]]))
    return np.linalg.norm(np.linalg.matrix_power(S, steps) - (V * np.exp(-1j * tk["t"] * w)) @ V.conj().T, 2)


def _operator_error(tk, unit, steps):
    """The same norm at 12 qubits without building S: the largest singular value of S^steps - e^{-iHt} by ARPACK
    (scipy's svds), applying the rotations to vectors. Checked against the dense route at 8 qubits in the notes."""
    from scipy.sparse.linalg import LinearOperator, svds
    n = tk["target_qubits"]
    N, idx = 1 << n, np.arange(1 << n)
    rots = []
    for factor in unit.factors:
        for x, z, c, _ in factor:
            xm = sum(1 << (n - 1 - q) for q in range(n) if x >> q & 1)
            zm = sum(1 << (n - 1 - q) for q in range(n) if z >> q & 1)
            src = idx ^ xm
            phase = (1j ** (x & z).bit_count()) * (1 - 2 * (np.bitwise_count(src & zm).astype(np.int64) & 1))
            rots.append((src, phase, math.cos(c), math.sin(c)))
    w, V = np.linalg.eigh(hamiltonian_matrix(n, [(s, float(c)) for s, c in tk["terms"]]))
    Ut = (V * np.exp(-1j * tk["t"] * w)) @ V.conj().T

    def forward(v):
        for _ in range(steps):
            for src, ph, co, si in rots:
                v = co * v - 1j * si * (ph[:, None] * v[src])
        return v

    def backward(v):  # (S^steps)^dagger: the rotations reversed, each e^{+i c P}; P is Hermitian, so P^dag = P
        for _ in range(steps):
            for src, ph, co, si in reversed(rots):
                v = co * v + 1j * si * (ph[:, None] * v[src])
        return v

    def mv(v):
        v = v.reshape(N, -1).astype(complex)
        return forward(v) - Ut @ v

    def rmv(v):
        v = v.reshape(N, -1).astype(complex)
        return backward(v) - Ut.conj().T @ v
    A = LinearOperator((N, N), matvec=mv, rmatvec=rmv, matmat=mv, rmatmat=rmv, dtype=complex)
    return float(svds(A, k=1, tol=1e-8, return_singular_vectors=False, random_state=0)[0])


def exact(sizes, t, steps_list, orders):
    for p in sizes:
        tk = task(p, 2, t)
        for g, order in itertools.product(GROUPINGS, orders):
            _, rows, _ = unit_rows(tk, order, g, cap=10 ** 12, windows=False)
            for r in steps_list:
                err, b = exact_error(tk, g, order, r), bound_at(rows, r)
                print(f"p={p} q=2 ({2 * p}q) {g} order {order} steps {r}: exact {err:.3e}, bound {b:.3e}, "
                      f"ratio {b / err:.3g} {'ok' if b >= err else 'VIOLATION'}", flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["census", "work", "prefix", "tune", "exact"])
    ap.add_argument("--size", type=int, nargs=2, default=[6, 6])
    ap.add_argument("--t", type=float, default=T)
    ap.add_argument("--grouping", nargs="+", default=list(GROUPINGS))
    ap.add_argument("--order", nargs="+", type=_order, default=[2, 4, "bm4"])
    ap.add_argument("--windows", nargs="+", type=int, default=[0])
    ap.add_argument("--middle", nargs="+", type=int, default=[0])
    ap.add_argument("--cap", type=int, default=MAX_WORK)
    ap.add_argument("--expansion", nargs="+", type=int, default=None)
    ap.add_argument("--p", nargs="+", type=int, default=[4, 5, 6])
    ap.add_argument("--factors", nargs="+", type=int, default=[10, 20, 30, 40])
    ap.add_argument("--steps", nargs="+", type=int, default=[1, 2, 4, 8])
    a = ap.parse_args()
    if a.cmd in ("census", "exact") and a.expansion is not None:
        ap.error(f"--expansion is not used by {a.cmd}")
    expansions = a.expansion if a.expansion is not None else [EXPANSION]
    p, q = a.size
    if a.cmd == "census":
        census(p, q, a.t)
    elif a.cmd == "work":
        work(p, q, a.t, a.grouping, a.order, a.windows, a.cap, a.middle, expansions)
    elif a.cmd == "prefix":
        for g, order in itertools.product(a.grouping, a.order):
            prefix(p, q, a.t, g, order, a.factors, expansions[0])
    elif a.cmd == "tune":
        for g, order, w, e in itertools.product(a.grouping, a.order, a.windows, expansions):
            tune(p, q, a.t, g, order, w, e)
    else:
        exact(a.p, a.t, a.steps, [o for o in a.order if o != "bm4"] or [2, 4])


if __name__ == "__main__":
    main()
