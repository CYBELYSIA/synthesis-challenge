"""Step-count and rounding-sensitivity diagnostic for task and family frontiers.

    uv run --frozen python research/step_sensitivity.py                       # print Markdown report
    uv run --frozen python research/step_sensitivity.py --out research/STEP_SENSITIVITY.md
    uv run --frozen python research/step_sensitivity.py --json

For every task and family in `suite/suite.json`, this script:
- collects exact `steps` and `order` headers from `submissions/*/circuit.txt` for product-formula entries
  (circuit-level submissions without a formula header are reported as having no machine-readable step count);
- computes the marginal cost of one whole step (`1 / steps` of T-count) for every formula entry;
- flags rounding-sensitive / cliff-dominated tasks where either `1 / steps >= 0.05` (a single step accounts for
  at least 5% of T-count, i.e. `steps <= 20`) or the task is annotated with a known step-count cliff fieldnote.
"""

import argparse
import json
import pathlib
import re
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verify"))
sys.path.insert(0, str(ROOT / "cli"))

import entry_figures  # noqa: E402
import frontier  # noqa: E402
import verify  # noqa: E402

CLIFF_THRESHOLD = 0.05  # flag when one whole step is >= 5% of T-count (steps <= 20)

# Curated step-count cliff annotations pointing to committed fieldnotes.
CLIFF_NOTES = {
    "molecular-evolution.beh2-10q-uncontrolled-t0.65-eps1e-3": (
        "one-step floor dominates the frontier",
        "fieldnotes/2026-12-26-beh2-10q-pilot.md",
    ),
    "molecular-evolution.lih-8q-controlled-t0.63-eps1e-3": (
        "one-step floor on controlled LiH",
        "fieldnotes/2026-12-24-baseline-headroom.md",
    ),
    "lattice-evolution.heisenberg-chain-100q-t0.4-eps1e-3": (
        "one whole step is ~1/6 to 1/7 of total T-count",
        "fieldnotes/2026-12-25-family-fitted-splitting-pilot.md",
    ),
    "lattice-evolution.heisenberg-chain-t0.4-eps1e-3": (
        "whole-step counts decide rankings between 8q and 10q",
        "fieldnotes/2026-12-22-v02-size-scaling.md",
    ),
    "lattice-evolution.hubbard-chain-t0.97-eps1e-3": (
        "whole-step counts decide rankings between 8q and 10q",
        "fieldnotes/2026-12-22-v02-size-scaling.md",
    ),
}

_STEPS_RE = re.compile(r"^steps\s+(\d+)\s*$", re.MULTILINE)
_ORDER_RE = re.compile(r"^order\s+(\d+)\s*$", re.MULTILINE)


def read_formula_meta(sub_dir: pathlib.Path) -> dict:
    """Return {'steps': int|None, 'order': int|None} from a submission's circuit.txt header."""
    p = sub_dir / "circuit.txt"
    if not p.is_file():
        return {"steps": None, "order": None}
    try:
        head = p.read_text(encoding="utf-8", errors="ignore")[:512]
    except OSError:
        return {"steps": None, "order": None}
    if not head.startswith("synthesis-formula"):
        return {"steps": None, "order": None}
    ms = _STEPS_RE.search(head)
    mo = _ORDER_RE.search(head)
    return {
        "steps": int(ms.group(1)) if ms else None,
        "order": int(mo.group(1)) if mo else None,
    }


def step_share(steps: int | None) -> float | None:
    """Fraction of cost carried by one whole step (`1 / steps`)."""
    if steps is None or steps <= 0:
        return None
    return 1.0 / steps


