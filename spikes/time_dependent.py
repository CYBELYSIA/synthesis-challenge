"""Pilot of issue 309: a driven Heisenberg chain, with target the time-ordered exponential, for
`fieldnotes/2026-12-26-time-dependent-heisenberg-pilot.md`.

H(t) = (1/4n) [ sum_i (X_i X_i+1 + Y_i Y_i+1 + Z_i Z_i+1) + sum_i cos(phi_i + omega_i t) Z_i ]
(Eq. 34 of arXiv:2403.13889), with phi_i = 2 pi (i-1)/n, omega_i = 1 + (i-1)/(n-1), from 0 to T.

Parts:

- `target`: the target integrator with its a-posteriori bound. On each step of length h the drive is replaced by its
  Taylor polynomial of degree P (Duhamel: the error is at most the integral of the norm of the difference), and the
  propagator of that polynomial Hamiltonian is its Taylor series in time, by an exact recursion, cut at M terms. The
  tail is bounded by a scalar majorant series in exact closed form (mpmath). Rounding is bounded by a forward-error
  estimate of the recursion (gamma_k bounds in the Frobenius norm), labelled as an estimate.
- `circuits`: time-dependent Suzuki (Wiebe et al., arXiv:0812.0562) and the fourth-order CFQM with two exponentials,
  each exponential split by a Suzuki formula, as product of commuting-group exponentials, written as Clifford+T with
  research/kit and GridSynth, and checked with verify.verify_circuit against the target above.

Untrusted, like every spike: nothing under verify/, site/ or suite/ imports it.

    python spikes/time_dependent.py target [--n 8] [--steps 16]      # target and its bound, seconds
    python spikes/time_dependent.py exact  [--n 8]                    # formula errors with exact rotations, a minute
    python spikes/time_dependent.py tune FORMULA GROUPING [--n 8]     # one tuned Clifford+T circuit, minutes
    python spikes/time_dependent.py tune-all [--n 8]                  # all eight, in turn, about an hour
    python spikes/time_dependent.py report                            # the saved rows
"""

import argparse
import json
import math
import pathlib
import sys
import time

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path[:0] = [str(ROOT), str(ROOT / "verify"), str(ROOT / "baselines"), str(ROOT / "spikes")]

RESULTS = ROOT / "spikes" / "time_dependent_results.json"
U64 = 2.0 ** -53  # unit roundoff of IEEE double


def gamma(k):
    return k * U64 / (1 - k * U64)


# ---------------------------------------------------------------- the instance

def instance(n=8, T=None):
    T = float(n if T is None else T)
    phi = [2 * math.pi * i / n for i in range(n)]
    omega = [1 + i / (n - 1) for i in range(n)]
    scale = 1.0 / (4 * n)
    static = []
    for kind in "XYZ":
        for i in range(n - 1):
            p = ["I"] * n
            p[i] = p[i + 1] = kind
            static.append(("".join(p), scale))
    field = ["I" * i + "Z" + "I" * (n - i - 1) for i in range(n)]
    return {"n": n, "T": T, "phi": phi, "omega": omega, "scale": scale, "static": static, "field": field}


def field_coeffs(inst, t):
    """The coefficient of each Z_i at time t (including the 1/4n)."""
    return [inst["scale"] * math.cos(p + w * t) for p, w in zip(inst["phi"], inst["omega"])]


def hamiltonian_terms(inst, t):
    return inst["static"] + list(zip(inst["field"], field_coeffs(inst, t)))


# ---------------------------------------------------------------- target integrator with a bound

def _static_sparse(inst):
    """H0 as a real CSR matrix: every entry is a multiple of 1/4n with a small numerator, so exact in binary when n is
    a power of two (and its rounding is included in the bound otherwise)."""
    import scipy.sparse as sp
    import hamiltonian
    H0 = np.real(hamiltonian.hamiltonian_matrix(inst["n"], inst["static"]))
    return sp.csr_matrix(H0)


