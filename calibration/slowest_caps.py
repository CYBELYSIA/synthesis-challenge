"""Combine several calibrate_caps.py runs into the slowest figure per task, and the caps the rule gives.

The rule (issue #355, CONTRIBUTING.md): a dense-op cap must fit the budget in
the slowest of at least MIN_RUNS runs on the pinned runner, with no further
margin, and is never lowered below a merged entry. The slowest of six runs is
itself the margin. In the 17 runs of December 2026 on image 20261129.29.1, a
dense op at 12 qubits over 10 target qubits took 23 to 31 ms in eight runs and
42 to 61 ms in the other nine, and one dispatch of three runs (51985858220) had
no slow run at all. In the first dispatch that recorded the processor
(52027123409), the three slow runs were on Intel Xeon and the three fast ones on
AMD EPYC. The cost of a monomial gate and of the error computation does not
follow the dense-op cost, so no single speed probe can normalise it, and the
slow runs are too common to drop as outliers.

The calibrate-caps workflow runs MIN_RUNS calibrations side by side and this
script reads their caps.json files; caps.json files of earlier dispatches on
the same verifier can be added. For every task (and ancilla count) it keeps the
smallest cap that fits the budget and the largest time, and for every family
the largest total. It reports per row `cap_under_rule`: the draft cap when it
fits, otherwise the fitting cap rounded down to a multiple of 10, or the most
dense ops of a merged entry rounded up to one if that is higher. It uses the
standard library only, so the workflow's last job needs no environment.

    python calibration/slowest_caps.py run1/caps.json run2/caps.json ... \
        --out slowest.json --summary summary.md [--min-runs 6]

It exits 1 when a draft cap does not fit in at least one run and is not held at
a merged entry, or when fewer than --min-runs runs were read.
"""
import argparse
import json
import pathlib
import sys

MIN_RUNS = 6
# For each row field: how the runs combine into the slowest run's figure.
ROW_FIELDS = {
    "error_computation_worst_s": max, "per_monomial_gate_us": max, "per_dense_op_ms": max,
    "per_mixture_letter_us": max, "per_mixture_ms": max,
    "gate_cap_without_dense_cap": min, "dense_op_cap_with_draft_gate_cap": min,
    "draft_dense_op_cap_fits": all, "worst_case_s_at_draft_caps": max, "largest_entry_dense_ops": max,
}
BLOCK_FIELDS = {
    "seconds_per_operation": max, "walk_seconds_per_operation_at_label_cap": max, "gate_list_seconds_at_caps": max,
    "seconds_at_draft_cap": max, "operation_cap_within_budget": min, "draft_caps_fit": all,
}
BOUND_FIELDS = {
    "seconds_at_draft_cap": max, "mixture_seconds_at_size_cap": max, "work_units_per_second": min,
    "work_cap_within_budget": min, "draft_work_cap_fits": all,
    "expansion_units_per_second": min, "patch_units_per_second": min, "patch_seconds_measured": max,
    "block_units_per_second": min,
}


def _combine(groups, fields):
    out = []
    for rows in groups.values():
        merged = dict(rows[0])
        for field, pick in fields.items():
            values = [r[field] for r in rows if field in r]
            if values:
                merged[field] = pick(values)
        merged["runs"] = len(rows)
        out.append(merged)
    return out


