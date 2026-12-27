"""Does the 100-site mixed-field Ising chain of Sun et al. (arXiv:2607.16116) at t = n / 2 fit the certified bound?

    uv run --frozen --group dev python spikes/mixed_field_ising.py census
    uv run --frozen --group dev python spikes/mixed_field_ising.py work --order 4 bm4 --t 50
    uv run --frozen --group dev python spikes/mixed_field_ising.py tune --order 4 --t 50

For fieldnotes/2026-12-27-mixed-field-ising-chain-100q-pilot.md. Not trusted code: nothing in verify/ imports it.

The model is Eq. S14 of the paper's supplement, taken as written,

    H = h_x sum_j X_j + h_z sum_j Z_j + J sum_j X_j X_{j+1},   J = 1, h_x = 0.8, h_z = 0.9,

on an open chain, site j on qubit j - 1. The file lists the couplings, then the X fields, then the Z fields.
The groups are the paper's split A (X X and X) and B (Z), which is baselines.split_terms(..., "pauli-type").
The task dict is built in memory in the shape of the 100-qubit 1D task files, with their patch windows
(chain, width 8) and their cap of 120,000,000; nothing under suite/ is written.

- census: terms, lambda_1, distinct coefficients.
- work:   units of work of certify()'s bound (patch norm included) for each formula and order of the groups, the
          same rows in the Pauli norm, and the fewest steps for the formula bound to reach epsilon / 2 and
          0.98 epsilon in each norm.
- tune:   baselines.tune_certified with real gridsynth words (it tunes on the Pauli rows), then the tuned formula
          as a file reads it, checked by structure() and certify() under the cap, with the patch norm.
"""

import argparse
import math
import pathlib
import resource
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "verify"), str(ROOT / "baselines")]
from verify import certified  # noqa: E402
import baselines  # noqa: E402

N = 100
J, HX, HZ = 1.0, 0.8, 0.9
EPS = 1e-3
T = 50.0  # t = n / 2
MAX_WORK = 120_000_000  # the cap of the 1D tasks with patch windows
MAX_TERMS = 20_000
WINDOWS = {"shape": "chain", "width": 8}
EXPANSION = 6  # baselines.CERTIFIED_EXPANSION, the order of every 1D task
GROUPING = "pauli-type"
GROUP_NAMES = ["A", "B"]


def pauli(n, letters):
    return "".join(letters.get(q, "I") for q in range(n))


def terms(n=N, j=J, hx=HX, hz=HZ):
    """[[pauli, coefficient]]: the couplings X_q X_{q+1}, then the X fields, then the Z fields."""
    out = [[pauli(n, {q: "X", q + 1: "X"}), j] for q in range(n - 1)]
    out += [[pauli(n, {q: "X"}), hx] for q in range(n)]
    out += [[pauli(n, {q: "Z"}), hz] for q in range(n)]
    return out


def task(n=N, t=T, windows=True):
    tm = terms(n)
    tk = {"id": f"lattice-evolution.ising-mixed-chain-{n}q-t{t:g}-eps1e-3", "model": "ising_mixed_chain",
          "target_qubits": n, "system_qubits": n, "controlled": False, "check": "bound", "max_ancillas": 0,
          "max_terms": MAX_TERMS, "max_work": MAX_WORK, "t": t, "epsilon": EPS, "terms": tm,
          "lambda1_t": round(t * math.fsum(abs(c) for _, c in tm), 7)}
    if windows:
        tk["patch_windows"] = dict(WINDOWS, width=min(WINDOWS["width"], n))
    return tk


def group_order(middle):
    names = list(GROUP_NAMES)
    names.insert(1, names.pop(middle))
    return names


def unit_rows(tk, order, middle, windows=True, cap=10 ** 10):
    """One step at the task's whole time, the rows of its bound (patch norm if asked), and the work they took."""
    unit = baselines.certified_formula(tk, None, order=order, grouping=GROUPING, middle=middle, steps=1,
                                       precision=None)
    work = certified._Work(cap)
    rows = certified.formula_rows([{(x, z): c for x, z, c, _ in f} for f in unit.factors],
                                  certified.hamiltonian(tk), unit.order, work,
                                  certified.patch_windows(tk) if windows else None)
    return unit, rows, work.done


def bound_at(rows, steps):
    return steps * math.fsum(c / (m + 1) / steps ** (m + 1) for m, c in enumerate(rows)) * (1.0 + certified.ROUNDING)


def fewest_steps(rows, target):
    r = 1
    while bound_at(rows, r) > target:
        r = max(r + 1, int(r * 1.05))
    while r > 1 and bound_at(rows, r - 1) <= target:
        r -= 1
    return r


def at_time(rows, t, t_new):
    """The rows at time t_new from those at t: row m is homogeneous of degree m + 1 in t, the remainder of degree
    len(rows), so a bound at one time gives every other with no new expansion."""
    r = t_new / t
    return [c * r ** (m + 1) for m, c in enumerate(rows[:-1])] + [rows[-1] * r ** len(rows)]