def _z_signs(n):
    d = 1 << n
    x = np.arange(d)
    return np.array([1.0 - 2.0 * ((x >> (n - 1 - i)) & 1) for i in range(n)])  # big-endian, qubit 0 is the MSB


def target(inst, steps=16, P=None, M=None, log=None):
    """(U, bound, parts): the propagator from 0 to T and a bound on ||U - U_exact||_2.

    parts holds the three contributions: `drive` (Taylor polynomial of the drive, proven), `series` (tail of the
    series in time, proven), and `rounding` (forward-error estimate of the floating-point recursion).
    """
    import mpmath
    mpmath.mp.dps = 60
    n, T = inst["n"], inst["T"]
    d = 1 << n
    h = T / steps
    wmax = max(inst["omega"])
    if P is None:  # degree of the drive's polynomial: remainder below 1e-30 per unit time
        P = 4
        while (wmax * h) ** (P + 1) / math.factorial(P + 1) > 1e-30:
            P += 1
    H0 = _static_sparse(inst)
    nnz_row = int(np.max(np.diff(H0.indptr)))
    exact_h0 = all(float(c * (4 * n)).is_integer() for _, c in inst["static"]) and (4 * n) & (4 * n - 1) == 0
    gersh0 = float(np.max(np.asarray(abs(H0).sum(axis=1)).ravel())) * (1 + 4 * U64)
    zs = _z_signs(n)
    scale = mpmath.mpf(1) / (4 * n)
    U = np.eye(d, dtype=np.complex128)
    drive = series = rounding = 0.0
    used_M = 0
    for k in range(steps):
        t0 = mpmath.mpf(T) * k / steps
        hm = mpmath.mpf(T) / steps
        # Taylor coefficients of the drive, c_ik = scale omega_i^j / j! cos(theta_i + j pi/2), in 60 digits.
        coef = np.zeros((P + 1, n))
        coef_err = np.zeros(P + 1)  # bound on the max over x of |D_j(x) - computed D_j(x)|
        for i, (p, w) in enumerate(zip(inst["phi"], inst["omega"])):
            th = mpmath.mpf(p) + mpmath.mpf(w) * t0
            # phi_i and omega_i are the doubles of the task file: the target is defined from those exact values.
            c, s = mpmath.cos(th), mpmath.sin(th)
            for j in range(P + 1):
                v = scale * mpmath.mpf(w) ** j / mpmath.factorial(j) * (c, -s, -c, s)[j % 4]
                coef[j, i] = float(v)
                coef_err[j] += float(abs(v - mpmath.mpf(coef[j, i])))
        D = coef @ zs  # (P+1, d): D_j(x) = sum_i c_ij z_i(x), summed in double
        a = np.abs(coef).sum(axis=1)  # max_x |D_j(x)| <= sum_i |c_ij|
        coef_err += gamma(n) * a
        a = a * (1 + 2 * U64) + coef_err
        a0 = gersh0 + a[0]
        # (a) the drive replaced by its polynomial, and the double coefficients: integral of ||H - H_p|| over the step
        rem = sum(scale * mpmath.mpf(w) ** (P + 1) * hm ** (P + 2) / mpmath.factorial(P + 2) for w in inst["omega"])
        drive += float(rem) + float(sum(coef_err[j] * h ** (j + 1) / (j + 1) for j in range(P + 1)))
        # Majorant: ||U_m|| <= u_m ||U_start||, with (m+1) u_{m+1} = a0 u_m + sum_{j>=1} a_j u_{m-j}; u(h) closed form.
        avec = [mpmath.mpf(a0)] + [mpmath.mpf(x) for x in a[1:]]
        u_h = mpmath.exp(sum(avec[j] * hm ** (j + 1) / (j + 1) for j in range(P + 1)))
        u = [mpmath.mpf(1)]
        partial = mpmath.mpf(1)
        m = 0
        target_tail = mpmath.mpf(10) ** -30
        while True:
            nxt = sum(avec[j] * u[m - j] for j in range(min(m, P) + 1)) / (m + 1)
            u.append(nxt)
            m += 1
            partial += nxt * hm ** m
            if (M is not None and m >= M) or (M is None and u_h - partial < target_tail and m > 4):
                break
        Mk = m
        used_M = max(used_M, Mk)
        start_norm = 1.0 + drive + series + rounding  # ||U_start||_2 <= 1 + the error so far
        series += float(u_h - partial) * start_norm
        # The recursion in double: U_{m+1} = (-i/(m+1)) (H0 U_m + sum_j D_j * U_{m-j}).
        terms = [U]
        fro = [float(np.linalg.norm(U))]
        inject = 0.0  # sum_m h^m ||delta_m||_F
        Kterms = nnz_row + P + 1 + 2
        for mm in range(Mk):
            acc = H0 @ terms[mm]
            for j in range(min(mm, P) + 1):
                acc = acc + D[j][:, None] * terms[mm - j]
            nxt = acc * (-1j / (mm + 1))
            terms.append(nxt)
            fro.append(float(np.linalg.norm(nxt)))
            bound_terms = gersh0 * fro[mm] + sum(a[j] * fro[mm - j] for j in range(min(mm, P) + 1))
            inject += h ** (mm + 1) * gamma(Kterms) * bound_terms / (mm + 1)
        new = terms[Mk].copy()
        for mm in range(Mk - 1, -1, -1):  # Horner: ((U_M h + U_{M-1}) h + ...) + U_0
            new = new * h + terms[mm]
        horner = gamma(2 * Mk + 2) * sum(h ** mm * f for mm, f in enumerate(fro))
        if not exact_h0:
            inject += float(u_h) * U64 * gersh0 * h * max(fro)
        rounding += float(u_h) * inject * (1 + 1e-12) + horner * (1 + 1e-12)
        U = new
        if log:
            log(f"step {k + 1}/{steps}: M={Mk}, drive {drive:.2e}, series {series:.2e}, rounding {rounding:.2e}")
    parts = {"drive": drive, "series": series, "rounding_estimate": rounding, "steps": steps, "P": P, "M": used_M,
             "h0_exact_in_binary": exact_h0}
    return U, drive + series + rounding, parts


