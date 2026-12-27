"""verify/time_ordered.py: the target of a driven task, and its bound."""

import json
import math
import pathlib
import sys

import numpy as np
import pytest
from scipy.linalg import expm

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "verify"), str(ROOT / "suite" / "generate")]

import time_ordered  # noqa: E402
import verify  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402

SUITE = verify.load_suite()
DRIVEN = [t["id"] for t in SUITE["tasks"] if t["model"] == "driven_heisenberg_chain"]


def small(n=4, T=2.0, steps=4, degree=12, order=24, freq=None):
    import build_suite
    static, drive = build_suite.driven_heisenberg_chain(n)
    if freq is not None:
        drive = [[p, a, ph, freq] for p, a, ph, _ in drive]
    return {"id": "small", "system_qubits": n, "t": T, "terms": [[p, c] for p, c in static], "drive": drive,
            "integrator": {"steps": steps, "degree": degree, "order": order}}


def cf4(task, steps):
    """An independent integrator: the fourth-order commutator-free Magnus operator with two exponentials."""
    n, T = task["system_qubits"], task["t"]
    H0 = hamiltonian_matrix(n, [(p, c) for p, c in task["terms"]])
    Z = [np.diag(hamiltonian_matrix(n, [(p, 1.0)])) for p, _, _, _ in task["drive"]]
    c1, c2 = 0.5 - math.sqrt(3) / 6, 0.5 + math.sqrt(3) / 6
    a1, a2 = 0.25 + math.sqrt(3) / 6, 0.25 - math.sqrt(3) / 6

    def D(t):
        return sum(a * math.cos(ph + w * t) * z for (_, a, ph, w), z in zip(task["drive"], Z))
    h, U = T / steps, np.eye(1 << n, dtype=complex)
    for k in range(steps):
        t = k * h
        for w1, w2 in ((a1, a2), (a2, a1)):
            U = expm(-1j * h * ((w1 + w2) * H0 + np.diag(w1 * D(t + c1 * h) + w2 * D(t + c2 * h)))) @ U
    return U


def test_constant_drive_is_expm():
    task = small(freq=0.0)
    U, parts = time_ordered.propagator(task)
    H = hamiltonian_matrix(4, [(p, c) for p, c in task["terms"]] + [(p, a * math.cos(ph)) for p, a, ph, _ in
                                                                     task["drive"]])
    assert np.linalg.norm(U - expm(-1j * H * task["t"]), 2) < parts["bound"] + 1e-13
    assert parts["bound"] < 1e-12


def test_agrees_with_an_independent_integrator():
    task = small()
    U, parts = time_ordered.propagator(task)
    a, b = (np.linalg.norm(U - cf4(task, r), 2) for r in (64, 128))
    assert b < 1e-9 and 12 < a / b < 20  # the reference converges to U at fourth order


def test_the_bound_holds_where_it_is_large():
    """A low degree and order make the proven parts large; the error must stay below them."""
    exact, _ = time_ordered.propagator(small())
    for degree, order in ((1, 24), (2, 24), (12, 6), (3, 8)):
        try:
            U, parts = time_ordered.propagator(small(degree=degree, order=order))
        except ValueError:  # an order too low for the step is refused, never trusted
            continue
        err = np.linalg.norm(U - exact, 2)
        assert err <= parts["bound"], (degree, order, err, parts)
        assert parts["bound"] > 1e-10  # these really are cases where the bound has work to do


def test_malformed_drives_are_refused():
    good = small()
    assert time_ordered.drive_problem(good) is None
    for bad in ([["XIII", 0.1, 0.0, 1.0]], [["ZII", 0.1, 0.0, 1.0]], [["ZIII", 0.1, 0.0]], [["IIII", 0.1, 0.0, 1.0]],
                [["ZIII", float("nan"), 0.0, 1.0]], [["ZIII", True, 0.0, 1.0]], []):
        assert time_ordered.drive_problem({**good, "drive": bad})
    assert time_ordered.drive_problem({**good, "integrator": {"steps": 4, "degree": 12}})
    with pytest.raises(ValueError):
        time_ordered.propagator({**good, "drive": [["XIII", 0.1, 0.0, 1.0]]})


@pytest.mark.parametrize("tid", DRIVEN)
def test_driven_task_file(tid):
    task, _ = verify.load_task(tid)
    assert task["target"] == "time-ordered" and not task["controlled"]
    U, parts = time_ordered.propagator(task)
    assert parts["bound"] <= task["target_error_bound"] <= SUITE["numerical_margin"]["floor"] / 10
    assert parts["drive"] + parts["series"] < 1e-13  # the proven parts are far below the rounding estimate
    assert np.linalg.norm(U.conj().T @ U - np.eye(U.shape[0]), 2) < 1e-12
    assert verify.target_unitary(task) is verify.target_unitary(task)  # cached once per process
    assert task["identity_circuit_error"] >= SUITE["identity_floor_factor"] * SUITE["epsilon"]


def test_a_drive_needs_its_target_field():
    tid = DRIVEN[0]
    task, _ = verify.load_task(tid)
    for bad in ({k: v for k, v in task.items() if k != "target"}, {k: v for k, v in task.items() if k != "drive"},
                {**task, "target": "expm"}):
        with pytest.raises(ValueError):
            verify.target_unitary(bad)


def test_task_file_matches_the_builder():
    import build_suite
    tid = DRIVEN[0]
    task, _ = verify.load_task(tid)
    static, drive = build_suite.driven_heisenberg_chain(task["system_qubits"])
    assert task["terms"] == [[p, c] for p, c in static] and task["drive"] == drive
    assert json.loads(json.dumps(drive)) == drive  # the doubles round-trip, so the file defines the target
