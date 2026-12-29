"""Pilots for issue 370: candidate tasks checked by the bound of verify/certified.py, re-evaluated.

    uv run --frozen --group dev python spikes/reeval_370.py census
    uv run --frozen --group dev python spikes/reeval_370.py work --case schwinger-t14 --order bm4 --expansion 5 --windows 8
    uv run --frozen --group dev python spikes/reeval_370.py tune --case tfim-tri --order 4 bm4 [--max-work 120000000]
    uv run --frozen --group dev python spikes/reeval_370.py report

For fieldnotes/2026-12-26-issue-370-reevaluation.md. Not trusted code: nothing in verify/ imports it. Every task is
built here in memory, in the shape of the suite's task files; nothing under suite/ is written.

Cases (all epsilon = 1e-3, uncontrolled, no ancillas, max_terms 20,000):

- schwinger-t14:  the committed truncated Schwinger task with t = 14 (spikes/schwinger_t14.py), grouping
                  even-odd-diagonal. --windows w gives it "patch_windows" {"shape": "chain", "width": w}.
- tfim-qdk:       the board's open 10 x 10 Ising lattice, H = -J sum ZZ - g sum X, at J = g = 1 and t = 30, the values
                  of samples/estimation/Dynamics.qs in microsoft/qdk (fieldnotes/2026-12-24-ising-2d-published-
                  estimate-pilot.md).
- tfim-periodic:  the same lattice closed into a torus, at the board's J = 1, g = 3, t = 0.4.
- tfim-tri:       an open 10 x 10 triangular lattice (the square bonds and one diagonal (r, c)-(r + 1, c + 1) a
                  plaquette), antiferromagnetic: H = +J sum ZZ - g sum X, J = 1, g = 3, t = 0.4.
- tfim-cubic:     an open 5 x 5 x 4 cubic lattice, H = -J sum ZZ - g sum X, J = 1, g = 3, t = 0.4.
- hubbard-u8:     the board's 10 x 5 Hubbard lattice (suite/generate/build_suite.py hubbard_grid) at U = 8, t = 0.97.
- heisenberg-cubic: an open 4 x 4 x 4 Heisenberg lattice, sum (XX + YY + ZZ) + sum h_a Z_a, the field drawn as for the
                  6 x 6 task (heisenberg_field, seed [2018, 64, 1]), t = 0.4, grouped by letters.

The Ising cases are grouped by letter (the ZZ couplings, then the field), as the board's 10 x 10 task is.

- census: terms, groups and lambda_1 t of every case.
- work:   units of work and the fewest steps the bound allows (rows alone, 0.98 epsilon and 0.95 of it).
- tune:   baselines.tune_certified with the case's groups, written to the file format, parsed back, and passed through
          structure(), certify() and resources(), timed, with the verifier's allowance on each word summed.
Each run appends a line to spikes/reeval_370_results.jsonl, which `report` prints.
"""

import argparse
import contextlib
import functools
import json
import math
import pathlib
import sys
import time
from unittest import mock

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "spikes"), str(ROOT / "verify"), str(ROOT / "baselines"),
                str(ROOT / "suite" / "generate")]
from verify import certified  # noqa: E402
import baselines  # noqa: E402
import build_suite  # noqa: E402

RESULTS = pathlib.Path(__file__).with_name("reeval_370_results.jsonl")
EPS = 1e-3
MAX_TERMS = 20_000
CAP = 60_000_000  # the cap of the 2D tasks checked by a bound; the 1D ones have 120,000,000 since suite 0.11.0
LIMIT = baselines.MAX_ERROR_OVER_EPSILON


def pauli(n, letters):
    return "".join(letters.get(q, "I") for q in range(n))


def square_bonds(rows, cols, periodic=False):
    bonds = []
    for r in range(rows):
        for c in range(cols):
            q = r * cols + c
            if c + 1 < cols or periodic:
                bonds.append(tuple(sorted((q, r * cols + (c + 1) % cols))))
            if r + 1 < rows or periodic:
                bonds.append(tuple(sorted((q, ((r + 1) % rows) * cols + c))))
    return sorted(set(bonds))


def triangular_bonds(rows, cols):
    return sorted(square_bonds(rows, cols) + [(r * cols + c, (r + 1) * cols + c + 1)
                                              for r in range(rows - 1) for c in range(cols - 1)])


def cubic_bonds(a, b, c):
    def q(i, j, k):
        return (i * b + j) * c + k
    bonds = []
    for i in range(a):
        for j in range(b):
            for k in range(c):
                for di, dj, dk in ((1, 0, 0), (0, 1, 0), (0, 0, 1)):
                    if i + di < a and j + dj < b and k + dk < c:
                        bonds.append((q(i, j, k), q(i + di, j + dj, k + dk)))
    return bonds


def ising(n, bonds, J, g):
    """[ZZ couplings], [X field]: H = J_sign sum ZZ - g sum X, J given with its sign."""
    return [[[pauli(n, {a: "Z", b: "Z"}), J] for a, b in bonds], [[pauli(n, {q: "X"}), -g] for q in range(n)]]


