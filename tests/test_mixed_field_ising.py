"""The mixed-field Ising spike: its terms against Eq. S14 of arXiv:2607.16116, its groups, and the bound (Pauli and
patch norm) against the exact error at 8 qubits."""

import itertools
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "spikes"), str(ROOT / "verify")]
import mixed_field_ising as spike  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402

X, Z, I2 = np.array([[0.0, 1.0], [1.0, 0.0]]), np.diag([1.0, -1.0]), np.eye(2)


def _on(n, ops):
    """The Kronecker product with ops[q] on qubit q, qubit 0 the most significant bit, as hamiltonian_matrix."""
    out = np.array([[1.0]])
    for q in range(n):
        out = np.kron(out, ops.get(q, I2))
    return out


def test_terms_are_eq_s14_at_eight_qubits():
    n = 8
    H = sum(spike.HX * _on(n, {j: X}) + spike.HZ * _on(n, {j: Z}) for j in range(n))
    H = H + sum(spike.J * _on(n, {j: X, j + 1: X}) for j in range(n - 1))
    assert np.allclose(hamiltonian_matrix(n, spike.terms(n)), H)


def test_census_at_100():
    tk = spike.task()
    assert len(tk["terms"]) == 299 and len({p for p, _ in tk["terms"]}) == 299
    assert tk["lambda1_t"] == pytest.approx(269 * 50)
    groups = spike.baselines.split_terms([(p, c) for p, c in tk["terms"]], spike.GROUPING)
    assert [len(g) for g in groups] == [199, 100]
    for g in groups:
        assert all(spike.baselines._commute(p, q) for (p, _), (q, _) in itertools.combinations(g, 2))


def _matrix(n, factor):
    strings = [("".join("IXZY"[(x >> q & 1) + 2 * (z >> q & 1)] for q in range(n)), c) for x, z, c, _ in factor]
    return hamiltonian_matrix(n, strings)


@pytest.mark.parametrize("order", [4, "bm4"])
@pytest.mark.parametrize("middle", [0, 1])
def test_bound_is_above_the_exact_error_at_eight_qubits(order, middle):
    n, t, steps = 8, 2.0, 3
    tk = spike.task(n, t)
    tk["patch_windows"] = {"shape": "chain", "width": 4}
    _, patch, _ = spike.unit_rows(tk, order, middle, True)
    _, pauli, _ = spike.unit_rows(tk, order, middle, False)
    unit, _, _ = spike.unit_rows(spike.task(n, t / steps), order, middle, False)
    S = np.eye(1 << n, dtype=complex)
    for factor in unit.factors:
        w, V = np.linalg.eigh(_matrix(n, factor))
        S = (V * np.exp(-1j * w)) @ V.conj().T @ S
    w, V = np.linalg.eigh(hamiltonian_matrix(n, tk["terms"]))
    exact = (V * np.exp(-1j * t * w)) @ V.conj().T
    error = np.linalg.norm(np.linalg.matrix_power(S, steps) - exact, 2)
    assert 1e-9 < error <= spike.bound_at(patch, steps) <= spike.bound_at(pauli, steps) * (1 + 1e-6)


def test_the_suites_builder_gives_the_piloted_model():
    """The task lists the spike's terms in the same order, with the windows, time and cap the pilot measured."""
    import verify
    task, _ = verify.load_task("lattice-evolution.ising-mixed-chain-100q-t50-eps1e-3")
    pilot = spike.task()
    assert task["terms"] == pilot["terms"]
    assert (task["t"], task["epsilon"], task["max_work"], task["lambda1_t"], task["patch_windows"]) == (
        pilot["t"], pilot["epsilon"], pilot["max_work"], pilot["lambda1_t"], pilot["patch_windows"])
    assert spike.baselines.CERTIFIED_GROUPING[task["model"]] == spike.GROUPING
    assert spike.baselines.certified_expansion(task) == spike.EXPANSION
