"""The kagome Hubbard spike: its lattice, its Jordan-Wigner terms against Eq. 11 of arXiv:2611.41716 on a fragment,
its groups, and the bound against the exact error on that fragment."""

import itertools
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "spikes"), str(ROOT / "verify")]
import kagome_hubbard as spike  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402


def test_fold_is_eq_118():
    assert [spike.fold(n, 4) for n in range(4)] == [0, 2, 3, 1]
    assert sorted(spike.fold(n, 6) for n in range(6)) == list(range(6))


@pytest.mark.parametrize("sites", ["rowmajor", "folded"])
def test_site_orders_are_permutations(sites):
    assert sorted(spike.site_index(sites).values()) == list(range(48))


def test_lattice_is_kagome():
    types = spike.kagome_bonds(4)
    bonds = [b for t in types for b in t]
    assert [len(t) for t in types] == [16] * 6 and len({frozenset(b) for b in bonds}) == 96
    for t in types:  # each type is a set of disjoint bonds
        ends = [s for b in t for s in b]
        assert len(ends) == len(set(ends)) == 32
    degree = {}
    for x, y in bonds:
        degree[x] = degree.get(x, 0) + 1
        degree[y] = degree.get(y, 0) + 1
    assert len(degree) == 48 and set(degree.values()) == {4}
    # corner-sharing triangles: the up triangles of the cells, and the down triangles; every site is in one of each
    adj = {s: set() for s in degree}
    for x, y in bonds:
        adj[x].add(y)
        adj[y].add(x)
    triangles = {frozenset((a, b, c)) for a in adj for b in adj[a] for c in adj[a] & adj[b]}
    assert len(triangles) == 32
    assert all(sum(s in tr for tr in triangles) == 2 for s in degree)
    # the Lieb lattice is the bonds at the corner site k = 0; the rest join edge sites, the tau' bonds
    assert sum(0 in (x[2], y[2]) for x, y in bonds) == 64


def _fermion(n, q):
    """The Jordan-Wigner annihilation operator on qubit q of n, qubit 0 the most significant bit."""
    Z, lower = np.diag([1.0, -1.0]), np.array([[0.0, 1.0], [0.0, 0.0]])
    out = np.array([[1.0]])
    for k in range(n):
        out = np.kron(out, Z if k < q else lower if k == q else np.eye(2))
    return out


# A fragment of the 4 x 4 lattice: the up triangle of cell (0, 0) and one bond of the down triangle through its
# site 1, in a site order that puts site 1 last, so that the hops carry Z strings. 8 qubits.
FRAGMENT = [[((0, 0, 0), (0, 0, 1)), ((0, 0, 1), (0, 0, 2)), ((0, 0, 0), (0, 0, 2))],
          [((0, 0, 1), (1, 0, 0))]]
FRAGMENT_INDEX = {(0, 0, 0): 0, (1, 0, 0): 1, (0, 0, 2): 2, (0, 0, 1): 3}


def _fragment_terms(u):
    groups = spike.hubbard_groups([[b] for t in FRAGMENT for b in t], FRAGMENT_INDEX, u)
    return groups, [term for g in groups for term in g]


def test_terms_are_eq_11_on_a_fragment():
    u, n = 4.0, 8
    _, terms = _fragment_terms(u)
    c = [_fermion(n, q) for q in range(n)]
    H = np.zeros((1 << n, 1 << n))
    for x, y in (b for t in FRAGMENT for b in t):
        for spin in (0, 1):
            hop = c[2 * FRAGMENT_INDEX[x] + spin].T @ c[2 * FRAGMENT_INDEX[y] + spin]
            H -= hop + hop.T
    half = 0.5 * np.eye(1 << n)
    for s in range(4):
        H += u * (c[2 * s].T @ c[2 * s] - half) @ (c[2 * s + 1].T @ c[2 * s + 1] - half)
    assert np.allclose(hamiltonian_matrix(n, terms), H)


@pytest.mark.parametrize("sites", ["rowmajor", "folded"])
def test_groups_are_the_bond_types_and_commute(sites):
    tk = spike.task(sites)
    assert len(tk["terms"]) == 432 and len({p for p, _ in tk["terms"]}) == 432
    assert tk["lambda1_t"] == pytest.approx(240 * spike.T)
    with spike.patched(tk):
        groups = spike.baselines.split_terms([(p, c) for p, c in tk["terms"]], spike.GROUPING)
    assert [len(g) for g in groups] == [64] * 6 + [48]
    for g in groups:
        assert all(spike.baselines._commute(p, q) for (p, _), (q, _) in itertools.combinations(g, 2))