def reference_cf4(inst, steps):
    """A second, independent integrator, for a cross-check only: the fourth-order CFQM with dense expm."""
    import scipy.linalg
    import hamiltonian
    n, T = inst["n"], inst["T"]
    H0 = hamiltonian.hamiltonian_matrix(n, inst["static"])
    zs = _z_signs(n)
    h = T / steps
    U = np.eye(1 << n, dtype=np.complex128)
    for k in range(steps):
        for w1, w2 in CF4_2:
            Dd = sum(wk * np.array(field_coeffs(inst, k * h + ck * h)) for wk, ck in ((w1, C1), (w2, C2))) @ zs
            U = scipy.linalg.expm(-1j * h * ((w1 + w2) * H0 + np.diag(Dd))) @ U
    return U


# ---------------------------------------------------------------- formulas as lists of group exponentials

C1, C2 = 0.5 - math.sqrt(3) / 6, 0.5 + math.sqrt(3) / 6  # Gauss-Legendre nodes on [0, 1]
A1, A2 = 0.25 + math.sqrt(3) / 6, 0.25 - math.sqrt(3) / 6
# Fourth-order CFQM with two exponentials (Blanes and Moan 2006; Alvermann and Fehske 2011), in time order: the first
# exponential applied is exp(-i h (A1 H(t+C1 h) + A2 H(t+C2 h))), the second swaps the weights.
CF4_2 = ((A1, A2), (A2, A1))
P4 = 1.0 / (4.0 - 4.0 ** (1.0 / 3.0))
S4_STAGES = (P4, P4, 1 - 4 * P4, P4, P4)


