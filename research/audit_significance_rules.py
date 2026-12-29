"""Leave-one-out false-positive audit of significance rules across all real task and family frontiers.

    uv run --frozen python research/audit_significance_rules.py
    uv run --frozen python research/audit_significance_rules.py --json

Compares the current board rule (`verify/frontier.py`, 5% bar against any lower-or-equal-ancilla point) against:
- `bucket_pow2_5pct`: 5% bar within the same power-of-two ancilla bucket (`floor(log2(anc+1))`)
- `ratio_10pct_5bar`: 5% bar against a point with `old.anc <= new.anc` and `new.anc <= 1.1 * old.anc` (or both 0)
- `ratio_10pct_10bar`: 10% bar with the same ancilla ratio constraint
- `hybrid_ratio10_nonprox_5`: `ratio_10pct_5bar` plus no existing point within 5% on all axes
- `hybrid_ratio10_nonprox_10`: `ratio_10pct_10bar` plus no existing point within 10% on all axes
- `eps_dominance_5`: weakly `<=` on all axes and `>= 5%` better on count or depth against some point, with no
  existing point within 5% on all axes (matching `fieldnotes/2026-12-28-v02-arith-reopen-pilot.md`).

For each task/family with at least 2 Pareto-frontier points, every frontier point is held out in turn and tested
against the remaining frontier points. A point that triggers "significant" against its own contemporaneous frontier
is counted as a leave-one-out false positive.
"""

import argparse
from fractions import Fraction
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verify"))
sys.path.insert(0, str(ROOT / "cli"))

import entry_figures  # noqa: E402
import frontier  # noqa: E402
import verify  # noqa: E402

RULES = (
    "current_board_5",
    "bucket_pow2_5",
    "ratio_10pct_5",
    "ratio_10pct_10",
    "hybrid_ratio10_nonprox_5",
    "hybrid_ratio10_nonprox_10",
    "eps_dominance_5",
)


def _anc_bucket(anc: int) -> int:
    return 0 if anc <= 0 else int(math.floor(math.log2(anc + 1)))


def _anc_within_ratio(new_anc: int, old_anc: int, ratio: float = 1.10) -> bool:
    if old_anc > new_anc:
        return False
    if old_anc == 0:
        return new_anc == 0
    return new_anc <= old_anc * ratio + 1e-12


def _near_on_all_axes(new_vec: tuple[int, int, int], old_vec: tuple[int, int, int], tol: float) -> bool:
    """True when `old_vec` is within `tol` of `new_vec` on all 3 axes (count, depth, ancillas)."""
    for nv, ov in zip(new_vec, old_vec):
        if nv == 0 and ov == 0:
            continue
        denom = max(abs(nv), abs(ov), 1)
        if abs(nv - ov) > tol * denom + 1e-12:
            return False
    return True


def _clears_bar(new_vec: tuple[int, int, int], old_vec: tuple[int, int, int], bar: float) -> bool:
    nc, nd, _ = new_vec
    oc, od, _ = old_vec
    if nc > oc * (1 + bar) + 1e-12 or nd > od * (1 + bar) + 1e-12:
        return False
    return nc <= oc * (1 - bar) + 1e-12 or nd <= od * (1 - bar) + 1e-12


def _is_sig_single(rule: str, cand: dict, others: list[dict]) -> bool:
    if rule == "current_board_5":
        return frontier.significance_verdict(cand, others, Fraction(1, 20))["is_significant"]
    nv = frontier.vector(cand)
    ov_list = [frontier.vector(o) for o in others]
    if rule == "bucket_pow2_5":
        nb = _anc_bucket(nv[2])
        return any(_anc_bucket(ov[2]) == nb and _clears_bar(nv, ov, 0.05) for ov in ov_list)
    if rule == "ratio_10pct_5":
        return any(_anc_within_ratio(nv[2], ov[2]) and _clears_bar(nv, ov, 0.05) for ov in ov_list)
    if rule == "ratio_10pct_10":
        return any(_anc_within_ratio(nv[2], ov[2]) and _clears_bar(nv, ov, 0.10) for ov in ov_list)
    if rule == "hybrid_ratio10_nonprox_5":
        if any(_near_on_all_axes(nv, ov, 0.05) for ov in ov_list):
            return False
        return any(_anc_within_ratio(nv[2], ov[2]) and _clears_bar(nv, ov, 0.05) for ov in ov_list)
    if rule == "hybrid_ratio10_nonprox_10":
        if any(_near_on_all_axes(nv, ov, 0.10) for ov in ov_list):
            return False
        return any(_anc_within_ratio(nv[2], ov[2]) and _clears_bar(nv, ov, 0.10) for ov in ov_list)
    if rule == "eps_dominance_5":
        if any(_near_on_all_axes(nv, ov, 0.05) for ov in ov_list):
            return False
        return any(
            nv[0] <= ov[0] and nv[1] <= ov[1] and nv[2] <= ov[2]
            and (nv[0] <= ov[0] * 0.95 + 1e-12 or nv[1] <= ov[1] * 0.95 + 1e-12)
            for ov in ov_list
        )
    raise ValueError(f"unknown rule: {rule}")


