"""The error-per-site spike (issue 281): its rules, its task, the scaling of the rows it stores, and its records."""

import json
import math
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spikes"))
import error_per_site as spike  # noqa: E402

certified, baselines = spike.certified, spike.baselines


def test_rules():
    assert spike.RULES["R1"](0.97) == pytest.approx(0.05) == spike.RULES["R1"](2.91)
    assert spike.RULES["R2"](0.97) == pytest.approx(0.24735)
    assert spike.RULES["R2"](2.91) == pytest.approx(0.74205)
    assert spike.RULES["fixed"](2.91) == 1e-3


def test_task_changes_only_epsilon_and_t():
    committed = json.loads(spike.TASK_FILE.read_text())
    tk = spike.task_at(2.91, 0.7)
    assert (tk["t"], tk["epsilon"]) == (2.91, 0.7)
    assert {k: v for k, v in tk.items() if k not in ("t", "epsilon")} == \
        {k: v for k, v in committed.items() if k not in ("t", "epsilon")}
    assert committed["max_work"] == 60_000_000 and committed["system_qubits"] == 2 * spike.N_SITES


def small_task(t):
    terms = [[p, c] for p, c in json.loads(spike.TASK_FILE.read_text())["terms"]]
    # The 2 x 2 corner of the lattice: sites 0, 1, 5, 6, so the hops and on-site terms among qubits 0-3 and 10-13.
    keep = {0, 1, 2, 3, 10, 11, 12, 13}
    small = [[p, c] for p, c in terms if all(ch == "I" or q in keep for q, ch in enumerate(p))]
    return {"id": "x", "model": "hubbard_grid", "target_qubits": 100, "t": t, "epsilon": 1e-3,
            "max_work": 10 ** 8, "max_terms": 20000, "terms": small}


@pytest.mark.parametrize("order", [2, 4])
def test_rows_scale_as_t_to_the_m_plus_1(order):
    """What `tune` relies on: rows computed at t = 0.97 give the rows at any t."""
    def rows(t):
        tk = small_task(t)
        unit = baselines.certified_formula(tk, None, order=order, grouping="hopping-colours", middle=0, steps=1,
                                           precision=None)
        return certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                      certified.hamiltonian(tk), unit.order, certified._Work(10 ** 8))
    base, longer = rows(spike.T0), rows(2.91)
    assert any(c > 0 for c in base)
    for m, (a, b) in enumerate(zip(base, longer)):
        assert b == pytest.approx(a * (2.91 / spike.T0) ** (m + 1), rel=1e-9, abs=1e-9)


def test_stored_rows_and_records():
    rows = json.loads(spike.ROWS_FILE.read_text())
    assert rows["4/0"]["work"] == 49_102_862  # the committed baseline's work, as the honeycomb pilot measured
    assert rows["2/2"]["factors"] == 9 and rows["4/0"]["factors"] == 41
    tuned = [json.loads(line) for line in spike.ROWS_FILE.with_name("error_per_site_tuned.jsonl").open()]
    today = [r for r in tuned if r["rule"] == "fixed" and r["order"] == 4]
    assert today and today[0]["steps"] == 53 and today[0]["t_count"] == 18_419_620  # the committed baseline
    for r in tuned:
        assert r["certified_error"] <= spike.LIMIT * r["eps"] and r["passed"]
        assert r["slack_over_eps"] <= 1e-3
        assert math.isclose(r["error_over_eps"], r["certified_error"] / r["eps"])
