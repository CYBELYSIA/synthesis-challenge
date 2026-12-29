"""Tests for dual unitary vs measurement-assisted uncomputation accounting (#526)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))

import site_block  # noqa: E402
import site_pages  # noqa: E402


def test_measurement_assisted_estimate_balanced_and_pairs():
    # Pure AND/AND_UNC circuit (e.g. FeMoco double-factorization-style balanced pairs):
    # 1,000 AND + 1,000 AND_UNC = 2,000 and_gadgets -> 8,000 T unitary vs 4,000 T measurement-assisted.
    res = {"t_per_use": 8000, "and_gadgets": 2000, "alpha": 100.0}
    est = site_block.measurement_assisted_estimate(res)
    assert est is not None
    assert est["saved_t"] == 4000
    assert est["non_and_t"] == 0
    assert est["t_per_use_meas_eq"] == 4000
    assert est["alpha_x_t_meas_eq"] == 400000.0
    assert "balanced (AND, AND_UNC)" in est["assumptions"]
    assert "Unranked" in est["assumptions"]


def test_measurement_assisted_estimate_preserves_non_and_t():
    # 100 AND + 100 AND_UNC = 200 and_gadgets (800 T) + 300 non-AND T = 1,100 T unitary.
    # Removing 100 AND_UNC (400 T) leaves 400 + 300 = 700 T measurement-assisted.
    res = {"t_per_use": 1100, "and_gadgets": 200, "alpha": 10.0}
    est = site_block.measurement_assisted_estimate(res)
    assert est is not None
    assert est["saved_t"] == 400
    assert est["non_and_t"] == 300
    assert est["t_per_use_meas_eq"] == 700
    assert est["alpha_x_t_meas_eq"] == 7000.0


def test_measurement_assisted_estimate_missing_fields():
    assert site_block.measurement_assisted_estimate({}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": 100}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": 100, "and_gadgets": -1}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": True, "and_gadgets": 0}) is None


def test_block_table_renders_unranked_meas_eq_column():
    head = site_pages.block_table_head()
    assert "T (meas. eq.)" in head
    assert "not ranked" in head
    entry = {
        "id": "baseline-be-femoco-example",
        "baseline": True,
        "level": "record",
        "badges": [],
        "envelope": {"authors": ["@tester"], "method": {"tags": []}, "provenance": {}},
        "receipt": {
            "resources": {
                "alpha_x_t": 800000.0,
                "t_depth": 500,
                "logical_qubits": 1200,
                "alpha": 100.0,
                "t_per_use": 8000,
                "qpe_uses": 1000,
                "and_gadgets": 2000,
            },
            "error": {"achieved_error": 1e-4, "delta_target": 1e-3},
        },
    }
    row = site_pages.block_entry_row(entry)
    assert "T per use (meas. eq.), not ranked" in row
    assert "4,000" in row
    assert "8,000" in row
