"""Does the periodic 48-site kagome Hubbard model of Erickson et al. (arXiv:2611.41716) fit the certified bound?

    uv run --frozen --group dev python spikes/kagome_hubbard.py census
    uv run --frozen --group dev python spikes/kagome_hubbard.py work --sites folded rowmajor --order 4 --perm 0123456
    uv run --frozen --group dev python spikes/kagome_hubbard.py tune --sites folded --order 4
    uv run --frozen --group dev python spikes/kagome_hubbard.py work --boundary open --sites rowmajor --order 4

For fieldnotes/2026-12-27-kagome-hubbard-96q-pilot.md. Not trusted code: nothing in verify/ imports it.

The lattice is kagome on an L x L torus of unit cells (i, j), sites (i, j, k) with k in {0, 1, 2}: the up
triangle of a cell joins its three sites, and the down triangles join (i, j, 1)-(i + 1, j, 0),
(i, j, 2)-(i, j + 1, 0) and (i, j, 1)-(i + 1, j - 1, 2), indices mod L. At L = 4 that is 48 sites and 96
bonds. With --boundary open (issue 423, not the paper's lattice) the down-triangle bonds that cross an edge of the
torus are dropped and nothing else changes: 81 bonds, with the same couplings and groups. The model is Eq. 12 of the paper at tau = tau' = 1,

    H = -1/2 sum_{bonds, spins} (X Z..Z X + Y Z..Z Y) + (U / 4) sum_sites Z_up Z_down,

under Jordan-Wigner with qubit 2 s + spin for site s, in one of two site orders: "rowmajor", s = 3 L i + 3 j + k,
or "folded", the paper's Eq. 119, s = 3 L fold(i) + 3 fold(j) + k with its fold of Eq. 118. The groups are the
six bond types, each a set of disjoint bonds (up 01, up 12, up 02, down 1-0, down 2-0, down 1-2), for both spins,
then the on-site term. Everything else is verify/certified.py as it stands (Pauli norm, as on every 2D task) and
the certified tuning of baselines/baselines.py, with split_terms and the expansion order replaced for the length
of a call, as spikes/honeycomb_hubbard.py does.

- census: bonds, degrees, string weights, terms and lambda_1 in each site order.
- work:   units of work of the bound for each site order, formula and order of the groups, and the fewest steps
          for the formula bound to reach epsilon / 2 and 0.98 epsilon.
- tune:   baselines.tune_certified with real gridsynth words, checked again by structure() and certify() under
          the cap. With --perm, for that one order of the groups only.
"""

import argparse
import contextlib
import itertools
import math
import pathlib
import resource
import sys
import time
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "verify"), str(ROOT / "baselines")]
from verify import certified  # noqa: E402
import baselines  # noqa: E402

L = 4
EPS = 1e-3
T = 12.8  # the paper's 128 steps of delta t = 0.1
U = 4.0
MAX_WORK = 60_000_000  # the cap of the 2D tasks
MAX_TERMS = 20_000
EXPANSION = 4
GROUPING = "kagome-bond-types"
GROUP_NAMES = ["u01", "u12", "u02", "d10", "d20", "d12", "U"]


# --- lattice ---

def fold(n, size=L):
    """Eq. 118 of the paper: 2 n for n < L / 2, else 2 (L / 2 - (n mod L / 2)) - 1."""
    half = size // 2
    return 2 * n if n < half else 2 * (half - n % half) - 1


def site_index(order, size=L):
    """{(i, j, k): s} for the site order."""
    if order == "rowmajor":
        return {(i, j, k): 3 * size * i + 3 * j + k for i in range(size) for j in range(size) for k in range(3)}
    if order == "folded":
        return {(i, j, k): 3 * size * fold(i, size) + 3 * fold(j, size) + k
                for i in range(size) for j in range(size) for k in range(3)}
    raise ValueError(f"unknown site order {order!r}")