def _matrix(n, factor):
    strings = [("".join("IXZY"[(x >> q & 1) + 2 * (z >> q & 1)] for q in range(n)), c) for x, z, c, _ in factor]
    return hamiltonian_matrix(n, strings)


@pytest.mark.parametrize("order", [4, "bm4"])
def test_bound_is_above_the_exact_error_on_a_fragment(order):
    """The bound of three groups of disjoint bonds and the on-site term, against the exact error at 8 qubits."""
    u, n, t, steps = 4.0, 8, 1.0, 3
    groups, terms = _fragment_terms(u)
    # three groups of disjoint bonds, numbered as in FRAGMENT: 0, 1, then 2 and 3
    picks = [[0], [1], [2, 3]]
    hops = [[term for k in pick for term in groups[k]] for pick in picks]
    tk = {"id": "fragment", "model": "hubbard_kagome", "target_qubits": n, "max_work": 10 ** 9, "t": t,
          "epsilon": 1e-3, "terms": terms, "sites": "fragment",
          "group_of": {p: g for g, part in enumerate(hops + [groups[-1]]) for p, _ in part}}
    with mock_names(4):
        _, rows, _ = spike.unit_rows(tk, order, 1)
        unit, _, _ = spike.unit_rows(dict(tk, t=t / steps), order, 1)
    S = np.eye(1 << n, dtype=complex)
    for factor in unit.factors:
        w, V = np.linalg.eigh(_matrix(n, factor))
        S = (V * np.exp(-1j * w)) @ V.conj().T @ S
    w, V = np.linalg.eigh(hamiltonian_matrix(n, terms))
    exact = (V * np.exp(-1j * t * w)) @ V.conj().T
    error = np.linalg.norm(np.linalg.matrix_power(S, steps) - exact, 2)
    assert 1e-9 < error <= spike.bound_at(rows, steps)


def mock_names(k):
    from unittest import mock
    return mock.patch.object(spike, "GROUP_NAMES", [f"g{i}" for i in range(k)])


def test_open_lattice_drops_only_the_bonds_across_the_edges():
    periodic, open_ = spike.kagome_bonds(4), spike.kagome_bonds(4, periodic=False)
    assert [len(t) for t in open_] == [16, 16, 16, 12, 12, 9]
    for p, o in zip(periodic, open_):
        assert set(o) <= set(p)  # same bonds, same types, nothing new
        dropped = set(p) - set(o)
        # a dropped bond is exactly one whose far end wrapped around the torus
        assert all(abs(x[0] - y[0]) > 1 or abs(x[1] - y[1]) > 1 for x, y in dropped)
        assert all(abs(x[0] - y[0]) <= 1 and abs(x[1] - y[1]) <= 1 for x, y in o)
    assert spike.kagome_bonds(4) == spike.kagome_bonds(4, periodic=True)  # the default is unchanged


def test_open_task_in_rowmajor_has_short_strings():
    tk = spike.task("rowmajor", boundary="open")
    assert len(tk["terms"]) == 2 * 2 * 81 + 48 and tk["lambda1_t"] == pytest.approx(210 * spike.T)
    assert max(len(p) - p.count("I") for p, _ in tk["terms"]) == 23
    assert tk["id"] == "lattice-evolution.hubbard-kagome-open-96q-t12.8-eps1e-3"
    with spike.patched(tk):
        groups = spike.baselines.split_terms([(p, c) for p, c in tk["terms"]], spike.GROUPING)
    assert [len(g) for g in groups] == [64, 64, 64, 48, 48, 36, 48]
    for g in groups:
        assert all(spike.baselines._commute(p, q) for (p, _), (q, _) in itertools.combinations(g, 2))


@pytest.mark.parametrize("boundary", ["periodic", "open"])
def test_builder_matches_the_spike(boundary):
    """suite/generate/build_suite.py builds the task from its own copy of the spike's form: the same terms, in order."""
    sys.path.insert(0, str(ROOT / "suite" / "generate"))
    import build_suite
    tk = spike.task("rowmajor", boundary=boundary)
    assert [list(t) for t in build_suite.hubbard_kagome(4, boundary == "periodic")] == tk["terms"]


def test_the_baselines_grouping_is_the_spikes_bond_types():
    """baselines.split_terms("kagome-bond-types") reads the spike's seven groups off the Pauli strings alone."""
    for boundary in ("periodic", "open"):
        tk = spike.task("rowmajor", boundary=boundary)
        groups = spike.baselines.split_terms([(p, c) for p, c in tk["terms"]], spike.GROUPING)
        assert [{tk["group_of"][p] for p, _ in g} for g in groups] == [{k} for k in range(7)]
        assert sum(len(g) for g in groups) == len(tk["terms"])