def groups_of(inst, grouping):
    """Group labels for every term: lists of Pauli strings, in the order a sweep takes them."""
    n = inst["n"]
    xx = [p for p, _ in inst["static"] if "X" in p]
    yy = [p for p, _ in inst["static"] if "Y" in p]
    zz = [p for p, _ in inst["static"] if "Z" in p]
    if grouping == "pauli":
        return [xx, yy, zz + inst["field"]]
    if grouping == "bonds":
        def bond(p):
            return min(i for i, ch in enumerate(p) if ch != "I")
        even = [p for p, _ in inst["static"] if bond(p) % 2 == 0]
        odd = [p for p, _ in inst["static"] if bond(p) % 2 == 1]
        return [even, odd, inst["field"]]
    raise ValueError(grouping)


def _hamiltonian_at(inst, weights):
    """{pauli: coefficient} of sum_k w_k H(t_k) for [(w_k, t_k)]."""
    out = {p: c * sum(w for w, _ in weights) for p, c in inst["static"]}
    for w, t in weights:
        for p, c in zip(inst["field"], field_coeffs(inst, t)):
            out[p] = out.get(p, 0.0) + w * c
    return out


def _sweep_s2(groups, coeffs, dt):
    """Second-order Suzuki of a time-independent {pauli: coeff} over dt: [(group index, {pauli: angle})]."""
    g = len(groups)
    order = list(range(g - 1)) + [g - 1] + list(range(g - 2, -1, -1))
    share = [0.5] * (g - 1) + [1.0] + [0.5] * (g - 1)
    return [(k, {p: coeffs[p] * dt * s for p in groups[k]}) for k, s in zip(order, share)]


def _merge(factors):
    out = []
    for k, ang in factors:
        if out and out[-1][0] == k:
            for p, x in ang.items():
                out[-1][1][p] = out[-1][1].get(p, 0.0) + x
        else:
            out.append((k, dict(ang)))
    return out


def schedule(inst, grouping, formula, steps):
    """[(group index, {pauli: angle})] in time order: the circuit is the product of exp(-i sum angle P)."""
    groups = groups_of(inst, grouping)
    T = inst["T"]
    h = T / steps
    factors = []

    def td_s2(t, dt):
        return _sweep_s2(groups, _hamiltonian_at(inst, [(1.0, t + dt / 2)]), dt)

    def td_s4(t, dt):
        out, s = [], t
        for p in S4_STAGES:
            out += td_s2(s, p * dt)
            s += p * dt
        return out

    def static_s2(coeffs, dt):
        return _sweep_s2(groups, coeffs, dt)

    def static_s4(coeffs, dt):
        return [f for p in S4_STAGES for f in _sweep_s2(groups, coeffs, p * dt)]

    for k in range(steps):
        t = k * h
        if formula == "td-s2":
            factors += td_s2(t, h)
        elif formula == "td-s4":
            factors += td_s4(t, h)
        elif formula in ("cf4-s2", "cf4-s4"):
            inner = static_s2 if formula == "cf4-s2" else static_s4
            for w1, w2 in CF4_2:
                eff = _hamiltonian_at(inst, [(w1 / (w1 + w2), t + C1 * h), (w2 / (w1 + w2), t + C2 * h)])
                factors += inner(eff, (w1 + w2) * h)
        else:
            raise ValueError(formula)
    return _merge(factors)


FORMULAS = ("td-s2", "td-s4", "cf4-s2", "cf4-s4")


def circuit(inst, grouping, formula, steps, synth, precision):
    from research.kit import formulas as kf
    n = inst["n"]
    gates = []
    for _, ang in schedule(inst, grouping, formula, steps):
        group = [(p, x) for p, x in ang.items() if abs(x) > 0]
        gates += kf.exponential(group, 1.0, synth, precision)
    return kf.finish({"id": task_id(inst), "target_qubits": n}, gates)


def task_id(inst):
    return f"lattice-evolution.driven-heisenberg-chain-{inst['n']}q-t{inst['T']:g}-eps1e-3"


