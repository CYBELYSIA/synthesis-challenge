"""Pilot 4 of issue #317: how much a T-count rewriter could take off the frontier circuits.

    uv run --frozen python spikes/issue317_rewriters.py census [--tasks ID ...] [--json OUT]
    uv run --frozen python spikes/issue317_rewriters.py fold <entry id> [--how fold|merge] --out gates.json

For fieldnotes/2026-12-26-t-count-rewriters-headroom.md. Not trusted code: nothing in verify/ imports it.

Every circuit is read as a phase polynomial over path variables (Amy, Maslov and Mosca, arXiv:1303.2042): each qubit
holds an affine parity of the variables, an H gives its qubit a new variable, and a T or T^dag adds +-1 (mod 8) to the
coefficient of the parity its qubit holds; X flips the parity's constant, which flips the sign. S, Z, CZ and the phase
of an H only add even coefficients or quadratic terms, which never change whether a coefficient is odd. Then:

- `folded`: the number of parities with an odd coefficient. Phase folding reaches it, and so does T-merging in any
  over the path variables.
- `merged`: the T gates left after greedy merging of Pauli rotations (`pauli_merge`), which can also merge across H;
  `shared`: the T gates whose Pauli another T gate shares anywhere in the circuit, the most any merging could touch.
- `rank`: the GF(2) rank of those parities. An optimiser of the TODD family (arXiv:1712.01557, and TOHPE and FastTODD
  of Vandaele, Quantum 9, 1860 (2025), DOI 10.22331/q-2025-09-16-1860) removes parities by adding a vector of the
  null space of an extended parity matrix that contains the parity matrix itself. When the parities are linearly
  independent that null space is trivial, so it removes none; `folded - rank` bounds the parities its moves can see.
- `internal_h`: the H gates that have a T gate on their qubit before and after them. TOHPE and FastTODD gadgetise each
  such H with one ancilla before they optimise, so this is the number of ancillas those runs would hold.
"""

import argparse
import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "verify"))
import verify  # noqa: E402

TASKS = [
    "lattice-evolution.hubbard-2x2-8q-uncontrolled-t0.26-eps1e-3",
    "lattice-evolution.hubbard-1x4-8q-controlled-t0.28-eps1e-3",
    "lattice-evolution.heisenberg-10q-uncontrolled-t0.11-eps1e-3",
    "molecular-evolution.h4-chain-8q-uncontrolled-t0.62-eps1e-3",
    "molecular-evolution.lih-8q-controlled-t0.63-eps1e-3",
    "molecular-evolution.n2-stretched-10q-uncontrolled-t0.64-eps1e-3",
    "molecular-evolution.beh2-stretched-10q-uncontrolled-t0.48-eps1e-3",
]


def phase_polynomial(n, gates):
    """({parity mask: coefficient mod 8}, T count, internal H count) of a Clifford+T gate list."""
    parity = [1 << q for q in range(n)]
    const = [0] * n
    fresh = n
    terms = {}
    seen_t = [False] * n
    pending_h = [0] * n  # H gates since the last T on the qubit, after at least one T
    internal = 0
    t_count = 0
    for g in gates:
        name = g[0]
        if name in ("T", "Tdg"):
            q = g[1]
            sign = (1 if name == "T" else -1) * (-1 if const[q] else 1)
            terms[parity[q]] = (terms.get(parity[q], 0) + sign) % 8
            t_count += 1
            internal += pending_h[q]
            pending_h[q], seen_t[q] = 0, True
        elif name == "H":
            q = g[1]
            parity[q], const[q] = 1 << fresh, 0
            fresh += 1
            if seen_t[q]:
                pending_h[q] += 1
        elif name in ("X", "Y"):
            const[g[1]] ^= 1
        elif name == "CNOT":
            c, t = g[1], g[2]
            parity[t] ^= parity[c]
            const[t] ^= const[c]
        elif name in ("S", "Sdg", "Z", "CZ"):
            pass
        else:
            raise ValueError(f"unexpected gate {name}")
    return terms, t_count, internal


PHASE = {0: [], 1: ["T"], 2: ["S"], 3: ["S", "T"], 4: ["Z"], 5: ["Z", "T"], 6: ["Sdg"], 7: ["Tdg"]}


