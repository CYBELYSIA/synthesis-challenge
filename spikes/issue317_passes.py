"""Pilot 3 of issue #317: group exponentials with one rotation per distinct eigenvalue (arXiv:2209.03478).

    OMP_NUM_THREADS=1 uv run --frozen python spikes/issue317_passes.py census <task id> [--steps R] [--schedule kit|two-rate]
    OMP_NUM_THREADS=1 uv run --frozen python spikes/issue317_passes.py build <task id> <method> --steps R \
        [--schedule kit|two-rate] [--ancillas A] [--precision P | --tune LO HI] [--out gates.json]
    OMP_NUM_THREADS=1 uv run --frozen python spikes/issue317_passes.py rows [--only TEXT] [--out-dir DIR]

For fieldnotes/2026-12-26-group-exponentials-pilot.md. Not trusted code: nothing in verify/ imports it. Only the
verifier's receipt (cli/synth.py new ... --dry-run on the gates written by --out) counts as a result.

Methods, each with the second-order formula and one rotation precision shared by every word:
- `plain`: one gridsynth word per rotation (the paper's reference); on a controlled task, the kit's controlled
  rotations (two axis words each);
- `paired`: equal rotations paired into one parity-controlled gate (uncontrolled tasks only);
- `ge-plain`, `ge-paired`: research/kit/groupexp.py on each block where it saves T gates, the rest as `plain` or
  `paired`;
- `layered`, `ge-layered`: the layout of the layered baselines (baselines/group_circuits.py, pairs), without and with
  the lemma on each block where it saves T gates.
Schedules: `kit`, the kit's greedy groups in S2 (formulas.schedule); `two-rate`, the groups and two-rate schedule of
baselines/group_circuits.py that the layered baselines use.
"""

import argparse
import json
import math
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "research"))
from kit import errors, formulas, groupexp, groups as grouping, rotations  # noqa: E402

import baselines as b  # noqa: E402
import group_circuits  # noqa: E402
import verify  # noqa: E402

EXACT = rotations.ExactRz()
HUBBARD_2X2 = "lattice-evolution.hubbard-2x2-8q-uncontrolled-t0.26-eps1e-3"
HEISENBERG = "lattice-evolution.heisenberg-10q-uncontrolled-t0.11-eps1e-3"
LIH = "molecular-evolution.lih-8q-controlled-t0.63-eps1e-3"
HUBBARD_1X4 = "lattice-evolution.hubbard-1x4-8q-controlled-t0.28-eps1e-3"
H4 = "molecular-evolution.h4-chain-8q-uncontrolled-t0.62-eps1e-3"
N2 = "molecular-evolution.n2-stretched-10q-uncontrolled-t0.64-eps1e-3"
BEH2 = "molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3"

# The rows of the fieldnote's tables: (task, method, schedule, steps, ancillas, precision), each precision the repr
# of the value the tuning kept; `rows` rebuilds them.
ROWS = [
    (HEISENBERG, "ge-plain", "kit", 6, 0, 6.368293530756276e-06),
    (LIH, "ge-plain", "kit", 1, 3, 2.7749581703372582e-05),
    (H4, "plain", "kit", 1, 0, 1e-05),
    (H4, "paired", "kit", 1, 0, 1e-05),
    (H4, "ge-plain", "kit", 1, 4, 1e-05),
    (N2, "layered", "two-rate", 2, 0, 1.551367685761543e-05),
    (N2, "ge-layered", "two-rate", 2, 2, 1.551367685761543e-05),
    (BEH2, "layered", "two-rate", 1, 0, 8.598287683299254e-06),
    (BEH2, "ge-layered", "two-rate", 1, 2, 8.598287683299254e-06),
    (BEH2, "ge-layered", "two-rate", 1, 2, 7.5e-06),
    (BEH2, "ge-layered", "two-rate", 1, 2, 9.5e-06),
    (BEH2, "ge-layered", "two-rate", 1, 2, 1.1e-05),
]