def pseudo_task(inst, epsilon=1e-3):
    """A task dict with what verify.verify_circuit reads, for a target passed in by hand."""
    return {"id": task_id(inst), "track": "lattice-evolution", "role": "pilot", "system_qubits": inst["n"],
            "target_qubits": inst["n"], "controlled": False, "max_ancillas": 0, "max_gates": 10 ** 7,
            "max_dense_ops": 10 ** 7, "t": inst["T"], "epsilon": epsilon,
            "terms": [list(x) for x in hamiltonian_terms(inst, 0.0)]}


def _tuples(gates):
    import verify
    return [(verify.Rz(g[2]), (g[1],)) if g[0] == "RZ" else (g[0], tuple(g[1:])) for g in gates]


def circuit_error(inst, circ, U):
    import baselines as b
    return b._unitary_error(inst["n"], _tuples(circ["gates"]), U)


def rotations_in(circ):
    return sum(g[0] == "RZ" for g in circ["gates"])


# ---------------------------------------------------------------- commands

def _load():
    return json.loads(RESULTS.read_text()) if RESULTS.exists() else {}


def _save(key, value):
    data = _load()
    data[key] = value
    RESULTS.write_text(json.dumps(data, indent=1, sort_keys=True) + "\n")


_TARGETS = {}


def cached_target(inst, steps=16):
    key = (inst["n"], inst["T"], steps)
    if key not in _TARGETS:
        _TARGETS[key] = target(inst, steps)
    return _TARGETS[key]


def cmd_target(args):
    inst = instance(args.n, args.T)
    t0 = time.perf_counter()
    U, bound, parts = target(inst, args.steps, log=print)
    sec = time.perf_counter() - t0
    U2, bound2, parts2 = target(inst, 2 * args.steps)
    diff = float(np.linalg.norm(U - U2, 2))
    diff_ref = {str(r): float(np.linalg.norm(U - reference_cf4(inst, r), 2)) for r in (64, 128, 256)}
    drift = float(np.linalg.norm(U.conj().T @ U - np.eye(U.shape[0]), 2))
    eig = np.linalg.eigvalsh(np.real(__import__("hamiltonian").hamiltonian_matrix(inst["n"], hamiltonian_terms(inst, 0.0))))
    row = {"bound": bound, **parts, "seconds": round(sec, 2), "bound_at_double_steps": bound2,
           "diff_double_steps": diff, "diff_cf4_dense_expm": diff_ref, "unitarity_drift": drift,
           "spread_H0": float(eig[-1] - eig[0])}
    print(json.dumps(row, indent=1))
    _save(f"target-{inst['n']}q-T{inst['T']:g}", row)


def cmd_exact(args):
    from research.kit import rotations
    inst = instance(args.n, args.T)
    U, bound, _ = cached_target(inst)
    rows = {}
    for grouping in ("pauli", "bonds"):
        for formula in FORMULAS:
            for steps in args.steps or ((4, 8, 16, 32, 64) if formula.endswith("s2") else (1, 2, 4, 8, 16)):
                c = circuit(inst, grouping, formula, steps, rotations.ExactRz(), None)
                e = circuit_error(inst, c, U)
                rows[f"{grouping} {formula} {steps}"] = {"error": e, "rotations": rotations_in(c)}
                print(f"{grouping:6s} {formula:7s} steps {steps:3d}: error {e:.4e}, rotations {rotations_in(c)}",
                      flush=True)
    _save(f"exact-{inst['n']}q-T{inst['T']:g}", rows)


def _least_steps(ok, start=1):
    r = start
    while not ok(r):
        r += 1
        if r > 400:
            return None
    return r


