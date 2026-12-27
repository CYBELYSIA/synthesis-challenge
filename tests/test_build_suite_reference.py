"""Regression tests for build_suite.expm_vs_eigh_check (issue #427)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ("verify", "suite/generate")]

import build_suite  # noqa: E402
from hamiltonian import hamiltonian_matrix  # noqa: E402


def test_expm_vs_eigh_check_uses_evd_driver(monkeypatch):
    """build_suite.expm_vs_eigh_check must pass driver='evd' to scipy.linalg.eigh."""
    seen = []
    real_eigh = build_suite.eigh

    def spy_eigh(H, **kwargs):
        seen.append(kwargs.get("driver"))
        return real_eigh(H, **kwargs)

    monkeypatch.setattr(build_suite, "eigh", spy_eigh)
    H = hamiltonian_matrix(4, build_suite.h2_sto3g_jw())
    _, ref_delta = build_suite.expm_vs_eigh_check(H, 1.5)
    assert seen == ["evd"]
    assert ref_delta < build_suite.REFERENCE_TOL


def test_expm_vs_eigh_check_passes_degenerate_10q_tasks():
    """10-qubit degenerate spectra stay well below REFERENCE_TOL with driver='evd'."""
    H_heis = hamiltonian_matrix(10, build_suite.BUILDERS["heisenberg_10q_obc_disordered"]())
    _, delta_heis = build_suite.expm_vs_eigh_check(H_heis, 0.11)
    assert delta_heis < build_suite.REFERENCE_TOL

    beh2_terms, _ = build_suite.molecular_data("beh2_stretched_sto3g_fc_4e5o_jw")
    H_beh2 = hamiltonian_matrix(10, beh2_terms)
    _, delta_beh2 = build_suite.expm_vs_eigh_check(H_beh2, 0.48)
    assert delta_beh2 < build_suite.REFERENCE_TOL
