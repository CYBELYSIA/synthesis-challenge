import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "research"))

import refresh_open_problems as rop  # noqa: E402


def test_open_problems_has_well_formed_markers():
    text = (ROOT / "research" / "OPEN_PROBLEMS.md").read_text(encoding="utf-8")
    ids = [m.group(2) for m in rop.BLOCK_RE.finditer(text)]
    assert "stamp" in ids
    assert len(ids) >= 11
    assert len(ids) == len(set(ids)), "duplicate GENERATED markers"


def test_apply_blocks_preserves_hand_written_text_and_respects_update_stamp():
    doc = (
        "Intro\n"
        "[//]: # (GENERATED:stamp)\nold stamp\n[//]: # (/GENERATED:stamp)\n"
        "[//]: # (GENERATED:t1)\nold t1\n[//]: # (/GENERATED:t1)\n"
        "Hand-written caveat.\n"
    )
    blocks = {"stamp": "new stamp\n", "t1": "new t1\n"}
    out, missing = rop.apply_blocks(doc, blocks, update_stamp=True)
    assert missing == []
    assert "new stamp" in out and "new t1" in out and "Hand-written caveat." in out
    out_nostamp, missing2 = rop.apply_blocks(doc, blocks, update_stamp=False)
    assert missing2 == []
    assert "old stamp" in out_nostamp and "new t1" in out_nostamp


def test_format_target_block_single_and_family():
    single = [
        {"submission_id": "a", "passed": True, "baseline": False, "resources": {"t_count": 100, "t_depth": 20, "ancillas": 0}},
        {"submission_id": "b", "passed": True, "baseline": False, "resources": {"t_count": 200, "t_depth": 10, "ancillas": 0}},
        {"submission_id": "c", "passed": True, "baseline": True, "resources": {"t_count": 300, "t_depth": 30, "ancillas": 0}},
    ]
    txt = rop._format_target_block(
        "t",
        single,
        ["multirate"],
        {"a": "instance_specific", "b": "general", "c": "general"},
        is_family=False,
    )
    assert "2 Pareto points" in txt
    assert "on the frontier (`submissions/b/`)" in txt
    assert "`multirate`" in txt

    fam = [
        {
            "submission_id": "f1",
            "passed": True,
            "baseline": False,
            "sizes": [
                {"size": 8, "scored": True, "resources": {"t_count": 10, "t_depth": 5, "ancillas": 0}},
                {"size": 10, "scored": True, "resources": {"t_count": 20, "t_depth": 8, "ancillas": 0}},
            ],
        },
    ]
    ftxt = rop._format_target_block("f", fam, [], {"f1": "general"}, is_family=True)
    assert "8q: 10 T, T-depth 5, 0 anc" in ftxt
    assert "on the frontier (`submissions/f1/`)" in ftxt
    assert "**No entry declares:** none." in ftxt
