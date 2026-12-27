"""Does an error per site change which product formula wins on the 100-qubit Hubbard lattice? (issue 281)

    uv run --frozen --group dev python spikes/error_per_site.py rows --order 2 4
    uv run --frozen --group dev python spikes/error_per_site.py rows --order o4 --middle 0
    uv run --frozen --group dev python spikes/error_per_site.py rows --order bm4 --perm 23014
    uv run --frozen --group dev python spikes/error_per_site.py estimate
    uv run --frozen --group dev python spikes/error_per_site.py tune --rule R2 --t 2.91 --order 2 --rows-only --out DIR
    uv run --frozen --group dev python spikes/error_per_site.py tune --rule R2 --t 2.91 --order 2 --scale 0.8 --rows-only --out DIR
    uv run --frozen --group dev python spikes/error_per_site.py tune --rule R2 --t 2.91 --order bm4 --perm 23014 --rows-only --out DIR
    uv run --frozen --group dev python spikes/error_per_site.py check --rule R2 --t 2.91 --order 4 --out DIR

For fieldnotes/2026-12-26-error-per-site-pilot.md. Not trusted code: nothing in verify/ imports it.

The task is the committed suite/tasks/lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3.json, read from disk, with
only epsilon and t replaced in memory. Two rules give epsilon from the 50 sites:

- R1: epsilon = 1e-3 x N_sites (the board's epsilon, per site);
- R2: epsilon = 0.0051 x N_sites x t (Campbell's energy error, arXiv:2012.09238, times t, so a spectral-norm error).

- rows:     the bound's rows c_0 .. c_4 of one step of each formula (orders 2, 4, bm4, o4) at t = 0.97, for every
            choice of the middle group, with their units of work, written to spikes/error_per_site_rows.json.
            Row m scales as t^(m+1) (certified.formula_rows), so these give the bound at any time.
- estimate: from those rows, for each rule, time and formula: the step count and rotation precision that minimise
            the estimate of 3 log2(1 / precision) + 4 T gates a rotation, and the order of the formulas at 0.8,
            1 and 1.25 times epsilon. Estimates only: no word is synthesised.
- tune:     baselines.tune_certified with real gridsynth words, taking the rows from `rows` (scaled to the task's t)
            in place of a fresh expansion; an order of the groups that `rows` did not compute is skipped. The
            formula is written to the file format, parsed back and judged by structure() and resources(), with the
            allowance on each word (certified.word_slack) summed. The certified error is certify()'s, or with
            --rows-only steps x (bound from the stored rows + word errors), which leaves out the bound's rounding
            allowance. --scale multiplies epsilon; --perm takes the groups h0 h1 v0 v1 U in a given order. The
            formula file goes to the folder given by --out, outside the repository.
- check:    certify() itself on a formula file written by tune, timed, to spikes/error_per_site_checked.jsonl.
"""

import argparse
import contextlib
import json
import math
import pathlib
import sys
import time
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "verify"), str(ROOT / "baselines")]
import baselines  # noqa: E402

certified = baselines.certified  # the module baselines itself uses, so that a patch reaches it

TASK_FILE = ROOT / "suite" / "tasks" / "lattice-evolution.hubbard-10x5-100q-t0.97-eps1e-3.json"
ROWS_FILE = pathlib.Path(__file__).with_name("error_per_site_rows.json")
T0 = 0.97
N_SITES = 50
ORDERS = [2, 4, "bm4", "o4"]
TIMES = [0.97, 2.91]
RULES = {"R1": lambda t: 1e-3 * N_SITES, "R2": lambda t: 0.0051 * N_SITES * t, "fixed": lambda t: 1e-3}
LIMIT = baselines.MAX_ERROR_OVER_EPSILON


def order_arg(text):
    return int(text) if text.isdigit() else text


def task_at(t, eps):
    task = json.loads(TASK_FILE.read_text())
    task["t"], task["epsilon"] = t, eps
    return task


def grouping(task):
    return baselines.CERTIFIED_GROUPING[task["model"]]


@contextlib.contextmanager
def in_order(perm):
    """With perm (a string such as "23014"), the groups h0 h1 v0 v1 U are taken in that order, outermost first,
    whatever `middle` says; baselines.certified_groups itself reaches only the orders that move one group to second
    place. As spikes/honeycomb_hubbard.py does, for the length of a call."""
    if not perm:
        yield
        return
    def certified_groups(task, grouping, middle):
        groups = baselines.split_terms([(p, float(c)) for p, c in task["terms"] if set(p) != {"I"}], grouping)
        return [groups[int(k)] for k in perm]
    with mock.patch.object(baselines, "certified_groups", certified_groups):
        yield