def fold(n, gates):
    """Phase folding: every T and T^dag of one parity moved to the first of them and merged (Amy, Maslov and Mosca).

    A diagonal phase on a parity of the path variables may sit wherever a qubit holds that parity, so the merged
    phase goes where the first of its T gates was; the others are dropped. Equal up to a global phase.
    """
    parity, const, fresh = [1 << q for q in range(n)], [0] * n, n
    total, first = {}, {}
    for i, g in enumerate(gates):
        name = g[0]
        if name in ("T", "Tdg"):
            q = g[1]
            sign = (1 if name == "T" else -1) * (-1 if const[q] else 1)
            total[parity[q]] = (total.get(parity[q], 0) + sign) % 8
            first.setdefault(parity[q], (i, q, const[q]))
        elif name == "H":
            parity[g[1]], const[g[1]] = 1 << fresh, 0
            fresh += 1
        elif name in ("X", "Y"):
            const[g[1]] ^= 1
        elif name == "CNOT":
            parity[g[2]] ^= parity[g[1]]
            const[g[2]] ^= const[g[1]]
    at = {i: (q, (-total[m] if c else total[m]) % 8) for m, (i, q, c) in first.items()}
    out = []
    for i, g in enumerate(gates):
        if g[0] in ("T", "Tdg"):
            if i in at:
                q, e = at[i]
                out += [[name, q] for name in PHASE[e]]
            continue
        out.append(list(g))
    return out


def pauli_merge(n, gates, with_shared=False):
    """T gates left after merging pi/8 Pauli rotations in the form of Zhang and Chen (arXiv:1903.12456).

    Every Clifford is pushed to the end, so that the T gates become rotations about Paulis P_i = C_i^dag Z C_i. A
    rotation merges into an earlier one about the same Pauli when every rotation between them commutes with it. A merged
    set of k rotations leaves one T gate if k is odd and none if k is even, whatever their signs, so the Paulis are kept
    without their phases. The Clifford a merge leaves behind is not pushed on, so later merges it would allow are
    missed: this counts what greedy merging finds, a lower bound on what an optimal merging pass removes.

    With `with_shared`, also the number of T gates whose Pauli some other T gate of the circuit shares, wherever it
    sits: only those can ever be merged, by any reordering that keeps the Paulis.
    """
    zb = [(0, 1 << q) for q in range(n)]  # C^dag Z_q C and C^dag X_q C as (x bits, z bits)
    xb = [(1 << q, 0) for q in range(n)]
    mul = lambda a, b: (a[0] ^ b[0], a[1] ^ b[1])  # noqa: E731
    rotations, sizes, every = [], [], {}

    def commute(a, b):
        return bin((a[0] & b[1]) ^ (a[1] & b[0])).count("1") % 2 == 0

    for g in gates:
        name = g[0]
        if name == "H":
            q = g[1]
            zb[q], xb[q] = xb[q], zb[q]
        elif name in ("S", "Sdg"):
            q = g[1]
            xb[q] = mul(xb[q], zb[q])
        elif name == "CNOT":
            c, t = g[1], g[2]
            xb[c] = mul(xb[c], xb[t])
            zb[t] = mul(zb[c], zb[t])
        elif name == "CZ":
            a, b2 = g[1], g[2]
            xb[a], xb[b2] = mul(xb[a], zb[b2]), mul(xb[b2], zb[a])
        elif name in ("T", "Tdg"):
            p = zb[g[1]]
            every[p] = every.get(p, 0) + 1
            for k in range(len(rotations) - 1, -1, -1):
                if rotations[k] == p:
                    sizes[k] += 1
                    break
                if not commute(rotations[k], p):
                    rotations.append(p)
                    sizes.append(1)
                    break
            else:
                rotations.append(p)
                sizes.append(1)
        elif name not in ("X", "Y", "Z"):
            raise ValueError(f"unexpected gate {name}")
    if with_shared:
        return sum(k % 2 for k in sizes), sum(k for k in every.values() if k > 1)
    return sum(k % 2 for k in sizes)


def _mul(a, b):
    """(r, x, z) for i^r X^x Z^z, times another."""
    return ((a[0] + b[0] + 2 * bin(a[2] & b[1]).count("1")) % 4, a[1] ^ b[1], a[2] ^ b[2])


