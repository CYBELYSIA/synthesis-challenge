import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(ROOT / "site"))

import site_pages  # noqa: E402
import step_sensitivity as ss  # noqa: E402


def test_read_formula_meta_and_step_share(tmp_path):
    d = tmp_path / "entry"
    d.mkdir()
    (d / "circuit.txt").write_text("synthesis-formula 2\ntask x\nsteps 7\norder 4\n")
    meta = ss.read_formula_meta(d)
    assert meta == {"steps": 7, "order": 4}
    assert round(ss.step_share(meta["steps"]), 4) == round(1 / 7, 4)

    c = tmp_path / "circuit"
    c.mkdir()
    (c / "circuit.txt").write_text("synthesis-circuit 1\nH 0\n")
    assert ss.read_formula_meta(c) == {"steps": None, "order": None}


def test_cliff_notes_point_to_existing_fieldnotes():
    for tid, (_reason, path) in ss.CLIFF_NOTES.items():
        assert (ROOT / path).is_file(), f"missing fieldnote for {tid}: {path}"


def test_site_step_context_renders_steps_and_cliff_note():
    tb = {
        "task": {"id": "lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3"},
        "frontier": ["f1"],
    }
    ents = {
        "f1": {"receipt": {"resources": {"t_count": 1400}, "error": {"steps": 7}}},
    }
    html = site_pages.step_context(tb, ents, rel="../")
    assert "Step-count cliff" in html
    assert "<b>7</b> steps" in html
    assert "14.3% of T" in html
    assert "rounding-sensitive" in html
    assert "2026-12-25-family-fitted-splitting-pilot" in html

    empty = site_pages.step_context({"task": {"id": "other"}, "frontier": ["c1"]}, {"c1": {"receipt": {}}}, rel="../")
    assert empty == ""
