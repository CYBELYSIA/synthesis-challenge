"""The NMR pilot of fieldnotes/2026-12-27-nmr-spins-pilot.md: the instance, the source checks and the exact pair block."""

import math
import pathlib
import sys

import numpy as np
from scipy.linalg import expm

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ("spikes", "verify", "baselines")]
import baselines as b  # noqa: E402
import beh2_task  # noqa: E402
import nmr_spins as m  # noqa: E402
import verify  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402


def test_instance_is_pinned():
    terms = m.load()
    assert len(terms) == 54
    assert m.terms_sha256(terms) == "d915bf244a6b65e49cfaee6dbe870f79687d953aa4cc52c721d30216631fd835"
    assert m.T == 0.7
    assert math.isclose(m.spread(), 4.512330, abs_tol=1e-6)


def test_paper_figures():
    nu = m.offsets()
    assert math.isclose(abs(m.COUPLINGS[12, 13] / (nu[12] - nu[13])), 0.505, abs_tol=5e-4)
    h = [v for a, v in nu.items() if m.SPINS[a][0] == "1H"]
    assert 1515 < max(h) - min(h) < 1525


def test_exact_pair_block():
    for g in m.pair_groups()[0]:
        gates = m.exact_pair_gates(g, 0.37, None, None, b.ExactRz())
        circuit = [(verify.Rz(x[0][1]), (x[1],)) if isinstance(x[0], tuple) else (x[0], tuple(x[1:])) for x in gates]
        assert b._circuit_error(m.N, circuit, expm(-0.37j * hamiltonian_matrix(m.N, g))) < 1e-12


def test_import_leaves_beh2_task_alone():
    assert beh2_task.N == 10 and beh2_task.T == 0.48 and beh2_task.load is not m.load