def factors(task, schedule, steps):
    t = float(task["t"])
    if schedule == "kit":
        _, groups = grouping.partition(task)
        return [(groups[k], dt) for k, dt in formulas.schedule(len(groups), t, steps, "S2")]
    if schedule == "two-rate":
        if task["controlled"]:
            raise ValueError("the two-rate schedule is for uncontrolled tasks")
        terms = [(p, float(c)) for p, c in task["terms"] if set(p) != {"I"}]  # as the layered baselines take them
        groups, sched = group_circuits.two_rate_schedule(terms, t, steps)
        return [(groups[k], dt) for k, dt in sched]
    raise ValueError(schedule)


def layered(task, schedule, steps, precision, ancillas, synth, use_lemma, stats=None):
    """The layered baseline's circuit (baselines.build_layered_circuit with pairs), the lemma on blocks where it pays.

    The groups keep the layout of baselines/group_circuits.py, rotations paired, with the ancillas holding parities;
    a block taken out for the lemma leaves the rest of its group to that layout.
    """
    n, exact = task["target_qubits"], isinstance(synth, rotations.ExactRz)
    words, layouts = {}, {}

    def single(angle, q):
        return [[g, q] for g in synth.synthesize_rz(angle, precision)]

    def pair(turns):
        if exact:
            return [g for q, angle in turns for g in single(angle, q)]
        return group_circuits.parity_controlled(turns, axis_word, b._inverse_word)

    def axis_word(axis):
        if axis not in words:
            words[axis] = b._axis_word(axis, synth, precision)
        return words[axis]

    def layout(terms):
        key = tuple(terms)
        if key not in layouts:
            layouts[key] = group_circuits.Group(terms, n, pairing=True, ancillas=ancillas)
        return layouts[key]

    gates = []
    for group, dt in factors(task, schedule, steps):
        rest = list(group)
        if use_lemma:
            for block in groupexp.blocks(group):
                built = groupexp.lemma_gates(block, dt, synth, precision, list(range(n, n + ancillas)))
                if built is None:
                    continue
                ordinary = layout(block).gates(dt, single, pair)
                if exact or rotations.t_count(built[0]) < rotations.t_count(ordinary):
                    gates += built[0]
                    rest = [x for x in rest if x not in block]
                    if stats is not None:
                        stats["lemma_blocks"] = stats.get("lemma_blocks", 0) + 1
                        stats["lemma_rotations"] = stats.get("lemma_rotations", 0) + built[1]
                        stats["replaced_terms"] = stats.get("replaced_terms", 0) + len(block)
        if rest:
            gates += layout(rest).gates(dt, single, pair)
            if stats is not None:
                stats["ordinary_terms"] = stats.get("ordinary_terms", 0) + len(rest)
    gates = b.peephole_circuit(n + ancillas, gates)
    gates = [["RZ", g[1], g[0][1]] if isinstance(g[0], tuple) else g for g in gates]
    return {"task_id": task["id"], "n_qubits": n + ancillas, "gates": gates}


def build(task, method, schedule, steps, precision, ancillas=0, synth=None, stats=None):
    synth = synth or (EXACT if precision is None else rotations.GridSynth())
    if (schedule == "two-rate") != (method in ("layered", "ge-layered")):
        raise ValueError("the layered methods take the two-rate schedule, and only they do")
    if method in ("layered", "ge-layered"):
        return layered(task, schedule, steps, precision, ancillas, synth, method == "ge-layered", stats)
    layer = rotations.paired if method.endswith("paired") else rotations.plain
    if task["controlled"] and layer is not rotations.plain:
        raise ValueError("a controlled task takes the kit's controlled rotations")
    return groupexp.product(task, factors(task, schedule, steps), synth, precision, layer=layer, ancillas=ancillas,
                            use_lemma=method.startswith("ge-"), stats=stats)


