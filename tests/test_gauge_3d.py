"""spikes/gauge_3d.py: the SU(2) expansion follows the paper's own counts and identities, and the Z2 model is as stated."""

import itertools
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "spikes")]
spike = pytest.importorskip("gauge_3d")


@pytest.mark.parametrize("dims,n", [((2, 2, 2), 5), ((2, 3, 3), 16), ((3, 3, 3), 28), ((4, 4, 4), 81)])
def test_the_qubits_are_those_of_table_1_and_equation_14(dims, n):
    lat = spike.SU2(*dims)
    assert lat.n == n
    if len(set(dims)) == 1:
        assert spike.su2_qubits(dims[0]) == n


def test_the_loops_of_equation_17_have_10_and_12_links_and_obey_equations_10_and_12():
    L = spike.SU2.loop
    assert [len(L(k, 0, 0, 0)) for k in "abcdAB"] == [10, 10, 10, 10, 12, 12]
    assert L("c", 0, 1, 0) == L("c", 0, 0, 0) ^ L("a", 0, 1, 0) ^ L("b", 0, 1, 0) ^ L("B", 1, 1, -1)
    assert L("c", 0, -1, 0) ^ L("d", 0, 0, 0) == L("B", 1, 0, -1)
    for k in "abcdAB":  # the controls of (19) are links next to the loop, never on it
        assert not {tuple(c) for c in spike.SU2.CONTROLS[k]} & L(k, 0, 0, 0)


def test_the_su2_hamiltonian_is_real_and_hermitian():
    lat = spike.SU2(2, 2, 3)
    terms, worst = lat.pauli_terms()
    assert worst == 0.0 and len(terms) == 488
    H = spike.sparse_h(terms, lat.n)
    assert abs(H - H.getH()).max() < 1e-12


def test_the_z2_lattice_has_its_stars_plaquettes_and_fields():
    groups, n = spike.z2_terms((4, 4, 2))
    stars, pxy, pxz, pyz, fz, fx = groups
    assert n == 96 and [len(g) for g in groups] == [32, 32, 32, 32, 96, 96]
    assert all(p.count("Z") == 6 for p, _ in stars) and all(p.count("X") == 4 for p, _ in pxy + pxz + pyz)
    for (a, _), (b, _) in itertools.product(stars, pxy + pxz + pyz):  # stars and plaquettes always share 0 or 2 links
        assert sum(x != "I" and y != "I" for x, y in zip(a, b)) % 2 == 0
