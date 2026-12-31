"""Tests for versioned significance rules and merge-position dispatch (issue #640)."""

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
for p in (ROOT / "verify", ROOT / "site"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

import frontier  # noqa: E402
import site_data  # noqa: E402


def _be(sid, axt, depth, qubits, *, baseline=False):
    return {
        "submission_id": sid,
        "passed": True,
        "baseline": baseline,
        "resources": {"alpha_x_t": float(axt), "t_depth": depth, "logical_qubits": qubits},
    }


def _evo(sid, t_count, t_depth, ancillas, *, baseline=False, extra=None):
    return {
        "submission_id": sid,
        "passed": True,
        "baseline": baseline,
        "resources": {"t_count": t_count, "t_depth": t_depth, "ancillas": ancillas},
        **(extra or {}),
    }


def test_unknown_rule_raises():
    b = _evo("base", 100, 100, 0, baseline=True)
    c = _evo("cand", 80, 100, 0)
    with pytest.raises(ValueError, match="unknown significance rule"):
        frontier.significance_verdict(c, [b], "0.05", rule="not_a_real_rule")


def test_entry_dict_cannot_select_its_own_rule():
    b = _be("base-be", 1000.0, 100, 20, baseline=True)
    # Candidate uses fewer qubits (16 < 20) and cuts alpha_x_t by 10%.
    # Under current_board_5 (strict fits_budget), it is NOT significant.
    # Under current_board_5_be_budget, it IS significant.
    c = _be("cand-be", 900.0, 100, 16)
    c["significance_rule"] = "current_board_5_be_budget"

    v_pre = frontier.significance_verdict(c, [b], "0.05", rule="current_board_5")
    assert not v_pre["is_significant"]

    v_post = frontier.significance_verdict(c, [b], "0.05", rule="current_board_5_be_budget")
    assert v_post["is_significant"]
    assert v_post["witness"] == "base-be"


def test_replay_dispatches_rule_per_entry_by_merge_position():
    b = _be("base-be", 1000.0, 100, 20, baseline=True)
    old_entry = _be("old-be", 900.0, 100, 16)
    new_entry = _be("new-be", 800.0, 100, 12)
    rules = {"old-be": "current_board_5", "new-be": "current_board_5_be_budget"}
    levels, _ = frontier.replay([b], [old_entry, new_entry], "0.05",
                                rule_for_entry=lambda e: rules[e["submission_id"]])
    assert levels["old-be"]["level"] == "valid"  # beaten by new-be, NOT significant under rule before PR 632
    assert levels["old-be"]["board_advancing"] is True
    assert levels["old-be"]["significance_witness"] is None
    assert levels["new-be"]["level"] == "significant_record"
    assert levels["new-be"]["significance_witness"] == "base-be"


def test_eps_dominance_5_rejects_large_tradeoff_on_evolution():
    b = _evo("base", 100, 100, 0, baseline=True)
    # Cuts t_count by 10% (90) and raises t_depth by 4% (104):
    # allowed under current_board_5, rejected under eps_dominance_5 (does not weakly dominate).
    c = _evo("cand", 90, 104, 0)
    assert frontier.significance_verdict(c, [b], "0.05", rule="current_board_5")["is_significant"]
    assert not frontier.significance_verdict(c, [b], "0.05", rule="eps_dominance_5")["is_significant"]


def test_git_rule_lookup_keeps_pre_632_entries_on_current_board_5():
    lookup = site_data.significance_rule_lookup(ROOT)
    # h4-reto-d10-91q existed before PR #632 (341d729)
    assert lookup({"submission_id": "h4-reto-d10-91q"}) == "current_board_5"
    # A hypothetical newly merged entry gets the rule after PR 632
    assert lookup({"submission_id": "hypothetical-brand-new-entry-xyz"}) == "current_board_5_be_budget"
