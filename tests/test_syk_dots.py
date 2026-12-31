"""The spike of fieldnotes/2026-12-27-syk-dot-chain-pilot.md: the instance, its groupings and the exact error."""

import math
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "spikes")]
syk_dots = pytest.importorskip("syk_dots")

from hamiltonian import hamiltonian_matrix  # noqa: E402
from verify import certified  # noqa: E402


@pytest.mark.parametrize("p,q", [(4, 2), (6, 6), (8, 5)])
def test_terms_counts_and_order(p, q):
    terms = syk_dots.dot_terms(p, q)
    assert len(terms) == q * 16 * math.comb(p, 4) + q - 1
    assert all(len(s) == p * q for s, _ in terms)
    assert [s for s, _ in terms[-(q - 1):]] == [
        "".join("Z" if i in ((x + 1) * p - 1, (x + 1) * p) else "I" for i in range(p * q)) for x in range(q - 1)]
    assert all(c == syk_dots.K for _, c in terms[-(q - 1):])
    assert terms == syk_dots.dot_terms(p, q)  # pinned draw


def test_draw_is_the_documented_one():
    rng = np.random.default_rng([2611, 8, 1])
    g = rng.standard_normal(16)
    terms = syk_dots.dot_terms(4, 2)
    assert terms[0] == ["XXXXIIII", round(math.sqrt(6) / 8 * float(g[0]), 6)]
    assert terms[15][0] == "YYYYIIII"


@pytest.mark.parametrize("grouping", syk_dots.GROUPINGS)
def test_groups_commute_and_cover(grouping):
    terms = [(s, float(c)) for s, c in syk_dots.dot_terms(5, 2)]
    groups = syk_dots.groups_of(terms, grouping, 5)
    assert sorted(t for g in groups for t in g) == sorted(terms)
    for g in groups:
        masks = [syk_dots.baselines._mask(s) for s, _ in g]
        assert not any(certified._anticommute(*a, *b) for i, a in enumerate(masks) for b in masks[i + 1:])


def test_rotation_matches_dense():
    from scipy.linalg import expm
    n, idx = 3, np.arange(8)
    for s in ("XYZ", "YIY", "ZZI", "IXY"):
        x, z = syk_dots.baselines._mask(s)
        got = syk_dots._apply_rotation(np.eye(8, dtype=complex), x, z, 0.37, n, idx)
        assert np.allclose(got, expm(-1j * 0.37 * hamiltonian_matrix(n, [(s, 1.0)])), atol=1e-12)


def test_patched_groups_do_not_leak_between_calls():
    # baselines.certified_groups moves the middle group in place; with a shared cached list the second call
    # inside one patched context used another group order than the first (fieldnote on issue 456, 36 qubits).
    tk = syk_dots.task(4, 2, 0.4)

    def factors():
        f = syk_dots.baselines.certified_formula(tk, None, order=2, grouping="halves", middle=2, steps=2,
                                                 precision=None)
        return [frozenset((x, z) for x, z, _, _ in g) for g in f.factors]

    with syk_dots.patched(tk, "halves", 2):
        first, second = factors(), factors()
    assert first == second
