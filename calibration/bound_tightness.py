"""Generate or check the bound-tightness calibration summary for every bound-checked task (#523).

Usage:
    uv run --frozen python calibration/bound_tightness.py --write
    uv run --frozen python calibration/bound_tightness.py --check
"""

import argparse
import json
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
SUITE_PATH = ROOT / "suite" / "suite.json"
OUT_PATH = ROOT / "calibration" / "bound_tightness.json"

sys.path.insert(0, str(ROOT / "baselines"))
import baselines  # noqa: E402

DEFAULT_EXPANSION = baselines.CERTIFIED_EXPANSION
EXPANSION_BY_MODEL = baselines.CERTIFIED_EXPANSION_BY_MODEL

import hashlib

CERTIFIED_PATH = ROOT / "verify" / "certified.py"

# Documented bound-over-exact ratios at matched small instances from committed fieldnotes.
# Tasks without a matched exact measurement are explicitly marked unknown, and mixed-channel
# tasks are marked channel_check (unitary ratios are never copied onto channel tasks).
KNOWN_RATIOS = {
    "heisenberg_grid": {
        "bound_over_exact_ratio": "132-512x",
        "reference_note": "fieldnotes/2026-12-26-heisenberg-6x6-pilot.md",
        "ratio_source_date": "2026-12-26",
    },
    "heisenberg_chain": {
        "bound_over_exact_ratio": "5.7-20x (12q, width-8 windows)",
        "reference_note": "fieldnotes/2026-12-24-patch-norm-bound-pilot.md",
        "ratio_source_date": "2026-12-24",
    },
    "hubbard_chain": {
        "bound_over_exact_ratio": "10-29x (12q, width-8 windows)",
        "reference_note": "fieldnotes/2026-12-24-patch-norm-bound-pilot.md",
        "ratio_source_date": "2026-12-24",
    },
    "tfim_grid": {
        "bound_over_exact_ratio": "33-131x (3x4, no windows)",
        "reference_note": "fieldnotes/2026-12-24-patch-norm-bound-pilot.md",
        "ratio_source_date": "2026-12-24",
    },
}


def certified_sha256():
    return hashlib.sha256(CERTIFIED_PATH.read_bytes()).hexdigest()


def build_report(suite=None):
    if suite is None:
        suite = json.loads(SUITE_PATH.read_text(encoding="utf-8"))
    tasks = []
    for t in suite["tasks"]:
        if t.get("check") != "bound":
            continue
        model = t.get("model")
        order = EXPANSION_BY_MODEL.get(model, DEFAULT_EXPANSION)
        is_mixed = bool(t.get("mixtures")) or "-mixed" in t["id"]
        if is_mixed:
            ratio = None
            status = "channel_check"
            ref = None
            src_date = None
        else:
            known = KNOWN_RATIOS.get(model)
            ratio = known["bound_over_exact_ratio"] if known else None
            status = "calibrated" if ratio else "unknown"
            ref = known["reference_note"] if known else None
            src_date = known["ratio_source_date"] if known else None
        tasks.append({
            "task_id": t["id"],
            "model": model,
            "patch_windows": t.get("patch_windows"),
            "max_work": t.get("max_work"),
            "max_terms": t.get("max_terms"),
            "reference_formula_expansion_order": order,
            "bound_over_exact_ratio": ratio,
            "ratio_status": status,
            "reference_note": ref,
            "ratio_source_date": src_date,
        })
    return {
        "default_expansion_order": DEFAULT_EXPANSION,
        "certified_py_sha256": certified_sha256(),
        "tasks": tasks,
    }


def main():
    ap = argparse.ArgumentParser()
    mode = ap.add_mutually_exclusive_group(required=True)
    mode.add_argument("--write", action="store_true")
    mode.add_argument("--check", action="store_true")
    args = ap.parse_args()
    report = build_report()
    text = json.dumps(report, indent=1, sort_keys=True) + "\n"
    if args.write:
        OUT_PATH.write_text(text, encoding="utf-8")
        print(f"Wrote {len(report['tasks'])} bound-checked tasks -> {OUT_PATH.relative_to(ROOT)}")
        return 0
    if not OUT_PATH.is_file():
        print(f"Missing {OUT_PATH.relative_to(ROOT)}; run with --write", file=sys.stderr)
        return 1
    current = json.loads(OUT_PATH.read_text(encoding="utf-8"))
    if current != report:
        print(f"{OUT_PATH.relative_to(ROOT)} is out of date; run with --write", file=sys.stderr)
        return 1
    print(f"ok: {len(report['tasks'])} bound-checked tasks match {OUT_PATH.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