def kagome_bonds(size=L, periodic=True):
    """The bonds as six types of disjoint bonds, each [((i, j, k), (i', j', k'))].

    With periodic=False, the open lattice: a down-triangle bond whose far end lies outside 0..size - 1 is dropped.
    """
    types = [[] for _ in range(6)]

    def add(k, x, i, j, c):
        if periodic or (0 <= i < size and 0 <= j < size):
            types[k].append((x, (i % size, j % size, c)))
    for i in range(size):
        for j in range(size):
            types[0].append(((i, j, 0), (i, j, 1)))
            types[1].append(((i, j, 1), (i, j, 2)))
            types[2].append(((i, j, 0), (i, j, 2)))
            add(3, (i, j, 1), i + 1, j, 0)
            add(4, (i, j, 2), i, j + 1, 0)
            add(5, (i, j, 1), i + 1, j - 1, 2)
    return types


def pauli(n, letters):
    return "".join(letters.get(q, "I") for q in range(n))


def hop_strings(n, a, b, hop):
    """The Jordan-Wigner hop between qubits a and b: -hop / 2 (X Z..Z X + Y Z..Z Y)."""
    a, b = min(a, b), max(a, b)
    string = {q: "Z" for q in range(a + 1, b)}
    return [[pauli(n, {a: g, b: g, **string}), -0.5 * hop] for g in "XY"]


def hubbard_groups(bond_types, index, u=U, hop=1.0):
    """[[pauli, coefficient]] for each bond type, both spins, then (u / 4) Z_up Z_down on every site."""
    sites = len(index)
    n = 2 * sites
    groups = []
    for bonds in bond_types:
        group = []
        for x, y in bonds:
            for spin in (0, 1):
                group += hop_strings(n, 2 * index[x] + spin, 2 * index[y] + spin, hop)
        groups.append(layered(group))
    groups.append([[pauli(n, {2 * s: "Z", 2 * s + 1: "Z"}), u / 4] for s in range(sites)])
    return groups


def layered(terms):
    """The terms in greedy layers of disjoint supports, so that file order gives certified.resources few layers."""
    layers = []
    for p, c in terms:
        support = {q for q, ch in enumerate(p) if ch != "I"}
        for used, layer in layers:
            if not used & support:
                used |= support
                layer.append([p, c])
                break
        else:
            layers.append((set(support), [[p, c]]))
    return [t for _, layer in layers for t in layer]


def task(sites="folded", u=U, t=T, size=L, boundary="periodic"):
    if boundary not in ("periodic", "open"):
        raise ValueError(f"unknown boundary {boundary!r}")
    groups = hubbard_groups(kagome_bonds(size, boundary == "periodic"), site_index(sites, size), u)
    terms = [term for g in groups for term in g]
    n = 6 * size * size
    kind = "kagome" if boundary == "periodic" else "kagome-open"
    return {"id": f"lattice-evolution.hubbard-{kind}-{n}q-t{t:g}-eps1e-3", "model": f"hubbard_{kind.replace('-', '_')}",
            "target_qubits": n, "system_qubits": n, "controlled": False, "check": "bound", "max_ancillas": 0,
            "max_terms": MAX_TERMS, "max_work": MAX_WORK, "t": t, "epsilon": EPS, "terms": terms,
            "lambda1_t": round(t * math.fsum(abs(c) for _, c in terms), 7), "sites": sites, "boundary": boundary,
            "group_of": {p: k for k, g in enumerate(groups) for p, _ in g}}


# --- groups, bound and tuning ---

_split = baselines.split_terms


@contextlib.contextmanager
def patched(tk, expansion=EXPANSION, perm=None):
    """baselines with the seven groups of this lattice and the bound expanded to `expansion`, for a call.

    With `perm`, the groups are taken in that order, outermost first, whatever `middle` says.
    """
    def split_terms(terms, grouping):
        if grouping != GROUPING:
            return _split(terms, grouping)
        groups = [[] for _ in GROUP_NAMES]
        for p, c in terms:
            groups[tk["group_of"][p]].append((p, c))
        groups = [g for g in groups if g]
        for g in groups:
            if not all(baselines._commute(a, b) for (a, _), (b, _) in itertools.combinations(g, 2)):
                raise ValueError("a bond type puts terms that do not commute in one group")
        return groups

    def certified_groups(task, grouping, middle):
        groups = split_terms([(p, float(c)) for p, c in task["terms"] if set(p) != {"I"}], grouping)
        return [groups[k] for k in perm]
    with contextlib.ExitStack() as stack:
        stack.enter_context(mock.patch.object(baselines, "split_terms", split_terms))
        stack.enter_context(mock.patch.object(baselines, "CERTIFIED_EXPANSION", expansion))
        if perm is not None:
            if sorted(perm) != list(range(len(GROUP_NAMES))):
                raise ValueError(f"{perm} is not an order of the {len(GROUP_NAMES)} groups")
            stack.enter_context(mock.patch.object(baselines, "certified_groups", certified_groups))
        yield


