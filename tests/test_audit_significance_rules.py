import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research"))

import audit_significance_rules as asr  # noqa: E402


def test_audit_detects_cross_ancilla_false_positives_and_eps_dominance_suppresses_them():
    # Higher ancilla point beats lower ancilla point on count and depth — a classic Pareto trade-off.
    by_target = {
        "t": [
            {"submission_id": "low", "passed": True, "resources": {"t_count": 1000, "t_depth": 500, "ancillas": 0}},
            {"submission_id": "high", "passed": True, "resources": {"t_count": 800, "t_depth": 400, "ancillas": 4}},
        ]
    }
    res = asr.audit_entries(by_target, set())
    assert res["targets_audited"] == 1
    assert res["summary"]["current_board_5"]["fp"] == 1  # 'high' falsely clears 5% vs 'low'
    assert res["summary"]["ratio_10pct_5"]["fp"] == 0
    assert res["summary"]["eps_dominance_5"]["fp"] == 0


def test_eps_dominance_accepts_genuine_dominance_and_rejects_near_duplicate():
    others = [{"submission_id": "base", "passed": True, "resources": {"t_count": 1000, "t_depth": 500, "ancillas": 2}}]
    genuine = {"submission_id": "gen", "passed": True, "resources": {"t_count": 900, "t_depth": 500, "ancillas": 2}}
    near = {"submission_id": "near", "passed": True, "resources": {"t_count": 950, "t_depth": 495, "ancillas": 2}}
    assert asr._is_sig_single("eps_dominance_5", genuine, others) is True
    assert asr._is_sig_single("eps_dominance_5", near, others) is False