def merge(n, gates):
    """The gate list after the merges `pauli_merge` counts, done in place, with signs.

    Each set of merged T and T^dag gates becomes one phase gate where the first of them was, and the others are dropped:
    a later rotation about the same Pauli moves back to it past rotations that commute with it, and the Cliffords
    between are untouched. Equal to the input up to a global phase.
    """
    zb = [(0, 0, 1 << q) for q in range(n)]
    xb = [(0, 1 << q, 0) for q in range(n)]
    anchors = []  # [(x, z), gate index, sign of the first, coefficient mod 8], in time order

    def commute(a, b):
        return bin((a[0] & b[1]) ^ (a[1] & b[0])).count("1") % 2 == 0

    drop = set()
    for i, g in enumerate(gates):
        name = g[0]
        if name == "H":
            q = g[1]
            zb[q], xb[q] = xb[q], zb[q]
        elif name == "S":
            q = g[1]
            xb[q] = _mul((3, 0, 0), _mul(xb[q], zb[q]))  # S^dag X S = -i X Z
        elif name == "Sdg":
            q = g[1]
            xb[q] = _mul((1, 0, 0), _mul(xb[q], zb[q]))
        elif name in ("X", "Y", "Z"):
            q = g[1]
            if name in ("X", "Y"):
                zb[q] = _mul((2, 0, 0), zb[q])
            if name in ("Z", "Y"):
                xb[q] = _mul((2, 0, 0), xb[q])
        elif name == "CNOT":
            c, t = g[1], g[2]
            xb[c] = _mul(xb[c], xb[t])
            zb[t] = _mul(zb[c], zb[t])
        elif name == "CZ":
            a, b2 = g[1], g[2]
            xb[a], xb[b2] = _mul(xb[a], zb[b2]), _mul(xb[b2], zb[a])
        elif name in ("T", "Tdg"):
            r, x, z = zb[g[1]]
            sign = 1 if (r - bin(x & z).count("1")) % 4 == 0 else -1  # against the Hermitian i^|x&z| X^x Z^z
            step = (1 if name == "T" else -1) * sign
            for k in range(len(anchors) - 1, -1, -1):
                if anchors[k][0] == (x, z):
                    anchors[k][3] = (anchors[k][3] + step) % 8
                    drop.add(i)
                    break
                if not commute(anchors[k][0], (x, z)):
                    anchors.append([(x, z), i, sign, step % 8])
                    break
            else:
                anchors.append([(x, z), i, sign, step % 8])
    at = {i: (gates[i][1], (e * s) % 8) for _, i, s, e in anchors}
    out = []
    for i, g in enumerate(gates):
        if i in drop:
            continue
        if i in at:
            q, e = at[i]
            out += [[name, q] for name in PHASE[e]]
            continue
        out.append(list(g))
    return out


def rank(vectors):
    pivots = {}
    r = 0
    for v in vectors:
        while v:
            top = v.bit_length() - 1
            if top in pivots:
                v ^= pivots[top]
            else:
                pivots[top] = v
                r += 1
                break
    return r


def frontier(task_id):
    out = subprocess.run([sys.executable, str(ROOT / "cli" / "synth.py"), "frontier", task_id, "--json"],
                         capture_output=True, text=True, check=True, cwd=ROOT)
    return json.loads(out.stdout)


def cmd_census(args):
    rows = []
    for task_id in args.tasks or TASKS:
        task = frontier(task_id)
        for entry in task["frontier"]:
            sid = entry["submission_id"]
            raw = (ROOT / "submissions" / sid / "circuit.txt").read_bytes()
            circuit = verify.parse_circuit_text(raw)
            terms, t_count, internal = phase_polynomial(circuit["n_qubits"], circuit["gates"])
            odd = [m for m, c in terms.items() if c % 2]
            row = {"task": task_id, "entry": sid, "t_count": t_count, "receipt_t": entry["t_count"],
                   "ancillas": entry["ancillas"], "max_ancillas": task["max_ancillas"], "folded": len(odd),
                   "rank": rank(odd), "internal_h": internal}
            row["merged"], row["shared"] = pauli_merge(circuit["n_qubits"], circuit["gates"], with_shared=True)
            print(json.dumps(row), flush=True)
            rows.append(row)
    if args.json:
        pathlib.Path(args.json).write_text(json.dumps(rows, indent=1) + "\n")


def cmd_fold(args):
    raw = (ROOT / "submissions" / args.entry / "circuit.txt").read_bytes()
    circuit = verify.parse_circuit_text(raw)
    folded = (merge if args.how == "merge" else fold)(circuit["n_qubits"], circuit["gates"])
    before = sum(g[0] in ("T", "Tdg") for g in circuit["gates"])
    after = sum(g[0] in ("T", "Tdg") for g in folded)
    print(json.dumps({"entry": args.entry, "t_before": before, "t_after": after}))
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps(folded) + "\n")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    cp = sub.add_parser("census")
    cp.add_argument("--tasks", nargs="*")
    cp.add_argument("--json")
    fp = sub.add_parser("fold")
    fp.add_argument("entry")
    fp.add_argument("--how", choices=("fold", "merge"), default="merge")
    fp.add_argument("--out")
    args = ap.parse_args(argv)
    {"census": cmd_census, "fold": cmd_fold}[args.cmd](args)


if __name__ == "__main__":
    main()
