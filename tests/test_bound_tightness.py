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
    """Fail when bound_tightness.json drifts from the generator, including certified_py_sha256.

    Any PR that edits verify/certified.py must regenerate calibration/bound_tightness.json
    so the recorded bound tightness figures stay in sync with the verifier.
    """
    path = ROOT / "calibration" / "bound_tightness.json"
    assert path.is_file()
    current = json.loads(path.read_text(encoding="utf-8"))
    expected = bound_tightness.build_report()
    assert current == expected


def test_expansion_map_uses_baselines():
    sys.path.insert(0, str(ROOT / "baselines"))
    import baselines  # noqa: E402
    assert bound_tightness.DEFAULT_EXPANSION == baselines.CERTIFIED_EXPANSION
    assert bound_tightness.EXPANSION_BY_MODEL is baselines.CERTIFIED_EXPANSION_BY_MODEL


def test_bound_quality_html_renders_for_bound_tasks():
    # Non-bound task renders nothing
    assert site_pages.bound_quality_html({"id": "x", "check": "exact"}) == ""
    # Bound task with cap limitation and calibrated ratio
    html_6x6 = site_pages.bound_quality_html(
        {"id": "lattice-evolution.heisenberg-6x6-36q-t0.4-eps1e-3", "check": "bound"}
    )
    assert "Bound quality" in html_6x6
    assert "<section" not in html_6x6
    assert "132-512x" in html_6x6
    assert "Ratio source" in html_6x6
    assert "2026-12-26" in html_6x6
    assert "Reference expansion order" in html_6x6
    assert "<dd>4</dd>" in html_6x6
    # Chains and TFIM use calibrated fieldnote ratios
    html_chain = site_pages.bound_quality_html(
        {"id": "lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3", "check": "bound"}
    )
    assert "5.7-20x" in html_chain and "2026-12-24" in html_chain
    html_hubbard = site_pages.bound_quality_html(
        {"id": "lattice-evolution.hubbard-chain-100q-t0.97-eps1e-3", "check": "bound"}
    )
    assert "10-29x" in html_hubbard and "2026-12-24" in html_hubbard
    html_tfim = site_pages.bound_quality_html(
        {"id": "lattice-evolution.tfim-10x10-100q-t0.4-eps1e-3", "check": "bound"}
    )
    assert "33-131x" in html_tfim and "2026-12-24" in html_tfim
    # Bound task with unknown ratio
    html_unknown = site_pages.bound_quality_html(
        {"id": "lattice-evolution.schwinger-truncated-100q-t0.38-eps1e-3", "check": "bound"}
    )
    assert "unknown" in html_unknown
    # Missing calibration task flags clearly
    html_missing = site_pages.bound_quality_html({"id": "nonexistent-bound-task", "check": "bound"})
    assert "Missing calibration" in html_missing and "<section" not in html_missing
