"""Split-operator baseline for the bosonic lattice phi^4 task in Clifford+T.

Uses a second-order split-operator formula over the diagonal field potential V
and the momentum-space kinetic term K = FT E FT^-1 on each site, merging
commuting diagonal Z phases across the QFT controlled-phase gates so each
single-qubit phase joins adjacent diagonal layers (Hariprakash et al.,
arXiv:2312.11637; Klco and Savage, arXiv:1808.10378). Never imports research/.

    uv run --frozen python baselines/bosonic.py --task lattice-evolution.phi4-2x4-8q-uncontrolled-t0.081-eps1e-3 --source-revision <commit>
"""

import argparse
from importlib.metadata import version
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [p for p in (str(ROOT / "verify"), str(ROOT / "baselines")) if p not in sys.path]

import baselines as b  # noqa: E402
import verify  # noqa: E402

SITES = 2
NQ = 4
VARIANT = "split-operator"
TAGS = ["trotter-product", "phase-gadget-optimization", "rotation-merging"]
# The digitization (Hariprakash et al.) and the symmetric Fourier transform (Klco and Savage) the circuit uses.
REFERENCES = ["arXiv:2312.11637", "arXiv:1808.10378"]
NAME = "second-order split-operator (QFT + merged diagonal phases) + gridsynth (Ross-Selinger)"


def _walsh_z(values, n, drop=1e-12):
    f = np.asarray(values, dtype=float).copy()
    h = 1
    while h < len(f):
        for i in range(0, len(f), 2 * h):
            a, c = f[i:i + h].copy(), f[i + h:i + 2 * h].copy()
            f[i:i + h], f[i + h:i + 2 * h] = a + c, a - c
        h *= 2
    f /= len(f)
    return {"".join("Z" if (s >> (n - 1 - q)) & 1 else "I" for q in range(n)): float(c)
            for s, c in enumerate(f) if abs(c) > drop}


def _qft_ops(qubits):
    ops, n = [], len(qubits)
    for i, q in enumerate(qubits):
        ops.append(("H", q))
        for j in range(i + 1, n):
            ops.append(("CP", qubits[j], q, math.pi / 2 ** (j - i)))
    return ops


def _cp_terms(a, bq, theta, n):
    def z(*qs):
        return "".join("Z" if q in qs else "I" for q in range(n))
    return {z(a): theta / 4.0, z(bq): theta / 4.0, z(a, bq): -theta / 4.0}


def _split_parts(task, sites=SITES, nq=NQ):
    n, N = sites * nq, 1 << nq
    V = {p: float(c) for p, c in task["terms"] if set(p) <= {"I", "Z"} and set(p) != {"I"}}
    k = np.arange(N)
    phi_max = N * math.sqrt(2.0 * math.pi / (2 * N + 1))
    dphi = 2.0 * phi_max / (N - 1)
    pi_max = math.pi / dphi
    p = -pi_max + (2.0 * pi_max / (N - 1)) * k
    e_site = _walsh_z(0.5 * p ** 2, nq)
    c_mid = (N - 1) / 2.0
    E, D, qubits = {}, {}, []
    for s in range(sites):
        qs = list(range(nq * s, nq * s + nq))
        qubits.append(qs)
        for zs, coef in e_site.items():
            if set(zs) == {"I"}:
                continue
            chars = ["I"] * n
            for q, ch in enumerate(zs):
                if ch == "Z":
                    chars[qs[nq - 1 - q]] = "Z"
            E["".join(chars)] = E.get("".join(chars), 0.0) + coef
        for q in range(nq):
            chars = ["I"] * n
            chars[qs[q]] = "Z"
            D["".join(chars)] = -math.pi * c_mid * 2 ** (nq - 1 - q) / N
    return V, E, D, qubits


def _emit_z_group(group, synth, precision):
    """Emit exp(-i sum c Z_S) as Z-string gadgets, with exact pi/4 multiples compiled directly."""
    gates = []
    for pstr, coef in group:
        angle = 2.0 * coef  # Rz(angle) = exp(-i coef Z)
        gates += b.pauli_gadget(pstr, angle, synth, precision)
    return gates


def circuit(task, steps, synth, precision, *, order=2, merge=True):
    """Merged split-operator circuit over (V, K) for the 2-site 4-qubit phi^4 task."""
    V, E, D, qubits = _split_parts(task)
    n = task["target_qubits"]
    gates, pending = [], {}

    def add_phase(terms):
        for s, c in terms.items():
            pending[s] = pending.get(s, 0.0) + c

    def flush(touch=None):
        take = {s: c for s, c in pending.items()
                if touch is None or any(s[q] == "Z" for q in touch)}
        for s in take:
            del pending[s]
        group = [(s, c) for s, c in sorted(take.items()) if abs(c) > 1e-15]
        if group:
            gates.extend(_emit_z_group(group, synth, precision))

    def apply_ops(ops, inverse=False):
        seq = list(reversed(ops)) if inverse else ops
        for op in seq:
            if op[0] == "H":
                flush((op[1],) if merge else None)
                gates.append(["H", op[1]])
            else:
                _, a, c, theta = op
                add_phase(_cp_terms(a, c, -theta if inverse else theta, n))
                if not merge:
                    flush()

    sched = b.suzuki_schedule(2, float(task["t"]), steps, order)
    if sched[0][0] != 0 or sched[-1][0] != 0:
        raise ValueError("split-operator schedule must start and end with V")
    add_phase({s: -c for s, c in D.items()})
    for grp, dt in sched:
        if grp == 0:
            add_phase({s: c * dt for s, c in V.items()})
            continue
        if not merge:
            flush()
        for qs in qubits:
            apply_ops(_qft_ops(qs[::-1]), inverse=True)
        add_phase({s: c * dt for s, c in E.items()})
        if not merge:
            flush()
        for qs in qubits:
            apply_ops(_qft_ops(qs[::-1]), inverse=False)
    add_phase(D)
    flush()
    gates = b.peephole_circuit(n, gates)
    gates = [["RZ", g[1], g[0][1]] if isinstance(g[0], tuple) else g for g in gates]
    return {"task_id": task["id"], "n_qubits": n, "gates": gates}