def peak_mb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024


def _order(text):
    return int(text) if text.isdigit() else text


def census(n=N):
    tk = task(n)
    print(f"{tk['id']}: {len(tk['terms'])} terms, lambda_1 = {tk['lambda1_t'] / tk['t']:g}, lambda_1 t = "
          f"{tk['lambda1_t']}, distinct coefficients {sorted({c for _, c in tk['terms']})}")
    groups = baselines.split_terms([(p, c) for p, c in tk["terms"]], GROUPING)
    print(f"  groups {[len(g) for g in groups]}")


def work(orders, middles, ts, n=N, also=()):
    for t in ts:
        tk = task(n, t)
        for order in orders:
            for middle in middles:
                label = f"t = {t:g} {order} order {','.join(group_order(middle))}"
                t0 = time.perf_counter()
                unit, prow, pwork = unit_rows(tk, order, middle, True)
                t1 = time.perf_counter()
                _, rows, w = unit_rows(tk, order, middle, False)
                t2 = time.perf_counter()
                print(f"{label}: {len(unit.factors)} factors, {unit.terms()} rotations a step; patch: work "
                      f"{pwork:,} ({pwork / MAX_WORK:.1%} of the cap), {t1 - t0:.0f} s, steps eps/2 "
                      f"{fewest_steps(prow, EPS / 2)}, 0.98 eps {fewest_steps(prow, 0.98 * EPS)}; Pauli: work "
                      f"{w:,} ({w / MAX_WORK:.1%}), {t2 - t1:.0f} s, steps eps/2 {fewest_steps(rows, EPS / 2)}, "
                      f"0.98 eps {fewest_steps(rows, 0.98 * EPS)}; peak {peak_mb():.0f} MB", flush=True)
                print(f"    rows patch {[f'{r:.4g}' for r in prow]}", flush=True)
                print(f"    rows Pauli {[f'{r:.4g}' for r in rows]}", flush=True)
                for t_new in also:
                    p, q = at_time(prow, t, t_new), at_time(rows, t, t_new)
                    print(f"    scaled to t = {t_new:g}: patch steps eps/2 {fewest_steps(p, EPS / 2)}, 0.98 eps "
                          f"{fewest_steps(p, 0.98 * EPS)}; Pauli steps eps/2 {fewest_steps(q, EPS / 2)}, 0.98 eps "
                          f"{fewest_steps(q, 0.98 * EPS)}", flush=True)


def distinct_angles(formula):
    return len({abs(c) for f in formula.factors for _, _, c, _ in f})


def tune(orders, ts, n=N):
    for t in ts:
        tk = task(n, t)
        for order in orders:
            print(f"{tk['id']}: formula {order}, expansion {EXPANSION}", flush=True)
            t0 = time.perf_counter()
            best = baselines.tune_certified(tk, order, GROUPING, log=lambda m: print(m, flush=True))
            if not best:
                print("  no formula found", flush=True)
                continue
            formula, recipe = best
            t1 = time.perf_counter()
            text = certified.dumps(tk["id"], formula)
            formula = certified.parse(text, "the tuned formula")["formula"]
            certified.structure(formula, tk)
            res = certified.resources(formula, n)
            cert = certified.certify(formula, tk)
            t2 = time.perf_counter()
            step_t = res["t_count"] // res["steps"]
            print(f"  {order} order {','.join(group_order(recipe['middle']))}: steps {res['steps']}, precision "
                  f"{recipe['rotation_precision']:.3e}, factors {res['factors']}, T {res['t_count']:,} "
                  f"(one step {step_t:,}, {step_t / res['t_count']:.3%}), T-depth {res['t_depth']:,}, rotations "
                  f"{res['rotations']:,}, distinct angles a step {distinct_angles(formula)}; certified "
                  f"{cert['certified_error']:.4e} (formula {cert['formula_bound']:.3e}, words "
                  f"{cert['word_error']:.3e}), work {cert['work']:,} ({cert['work'] / MAX_WORK:.1%} of the cap), "
                  f"passed {cert['certified_error'] <= 0.98 * EPS}; tune {t1 - t0:.0f} s, certify {t2 - t1:.0f} s, "
                  f"file {len(text):,} bytes, peak {peak_mb():.0f} MB", flush=True)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["census", "work", "tune"])
    ap.add_argument("--order", nargs="+", default=["4"], help="4 for Suzuki, bm4 for Blanes-Moan")
    ap.add_argument("--middle", type=int, nargs="+", default=[1, 0], help="1: A, B; 0: B, A")
    ap.add_argument("--t", type=float, nargs="+", default=[T])
    ap.add_argument("--also-t", type=float, nargs="+", default=[], help="work: steps at these times, by scaling")
    a = ap.parse_args()
    orders = [_order(o) for o in a.order]
    if a.command == "census":
        census()
    elif a.command == "work":
        work(orders, a.middle, a.t, also=a.also_t)
    else:
        tune(orders, a.t)


if __name__ == "__main__":
    main()
