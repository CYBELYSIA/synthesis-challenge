"""Tests for bound-tightness calibration report (#523)."""

import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "calibration"))
sys.path.insert(0, str(ROOT / "site"))

import bound_tightness  # noqa: E402
import site_pages  # noqa: E402


def test_bound_tightness_json_matches_generator():
    path = ROOT / "calibration" / "bound_tightness.json"
    assert path.is_file()
    current = json.loads(path.read_text(encoding="utf-8"))
    expected = bound_tightness.build_report()
    assert current == expected


def test_expansion_map_matches_baselines():
    sys.path.insert(0, str(ROOT / "baselines"))
    import baselines  # noqa: E402
    assert bound_tightness.DEFAULT_EXPANSION == baselines.CERTIFIED_EXPANSION
    assert bound_tightness.EXPANSION_BY_MODEL == baselines.CERTIFIED_EXPANSION_BY_MODEL


def test_bound_quality_html_renders_for_bound_tasks():
    # Non-bound task renders nothing
    assert site_pages.bound_quality_html({"id": "x", "check": "exact"}) == ""
    # Bound task with cap limitation and calibrated ratio
    html_6x6 = site_pages.bound_quality_html(
        {"id": "lattice-evolution.heisenberg-6x6-36q-t0.4-eps1e-3", "check": "bound"}
    )
    assert "Bound quality" in html_6x6
    assert "132-512x" in html_6x6
    assert "capped below default order 6" in html_6x6
    # Bound task with unknown ratio
    html_tfim = site_pages.bound_quality_html(
        {"id": "lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3", "check": "bound"}
    )
    assert "unknown" in html_tfim
    # Missing calibration task flags clearly
    html_missing = site_pages.bound_quality_html({"id": "nonexistent-bound-task", "check": "bound"})
    assert "Missing calibration" in html_missing
