"""Tests for dual unitary vs measurement-assisted uncomputation accounting (#526)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
sys.path.insert(0, str(ROOT / "verify"))

import be_staged  # noqa: E402
import block_encoding as be  # noqa: E402
import site_block  # noqa: E402
import site_pages  # noqa: E402


def test_measurement_assisted_estimate_balanced_and_pairs():
    # 1,000 AND + 1,000 AND_UNC = 2,000 and_gadgets -> 8,000 T unitary vs 4,000 T measurement-assisted.
    res = {"t_per_use": 8000, "and_gadgets": 2000, "and_unc_gadgets": 1000, "alpha": 100.0}
    est = site_block.measurement_assisted_estimate(res)
    assert est is not None
    assert est["saved_t"] == 4000
    assert est["non_and_t"] == 0
    assert est["and_unc_gadgets"] == 1000
    assert est["t_per_use_meas_eq"] == 4000
    assert est["alpha_x_t_meas_eq"] == 400000.0
    assert "Unranked" in est["assumptions"]


def test_measurement_assisted_estimate_unbalanced_and_and_unc():
    # 3 forward ANDs (12 T) + 1 AND_UNC (4 T) + 5 non-AND T = 21 T unitary.
    # Exact subtraction removes only the 1 AND_UNC (4 T), leaving 17 T.
    res = {"t_per_use": 21, "and_gadgets": 4, "and_unc_gadgets": 1, "alpha": 2.0}
    est = site_block.measurement_assisted_estimate(res)
    assert est is not None
    assert est["saved_t"] == 4
    assert est["non_and_t"] == 5
    assert est["t_per_use_meas_eq"] == 17
    assert est["alpha_x_t_meas_eq"] == 34.0


def test_verifier_and_staged_feed_report_exact_and_unc_gadgets():
    ops = [("AND", 0, 1, 2), ("AND", 0, 1, 3), ("AND_UNC", 0, 1, 2)]
    fig = be.resources({"n": 4, "pg": (), "ops": ops})
    assert fig["and_gadgets"] == 3
    assert fig["and_unc_gadgets"] == 1
    assert fig["t_per_use"] == 12

    feed = be_staged.Feed((), 4, ["block-encoding v1"])
    for op in ops:
        feed.op(op)
    sfig = feed.result(4)
    assert sfig["and_gadgets"] == 3
    assert sfig["and_unc_gadgets"] == 1
    assert sfig["t_per_use"] == 12


def test_measurement_assisted_estimate_missing_fields():
    assert site_block.measurement_assisted_estimate({}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": 100}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": 100, "and_gadgets": 20}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": 100, "and_unc_gadgets": -1}) is None
    assert site_block.measurement_assisted_estimate({"t_per_use": True, "and_unc_gadgets": 0}) is None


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
                "and_unc_gadgets": 1000,
            },
            "error": {"achieved_error": 1e-4, "delta_target": 1e-3},
        },
    }
    row = site_pages.block_entry_row(entry)
    assert "T per use (meas. eq.), not ranked" in row
    assert "4,000" in row
    assert "8,000" in row
