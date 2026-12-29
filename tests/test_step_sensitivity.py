import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research"))
sys.path.insert(0, str(ROOT / "site"))
sys.path.insert(0, str(ROOT / "verify"))

import certified  # noqa: E402
import site_pages  # noqa: E402
import step_sensitivity as ss  # noqa: E402


def test_read_formula_meta(tmp_path):
    d = tmp_path / "entry"
    d.mkdir()
    (d / "circuit.txt").write_text("synthesis-formula 2\ntask x\nsteps 7\norder 4\n")
    meta = ss.read_formula_meta(d)
    assert meta == {"steps": 7, "expansion_order": 4}

    c = tmp_path / "circuit"
    c.mkdir()
    (c / "circuit.txt").write_text("synthesis-circuit 1\nH 0\n")
    assert ss.read_formula_meta(c) == {"steps": None, "expansion_order": None}


def test_formula_bound_at_prev_step_direct():
    task = {"terms": [["XX", 1.0], ["ZI", 0.5]], "t": 0.2, "epsilon": 1e-2, "max_work": 10**6}
    # 2-step symmetric Trotter formula for H = XX + 0.5 ZI at t = 0.2 (each step has t/2 = 0.1).
    # Factors: (0.5 * 0.1 ZI) (0.1 XX) (0.5 * 0.1 ZI) -> coefficients per step: 0.025 ZI, 0.1 XX, 0.025 ZI
    f2 = certified.Formula(
        steps=2,
        order=4,
        factors=[[(0, 0b1, 0.025, "")], [(0b11, 0, 0.1, "")], [(0, 0b1, 0.025, "")]],
    )
    b_prev = ss.formula_bound_at_prev_step(f2, task)
    assert b_prev is not None and b_prev > 0
    # At steps=1, rescaling by 2/(2-1) = 2 matches certifying the 1-step formula directly.
    f1 = certified.Formula(
        steps=1,
        order=4,
        factors=[[(0, 0b1, 0.05, "")], [(0b11, 0, 0.2, "")], [(0, 0b1, 0.05, "")]],
    )
    assert abs(b_prev - certified.certify(f1, task)["formula_bound"]) < 1e-12
    # Cannot step down from 1 step.
    assert ss.formula_bound_at_prev_step(f1, task) is None


def test_render_markdown_uses_expansion_order_and_prev_step_bound():
    report = {
        "suite_version": "0.18.0",
        "prev_step_cliff_ratio": 1.5,
        "targets": [
            {
                "target_id": "demo-task",
                "is_family": False,
                "entries": 1,
                "frontier": [
                    {
                        "submission_id": "demo-entry",
                        "training_regime": "general",
                        "baseline": True,
                        "on_frontier": True,
                        "t_count": 4000,
                        "steps": 4,
                        "expansion_order": 6,
                        "t_per_step": 1000.0,
                        "prev_step_bound": 0.00099,
                        "prev_step_bound_over_eps": 0.99,
                    }
                ],
                "best_general": None,
                "min_prev_step_bound_over_eps": 0.99,
                "rounding_sensitive": True,
                "cliff_reason": "formula bound at steps - 1 is 0.99\u03b5",
                "cliff_fieldnote": None,
            }
        ],
    }
    md = ss.render_markdown(report)
    assert "Expansion order" in md
    assert "Bound(r-1) / \u03b5" in md
    assert "1 step share" not in md
    assert "| 4 | 6 | 4,000 | 1,000.0 | 0.99 |" in md


def test_cliff_notes_point_to_existing_fieldnotes():
    for tid, (_reason, path) in ss.CLIFF_NOTES.items():
        assert (ROOT / path).is_file(), f"missing fieldnote for {tid}: {path}"


def test_site_step_context_renders_steps_and_cliff_note():
    tb = {
        "task": {"id": "lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3"},
        "frontier": ["f1"],
    }
    ents = {
        "f1": {
            "receipt": {
                "resources": {"t_count": 1400, "steps": 7},
                "error": {"formula_bound": 5e-4, "epsilon_target": 1e-3},
            }
        },
    }
    html = site_pages.step_context(tb, ents, rel="../")
    assert "Step-count cliff" in html
    assert "<b>7</b> steps" in html
    assert "200 T/step" in html
    assert "formula bound 0.50&epsilon;" in html
    assert "2026-12-25-family-fitted-splitting-pilot" in html

    empty = site_pages.step_context({"task": {"id": "other"}, "frontier": ["c1"]}, {"c1": {"receipt": {}}}, rel="../")
    assert empty == ""