def _tuples(gates):
    return [(verify.Rz(g[2]), (g[1],)) if g[0] == "RZ" else (g[0], tuple(g[1:])) for g in gates]


def tune(task, *, order=2, extra=2, rounds=8, log=print):
    """Find cheapest passing (circuit, params) with verified error <= 0.98 * epsilon."""
    U = verify.target_unitary(task)
    eps = task["epsilon"]
    limit = b.MAX_ERROR_OVER_EPSILON * eps
    exact = b.ExactRz()
    r = 1
    while b._unitary_error(task["target_qubits"], _tuples(circuit(task, r, exact, None, order=order)["gates"]), U) > 0.99 * limit:
        r += 1
        if r > 64:
            raise RuntimeError("no step count up to 64 passes with exact rotations")
    synth, best = b.GridSynth(), None
    for steps in range(r, r + extra + 1):
        c0 = circuit(task, steps, exact, None, order=order)
        ef = b._unitary_error(task["target_qubits"], _tuples(c0["gates"]), U)
        R = sum(g[0] == "RZ" for g in c0["gates"])
        room = limit - ef
        if room <= 0:
            continue
        lo, hi = math.log10(room / max(R, 1)), math.log10(6.0 * room / math.sqrt(max(R, 1)))
        hit = None
        for _ in range(rounds):
            mid = 0.5 * (lo + hi)
            p = 10.0 ** mid
            cand = circuit(task, steps, synth, p, order=order)
            err = b._unitary_error(task["target_qubits"], _tuples(cand["gates"]), U)
            if err <= limit:
                tc = sum(g[0] in ("T", "Tdg") for g in cand["gates"])
                hit = (tc, cand, p, err)
                lo = mid
            else:
                hi = mid
        if hit is not None:
            log(f"  steps={steps}: T={hit[0]} prec={hit[2]:.4e} err/eps={hit[3] / eps:.3f}")
            if best is None or hit[0] < best[0]:
                best = (hit[0], hit[1], {"order": order, "steps": steps, "rotation_precision": hit[2], "merge": True})
    if best is None:
        raise RuntimeError("no passing precision found")
    return best[1], best[2]


def write_baseline(task_id, source_revision, *, out=b.SUBMISSIONS):
    suite, (task, _) = verify.load_suite(), verify.load_task(task_id)
    circ, params = tune(task)
    slug = re_slug(task["id"])
    sid = f"baseline-{slug}-{VARIANT}"
    text = verify.dumps_circuit(task["id"], circ["n_qubits"], circ["gates"])
    env = {
        "schema_version": "0.1.0",
        "challenge_id": verify.CHALLENGE_ID,
        "challenge_version": suite["version"],
        "track_id": task["track"],
        "task_ids": [f"{task['id']}@{suite['version']}"],
        "submission_id": sid,
        "authors": [b.BASELINE_AUTHOR],
        "baseline": True,
        "method": {"name": NAME, "tags": TAGS},
        "recipe": {
            "script": "baselines/bosonic.py",
            "variant": VARIANT,
            **params,
            "pygridsynth": version("pygridsynth"),
            "max_error_over_epsilon": b.MAX_ERROR_OVER_EPSILON,
        },
        "artifact": {
            "kind": "synthesis-circuit",
            "path": verify.CIRCUIT_FILE,
            "sha256": verify.sha256_bytes(text.encode("ascii")),
        },
        "provenance": {
            "source_repository": "https://github.com/unitaryfoundation/synthesis-challenge",
            "source_revision": source_revision,
            "references": REFERENCES,
        },
        # Only the steps and one rotation precision are tuned on this task's error; the split into the field
        # potential and the Fourier-transformed kinetic term follows from the form of the Hamiltonian.
        "training_regime": "general",
    }
    d = out / sid
    d.mkdir(parents=True, exist_ok=True)
    (d / verify.CIRCUIT_FILE).write_text(text)
    (d / verify.ENVELOPE_FILE).write_text(json.dumps(env, indent=1, ensure_ascii=False) + "\n")
    r = verify.verify_submission_dir(d)
    print(f"  {sid}: {'passed' if r['passed'] else 'FAILED: ' + str(r['reason'])}"
          + (f", {verify.figures(r)}" if r["passed"] else ""), flush=True)
    if not r["passed"]:
        raise SystemExit(f"{sid} failed verification: {r['reason']}")


def re_slug(tid):
    return tid.split(".", 1)[1].split("-uncontrolled")[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", required=True)
    ap.add_argument("--source-revision", default="unrecorded")
    args = ap.parse_args()
    write_baseline(args.task, args.source_revision)


if __name__ == "__main__":
    main()