def cmd_rows(args):
    task = task_at(T0, 1e-3)
    H = certified.hamiltonian(task)
    n_groups = len(baselines.certified_groups(task, grouping(task), 0))
    out = json.loads(ROWS_FILE.read_text()) if ROWS_FILE.exists() else {}
    for order in args.order or ORDERS:
        for middle in ([0] if args.perm else args.middle if args.middle is not None else range(n_groups)):
            key = f"{order}/p{args.perm}" if args.perm else f"{order}/{middle}"
            if key in out:
                continue
            with in_order(args.perm):
                unit = baselines.certified_formula(task, None, order=order, grouping=grouping(task), middle=middle,
                                                   steps=1, precision=None)
            work = certified._Work(task["max_work"])
            start = time.time()
            try:
                rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors], H,
                                              unit.order, work)
            except certified.WorkCap:
                rows = None
            out[key] = {"order": order, "middle": middle, "perm": args.perm, "rows": rows, "work": work.done,
                        "terms": unit.terms(), "factors": len(unit.factors), "seconds": round(time.time() - start, 1)}
            print(key, out[key], flush=True)
            ROWS_FILE.write_text(json.dumps(out, indent=1) + "\n")


def bound_per_step(rows, t, steps):
    s = t / T0
    return math.fsum(c * s ** (m + 1) / (m + 1) / steps ** (m + 1) for m, c in enumerate(rows))


def best_estimate(entry, t, eps):
    """(estimated T-count, steps, precision) minimising 3 log2(1 / precision) + 4 T gates a rotation."""
    rows, terms, best = entry["rows"], entry["terms"], None
    first = None
    for steps in range(1, 200000):
        room = LIMIT * eps / steps - bound_per_step(rows, t, steps)
        if room <= 0.05 * LIMIT * eps / steps:
            continue
        first = first or steps
        precision = room / terms
        est = steps * terms * (3.0 * math.log2(1.0 / precision) + 4.0)
        if best is None or est < best[0]:
            best = (est, steps, precision)
        if steps > 4 * first + 50:
            break
    return best


def cmd_estimate(args):
    data = json.loads(ROWS_FILE.read_text())
    report = []
    for rule in ["fixed", "R1", "R2"]:
        for t in TIMES:
            eps0 = RULES[rule](t)
            line = {"rule": rule, "t": t, "epsilon": eps0, "formulas": {}, "order_by_scale": {}}
            for scale in (0.8, 1.0, 1.25):
                eps = eps0 * scale
                per = {}
                for order in ORDERS:
                    cands = [(best_estimate(e, t, eps), k) for k, e in data.items()
                             if str(e["order"]) == str(order) and e["rows"] is not None]
                    cands = [(b, m) for b, m in cands if b]
                    if not cands:
                        continue
                    (est, steps, prec), middle = min(cands)
                    per[str(order)] = {"T_est": round(est), "steps": steps, "precision": prec, "groups": middle}
                ranking = sorted(per, key=lambda o: per[o]["T_est"])
                line["order_by_scale"][str(scale)] = ranking
                if scale == 1.0:
                    line["formulas"] = per
            report.append(line)
            f = line["formulas"]
            best4 = min(f[o]["T_est"] for o in ("4", "bm4", "o4") if o in f)
            print(f"{rule:5s} t={t:<5} eps={eps0:.5g}  " + "  ".join(
                f"{o}: r={f[o]['steps']} T~{f[o]['T_est']:.3e}" for o in f)
                + f"  T2/best4={f['2']['T_est'] / best4:.3f}  order@0.8/1/1.25={list(line['order_by_scale'].values())}")
    out = pathlib.Path(__file__).with_name("error_per_site_estimates.json")
    out.write_text(json.dumps(report, indent=1) + "\n")


def rows_certificate(formula, task, key):
    """What certify() would give, from the stored rows instead of a fresh expansion: steps x (formula bound + word
    errors), with the rows scaled to the task's t. It leaves out the bound's rounding allowance, so it is a figure of
    the bound, not a certificate, and is labelled as such."""
    entry = json.loads(ROWS_FILE.read_text())[key]
    words = math.fsum(certified.term_error(w, c) for f in formula.factors for _, _, c, w in f)
    bound = bound_per_step(entry["rows"], task["t"], formula.steps)
    return {"formula_bound": formula.steps * bound, "word_error": formula.steps * words,
            "certified_error": formula.steps * (bound + words), "work": entry["work"], "from_stored_rows": True}


