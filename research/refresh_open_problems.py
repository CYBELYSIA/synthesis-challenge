"""Generate and freshness-check the per-task sections of research/OPEN_PROBLEMS.md.

    uv run --frozen python research/refresh_open_problems.py            # refresh in place
    uv run --frozen python research/refresh_open_problems.py --check    # exit 1 if stale

Only content inside `[//]: # (GENERATED:<id>)` ... `[//]: # (/GENERATED:<id>)` markers is updated; hand-written
method notes, caveats, papers, and closed/measured lines are preserved verbatim.

The `[//]: # (GENERATED:stamp)` block records the suite version, git short commit SHA, and UTC date when the page
was last refreshed. `--check` compares every task/family generated block against the current local checkout
(ignoring the stamp block, which moves on every commit).
"""

import argparse
import datetime as dt
import difflib
import json
import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verify"))
sys.path.insert(0, str(ROOT / "cli"))
sys.path.insert(0, str(ROOT / "research"))

import entry_figures  # noqa: E402
import frontier  # noqa: E402
import method_tags  # noqa: E402
import verify  # noqa: E402

DOC_PATH = ROOT / "research" / "OPEN_PROBLEMS.md"
BLOCK_RE = re.compile(
    r"(\[//\]: # \(GENERATED:([^\s)]+)\)\n)(.*?)(\[//\]: # \(/GENERATED:\2\))",
    re.DOTALL,
)