def held_at(largest_entry):
    """The highest dense-op cap a merged entry with `largest_entry` dense ops holds (calibrate_caps.held_at)."""
    return -(-largest_entry // 10) * 10


def apply_rule(row):
    """Add the rule's verdict to a combined row: whether its draft cap is held at a merged entry, and the cap to set."""
    draft, fit, largest = row["draft_dense_op_cap"], row["dense_op_cap_with_draft_gate_cap"], row.get("largest_entry_dense_ops", 0)
    row["draft_dense_op_cap_held"] = not row["draft_dense_op_cap_fits"] and draft <= held_at(largest)
    row["cap_under_rule"] = draft if row["draft_dense_op_cap_fits"] else max(fit // 10 * 10, held_at(largest))
    return row


def slowest(runs):
    """The slowest figure per task over a list of loaded caps.json documents."""
    rows, bounds, blocks, families = {}, {}, {}, {}
    for run in runs:
        for r in run.get("rows", []):
            rows.setdefault((r["task"], r["ancillas"]), []).append(r)
        for r in run.get("bound_rows", []):
            bounds.setdefault(r["task"], []).append(r)
        for r in run.get("block_rows", []):
            blocks.setdefault(r["task"], []).append(r)
        for fid, total in (run.get("family_worst_case_s") or {}).items():
            families[fid] = max(families.get(fid, 0.0), total)
    return {
        # A run of the heavy tasks alone (calibrate_caps.py --heavy only) is counted apart: each task's row has its own.
        "runs": sum(1 for run in runs if run.get("heavy") != "only"),
        "heavy_runs": sum(1 for run in runs if run.get("heavy") == "only"),
        "runners": [run.get("runner") for run in runs],
        "cpu_models": [run.get("cpu_model") for run in runs],
        "slowest_dense_op_ms_per_run": [max((r.get("per_dense_op_ms", 0.0) for r in run.get("rows", [])), default=None)
                                        for run in runs],
        "pinned_runner": bool(runs) and all(run.get("pinned_runner") for run in runs),
        "budget_seconds": sorted({run.get("budget_seconds") for run in runs}, key=str),
        "family_budget_seconds": sorted({run.get("family_budget_seconds") for run in runs}, key=str),
        "bound_budget_seconds": sorted({run.get("bound_budget_seconds") for run in runs}, key=str),
        "family_worst_case_s": families,
        "bound_rows": _combine(bounds, BOUND_FIELDS),
        "block_budget_seconds": sorted({run.get("block_budget_seconds") for run in runs}, key=str),
        "block_rows": _combine(blocks, BLOCK_FIELDS),
        "rows": [apply_rule(r) for r in _combine(rows, ROW_FIELDS)],
    }


def misfits(result):
    """The ids of tasks and families whose draft cap does not fit in the slowest run."""
    bad = [f"{r['task']} ({r['ancillas']} ancillas)" for r in result["rows"]
           if not r["draft_dense_op_cap_fits"] and not r["draft_dense_op_cap_held"]]
    bad += [r["task"] for r in result["bound_rows"] if not r["draft_work_cap_fits"]]
    bad += [r["task"] for r in result.get("block_rows", []) if not r["draft_caps_fit"]]
    budget = max((b for b in result["family_budget_seconds"] if isinstance(b, (int, float))), default=None)
    if budget is not None:
        bad += [fid for fid, total in result["family_worst_case_s"].items() if total > budget]
    return bad


def summary(result):
    """A Markdown table of the slowest run's caps, for the job summary."""
    lines = [f"### Slowest of {result['runs']} calibration runs (pinned ubuntu-24.04 runner)", ""]
    if not result["pinned_runner"]:
        lines += ["**At least one run was not on the pinned runner.**", ""]
    if result["runs"] < result.get("min_runs", 0):
        lines += [f"**Only {result['runs']} runs: the rule takes the slowest of at least {result['min_runs']}.**", ""]
    bad = misfits(result)
    if bad:
        lines += ["**Draft caps that do not fit in the slowest run: " + ", ".join(bad) + ".**", ""]
    if result["runs"]:
        lines += ["| Run | CPU | Slowest dense op (ms) |", "|---:|---|---:|"]
        lines += [f"| {i + 1} | {cpu or '?'} | {ms} |"
                  for i, (cpu, ms) in enumerate(zip(result["cpu_models"], result["slowest_dense_op_ms_per_run"]))]
        lines.append("")
    if result["rows"]:
        lines += ["| Task | Ancillas | Runs | Gate cap alone | Dense-op cap with draft gate cap | Draft dense-op cap | Fits | "
                  "Largest entry | Cap under the rule | Worst case (s) |",
                  "|---|---:|---:|---:|---:|---:|---|---:|---:|---:|"]
        lines += [f"| {r['task']} | {r['ancillas']} | {r['runs']} | {r['gate_cap_without_dense_cap']} | "
                  f"{r['dense_op_cap_with_draft_gate_cap']} | {r['draft_dense_op_cap']} | "
                  f"{'yes' if r['draft_dense_op_cap_fits'] else 'held' if r['draft_dense_op_cap_held'] else 'NO'} | "
                  f"{r.get('largest_entry_dense_ops', '')} | {r['cap_under_rule']} | {r['worst_case_s_at_draft_caps']} |"
                  for r in sorted(result["rows"], key=lambda r: (r["task"], r["ancillas"]))]
        lines.append("")
    if result["bound_rows"]:
        lines += ["| Task checked by a bound | Runs | Work cap within budget | Draft work cap | Fits | Seconds at draft cap |",
                  "|---|---:|---:|---:|---|---:|"]
        lines += [f"| {r['task']} | {r['runs']} | {r['work_cap_within_budget']} | {r['draft_work_cap']} | "
                  f"{'yes' if r['draft_work_cap_fits'] else 'NO'} | {r['seconds_at_draft_cap']} |"
                  for r in sorted(result["bound_rows"], key=lambda r: r["task"])]
        lines.append("")
    if result.get("block_rows"):
        lines += ["| Block-encoding task | Runs | us per operation (baselines) | us per walked gate at label cap | "
                  "Operation cap within budget | Draft operation cap | Fits | Seconds at draft cap |",
                  "|---|---:|---:|---:|---:|---:|---|---:|"]
        lines += [f"| {r['task']} | {r['runs']} | {r['seconds_per_operation'] * 1e6:.2f} | "
                  f"{r['walk_seconds_per_operation_at_label_cap'] * 1e6:.1f} | {r['operation_cap_within_budget']} | "
                  f"{r['draft_operation_cap']} | {'yes' if r['draft_caps_fit'] else 'NO'} | {r['seconds_at_draft_cap']} |"
                  for r in sorted(result["block_rows"], key=lambda r: r["task"])]
        lines.append("")
    if result["family_worst_case_s"]:
        lines += ["| Family | Worst case for all members (s) |", "|---|---:|"]
        lines += [f"| {fid} | {total:.0f} |" for fid, total in sorted(result["family_worst_case_s"].items())]
        lines.append("")
    return "\n".join(lines) + "\n"


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("caps", nargs="*", help="caps.json files written by calibrate_caps.py --out")
    ap.add_argument("--out", help="write the slowest figures as JSON")
    ap.add_argument("--summary", help="append a Markdown table to this file (the job summary)")
    ap.add_argument("--min-runs", type=int, default=MIN_RUNS, help="the fewest runs the rule takes the slowest of")
    args = ap.parse_args(argv)
    runs = []
    for path in args.caps:
        try:
            runs.append(json.loads(pathlib.Path(path).read_text()))
        except (OSError, ValueError) as exc:
            print(f"::warning::{path}: not read ({exc})", flush=True)
    result = {**slowest(runs), "min_runs": args.min_runs}
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(result, indent=1) + "\n")
    text = summary(result)
    if args.summary:
        with open(args.summary, "a") as fh:
            fh.write(text)
    print(text, end="")
    if not runs:
        print("::error::no caps.json was read", flush=True)
        return 1
    if len(runs) < args.min_runs:
        print(f"::error::only {len(runs)} runs were read: the rule takes the slowest of at least {args.min_runs}; "
              "dispatch again and pass the earlier dispatch's caps.json files too", flush=True)
    for name in misfits(result):
        print(f"::error::{name}: a draft cap does not fit in the slowest of {len(runs)} runs", flush=True)
    return 1 if misfits(result) or len(runs) < args.min_runs else 0


if __name__ == "__main__":
    sys.exit(main())