def judge(task, text, key=None):
    start = time.time()
    formula = certified.parse(text, "formula")["formula"]
    certified.structure(formula, task)
    cert = certified.certify(formula, task) if key is None else rows_certificate(formula, task, key)
    res = certified.resources(formula, task["target_qubits"])
    slack = formula.steps * math.fsum(certified.word_slack(w) for f in formula.factors for _, _, _, w in f)
    return {**cert, **res, "eps": task["epsilon"], "error_over_eps": cert["certified_error"] / task["epsilon"],
            "work_share": cert["work"] / task["max_work"], "terms_per_step": formula.terms(),
            "slack": slack, "slack_over_eps": slack / task["epsilon"], "bytes": len(text.encode()),
            "judge_seconds": round(time.time() - start, 1), "one_step_share": 1.0 / formula.steps}


@contextlib.contextmanager
def stored_rows(order, perm):
    """tune_certified, with the rows of `rows` in place of a fresh expansion, scaled from t = 0.97 to the task's t
    (row m as t^(m+1), certified.formula_rows). An order of the groups that `rows` did not compute is skipped as if
    over the cap, and the log says so. The tuned formula is then certified afresh by judge()."""
    data = json.loads(ROWS_FILE.read_text())
    seen = {}
    real = baselines.certified_formula

    def certified_formula(task, synth, **kw):
        if kw.get("steps") == 1 and kw.get("precision") is None:
            seen["key"], seen["t"] = (f"{order}/p{perm}" if perm else f"{order}/{kw['middle']}"), task["t"]
        return real(task, synth, **kw)

    def formula_rows(factors, H, order_, work, windows=None):
        entry = data.get(seen["key"])
        if entry is None or entry["rows"] is None:
            print(f"    {seen['key']}: rows not computed by `rows` (or over the cap), skipped", flush=True)
            raise certified.WorkCap(seen["key"])
        s = seen["t"] / T0
        return [c * s ** (m + 1) for m, c in enumerate(entry["rows"])]

    with mock.patch.object(baselines, "certified_formula", certified_formula), \
            mock.patch.object(certified, "formula_rows", formula_rows):
        yield


def cmd_tune(args):
    task = task_at(args.t, RULES[args.rule](args.t) * args.scale)
    start = time.time()
    with in_order(args.perm), stored_rows(args.order, args.perm):
        best = baselines.tune_certified(task, args.order, grouping(task))
    seconds = round(time.time() - start, 1)
    if best is None:
        print(json.dumps({"rule": args.rule, "t": args.t, "order": args.order, "passed": False}))
        return
    formula, recipe = best
    text = certified.dumps(task["id"], formula)
    out = pathlib.Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    (out / f"{args.rule}-t{args.t}-x{args.scale:g}-{args.order}{args.perm}.txt").write_text(text)
    key = f"{args.order}/p{args.perm}" if args.perm else f"{args.order}/{recipe['middle']}"
    result = {"rule": args.rule, "t": args.t, "scale": args.scale, "order": args.order, "perm": args.perm, "recipe": recipe,
              "tune_seconds": seconds, **judge(task, text, key if args.rows_only else None)}
    result["passed"] = result["certified_error"] <= LIMIT * task["epsilon"]
    print(json.dumps(result), flush=True)
    log = pathlib.Path(__file__).with_name("error_per_site_tuned.jsonl")
    with log.open("a") as fh:
        fh.write(json.dumps(result) + "\n")


def cmd_check(args):
    task = task_at(args.t, RULES[args.rule](args.t) * args.scale)
    text = (pathlib.Path(args.out) / f"{args.rule}-t{args.t}-x{args.scale:g}-{args.order}{args.perm}.txt").read_text()
    result = {"rule": args.rule, "t": args.t, "scale": args.scale, "order": args.order, "perm": args.perm, **judge(task, text)}
    print(json.dumps(result), flush=True)
    with pathlib.Path(__file__).with_name("error_per_site_checked.jsonl").open("a") as fh:
        fh.write(json.dumps(result) + "\n")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd", choices=["rows", "estimate", "tune", "check"])
    ap.add_argument("--order", type=order_arg, nargs="*")
    ap.add_argument("--rule", choices=list(RULES), default="R2")
    ap.add_argument("--t", type=float, default=T0)
    ap.add_argument("--out", default=".")
    ap.add_argument("--middle", type=int, nargs="*")
    ap.add_argument("--scale", type=float, default=1.0, help="tune, check: epsilon times this")
    ap.add_argument("--rows-only", action="store_true",
                    help="tune: take the certificate from the stored rows; `check` then runs certify() itself")
    ap.add_argument("--perm", default="", help="an order of the groups h0 h1 v0 v1 U, e.g. 23014")
    args = ap.parse_args()
    if args.cmd in ("tune", "check"):
        args.order = args.order[0]
    {"rows": cmd_rows, "estimate": cmd_estimate, "tune": cmd_tune, "check": cmd_check}[args.cmd](args)


if __name__ == "__main__":
    main()