def group_order(middle):
    names = list(GROUP_NAMES)
    names.insert(1, names.pop(middle))
    return names


def unit_rows(tk, order, middle, expansion=EXPANSION, cap=10 ** 10, perm=None):
    with patched(tk, expansion, perm):
        unit = baselines.certified_formula(tk, None, order=order, grouping=GROUPING, middle=middle, steps=1,
                                           precision=None)
    work = certified._Work(cap)
    rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                  certified.hamiltonian(tk), expansion, work)
    return unit, rows, work.done


def bound_at(rows, steps):
    return steps * math.fsum(c / (m + 1) / steps ** (m + 1) for m, c in enumerate(rows)) * (1.0 + certified.ROUNDING)


def fewest_steps(rows, target):
    r = 1
    while bound_at(rows, r) > target:
        r = max(r + 1, int(r * 1.05))
    while r > 1 and bound_at(rows, r - 1) <= target:
        r -= 1
    return r


def peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def _order(text):
    return int(text) if text.isdigit() else text


def measure(tk, order, middle, expansion, cap, perm=None):
    t0 = time.perf_counter()
    met = [GROUP_NAMES[k] for k in perm] if perm is not None else group_order(middle)
    label = f"{tk.get('boundary', 'periodic')} {tk['sites']} {order} order {','.join(met)} expansion {expansion}"
    try:
        unit, rows, done = unit_rows(tk, order, middle, expansion, cap, perm)
    except certified.WorkCap:
        print(f"{label}: over {cap:,} units after {time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB",
              flush=True)
        return None
    r_half, r_full = fewest_steps(rows, EPS / 2), fewest_steps(rows, 0.98 * EPS)
    print(f"{label}: {len(unit.factors)} factors, {unit.terms()} rotations a step, work {done:,} "
          f"({done / MAX_WORK:.1%} of the cap), {time.perf_counter() - t0:.0f} s, peak {peak_mb():.0f} MB; "
          f"steps for bound <= eps/2: {r_half}, <= 0.98 eps: {r_full}; rows {[f'{r:.3g}' for r in rows]}",
          flush=True)
    return done, r_half, r_full


def work(site_orders, us, orders, middles, expansions, cap, perms=(), ts=(T,), boundary="periodic"):
    for sites, u, t in itertools.product(site_orders, us, ts):
        tk = task(sites, u, t, boundary=boundary)
        print(f"{tk['id']} sites {sites} U = {u:g}: {len(tk['terms'])} terms, lambda_1 t = {tk['lambda1_t']}",
              flush=True)
        for order, expansion in itertools.product(orders, expansions):
            for middle in () if perms else middles:
                measure(tk, order, middle, expansion, cap)
            for perm in perms:
                measure(tk, order, 0, expansion, cap, perm=perm)


def distinct_angles(formula):
    return len({abs(c) for f in formula.factors for _, _, c, _ in f})