def bound_task(case_id, model, n, t, groups, **extra):
    terms = [term for g in groups for term in g]
    return {"id": case_id, "model": model, "target_qubits": n, "system_qubits": n, "controlled": False, "check": "bound",
            "max_ancillas": 0, "max_terms": MAX_TERMS, "max_work": CAP, "t": t, "epsilon": EPS, "terms": terms,
            "lambda1_t": round(t * math.fsum(abs(c) for _, c in terms), 7), "_groups": groups, **extra}


def case(name, windows=None):
    if name == "schwinger-t14":
        import schwinger_t14
        tk = schwinger_t14.task()
        tk["max_work"] = CAP
        groups = [[[p, c] for p, c in g] for g in baselines.split_terms(
            [(p, float(c)) for p, c in tk["terms"] if set(p) != {"I"}], "even-odd-diagonal")]
        tk["_groups"] = groups
    elif name == "tfim-qdk":
        tk = bound_task("lattice-evolution.tfim-10x10-100q-j1-g1-t30-eps1e-3", "tfim_grid", 100, 30.0,
                        ising(100, build_suite.grid_bonds(10, 10), -1.0, 1.0))
    elif name == "tfim-periodic":
        tk = bound_task("lattice-evolution.tfim-10x10-periodic-100q-t0.4-eps1e-3", "tfim_grid", 100, 0.4,
                        ising(100, square_bonds(10, 10, periodic=True), -1.0, 3.0))
    elif name == "tfim-tri":
        tk = bound_task("lattice-evolution.tfim-triangular-10x10-100q-t0.4-eps1e-3", "tfim_triangular", 100, 0.4,
                        ising(100, triangular_bonds(10, 10), 1.0, 3.0))
    elif name == "tfim-cubic":
        tk = bound_task("lattice-evolution.tfim-5x5x4-100q-t0.4-eps1e-3", "tfim_cubic", 100, 0.4,
                        ising(100, cubic_bonds(5, 5, 4), -1.0, 3.0))
    elif name == "hubbard-u8":
        terms = [[p, c] for p, c in build_suite.hubbard_grid(10, 5, t_hop=1.0, U=8.0)]
        groups = [[[p, c] for p, c in g] for g in baselines.split_terms(
            [(p, float(c)) for p, c in terms if set(p) != {"I"}], "hopping-colours")]
        tk = bound_task("lattice-evolution.hubbard-10x5-u8-100q-t0.97-eps1e-3", "hubbard_grid", 100, 0.97, groups)
    elif name == "heisenberg-cubic":
        n, bonds = 64, cubic_bonds(4, 4, 4)
        field = build_suite.heisenberg_field([2018, n, 1], n)
        groups = [[[pauli(n, {a: g, b: g}), 1.0] for a, b in bonds] for g in "XY"]
        groups.append([[pauli(n, {a: "Z", b: "Z"}), 1.0] for a, b in bonds] + [[pauli(n, {q: "Z"}), h]
                                                                               for q, h in enumerate(field)])
        tk = bound_task("lattice-evolution.heisenberg-4x4x4-64q-t0.4-eps1e-3", "heisenberg_cubic", n, 0.4, groups)
    else:
        raise ValueError(name)
    if windows:
        tk["patch_windows"] = {"shape": "chain", "width": windows}
    for g in tk["_groups"]:
        layered = baselines._commute
        for i in range(0, len(g), max(1, len(g) // 40)):  # a sample: every group's terms commute by construction
            for j in range(i + 1, len(g), max(1, len(g) // 40)):
                assert layered(g[i][0], g[j][0])
    return tk


@contextlib.contextmanager
def patched(tk, expansion):
    """baselines with the case's groups (group `middle` moved to second place) and this expansion order; formula_rows
    takes the task's patch windows, so that the tuning sees the rows certify() will compute."""
    def certified_groups(task, grouping, middle):
        groups = [[(p, float(c)) for p, c in g] for g in tk["_groups"]]
        groups.insert(1, groups.pop(middle))
        return groups
    windows = certified.patch_windows(tk)
    rows_of = certified.formula_rows
    with mock.patch.object(baselines, "certified_groups", certified_groups), \
            mock.patch.dict(baselines.CERTIFIED_EXPANSION_BY_MODEL, {tk["model"]: expansion}), \
            mock.patch.object(certified, "formula_rows", functools.partial(rows_of, windows=windows)):
        yield


def store(kind, **row):
    line = json.dumps({"kind": kind, **row}, separators=(",", ":"))
    with RESULTS.open("a") as f:
        f.write(line + "\n")
    print(line, flush=True)


def bound_at(rows, steps):
    return steps * math.fsum(c / (m + 1) / steps ** (m + 1) for m, c in enumerate(rows)) * (1.0 + certified.ROUNDING)


def fewest_steps(rows, target):
    lo, hi = 0, 1
    while bound_at(rows, hi) > target:
        lo, hi = hi, 2 * hi
    while hi - lo > 1:
        mid = (lo + hi) // 2
        lo, hi = (lo, mid) if bound_at(rows, mid) <= target else (mid, hi)
    return hi


def estimated_t(rotations):
    return rotations * (3 * math.log2(rotations / (EPS / 2)) + 4)


def work(name, order, expansion, middle, cap, windows):
    tk, t0 = case(name, windows), time.perf_counter()
    with patched(tk, expansion):
        unit = baselines.certified_formula(tk, None, order=order, grouping="case", middle=middle, steps=1, precision=None)
        counter = certified._Work(cap)
        try:
            rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                          certified.hamiltonian(tk), expansion, counter)
        except certified.WorkCap:
            store("work", case=name, order=order, expansion=expansion, middle=middle, windows=windows, over=cap,
                  seconds=round(time.perf_counter() - t0))
            return
    steps = fewest_steps(rows, LIMIT * EPS)
    store("work", case=name, order=order, expansion=expansion, middle=middle, windows=windows, factors=len(unit.factors),
          rotations_a_step=unit.terms(), work=counter.done, of_60M=counter.done / 60e6, of_120M=counter.done / 120e6,
          steps_bound_only=steps, steps_95=fewest_steps(rows, 0.95 * LIMIT * EPS),
          t_estimate=round(estimated_t(fewest_steps(rows, 0.5 * EPS) * unit.terms())),
          rows=[float(f"{r:.4g}") for r in rows], seconds=round(time.perf_counter() - t0))


def slack_total(f):
    return f.steps * math.fsum(certified.word_slack(w) for fac in f.factors for _, _, _, w in fac)


def tune(name, order, expansion, max_work, windows):
    tk, t0 = case(name, windows), time.perf_counter()
    tk["max_work"] = max_work
    with patched(tk, expansion):
        best = baselines.tune_certified(tk, order, "case", log=lambda m: print(m, flush=True))
    tuned = time.perf_counter() - t0
    if best is None:
        store("tune", case=name, order=order, expansion=expansion, max_work=max_work, windows=windows, found=False)
        return
    f, recipe = best
    text = certified.dumps(tk["id"], f)
    t1 = time.perf_counter()
    g = certified.parse(text, "the formula")["formula"]
    certified.structure(g, tk)
    cert = certified.certify(g, tk)
    res = certified.resources(g, tk["target_qubits"])
    seconds = time.perf_counter() - t1
    slack = slack_total(g)
    store("tune", case=name, order=order, expansion=expansion, max_work=max_work, windows=windows, found=True,
          middle=recipe["middle"], steps=res["steps"], precision=recipe["rotation_precision"], factors=res["factors"],
          t_count=res["t_count"], t_depth=res["t_depth"], rotations=res["rotations"],
          certified=cert["certified_error"], formula_bound=cert["formula_bound"], words=cert["word_error"],
          work=cert["work"], of_cap=cert["work"] / max_work, passed=cert["certified_error"] <= LIMIT * EPS,
          step_share=1.0 / res["steps"], slack_over_eps=slack / EPS,
          slack_over_words=slack / cert["word_error"] if cert["word_error"] else None, bytes=len(text.encode()),
          verify_seconds=round(seconds, 1), tune_seconds=round(tuned))


NAMES = ["schwinger-t14", "tfim-qdk", "tfim-periodic", "tfim-tri", "tfim-cubic", "hubbard-u8", "heisenberg-cubic"]


def census():
    for name in NAMES:
        tk = case(name)
        weights = sorted({len(p) - p.count("I") for p, _ in tk["terms"]})
        store("census", case=name, id=tk["id"], qubits=tk["target_qubits"], terms=len(tk["terms"]),
              groups=[len(g) for g in tk["_groups"]], weights=weights, t=tk["t"], lambda1_t=tk["lambda1_t"])


def report():
    for line in RESULTS.read_text().splitlines():
        print(line)


def _order(text):
    return int(text) if text.isdigit() else text


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["census", "work", "tune", "report"])
    ap.add_argument("--case", choices=NAMES)
    ap.add_argument("--order", type=_order, nargs="+", default=[4])
    ap.add_argument("--expansion", type=int, default=None, help="by default the model's, as baselines/baselines.py has it")
    ap.add_argument("--middle", type=int, nargs="+", default=[0])
    ap.add_argument("--cap", type=int, default=240_000_000, help="work: stop a bound past this many units")
    ap.add_argument("--max-work", type=int, default=CAP, help="tune: the task's cap")
    ap.add_argument("--windows", type=int, default=None, help="patch windows of this width along the qubit order")
    a = ap.parse_args()
    if a.command == "census":
        return census()
    if a.command == "report":
        return report()
    model = case(a.case)["model"]
    expansion = a.expansion or baselines.CERTIFIED_EXPANSION_BY_MODEL.get(model, baselines.CERTIFIED_EXPANSION)
    for order in a.order:
        if a.command == "work":
            for middle in a.middle:
                work(a.case, order, expansion, middle, a.cap, a.windows)
        else:
            tune(a.case, order, expansion, a.max_work, a.windows)


if __name__ == "__main__":
    main()
