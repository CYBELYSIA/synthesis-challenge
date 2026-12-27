"""Lattice block-encoding pilot (issue 381, the 2026 arXiv scan's first candidate): Pauli-LCU block encodings of
the open Fermi-Hubbard lattice and of the Kitaev honeycomb, built by `encode` of spikes/double_factorization.py
without measurement and checked by the trusted verifier, verify/block_encoding.py, against the Pauli strings.

    python spikes/lattice_be_pilot.py hubbard ROWS COLS U COIN_BITS
    python spikes/lattice_be_pilot.py kitaev ROWS COLS FIELD COIN_BITS

Each run prints one JSON line; spikes/lattice_be_pilot_results.jsonl holds the runs of the fieldnote
fieldnotes/2026-12-27-lattice-block-encoding-pilot.md. delta is set to 5% of alpha: the pilot measures the cost of
the check and the figures, not a task's precision.
"""
import json
import pathlib
import sys
import time

ROOT = pathlib.Path(__file__).resolve().parent.parent
for d in ("spikes", "verify", "suite/generate"):
    sys.path.insert(0, str(ROOT / d))
import block_encoding as be  # noqa: E402
import build_suite as bs  # noqa: E402
import double_factorization as df  # noqa: E402


def hubbard(rows, cols, U):
    return [(p, c) for p, c in bs.hubbard_grid(rows, cols, U=U) if set(p) != {"I"}]


def kitaev(rows, cols, field):
    """J = 1 on the x, y and z bonds of the brick wall of `build_suite.brick_wall_bonds`, and a field along X and Z
    (the spike's builder takes real strings only, so no single Y)."""
    n, terms = rows * cols, []
    for kind, bonds in zip("XYZ", bs.brick_wall_bonds(rows, cols)):
        for a, b in bonds:
            p = ["I"] * n
            p[a] = p[b] = kind
            terms.append(("".join(p), -1.0))
    for q in range(n if field else 0):
        for k in "XZ":
            p = ["I"] * n
            p[q] = k
            terms.append(("".join(p), field))
    return terms


def run(model, rows, cols, value, mu):
    terms = hubbard(rows, cols, value) if model == "hubbard" else kitaev(rows, cols, value)
    n = len(terms[0][0])
    t0 = time.perf_counter()
    c, alpha, _ = df.encode(df.pauli_groups(terms), n, mu, measure=False)
    c = {**c, "ops": [tuple(tuple(x) if isinstance(x, list) else x for x in op) for op in c["ops"]]}
    text = be.dumps("lattice-pilot", c, {"alpha": alpha, "family": "pauli-lcu", "parameters": {"coin_bits": mu}})
    t1 = time.perf_counter()
    task = {"id": "lattice-pilot", "system_qubits": n, "max_qubits": 10 ** 6, "electrons": 0, "delta": 0.05 * alpha,
            "max_operations": 10 ** 8}
    r = be.check_entry(text, task, terms)  # Pauli strings: the Majorana form
    e, res = r.get("error", {}), r.get("resources", {})
    return {"model": model, "lattice": f"{rows}x{cols}", "parameter": value, "system_qubits": n, "terms": len(terms),
            "coin_bits": mu, "alpha": alpha, "lines": len(c["ops"]), "bytes": len(text.encode()),
            "build_s": round(t1 - t0, 1), "check_s": round(time.perf_counter() - t1, 1), "passed": r["passed"],
            "bound": e.get("bound"), "operator_error": e.get("operator_error"), "rounding": e.get("rounding"),
            "t_per_use": res.get("t_per_use"), "t_depth": res.get("t_depth"), "logical_qubits": res.get("logical_qubits"),
            "alpha_x_t": res.get("alpha_x_t")}


if __name__ == "__main__":
    model, rows, cols, value, mu = sys.argv[1], int(sys.argv[2]), int(sys.argv[3]), float(sys.argv[4]), int(sys.argv[5])
    print(json.dumps(run(model, rows, cols, value, mu)))