def tune(site_orders, us, orders, expansion, cap, perm=None, ts=(T,), boundary="periodic"):
    rows_of, kept = certified.formula_rows, {}

    def formula_rows(factors, H, order, work, windows=None):
        key = repr(factors)
        if key not in kept:
            kept[key] = rows_of(factors, H, order, work, windows)
        return kept[key]
    for sites, u, t, order in itertools.product(site_orders, us, ts, orders):
        tk = task(sites, u, t, boundary=boundary)
        print(f"{tk['id']} sites {sites} U = {u:g}: expansion {expansion}, formula {order}", flush=True)
        t0 = time.perf_counter()
        kept.clear()
        with patched(tk, expansion, perm), \
                mock.patch.object(certified, "formula_rows", formula_rows if perm is not None else rows_of):
            best = baselines.tune_certified(dict(tk, max_work=cap), order, GROUPING,
                                            log=lambda m: print(m, flush=True))
        if not best:
            print("  no formula found", flush=True)
            continue
        formula, recipe = best
        t1 = time.perf_counter()
        formula = certified.parse(certified.dumps(tk["id"], formula), "the tuned formula")["formula"]
        certified.structure(formula, tk)
        res = certified.resources(formula, tk["target_qubits"])
        names = [GROUP_NAMES[k] for k in perm] if perm is not None else group_order(recipe["middle"])
        step_t = res["t_count"] // res["steps"]
        head = (f"  {order} order {','.join(names)}: steps {res['steps']}, precision "
                f"{recipe['rotation_precision']:.3e}, factors {res['factors']}, T {res['t_count']:,} (one step "
                f"{step_t:,}, {step_t / res['t_count']:.3%}), T-depth {res['t_depth']:,}, rotations "
                f"{res['rotations']:,}, distinct angles a step {distinct_angles(formula)}")
        try:
            cert = certified.certify(formula, tk)
        except certified.WorkCap:
            print(f"{head}; certify over the cap of {tk['max_work']:,}; tune {t1 - t0:.0f} s", flush=True)
            continue
        print(f"{head}; certified {cert['certified_error']:.4e} (formula {cert['formula_bound']:.3e}, words "
              f"{cert['word_error']:.3e}), work {cert['work']:,} ({cert['work'] / MAX_WORK:.1%} of the cap), passed "
              f"{cert['certified_error'] <= 0.98 * EPS}; tune {t1 - t0:.0f} s, certify "
              f"{time.perf_counter() - t1:.0f} s, peak {peak_mb():.0f} MB", flush=True)


def census(size=L, boundary="periodic"):
    types = kagome_bonds(size, boundary == "periodic")
    bonds = [b for t in types for b in t]
    degree = {}
    for x, y in bonds:
        degree[x] = degree.get(x, 0) + 1
        degree[y] = degree.get(y, 0) + 1
    print(f"kagome {size} x {size}, {boundary}: {len(degree)} sites, {len(bonds)} bonds, types {[len(t) for t in types]}, "
          f"degrees {sorted(set(degree.values()))}")
    for sites in ("rowmajor", "folded"):
        tk = task(sites, U, T, size, boundary)
        weights = {}
        for p, _ in tk["terms"]:
            w = len(p) - p.count("I")
            weights[w] = weights.get(w, 0) + 1
        hop = [len(p) - p.count("I") for p, _ in tk["terms"] if "X" in p]
        print(f"  {sites}: {len(tk['terms'])} terms, lambda_1 t = {tk['lambda1_t']}, hop weights mean "
              f"{sum(hop) / len(hop):.2f}, max {max(hop)}, by weight {sorted(weights.items())}")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["census", "work", "tune"])
    ap.add_argument("--boundary", choices=["periodic", "open"], default="periodic")
    ap.add_argument("--sites", nargs="+", choices=["folded", "rowmajor"], default=["folded"])
    ap.add_argument("--u", type=float, nargs="+", default=[U])
    ap.add_argument("--t", type=float, nargs="+", default=[T])
    ap.add_argument("--order", nargs="+", default=["4"], help="4 for Suzuki, bm4 for Blanes-Moan")
    ap.add_argument("--middle", type=int, nargs="+", default=[1])
    ap.add_argument("--perm", nargs="+", default=[], help="orders of the 7 groups, outermost first, e.g. 6012345")
    ap.add_argument("--expansion", type=int, nargs="+", default=[EXPANSION])
    ap.add_argument("--cap", type=int, default=4 * MAX_WORK, help="stop a bound past this many units")
    a = ap.parse_args()
    orders = [_order(o) for o in a.order]
    perms = [[int(ch) for ch in p] for p in a.perm]
    if a.command == "census":
        census(boundary=a.boundary)
    elif a.command == "work":
        work(a.sites, a.u, orders, a.middle, a.expansion, a.cap, perms, a.t, a.boundary)
    else:
        tune(a.sites, a.u, orders, a.expansion[0], a.cap, perms[0] if perms else None, a.t, a.boundary)


if __name__ == "__main__":
    main()