def _git_short_sha(root: pathlib.Path = ROOT) -> str:
    try:
        out = subprocess.check_output(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=root,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        return out.strip()
    except (OSError, subprocess.CalledProcessError):
        return "unknown"


def _committed_dirs(root: pathlib.Path):
    subs = root / "submissions"
    if not subs.is_dir():
        return []
    try:
        out = subprocess.check_output(
            ["git", "ls-files", "submissions/"],
            cwd=root,
            stderr=subprocess.DEVNULL,
            text=True,
        )
        tracked = {p.split("/", 2)[1] for p in out.splitlines() if p.count("/") >= 2}
    except (OSError, subprocess.CalledProcessError):
        tracked = None
    return [
        d for d in sorted(subs.iterdir())
        if d.is_dir() and (tracked is None or d.name in tracked)
    ]


def _entry_regime(root: pathlib.Path, sid: str) -> str | None:
    p = root / "submissions" / sid / "submission.json"
    try:
        env = json.loads(p.read_text(encoding="utf-8"))
        return env.get("training_regime")
    except (OSError, ValueError):
        return None


def _entry_label(entry: dict, regime: str | None) -> str:
    sid = entry["submission_id"]
    parts = []
    if entry.get("baseline"):
        parts.append("baseline")
    if regime:
        parts.append(f"`{regime}`")
    suffix = f" ({', '.join(parts)})" if parts else ""
    return f"`submissions/{sid}/`{suffix}"


def _format_single_metrics(entry: dict) -> str:
    res = entry["resources"]
    t = f"{res['t_count']:,} T"
    d = f"T-depth {res['t_depth']:,}"
    anc = res.get("ancillas", 0)
    if anc == 1:
        return f"{t}, {d}, 1 ancilla"
    if anc:
        return f"{t}, {d}, {anc:,} ancillas"
    return f"{t}, {d}, 0 ancillas"


def _scored_sizes(entry: dict) -> list[dict]:
    return [s for s in entry["sizes"] if s.get("scored", True)]


def _format_family_metrics(entry: dict) -> str:
    parts = []
    for s in sorted(_scored_sizes(entry), key=lambda x: x["size"]):
        r = s["resources"]
        parts.append(f"{s['size']}q: {r['t_count']:,} T, T-depth {r['t_depth']:,}, {r.get('ancillas', 0)} anc")
    return "; ".join(parts)


def _format_target_block(
    target_id: str,
    entries: list[dict],
    unused_tags: list[str],
    regimes: dict[str, str | None],
    *,
    is_family: bool,
) -> str:
    if not entries:
        to_beat = "no entries on the local board."
        best_general = "none."
    else:
        if is_family:
            fr = frontier.board_order(frontier.pareto_frontier(entries))
            if len(fr) == 1:
                e = fr[0]
                to_beat = f"{_format_family_metrics(e)} ({_entry_label(e, regimes.get(e['submission_id']))})."
            else:
                items = [f"{_entry_label(e, regimes.get(e['submission_id']))} ({_format_family_metrics(e)})" for e in fr]
                to_beat = f"{len(fr)} Pareto points — " + "; ".join(items) + "."
            general = [e for e in entries if regimes.get(e["submission_id"]) == "general"]
            if not general:
                best_general = "none declared `general`."
            else:
                g = min(
                    general,
                    key=lambda e: (sum(s["resources"]["t_count"] for s in _scored_sizes(e)), e["submission_id"]),
                )
                if g["submission_id"] in {e["submission_id"] for e in fr}:
                    best_general = f"on the frontier (`submissions/{g['submission_id']}/`)."
                else:
                    best_general = f"{_format_family_metrics(g)} (`submissions/{g['submission_id']}/`)."
        else:
            fr = frontier.board_order(frontier.pareto_frontier(entries))
            if len(fr) == 1:
                e = fr[0]
                to_beat = f"{_format_single_metrics(e)} ({_entry_label(e, regimes.get(e['submission_id']))})."
            else:
                items = [f"{_format_single_metrics(e)} ({_entry_label(e, regimes.get(e['submission_id']))})" for e in fr]
                to_beat = f"{len(fr)} Pareto points — " + "; ".join(items) + "."
            general = [e for e in entries if regimes.get(e["submission_id"]) == "general"]
            if not general:
                best_general = "none declared `general`."
            else:
                g = min(general, key=lambda e: (e["resources"]["t_count"], e["resources"]["t_depth"], e["submission_id"]))
                if g["submission_id"] in {e["submission_id"] for e in fr}:
                    best_general = f"on the frontier (`submissions/{g['submission_id']}/`)."
                else:
                    best_general = f"{_format_single_metrics(g)} (`submissions/{g['submission_id']}/`)."

    unused = ", ".join(f"`{t}`" for t in unused_tags) + "." if unused_tags else "none."
    lines = [
        f"- **To beat:** {to_beat}",
        f"- **Best general:** {best_general}",
        f"- **No entry declares:** {unused}",
    ]
    return "\n".join(lines) + "\n"


def render_blocks(root: pathlib.Path = ROOT, target_ids: list[str] | None = None, *, date: str | None = None) -> dict[str, str]:
    suite = verify.load_suite()
    family_ids = {f["id"] for f in suite.get("families", [])}
    all_targets = [t["id"] for t in suite["tasks"]] + sorted(family_ids)
    wanted = [t for t in (target_ids or all_targets) if t in all_targets]

    figs = entry_figures.figures(_committed_dirs(root), suite, only=set(wanted))
    by_target: dict[str, list[dict]] = {t: [] for t in wanted}
    regimes: dict[str, str | None] = {}
    for e in figs.values():
        sid = e["submission_id"]
        regimes[sid] = _entry_regime(root, sid)
        target = e["family_id"] if "sizes" in e else e["task_id"]
        if target in by_target:
            by_target[target].append(e)

    tags = method_tags.tag_use(root)
    stamp_date = date or dt.datetime.now(dt.timezone.utc).strftime("%Y-%m-%d")
    sha = _git_short_sha(root)
    blocks = {
        "stamp": f"Read on {stamp_date} at `main` commit `{sha}`, suite `{suite['version']}`.\n"
    }
    for tid in wanted:
        u = tags.get(tid, {"unused": []})
        blocks[tid] = _format_target_block(
            tid,
            by_target.get(tid, []),
            u["unused"],
            regimes,
            is_family=tid in family_ids,
        )
    return blocks


def apply_blocks(text: str, blocks: dict[str, str], *, update_stamp: bool = True) -> tuple[str, list[str]]:
    missing = []
    seen = set()

    def _repl(m: re.Match) -> str:
        opening, bid, _body, closing = m.groups()
        seen.add(bid)
        if bid == "stamp" and not update_stamp:
            return m.group(0)
        if bid not in blocks:
            return m.group(0)
        return f"{opening}{blocks[bid]}{closing}"

    updated = BLOCK_RE.sub(_repl, text)
    for bid in sorted(blocks):
        if bid == "stamp" and not update_stamp:
            continue
        if bid not in seen:
            missing.append(bid)
    return updated, missing


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--doc", type=pathlib.Path, default=DOC_PATH, help="path to OPEN_PROBLEMS.md")
    ap.add_argument("--root", type=pathlib.Path, default=ROOT, help="repository root")
    ap.add_argument("--check", action="store_true", help="exit 1 if any generated target block is stale")
    ap.add_argument("--date", help="override ISO date for the stamp block")
    args = ap.parse_args(argv)

    text = args.doc.read_text(encoding="utf-8")
    marker_ids = [m.group(2) for m in BLOCK_RE.finditer(text) if m.group(2) != "stamp"]
    if not marker_ids:
        print(f"no <!-- GENERATED:... --> markers found in {args.doc}", file=sys.stderr)
        return 1

    blocks = render_blocks(args.root, marker_ids, date=args.date)
    updated, _ = apply_blocks(text, blocks, update_stamp=not args.check)

    if args.check:
        if updated != text:
            diff = difflib.unified_diff(
                text.splitlines(keepends=True),
                updated.splitlines(keepends=True),
                fromfile=str(args.doc),
                tofile=str(args.doc) + " (generated)",
            )
            sys.stdout.writelines(diff)
            print("\nOPEN_PROBLEMS.md generated sections are stale; run `uv run --frozen python research/refresh_open_problems.py`.", file=sys.stderr)
            return 1
        print(f"ok: {len(marker_ids)} generated sections in {args.doc.name} match current repo state")
        return 0

    args.doc.write_text(updated, encoding="utf-8")
    print(f"updated {len(marker_ids)} generated sections (and stamp) in {args.doc.name}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
