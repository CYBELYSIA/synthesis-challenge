"""Baselines of a driven task ("target": "time-ordered"): time-dependent Suzuki formulas in Clifford+T.

The formulas are those of Wiebe, Berry, Hoyer and Sanders (arXiv:0812.0562): the second-order formula over a step
takes every group at the step's midpoint, and the fourth-order one is Suzuki's five stages of it, each at its own
midpoint. The groups are by Pauli type, all XX, all YY, then all ZZ with the driven Z strings, so the drive sits in the
group a sweep applies once. Each term is its own Pauli gadget (baselines.pauli_gadget): trusted code and the
baselines never import research/.

The tuner is the rule of the pilot (fieldnotes/2026-12-26-time-dependent-heisenberg-pilot.md): from the fewest steps
whose error with exact rotations is at most 0.9 x 0.98 epsilon, and for two step counts more, bisect one shared
GridSynth precision in seven rounds for the fewest T gates at an error of at most 0.98 epsilon; keep the cheapest.

    uv run --frozen python baselines/driven.py --task <id> --order 2 --source-revision <commit> [--dry-run]
    uv run --frozen python baselines/driven.py --task <id> --order 2 --steps 34 --precision 1e-6 --dry-run --out gates.json
"""

import argparse
import json
import math
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT / "verify"), str(ROOT / "baselines")) if p not in sys.path]

import baselines as b  # noqa: E402
import verify  # noqa: E402

P4 = 1.0 / (4.0 - 4.0 ** (1.0 / 3.0))
S4_STAGES = (P4, P4, 1 - 4 * P4, P4, P4)
VARIANTS = {2: "td-suzuki2-pauli-type", 4: "td-suzuki4-pauli-type"}
TAGS = {2: ["commuting-groups", "time-quadrature"], 4: ["commuting-groups", "higher-order-product", "time-quadrature"]}
NAMES = {2: "time-dependent second-order Suzuki (midpoint) + gridsynth (Ross-Selinger)",
         4: "time-dependent fourth-order Suzuki + gridsynth (Ross-Selinger)"}


def groups(task):
    """All XX, all YY, then all ZZ with the driven strings: lists of Pauli strings in sweep order."""
    static = [p for p, _ in task["terms"]]
    driven = [p for p, _, _, _ in task["drive"]]
    kinds = [[p for p in static if set(p) - {"I"} == {k}] for k in "XY"]
    rest = [p for p in static if p not in kinds[0] and p not in kinds[1]]
    out = [*kinds, rest + [p for p in driven if p not in rest]]
    if sorted(q for g in out for q in g) != sorted(set(static) | set(driven)):
        raise ValueError("the terms do not split by Pauli type")
    return out


def hamiltonian_at(task, t):
    out = {p: float(c) for p, c in task["terms"]}
    for p, a, ph, w in task["drive"]:
        out[p] = out.get(p, 0.0) + a * math.cos(ph + w * t)
    return out


def schedule(task, order, steps):
    """[(group, {pauli: angle})] in time order; the circuit is the product of exp(-i sum angle P)."""
    gs = groups(task)
    g = len(gs)
    sweep = list(range(g - 1)) + [g - 1] + list(range(g - 2, -1, -1))
    share = [0.5] * (g - 1) + [1.0] + [0.5] * (g - 1)
    h = float(task["t"]) / steps
    stages = (1.0,) if order == 2 else S4_STAGES
    out = []
    for k in range(steps):
        s = k * h
        for p in stages:
            dt = p * h
            H = hamiltonian_at(task, s + dt / 2)
            for gi, sh in zip(sweep, share):
                ang = {q: H[q] * dt * sh for q in gs[gi]}
                if out and out[-1][0] == gi:  # neighbouring factors of one group commute, at any two times
                    for q, x in ang.items():
                        out[-1][1][q] += x
                else:
                    out.append((gi, ang))
            s += dt
    return out


def circuit(task, order, steps, synth, precision):
    """The verifier's circuit: each term of each factor as its own Pauli gadget, then the peephole pass."""
    gates = []
    for _, ang in schedule(task, order, steps):
        for p, x in ang.items():
            if x:
                gates += b.pauli_gadget(p, 2.0 * x, synth, precision)  # exp(-i x P)
    gates = b.peephole_circuit(task["target_qubits"], gates)
    gates = [["RZ", g[1], g[0][1]] if isinstance(g[0], tuple) else g for g in gates]
    return {"task_id": task["id"], "n_qubits": task["target_qubits"], "gates": gates}


def _tuples(gates):
    return [(verify.Rz(g[2]), (g[1],)) if g[0] == "RZ" else (g[0], tuple(g[1:])) for g in gates]


def error(task, circ, U):
    return b._unitary_error(task["target_qubits"], _tuples(circ["gates"]), U)


def t_count(circ):
    return sum(g[0] in ("T", "Tdg") for g in circ["gates"])


