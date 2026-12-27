"""research/kit/groupexp.py and spikes/issue317_rewriters.py: each circuit is the operator it claims, on small systems."""

import pathlib
import random
import sys

import numpy as np
import pytest
import scipy.linalg as sl

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(ROOT / "spikes"))
import issue317_rewriters as rewriters  # noqa: E402
import verify  # noqa: E402
from hamiltonian import pauli_matrix  # noqa: E402
from kit import errors, groupexp, rotations  # noqa: E402

EXACT = rotations.ExactRz()


def isometry(n_total, n, gates):
    """The circuit on |x>|0...0>, read back on the ancillas' |0...0>; the rest must vanish."""
    gates = [["RZ", g[1], g[0][1]] if isinstance(g[0], tuple) else g for g in gates]
    V = np.asarray(verify.simulate_isometry(n_total, n, errors._tuples(gates))[0])
    kept = V[:: 1 << (n_total - n)]
    assert abs(np.linalg.norm(kept) ** 2 - (1 << n)) < 1e-9  # the ancillas come back clean
    return kept


def distance(A, B):
    ov = np.vdot(A.ravel(), B.ravel())
    return np.linalg.norm(B - ov / abs(ov) * A, 2)


def target(block, dt, controlled):
    U = sl.expm(-1j * dt * sum(c * pauli_matrix(len(p), p) for p, c in block))
    if not controlled:
        return U
    d = U.shape[0]
    return np.block([[np.eye(d), np.zeros((d, d))], [np.zeros((d, d)), U]])


def double_excitation(h1, h2, h3, z=""):
    """The eight strings of one real double excitation with the coefficients of the paper's equation for H_gen."""
    coefficients = {"XXXX": -h1 - h2 + h3, "YYYY": -h1 - h2 + h3, "XXYY": h1 - h2 + h3, "YYXX": h1 - h2 + h3,
                    "YXYX": -h1 - h2 - h3, "XYXY": -h1 - h2 - h3, "YXXY": -h1 + h2 + h3, "XYYX": -h1 + h2 + h3}
    return [(p[:2] + z + p[2:], c / 8) for p, c in coefficients.items()]


BLOCKS = {
    "case-iii": double_excitation(0.3, -0.17, 0.08),
    "case-iii-with-z": double_excitation(0.3, -0.17, 0.08, "ZZ"),
    "exchange": [("XX", 0.5), ("YY", 0.5), ("ZZ", 0.5)],
    "hopping": [("XZX", 0.4), ("YZY", 0.4)],
    "site": [("ZI", 0.3), ("IZ", 0.3), ("ZZ", 0.2)],
}


@pytest.mark.parametrize("name", sorted(BLOCKS))
@pytest.mark.parametrize("controlled", [False, True])
def test_lemma_is_the_exponential(name, controlled):
    block, dt, ancillas = BLOCKS[name], 0.7, 3
    n = len(block[0][0]) + controlled
    shifts = []
    built = groupexp.lemma_gates(block, dt, EXACT, None, list(range(n, n + ancillas)), int(controlled),
                                 0 if controlled else None, shifts)
    assert built is not None
    gates, _ = built
    if shifts:
        gates = gates + [["RZ", 0, -sum(shifts)]]
    V = isometry(n + ancillas, n, gates)
    assert distance(target(block, dt, controlled), V) < 1e-10


def test_case_iii_takes_three_rotations_and_three_ands():
    """The paper's Case III: three (controlled) rotations; the shared ladder needs three ANDs, 24 T gates."""
    gates, count = groupexp.lemma_gates(BLOCKS["case-iii"], 0.7, EXACT, None, [4, 5])
    assert count == 3
    assert rotations.t_count(gates) == 24


def test_pieces_refuse_a_non_affine_size():
    phi = [0.0, 1.0, 1.0, 1.0]  # the size 1 sits on three states, not an affine subspace
    assert groupexp.pieces(phi, 2, 0.0) is None


def random_circuit(rng, n, length):
    gates = []
    for _ in range(length):
        r = rng.random()
        if r < 0.35:
            gates.append([rng.choice(["T", "Tdg"]), rng.randrange(n)])
        elif r < 0.65:
            gates.append([rng.choice(["H", "S", "Sdg", "X", "Y", "Z"]), rng.randrange(n)])
        else:
            a, b = rng.sample(range(n), 2)
            gates.append([rng.choice(["CNOT", "CZ"]), a, b])
    return gates


@pytest.mark.parametrize("seed", range(40))
def test_fold_and_merge_keep_the_unitary(seed):
    rng = random.Random(seed)
    n = rng.choice([2, 3, 4])
    gates = random_circuit(rng, n, rng.randint(10, 40))
    U = isometry(n, n, gates)
    for rewrite in (rewriters.fold, rewriters.merge):
        assert distance(U, isometry(n, n, rewrite(n, gates))) < 1e-10
    merged = rewriters.merge(n, gates)
    assert sum(g[0] in ("T", "Tdg") for g in merged) == rewriters.pauli_merge(n, gates)
    terms, _, _ = rewriters.phase_polynomial(n, gates)
    folded = rewriters.fold(n, gates)
    assert sum(g[0] in ("T", "Tdg") for g in folded) == sum(c % 2 for c in terms.values())


def test_merge_crosses_a_hadamard_that_folding_cannot():
    """T, then H H around nothing on that qubit's Z: H T H H T H on X is two rotations about X, which merge."""
    gates = [["H", 0], ["T", 0], ["H", 0], ["CNOT", 1, 0], ["CNOT", 1, 0], ["H", 0], ["T", 0], ["H", 0]]
    assert rewriters.pauli_merge(2, gates) == 0
    terms, _, _ = rewriters.phase_polynomial(2, gates)
    assert sum(c % 2 for c in terms.values()) == 2