def tune(inst, grouping, formula, U, *, extra=2, rounds=7, eps=1e-3, log=print):
    """For each step count from the least that passes with exact rotations, bisect one shared GridSynth precision
    for the fewest T gates at error <= 0.98 eps. Returns the rows."""
    import baselines as b
    from research.kit import rotations
    exact = rotations.ExactRz()
    cache = {}

    def fe(r):
        if r not in cache:
            c = circuit(inst, grouping, formula, r, exact, None)
            cache[r] = (circuit_error(inst, c, U), rotations_in(c))
        return cache[r]

    r0 = _least_steps(lambda r: fe(r)[0] <= 0.9 * 0.98 * eps)
    rows = []
    synth = b.GridSynth()
    for r in range(r0, r0 + extra + 1):
        ef, R = fe(r)
        room = 0.98 * eps - ef
        lo, hi = math.log10(room / R), math.log10(4 * room / math.sqrt(R))  # linear sum passes, random-walk may not
        best = None
        for _ in range(rounds):
            mid = (lo + hi) / 2
            c = circuit(inst, grouping, formula, r, synth, 10 ** mid)
            e = circuit_error(inst, c, U)
            if e <= 0.98 * eps:
                lo = mid
                tc = sum(g[0] in ("T", "Tdg") for g in c["gates"])
                if best is None or tc < best["t_count"]:
                    best = {"steps": r, "precision": 10 ** mid, "error": e, "t_count": tc}
            else:
                hi = mid
        if best is None:
            c = circuit(inst, grouping, formula, r, synth, 10 ** lo)
            best = {"steps": r, "precision": 10 ** lo, "error": circuit_error(inst, c, U),
                    "t_count": sum(g[0] in ("T", "Tdg") for g in c["gates"])}
        best.update({"formula_error": ef, "rotations": R})
        log(json.dumps(best))
        rows.append(best)
    return rows


def receipt(inst, grouping, formula, steps, precision, U):
    """The verifier's receipt for one circuit, with the target passed in."""
    import baselines as b
    import verify
    c = circuit(inst, grouping, formula, steps, b.GridSynth(), precision)
    rec = verify.verify_circuit(c, submission_id="pilot-309", task=pseudo_task(inst), U_tgt=U)
    return c, rec


def cmd_tune(args):
    inst = instance(args.n, args.T)
    U, bound, _ = cached_target(inst)
    rows = tune(inst, args.grouping, args.formula, U, extra=args.extra)
    best = min(rows, key=lambda r: r["t_count"])
    c, rec = receipt(inst, args.grouping, args.formula, best["steps"], best["precision"], U)
    best["receipt"] = {"passed": rec["passed"], "achieved_error": rec["error"]["achieved_error"],
                       "numerical_upper_bound": rec["error"]["numerical_upper_bound"],
                       "t_count": rec["resources"]["t_count"], "t_depth": rec["resources"]["t_depth"],
                       "total_gates": rec["resources"]["total_gates"], "dense_ops": rec["dense_ops"]}
    print(json.dumps(best, indent=1))
    _save(f"tune-{inst['n']}q-T{inst['T']:g} {args.grouping} {args.formula}", {"rows": rows, "best": best})


def cmd_tune_all(args):
    for grouping in ("pauli", "bonds"):
        for formula in FORMULAS:
            args.grouping, args.formula = grouping, formula
            cmd_tune(args)


def cmd_report(args):
    print(json.dumps(_load(), indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("target", "exact", "tune", "tune-all", "report"):
        p = sub.add_parser(name)
        p.add_argument("--n", type=int, default=8)
        p.add_argument("--T", type=float, default=None)
        if name == "target":
            p.add_argument("--steps", type=int, default=16)
        if name == "exact":
            p.add_argument("--steps", type=int, nargs="+", help="default: 4 to 64 for second-order sweeps, 1 to 16 else")
        if name == "tune":
            p.add_argument("formula", choices=FORMULAS)
            p.add_argument("grouping", choices=("pauli", "bonds"))
        if name in ("tune", "tune-all"):
            p.add_argument("--extra", type=int, default=2)
    args = ap.parse_args(argv)
    {"target": cmd_target, "exact": cmd_exact, "tune": cmd_tune, "tune-all": cmd_tune_all, "report": cmd_report}[args.cmd](args)


if __name__ == "__main__":
    main()