def tune(task, order, log=print, extra=2, rounds=7):
    """(circuit, params) of the cheapest passing circuit by the rule in the module's docstring."""
    U = verify.target_unitary(task)
    eps = task["epsilon"]
    exact = b.ExactRz()
    r = 1
    while error(task, circuit(task, order, r, exact, None), U) > 0.9 * b.MAX_ERROR_OVER_EPSILON * eps:
        r += 1
        if r > 400:
            raise RuntimeError("no step count up to 400 passes with exact rotations")
    synth, best = b.GridSynth(), None
    for steps in range(r, r + extra + 1):
        c = circuit(task, order, steps, exact, None)
        ef, R = error(task, c, U), sum(g[0] == "RZ" for g in c["gates"])
        room = b.MAX_ERROR_OVER_EPSILON * eps - ef
        lo, hi = math.log10(room / R), math.log10(4 * room / math.sqrt(R))
        for _ in range(rounds):
            mid = (lo + hi) / 2
            precision = float(f"{10 ** mid:.4e}")
            c = circuit(task, order, steps, synth, precision)
            e = error(task, c, U)
            if e <= b.MAX_ERROR_OVER_EPSILON * eps:
                lo = mid
                if best is None or t_count(c) < t_count(best[0]):
                    best = (c, {"steps": steps, "rotation_precision": precision, "rotations": R,
                                "achieved_over_epsilon": e / eps})
            else:
                hi = mid
        log(f"order {order}, {steps} steps: best so far {best[1] if best else None}")
    if best is None:
        raise RuntimeError("no precision passed")
    return best


def envelope(task, suite, sid, order, text, params, source_revision):
    import importlib.metadata
    return {
        "schema_version": "0.1.0",
        "challenge_id": verify.CHALLENGE_ID,
        "challenge_version": suite["version"],
        "track_id": task["track"],
        "task_ids": [f"{task['id']}@{suite['version']}"],
        "submission_id": sid,
        "authors": [b.BASELINE_AUTHOR],
        "baseline": True,
        "method": {"name": NAMES[order], "tags": TAGS[order]},
        "recipe": {"script": "baselines/driven.py", "variant": VARIANTS[order], "steps": params["steps"],
                   "rotation_precision": params["rotation_precision"],
                   "pygridsynth": importlib.metadata.version("pygridsynth"),
                   "max_error_over_epsilon": b.MAX_ERROR_OVER_EPSILON},
        "self_reported": {"rotations": params["rotations"], "achieved_over_epsilon": params["achieved_over_epsilon"]},
        "artifact": {"kind": "synthesis-circuit", "path": verify.CIRCUIT_FILE,
                     "sha256": verify.sha256_bytes(text.encode("ascii"))},
        "provenance": {"source_repository": "https://github.com/unitaryfoundation/synthesis-challenge",
                       "source_revision": source_revision},
        # Only the steps and one shared precision were chosen on this task, so by SUBMIT.md the regime is general.
        "training_regime": "general",
    }


def baseline_id(task, order):
    slug = task["id"].split(".", 1)[1].split("-t")[0]  # driven-heisenberg-chain-8q
    return f"baseline-{slug}-{VARIANTS[order]}"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--task", required=True)
    ap.add_argument("--order", type=int, choices=(2, 4), required=True)
    ap.add_argument("--steps", type=int, help="rebuild at these steps and --precision instead of tuning")
    ap.add_argument("--precision", type=float)
    ap.add_argument("--source-revision", default="unrecorded")
    ap.add_argument("--dry-run", action="store_true", help="print the receipt's figures, write no baseline")
    ap.add_argument("--out", help="also write the gate list here, as JSON for cli/synth.py new --gates")
    args = ap.parse_args(argv)
    task, _ = verify.load_task(args.task)
    if task.get("target") != "time-ordered":
        raise SystemExit(f"{args.task} is not a driven task")
    suite = verify.load_suite()
    if args.steps:
        c = circuit(task, args.order, args.steps, b.GridSynth(), args.precision)
        U = verify.target_unitary(task)
        R = sum(g[0] == "RZ" for g in circuit(task, args.order, args.steps, b.ExactRz(), None)["gates"])
        params = {"steps": args.steps, "rotation_precision": args.precision, "rotations": R,
                  "achieved_over_epsilon": error(task, c, U) / task["epsilon"]}
    else:
        c, params = tune(task, args.order)
    rec = verify.verify_circuit(c, task=task)
    print(json.dumps({**params, "passed": rec["passed"], "t_count": rec["resources"]["t_count"],
                      "t_depth": rec["resources"]["t_depth"], "dense_ops": rec["dense_ops"]}))
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(c["gates"]) + "\n")
    if not rec["passed"]:
        raise SystemExit("the circuit does not pass")
    if args.dry_run:
        return
    sid = baseline_id(task, args.order)
    text = verify.dumps_circuit(task["id"], c["n_qubits"], c["gates"])
    out = b.SUBMISSIONS / sid
    out.mkdir(parents=True, exist_ok=True)
    (out / verify.CIRCUIT_FILE).write_text(text)
    env = envelope(task, suite, sid, args.order, text, params, args.source_revision)
    (out / verify.ENVELOPE_FILE).write_text(json.dumps(env, indent=1, ensure_ascii=False) + "\n")
    print(out)


if __name__ == "__main__":
    main()