def analyze(root: pathlib.Path = ROOT) -> dict:
    suite = verify.load_suite()
    family_ids = {f["id"] for f in suite.get("families", [])}
    targets = [t["id"] for t in suite["tasks"]] + sorted(family_ids)
    subs_dir = root / "submissions"
    dirs = sorted(d for d in subs_dir.iterdir() if d.is_dir()) if subs_dir.is_dir() else []
    figs = entry_figures.figures(dirs, suite, only=set(targets))

    by_target: dict[str, list[dict]] = {t: [] for t in targets}
    regimes: dict[str, str | None] = {}
    meta: dict[str, dict] = {}
    for e in figs.values():
        sid = e["submission_id"]
        env_p = subs_dir / sid / "submission.json"
        try:
            env = json.loads(env_p.read_text(encoding="utf-8"))
            regimes[sid] = env.get("training_regime")
        except (OSError, ValueError):
            regimes[sid] = None
        meta[sid] = read_formula_meta(subs_dir / sid)
        target = e["family_id"] if "sizes" in e else e["task_id"]
        if target in by_target:
            by_target[target].append(e)

    rows = []
    for tid in targets:
        ents = by_target[tid]
        is_family = tid in family_ids
        fr = frontier.board_order(frontier.pareto_frontier(ents)) if ents else []
        fr_ids = {e["submission_id"] for e in fr}
        general = [e for e in ents if regimes.get(e["submission_id"]) == "general"]
        best_gen = None
        if general:
            if is_family:
                best_gen = min(
                    general,
                    key=lambda e: (
                        sum(s["resources"]["t_count"] for s in e["sizes"] if s.get("scored", True)),
                        e["submission_id"],
                    ),
                )
            else:
                best_gen = min(
                    general,
                    key=lambda e: (e["resources"]["t_count"], e["resources"]["t_depth"], e["submission_id"]),
                )

        def _row_entry(e):
            sid = e["submission_id"]
            m = meta[sid]
            t_count = None
            if not is_family:
                t_count = e["resources"].get("t_count")
            share = step_share(m["steps"])
            per_step_t = (t_count / m["steps"]) if (t_count is not None and m["steps"]) else None
            return {
                "submission_id": sid,
                "training_regime": regimes.get(sid),
                "baseline": bool(e.get("baseline")),
                "on_frontier": sid in fr_ids,
                "t_count": t_count,
                "steps": m["steps"],
                "order": m["order"],
                "step_share": round(share, 4) if share is not None else None,
                "t_per_step": round(per_step_t, 1) if per_step_t is not None else None,
            }

        fr_rows = [_row_entry(e) for e in fr]
        gen_row = _row_entry(best_gen) if best_gen else None
        step_shares = [r["step_share"] for r in fr_rows + ([gen_row] if gen_row else []) if r["step_share"] is not None]
        max_share = max(step_shares) if step_shares else None
        cliff_note = CLIFF_NOTES.get(tid)
        flagged = bool((max_share is not None and max_share >= CLIFF_THRESHOLD) or cliff_note is not None)

        rows.append({
            "target_id": tid,
            "is_family": is_family,
            "entries": len(ents),
            "frontier": fr_rows,
            "best_general": gen_row,
            "max_step_share": max_share,
            "rounding_sensitive": flagged,
            "cliff_reason": cliff_note[0] if cliff_note else (
                f"one step is {max_share * 100:.1f}% of T-count" if max_share is not None and max_share >= CLIFF_THRESHOLD else None
            ),
            "cliff_fieldnote": cliff_note[1] if cliff_note else None,
        })

    return {
        "suite_version": suite["version"],
        "cliff_threshold": CLIFF_THRESHOLD,
        "targets": rows,
    }


def render_markdown(report: dict) -> str:
    lines = [
        "# Step-count and rounding-sensitivity report",
        "",
        f"Generated from suite `{report['suite_version']}` by `research/step_sensitivity.py`.",
        f"Tasks and families are flagged as **rounding-sensitive** when a frontier or best-general formula entry has "
        f"one whole step accounting for at least `{report['cliff_threshold'] * 100:.0f}%` of its T-count (`steps <= 20`), "
        "or when a committed fieldnote documents a step-count cliff on that task.",
        "",
        "Note: circuit-level submissions do not carry a `steps` header in `circuit.txt`; those are shown as `—`.",
        "",
        "## Flagged rounding-sensitive frontiers",
        "",
        "| Task / family | Frontier steps | Best general steps | Max step share | Cliff note |",
        "| --- | --- | --- | --- | --- |",
    ]
    for t in report["targets"]:
        if not t["rounding_sensitive"]:
            continue
        fsteps = ", ".join(
            f"`{r['submission_id']}`: {r['steps'] if r['steps'] is not None else '—'}"
            for r in t["frontier"]
        ) or "—"
        gsteps = (
            f"`{t['best_general']['submission_id']}`: {t['best_general']['steps'] if t['best_general']['steps'] is not None else '—'}"
            if t["best_general"] else "—"
        )
        mshare = f"{t['max_step_share'] * 100:.1f}%" if t["max_step_share"] is not None else "—"
        note = t["cliff_reason"] or ""
        if t["cliff_fieldnote"]:
            note += f" ([note]({t['cliff_fieldnote']}))"
        lines.append(f"| `{t['target_id']}` | {fsteps} | {gsteps} | {mshare} | {note} |")

    lines += [
        "",
        "## All formula-step entries on task and family frontiers",
        "",
        "| Task / family | Entry | Role | Steps | Order | T-count | T / step | 1 step share |",
        "| --- | --- | --- | ---: | ---: | ---: | ---: | ---: |",
    ]
    for t in report["targets"]:
        seen = set()
        for r in t["frontier"] + ([t["best_general"]] if t["best_general"] else []):
            if r["submission_id"] in seen or r["steps"] is None:
                continue
            seen.add(r["submission_id"])
            role = "frontier" if r["on_frontier"] else "best general"
            tc = f"{r['t_count']:,}" if r["t_count"] is not None else "—"
            tps = f"{r['t_per_step']:,.1f}" if r["t_per_step"] is not None else "—"
            sh = f"{r['step_share'] * 100:.1f}%" if r["step_share"] is not None else "—"
            ord_s = str(r["order"]) if r["order"] is not None else "—"
            lines.append(f"| `{t['target_id']}` | `{r['submission_id']}` | {role} | {r['steps']} | {ord_s} | {tc} | {tps} | {sh} |")
    lines.append("")
    return "\n".join(lines)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", type=pathlib.Path, default=ROOT)
    ap.add_argument("--out", type=pathlib.Path, help="write Markdown report to this path")
    ap.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    args = ap.parse_args(argv)

    report = analyze(args.root)
    if args.json:
        print(json.dumps(report, indent=1))
        return 0
    md = render_markdown(report)
    if args.out:
        args.out.write_text(md, encoding="utf-8")
        flagged = sum(1 for t in report["targets"] if t["rounding_sensitive"])
        print(f"wrote {args.out} ({len(report['targets'])} targets, {flagged} rounding-sensitive)")
    else:
        print(md)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