def cmd_census(args):
    """The paper's count: one rotation per piece and per ordinary term (a controlled Rz counting one), per factor."""
    task, _ = verify.load_task(args.task)
    for method in ("layered", "ge-layered") if args.schedule == "two-rate" else ("plain", "ge-plain"):
        stats, t0 = {}, time.time()
        c = build(task, method, args.schedule, args.steps, None, args.ancillas, stats=stats)
        out = {"method": method, "schedule": args.schedule, "steps": args.steps, "ancillas": args.ancillas,
               "rotations": stats.get("lemma_rotations", 0) + stats.get("ordinary_terms", 0),
               "and_T": rotations.t_count(c["gates"]), **stats,
               "formula_error": errors.error(task, c) if args.error else None, "seconds": round(time.time() - t0, 1)}
        print(json.dumps(out), flush=True)


def attempt(task, method, schedule, steps, ancillas, p, synth):
    t0 = time.time()
    c = build(task, method, schedule, steps, p, ancillas, synth)
    r = errors.check(task, c)
    r.update(precision=p, seconds=round(time.time() - t0, 1), gates=len(c["gates"]))
    print(json.dumps(r), flush=True)
    return c, r


def tune(task, method, schedule, steps, ancillas, synth, bounds, rounds=7):
    """The circuit at the loosest shared precision that passes: a log-scale bisection, then a few points past it."""
    lo, hi = bounds
    best = attempt(task, method, schedule, steps, ancillas, lo, synth)
    if not best[1]["ok"]:
        raise SystemExit(f"the tight end {lo!r} does not pass")
    for _ in range(rounds):
        mid = math.sqrt(lo * hi)
        c, r = attempt(task, method, schedule, steps, ancillas, mid, synth)
        if r["ok"]:
            lo, best = mid, (c, r)
        else:
            hi = mid
    for f in (1.03, 1.06, 1.1):
        c, r = attempt(task, method, schedule, steps, ancillas, lo * f, synth)
        if r["ok"] and r["t_count"] < best[1]["t_count"]:
            best = (c, r)
    return best


def write(path, circuit):
    pathlib.Path(path).write_text(json.dumps(circuit["gates"]) + "\n")


def cmd_build(args):
    task, _ = verify.load_task(args.task)
    synth = rotations.GridSynth()
    if args.precision:
        c, r = attempt(task, args.method, args.schedule, args.steps, args.ancillas, args.precision, synth)
    else:
        c, r = tune(task, args.method, args.schedule, args.steps, args.ancillas, synth, args.tune, args.rounds)
    print(json.dumps({"best": r}))
    if args.out:
        write(args.out, c)


def cmd_rows(args):
    synth = rotations.GridSynth()
    for task_id, method, schedule, steps, ancillas, precision in ROWS:
        label = f"{task_id} {method} {schedule} {steps} {ancillas}"
        if args.only and args.only not in label:
            continue
        task, _ = verify.load_task(task_id)
        print(f"== {label} at {precision!r}", flush=True)
        c, r = attempt(task, method, schedule, steps, ancillas, precision, synth)
        print(json.dumps({"row": label, **r}), flush=True)
        if args.out_dir:
            name = f"{task_id.split('.', 1)[1]}-{method}-{schedule}-r{steps}-a{ancillas}.json"
            write(pathlib.Path(args.out_dir) / name, c)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    cp = sub.add_parser("census")
    cp.add_argument("task")
    cp.add_argument("--steps", type=int, default=1)
    cp.add_argument("--schedule", default="kit")
    cp.add_argument("--ancillas", type=int, default=0)
    cp.add_argument("--error", action="store_true")
    bp = sub.add_parser("build")
    bp.add_argument("task")
    bp.add_argument("method")
    bp.add_argument("--steps", type=int, required=True)
    bp.add_argument("--schedule", default="kit")
    bp.add_argument("--ancillas", type=int, default=0)
    bp.add_argument("--precision", type=float)
    bp.add_argument("--tune", type=float, nargs=2)
    bp.add_argument("--rounds", type=int, default=7)
    bp.add_argument("--out")
    rp = sub.add_parser("rows")
    rp.add_argument("--only")
    rp.add_argument("--out-dir")
    args = ap.parse_args(argv)
    {"census": cmd_census, "build": cmd_build, "rows": cmd_rows}[args.cmd](args)


if __name__ == "__main__":
    main()
