"""spikes/time_dependent.py, the pilot of issue 309: its target integrator and its two families of formulas."""

import math
import pathlib
import sys

import numpy as np
import pytest
from scipy.linalg import expm

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "spikes"), str(ROOT / "verify"), str(ROOT / "baselines"), str(ROOT)]

import time_dependent as td  # noqa: E402


@pytest.fixture(scope="module")
def small():
    inst = td.instance(4, T=2.0)
    U, bound, parts = td.target(inst, steps=4)
    return inst, U, bound, parts


def test_the_instance_is_eq_34_with_the_pinned_drive():
    inst = td.instance(8)
    assert inst["T"] == 8.0 and inst["scale"] == 1 / 32 and len(inst["static"]) == 21
    assert inst["phi"][2] == pytest.approx(math.pi / 2) and inst["omega"][0] == 1 and inst["omega"][-1] == 2
    assert td.field_coeffs(inst, 0.0)[0] == pytest.approx(1 / 32)


def test_the_bound_is_small_and_covers_an_independent_integrator(small):
    inst, U, bound, parts = small
    assert bound < 1e-11 and parts["drive"] + parts["series"] < 1e-14
    a, b = (np.linalg.norm(U - td.reference_cf4(inst, r), 2) for r in (32, 64))
    assert b < 1e-8 and 12 < a / b < 20  # the reference converges to U at fourth order


def test_a_constant_drive_gives_expm():
    inst = {**td.instance(4, T=2.0), "omega": [0.0] * 4}
    U, bound, _ = td.target(inst, steps=2)
    import hamiltonian
    H = hamiltonian.hamiltonian_matrix(4, td.hamiltonian_terms(inst, 0.0))
    assert np.linalg.norm(U - expm(-1j * 2.0 * H), 2) <= bound + 1e-13


def test_the_formulas_have_their_orders(small):
    """Exact rotations: the fourth-order CFQM with fourth-order sweeps, and time-dependent S4, gain 16x per halving."""
    from research.kit import rotations
    inst, U, _, _ = small
    for formula, order in (("td-s2", 2), ("cf4-s2", 2), ("td-s4", 4), ("cf4-s4", 4)):
        e = [td.circuit_error(inst, td.circuit(inst, "pauli", formula, r, rotations.ExactRz(), None), U) for r in (8, 16)]
        assert e[0] / e[1] == pytest.approx(2 ** order, rel=0.25), formula


def test_cfqm_with_second_order_sweeps_is_two_sweeps_per_step(small):
    inst = small[0]
    cf = td.schedule(inst, "pauli", "cf4-s2", 3)
    s2 = td.schedule(inst, "pauli", "td-s2", 6)
    assert [k for k, _ in cf] == [k for k, _ in s2]  # the same circuit structure, only the field's angles differ
    static = {p for p, _ in inst["static"]}
    for (_, a), (_, b) in zip(cf, s2):
        assert all(a[p] == pytest.approx(b[p]) for p in a if p in static)