def _is_sig_entry(rule: str, cand: dict, others: list[dict], *, is_family: bool) -> bool:
    if not is_family:
        return _is_sig_single(rule, cand, others)
    if rule == "current_board_5":
        return frontier.significance_verdict(cand, others, Fraction(1, 20))["is_significant"]
    # For families, require the rule to hold at every scored size against the same other entry (conservatively)
    # and use per-size vector projection.
    def _proj(e, idx):
        s = e["sizes"][idx]
        return {"passed": True, "submission_id": e["submission_id"], "resources": s["resources"]}

    scored_indices = [i for i, s in enumerate(cand["sizes"]) if s.get("scored", True)]
    if not scored_indices:
        return False
    return all(_is_sig_single(rule, _proj(cand, i), [_proj(o, i) for o in others]) for i in scored_indices)


def audit_entries(by_target: dict[str, list[dict]], family_ids: set[str]) -> dict:
    per_target = []
    totals = {r: {"fp": 0, "n": 0} for r in RULES}
    for tid, ents in by_target.items():
        fr = frontier.board_order(frontier.pareto_frontier(ents)) if ents else []
        if len(fr) < 2:
            continue
        is_fam = tid in family_ids
        row = {"target_id": tid, "is_family": is_fam, "frontier_size": len(fr), "rules": {}}
        for rule in RULES:
            fp = 0
            for i, cand in enumerate(fr):
                others = fr[:i] + fr[i + 1:]
                if _is_sig_entry(rule, cand, others, is_family=is_fam):
                    fp += 1
            row["rules"][rule] = {"fp": fp, "n": len(fr), "rate": round(fp / len(fr), 4)}
            totals[rule]["fp"] += fp
            totals[rule]["n"] += len(fr)
        per_target.append(row)

    summary = {
        r: {
            "fp": totals[r]["fp"],
            "n": totals[r]["n"],
            "rate": round(totals[r]["fp"] / totals[r]["n"], 4) if totals[r]["n"] else 0.0,
        }
        for r in RULES
    }
    return {"targets_audited": len(per_target), "summary": summary, "per_target": per_target}


def run_repo_audit(root: pathlib.Path = ROOT) -> dict:
    suite = verify.load_suite()
    family_ids = {f["id"] for f in suite.get("families", [])}
    targets = [t["id"] for t in suite["tasks"]] + sorted(family_ids)
    subs_dir = root / "submissions"
    dirs = sorted(d for d in subs_dir.iterdir() if d.is_dir()) if subs_dir.is_dir() else []
    figs = entry_figures.figures(dirs, suite, only=set(targets))
    by_target: dict[str, list[dict]] = {t: [] for t in targets}
    for e in figs.values():
        target = e["family_id"] if "sizes" in e else e["task_id"]
        if target in by_target:
            by_target[target].append(e)
    res = audit_entries(by_target, family_ids)
    res["suite_version"] = suite["version"]
    return res


def format_markdown(res: dict) -> str:
    lines = [
        f"Audited **{res['targets_audited']}** tasks/families with frontier size >= 2 on suite `{res['suite_version']}`.",
        "",
        "### Aggregate leave-one-out false-positive rate",
        "",
        "| Rule | False positives | Total frontier points | Rate |",
        "| --- | ---: | ---: | ---: |",
    ]
    for r in RULES:
        s = res["summary"][r]
        lines.append(f"| `{r}` | {s['fp']} | {s['n']} | {s['rate'] * 100:.1f}% |")
    lines += [
        "",
        "### Per-target breakdown",
        "",
        "| Target | |F| | `current_board_5` | `bucket_pow2_5` | `ratio_10pct_5` | `hybrid_10_5` | `hybrid_10_10` | `eps_dominance_5` |",
        "| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |",
    ]
    for row in sorted(res["per_target"], key=lambda x: (-x["frontier_size"], x["target_id"])):
        r = row["rules"]
        lines.append(
            f"| `{row['target_id']}` | {row['frontier_size']} | "
            f"{r['current_board_5']['fp']}/{r['current_board_5']['n']} | "
            f"{r['bucket_pow2_5']['fp']}/{r['bucket_pow2_5']['n']} | "
            f"{r['ratio_10pct_5']['fp']}/{r['ratio_10pct_5']['n']} | "
            f"{r['hybrid_ratio10_nonprox_5']['fp']}/{r['hybrid_ratio10_nonprox_5']['n']} | "
            f"{r['hybrid_ratio10_nonprox_10']['fp']}/{r['hybrid_ratio10_nonprox_10']['n']} | "
            f"{r['eps_dominance_5']['fp']}/{r['eps_dominance_5']['n']} |"
        )
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=pathlib.Path, default=ROOT)
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)
    res = run_repo_audit(args.root)
    if args.json:
        print(json.dumps(res, indent=1))
    else:
        print(format_markdown(res))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
