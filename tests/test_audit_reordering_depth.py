"""Tests for schedule-independent depth display and reordering-only frontier audit (#527)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))
sys.path.insert(0, str(ROOT / "research"))

import audit_reordering_depth  # noqa: E402
import site_pages  # noqa: E402


def _entry(sid, *, t_count, t_depth, ancillas, pauli_layers, baseline=False,
           merge_index=None, board_advancing=False, level="valid"):
    return {
        "id": sid,
        "task_id": "demo-task",
        "baseline": baseline,
        "merge_index": merge_index,
        "board_advancing": board_advancing,
        "level": level,
        "envelope": {"authors": ["@alice"], "method": {"name": "demo", "tags": []}},
        "receipt": {
            "passed": True,
            "resources": {
                "t_count": t_count,
                "t_depth": t_depth,
                "ancillas": ancillas,
                "pauli_layers": pauli_layers,
                "two_qubit_count": 4,
                "two_qubit_depth": 2,
            },
            "error": {"achieved_error": 1e-4, "epsilon_target": 1e-3},
        },
    }


def test_detects_reordering_only_frontier_move():
    base = _entry("base", t_count=10, t_depth=6, ancillas=0, pauli_layers=3, baseline=True)
    # Same (t_count, ancillas, pauli_layers), only submitted t_depth improved.
    reordered = _entry(
        "reordered", t_count=10, t_depth=4, ancillas=0, pauli_layers=3,
        merge_index=0, board_advancing=True, level="significant_record",
    )
    # Genuinely improves pauli_layers as well.
    genuine = _entry(
        "genuine", t_count=10, t_depth=3, ancillas=0, pauli_layers=2,
        merge_index=1, board_advancing=True, level="significant_record",
    )

    entries = [base, reordered, genuine]
    assert site_pages.reordering_only_ids(entries) == {"reordered"}

    report = audit_reordering_depth.audit_board({"tasks": {"demo-task": {"baselines": [base], "submissions": [reordered, genuine]}}})
    assert report["total_reordering_only"] == 1
    assert report["total_same_canonical_depth_pairs"] == 1
    item = report["tasks"][0]["reordering_only"][0]
    assert item["submission_id"] == "reordered"
    assert item["dominated_under_pauli_layers_by"] == ["base"]


def test_frontier_table_exposes_pauli_layers_and_flag():
    head = site_pages.table_head()
    assert "Pauli layers" in head
    e = _entry(
        "reordered", t_count=10, t_depth=4, ancillas=0, pauli_layers=7,
        merge_index=0, board_advancing=True, level="record",
    )
    row_plain = site_pages.entry_row(e)
    assert "Pauli layers, not ranked" in row_plain
    assert ">7<" in row_plain
    assert "ordering-only" not in row_plain

    row_flagged = site_pages.entry_row(e, ordering_only=True)
    assert "ordering-only" in row_flagged


def test_entry_strip_shows_pauli_layers_and_flag():
    base = _entry("base", t_count=10, t_depth=6, ancillas=0, pauli_layers=3, baseline=True)
    reordered = _entry(
        "reordered", t_count=10, t_depth=4, ancillas=0, pauli_layers=3,
        merge_index=0, board_advancing=True, level="record",
    )
    board = {
        "tasks": {"demo-task": {"baselines": [base], "submissions": [reordered], "frontier": ["reordered"]}},
        "families": {},
        "entries": {"base": base, "reordered": reordered},
        "merged_order": ["reordered"],
    }
    strip = site_pages.entry_strip(board, reordered)
    assert "Pauli layers: 3" in strip
    assert "Flagged as ordering-only" in strip


def test_audit_skips_entries_without_pauli_layers():
    be = {
        "id": "be-entry",
        "task_id": "femoco",
        "baseline": False,
        "merge_index": 0,
        "board_advancing": True,
        "level": "record",
        "envelope": {"authors": ["@alice"]},
        "receipt": {
            "passed": True,
            "resources": {"alpha_x_t": 100.0, "t_depth": 50, "logical_qubits": 108},
        },
    }
    assert site_pages.reordering_only_ids([be]) == set()
    rep = audit_reordering_depth.audit_board({"tasks": {"femoco": {"baselines": [], "submissions": [be]}}})
    assert rep["tasks_checked"] == 0
    assert rep["total_reordering_only"] == 0
