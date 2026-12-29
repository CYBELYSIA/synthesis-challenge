"""Two pilots from the 2026 arXiv scan, for issue 370: the multi-flavour Gross-Neveu model, and dephasing as a channel task.

    uv run --frozen --group dev python spikes/gn_dephasing.py census
    uv run --frozen --group dev python spikes/gn_dephasing.py gn-tune --sites 3 [--build s2-plain ...]
    uv run --frozen --group dev python spikes/gn_dephasing.py gn-work --order 4 bm4 --middle 0 1 [--windows 8]
    uv run --frozen --group dev python spikes/gn_dephasing.py gn-bound-tune --order 4 bm4 [--windows 8] [--max-work N]
    uv run --frozen --group dev python spikes/gn_dephasing.py sdp-check
    uv run --frozen --group dev python spikes/gn_dephasing.py dephasing --gamma 0.1 0.5 --formula S2 S4

For fieldnotes/2026-12-27-gross-neveu-and-dephasing-pilots.md. Not trusted code: nothing in verify/ imports it.

**Gross-Neveu.** The lattice Hamiltonian of Bakalov et al. (arXiv:2602.22313, Eqs. 6, 7 and 9), open ends, a = 1:

    H_k  = -(i/2) sum_{n=0}^{L-2} sum_f [c+_{n,f,0} c_{n+1,f,1} + c+_{n,f,1} c_{n+1,f,0} - h.c.]
    H_m  = m sum_{n,f} (c+_{n,f,0} c_{n,f,0} - c+_{n,f,1} c_{n,f,1})
    H_FF = -g sum_n [sum_f (c+_{n,f,0} c_{n,f,0} - c+_{n,f,1} c_{n,f,1})]^2

at the paper's m = 0.5 and g = 0.2, with N_f = 2 flavours. Mode (n, f, s) is qubit 2 N_f n + 2 f + s, Jordan-Wigner in
qubit order (the paper gives 2 N_f qubits a site, not the order inside a site: ours). `gn_terms` writes the Pauli
strings in closed form; `gn_dense` builds the same operator from fermion matrices, as the paper writes it, to check.
The identity is dropped. The time of the small tasks is the spectral rule's; the 100-qubit task (L = 25) takes the
time of the 12-qubit one, as the Schwinger task once did. Exact tasks are tuned by spikes/bosonic_task.py's tune.

**Dephasing.** The 4-qubit Heisenberg chain of the board (lattice-evolution.heisenberg-chain-4q-t0.4-eps1e-3) with
the Lindbladian L(rho) = -i[H, rho] + gamma sum_j (Z_j rho Z_j - rho), target e^{tL} at t = 0.4. A formula is the
board's product formula over the even bonds, the odd bonds and the field, with the dephasing as one more group:
e^{tau gamma sum_j (Z_j . Z_j - 1)} is exactly a mixture of Z's, ((1 + e^{-2 gamma tau}) / 2) rho + ((1 - e^{-2 gamma tau}) / 2)
Z rho Z on each qubit, and costs no T gate. Its error is half the diamond distance to e^{tL}, computed by the SDP of
Watrous (arXiv:1207.5726) with cvxpy, against the same formula without dephasing on the unitary task, whose half
diamond distance has a closed form (sin of half the arc that holds the eigenphases of U^dag V).
"""

import argparse
import functools
import itertools
import json
import math
import pathlib
import sys
import time
from unittest import mock

import numpy as np
from scipy.linalg import expm

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT), str(ROOT / "spikes"), str(ROOT / "research"), str(ROOT / "verify"), str(ROOT / "baselines"),
                str(ROOT / "suite" / "generate")]
RESULTS = pathlib.Path(__file__).with_name("gn_dephasing_results.jsonl")
M, G, NF = 0.5, 0.2, 2
EPS = 1e-3


def store(kind, **row):
    line = json.dumps({"kind": kind, **row}, separators=(",", ":"))
    with RESULTS.open("a") as f:
        f.write(line + "\n")
    print(line, flush=True)


# --- the Gross-Neveu instance ---

def mode(n, f, s, nf=NF):
    return 2 * nf * n + 2 * f + s


def pstr(nq, letters):
    return "".join(letters.get(q, "I") for q in range(nq))


def gn_terms(L, nf=NF, m=M, g=G):
    """[(Pauli string, coefficient)]: the hops by bond, the mass, then each site's ZZ couplings. Identity dropped.

    For a < b, -(i/2)(c+_a c_b - c+_b c_a) = (1/4)(X_a Z..Z Y_b - Y_a Z..Z X_b) (checked by gn_dense). With
    n = (1 - Z) / 2, n_{f,0} - n_{f,1} = (Z_{f,1} - Z_{f,0}) / 2, and the square of the sum over f is N_f / 2 plus
    (1/2) sum over pairs of +-Z Z, + for two modes of the same component and - otherwise.
    """
    nq = 2 * nf * L
    terms = []
    for n in range(L - 1):
        for f in range(nf):
            for a, b in ((mode(n, f, 0, nf), mode(n + 1, f, 1, nf)), (mode(n, f, 1, nf), mode(n + 1, f, 0, nf))):
                z = {q: "Z" for q in range(a + 1, b)}
                terms.append((pstr(nq, {a: "X", **z, b: "Y"}), 0.25))
                terms.append((pstr(nq, {a: "Y", **z, b: "X"}), -0.25))
    for n in range(L):
        for f in range(nf):
            terms.append((pstr(nq, {mode(n, f, 0, nf): "Z"}), -m / 2))
            terms.append((pstr(nq, {mode(n, f, 1, nf): "Z"}), m / 2))
    for n in range(L):
        qs = [(mode(n, f, s, nf), s) for f in range(nf) for s in (0, 1)]
        for (qa, sa), (qb, sb) in itertools.combinations(qs, 2):
            terms.append((pstr(nq, {qa: "Z", qb: "Z"}), -g * 0.5 * (1 if sa == sb else -1)))
    return terms


def paper_term_count(L, nf=NF):
    """gamma = 5 N_f L + 2 L N_f^2 - 4 N_f for Gross-Neveu (arXiv:2602.22313, below Eq. 18)."""
    return 5 * nf * L + 2 * L * nf ** 2 - 4 * nf


def _sparse_string(nq, letters):
    """The big-endian (qubit 0 most significant, as verify/hamiltonian.py) sparse matrix of a Pauli string."""
    import scipy.sparse as sp
    P = {"I": sp.identity(2, format="csr"), "X": sp.csr_matrix([[0, 1], [1, 0]]),
         "Y": sp.csr_matrix([[0, -1j], [1j, 0]]), "Z": sp.csr_matrix([[1, 0], [0, -1]])}
    out = sp.identity(1, dtype=complex, format="csr")
    for q in range(nq):
        out = sp.kron(out, P[letters.get(q, "I")], format="csr")
    return out


def gn_dense(L, nf=NF, m=M, g=G):
    """The same H from Jordan-Wigner fermion matrices, written as the paper writes it, identity kept (sparse)."""
    nq = 2 * nf * L
    c = [0.5 * (_sparse_string(nq, {**{q: "Z" for q in range(j)}, j: "X"})
                + 1j * _sparse_string(nq, {**{q: "Z" for q in range(j)}, j: "Y"})) for j in range(nq)]
    cd = [x.conj().T.tocsr() for x in c]
    num = [cd[j] @ c[j] for j in range(nq)]
    H = 0 * num[0]
    for n in range(L - 1):
        for f in range(nf):
            a0, a1 = mode(n, f, 0, nf), mode(n, f, 1, nf)
            b0, b1 = mode(n + 1, f, 0, nf), mode(n + 1, f, 1, nf)
            K = cd[a0] @ c[b1] + cd[a1] @ c[b0]
            H = H - 0.5j * (K - K.conj().T)
    for n in range(L):
        S = sum(num[mode(n, f, 0, nf)] - num[mode(n, f, 1, nf)] for f in range(nf))
        H = H + m * S - g * (S @ S)
    return H.toarray()


def gn_task(L, t=None, max_ancillas=None):
    """An in-memory exact task in the shape of the suite's, with the checks of spikes/bosonic_task.py's make_task."""
    import build_suite
    from hamiltonian import hamiltonian_matrix
    from scipy.linalg import eigh
    nq = 2 * NF * L
    terms = gn_terms(L)
    H = hamiltonian_matrix(nq, terms)
    evals, evecs = eigh(H)
    rule = build_suite.spectral_rule_time(evals)
    t = rule if t is None else t
    ref = float(np.linalg.norm(expm(-1j * H * t) - (evecs * np.exp(-1j * evals * t)) @ evecs.conj().T, ord=2)) \
        if nq <= 10 else None  # the builder's check of expm against eigh, skipped at 12 qubits for its cost
    max_ancillas = 12 - nq if max_ancillas is None else max_ancillas
    dense = {8: 5500, 12: 730}.get(nq + max_ancillas, 730)  # the caps of the existing task at that total width
    task = {"id": f"lattice-evolution.gross-neveu-nf2-l{L}-{nq}q-t{t:g}-eps1e-3", "track": "lattice-evolution",
            "role": "pilot", "model": "gross_neveu", "system_qubits": nq, "controlled": False, "target_qubits": nq,
            "max_ancillas": max_ancillas, "max_gates": 400_000, "max_dense_ops": dense, "t": t, "epsilon": EPS,
            "terms": [[p, c] for p, c in terms]}
    return task, {"spectral_rule_t": rule, "spread": float(evals[-1] - evals[0]), "expm_vs_eigh": ref,
                  "identity_error": build_suite.identity_error(list(-evals * t)), "ground": float(evals[0])}, H


def census():
    from hamiltonian import hamiltonian_matrix
    for L in (2, 3):
        nq = 2 * NF * L
        terms = gn_terms(L)
        D = gn_dense(L)
        shift = np.trace(D).real / (1 << nq)
        diff = float(np.abs(hamiltonian_matrix(nq, terms) + shift * np.eye(1 << nq) - D).max())
        task, checks, _ = gn_task(L)
        store("gn-census", sites=L, qubits=nq, terms=len(terms), paper_count=paper_term_count(L), dense_diff=diff,
              lambda1=math.fsum(abs(c) for _, c in terms), **checks)
    terms = gn_terms(25)
    store("gn-census", sites=25, qubits=100, terms=len(terms), paper_count=paper_term_count(25),
          lambda1=math.fsum(abs(c) for _, c in terms), max_span=max(
              max(q for q, ch in enumerate(p) if ch != "I") - min(q for q, ch in enumerate(p) if ch != "I") + 1
              for p, _ in terms))


# --- exact tasks: tuning ---

BUILDS = ("trotter2-gridsynth", "trotter2-gridsynth-grouped", "trotter2-gridsynth-parity",
          "s2-plain", "s2-paired", "s2-hamming-weight", "s4-plain", "s4-paired")


def builder(task, name, ancillas):
    import baselines as b
    import bosonic_task as bt
    from kit import rotations
    synth = b.GridSynth()
    if name.startswith("trotter2"):
        def build(steps, precision):
            return b.build_trotter_circuit(task, synth, steps=steps, precision=precision, variant=name)
        return build
    formula, layer = name.split("-", 1)
    layer = {"plain": rotations.plain, "paired": rotations.paired, "hamming-weight": rotations.hamming_weight}[layer]

    def build(steps, precision):
        return bt.pauli_circuit(task, synth, formula=formula.upper(), steps=steps, precision=precision, layer=layer,
                                ancillas=ancillas)
    return build


def gn_tune(L, builds, ancillas_list, max_steps):
    import bosonic_task as bt
    import verify
    for name, anc in itertools.product(builds, ancillas_list):
        task, _, H = gn_task(L)
        if name == "trotter2-gridsynth-parity" and anc < 2 or anc > task["max_ancillas"]:
            continue
        task = dict(task, max_ancillas=anc) if name.startswith("trotter2") else task
        if name == "s2-hamming-weight" and anc == 0:
            continue
        U = verify.target_unitary(task)
        t0 = time.perf_counter()
        try:
            best = bt.tune(task, U, builder(task, name, anc), log=lambda m: print(m, flush=True), max_steps=max_steps)
        except ValueError as e:
            store("gn-tune", sites=L, build=name, ancillas=anc, refused=str(e))
            continue
        if best is None:
            store("gn-tune", sites=L, build=name, ancillas=anc, found=False, seconds=round(time.perf_counter() - t0))
            continue
        circ, res, steps, precision = best
        store("gn-tune", sites=L, t=task["t"], build=name, ancillas_allowed=anc,
              **bt.summary(res, steps, precision), seconds=round(time.perf_counter() - t0))


# --- the 100-qubit task under the bound ---

def gn_bound_task(t, windows=None):
    from verify import certified  # noqa: F401
    import baselines
    terms = gn_terms(25)
    diag = [[p, c] for p, c in terms if set(p) <= {"I", "Z"}]
    hops, groups = [[p, c] for p, c in terms if not set(p) <= {"I", "Z"}], []
    for p, c in hops:  # greedy: each hop into the first colour whose strings it commutes with
        for grp in groups:
            if all(baselines._commute(p, q) for q, _ in grp):
                grp.append([p, c])
                break
        else:
            groups.append([[p, c]])
    groups.append(diag)
    tk = {"id": f"lattice-evolution.gross-neveu-nf2-100q-t{t:g}-eps1e-3", "model": "gross_neveu", "target_qubits": 100,
          "system_qubits": 100, "controlled": False, "check": "bound", "max_ancillas": 0, "max_terms": 20_000,
          "max_work": 60_000_000, "t": t, "epsilon": EPS, "terms": [term for g_ in groups for term in g_],
          "_groups": groups}
    if windows:
        tk["patch_windows"] = {"shape": "chain", "width": windows}
    return tk


def gn_bound(command, t, orders, middles, expansion, cap, windows, max_work):
    import reeval_370 as r
    tk = gn_bound_task(t, windows)
    r.RESULTS = RESULTS
    with mock.patch.object(r, "case", lambda name, w=None: tk):
        for order in orders:
            if command == "work":
                for middle in middles:
                    r.work("gross-neveu", order, expansion, middle, cap, windows)
            else:
                r.tune("gross-neveu", order, expansion, max_work, windows)


# --- dephasing ---

def chain4():
    task = json.loads((ROOT / "suite" / "tasks" / "lattice-evolution.heisenberg-chain-4q-t0.4-eps1e-3.json").read_text())
    return task


def _mat(n, s):
    from hamiltonian import pauli_matrix
    return pauli_matrix(n, s)


def superop_unitary(U):
    return np.kron(U.conj(), U)  # vec(U rho U^dag) = (conj(U) (x) U) vec(rho), columns stacked


def dephasing_generator(n, gamma):
    I = np.eye(1 << n)
    out = np.zeros((1 << (2 * n), 1 << (2 * n)), dtype=complex)
    for j in range(n):
        Z = _mat(n, pstr(n, {j: "Z"}))
        out += gamma * (np.kron(Z.conj(), Z) - np.kron(I, I))
    return out


def liouvillian(H, n, gamma):
    I = np.eye(1 << n)
    return -1j * (np.kron(I, H) - np.kron(H.T, I)) + dephasing_generator(n, gamma)


def _choi(S, d):
    J = np.zeros((d * d, d * d), dtype=complex)
    for i in range(d):
        for j in range(d):
            Eij = np.zeros((d, d))
            Eij[i, j] = 1.0
            out = (S @ Eij.reshape(-1, order="F")).reshape(d, d, order="F")
            J += np.kron(Eij, out)
    return J


def half_diamond(S1, S2, d):
    """Half the diamond norm of S1 - S2, by Watrous's SDP (arXiv:1207.5726, Theorem 6), solved by cvxpy."""
    import cvxpy as cp
    J = _choi(S1 - S2, d)
    X = cp.Variable((d * d, d * d), complex=True)
    r0 = cp.Variable((d, d), hermitian=True)
    r1 = cp.Variable((d, d), hermitian=True)
    I = np.eye(d)
    block = cp.bmat([[cp.kron(r0, I), X], [X.H, cp.kron(r1, I)]])
    cons = [block >> 0, r0 >> 0, r1 >> 0, cp.trace(r0) == 1, cp.trace(r1) == 1]
    prob = cp.Problem(cp.Maximize(cp.real(cp.trace(J.conj().T @ X))), cons)
    prob.solve(solver="CLARABEL")
    return 0.5 * prob.value


def half_diamond_bounds(S1, S2, d):
    """(lower, upper) on half the diamond norm of S1 - S2, without an SDP.

    With J the Choi matrix of the difference (unnormalised, input first) and J = P - N its Jordan decomposition:
    the maximally entangled input gives ||D||_dia >= ||J||_1 / d; and (Y0, Y1) = (P, N) is feasible for the dual of
    Watrous's SDP, so ||D||_dia <= ||Tr_out P|| + ||Tr_out N|| in the spectral norm (arXiv:1207.5726, Sec. 3).
    """
    J = _choi(S1 - S2, d)
    J = (J + J.conj().T) / 2
    w, V = np.linalg.eigh(J)
    P = (V * np.clip(w, 0, None)) @ V.conj().T
    N = (V * np.clip(-w, 0, None)) @ V.conj().T

    def tr_out(A):
        return np.trace(A.reshape(d, d, d, d), axis1=1, axis2=3)
    upper = np.linalg.norm(tr_out(P), 2) + np.linalg.norm(tr_out(N), 2)
    return 0.5 * float(np.abs(w).sum()) / d, 0.5 * float(upper)


def half_diamond_search(S1, S2, d, rounds=40, tol=1e-7):
    """A lower bound on half the diamond norm of S1 - S2, from an input optimised by alternating maximisation.

    The input is |psi> = sum_ik A_ik |i>|k> on the system and a reference of the same size, ||A||_F = 1, and the
    output O(A) = sum_ij D(|i><j|) (x) a_i a_j^dag, with a_i the i-th row of A. Given the sign W of O(A), the best A
    for tr(W O(A)) is the top eigenvector of a quadratic form; the two steps alternate from the maximally entangled
    input. Every iterate's trace norm is a valid lower bound; the last is returned, with the rounds it took.
    """
    D = np.zeros((d, d, d, d), dtype=complex)  # [i, j, a, b] = D(|i><j|)[a, b]
    for i in range(d):
        for j in range(d):
            E = np.zeros((d, d))
            E[i, j] = 1.0
            D[i, j] = ((S1 - S2) @ E.reshape(-1, order="F")).reshape(d, d, order="F")
    A = np.eye(d, dtype=complex) / math.sqrt(d)
    best, used = 0.0, 0
    for used in range(1, rounds + 1):
        O = np.einsum("ijab,ik,jl->akbl", D, A, A.conj(), optimize=True).reshape(d * d, d * d)
        O = (O + O.conj().T) / 2
        w, V = np.linalg.eigh(O)
        value = float(np.abs(w).sum())
        if value <= best * (1 + tol):
            best = max(best, value)
            break
        best = value
        W4 = ((V * np.sign(w)) @ V.conj().T).reshape(d, d, d, d)  # [out, ref, out', ref']
        # tr(W O(A)) = sum_ij a_j^dag M_ij a_i, with (M_ij)_{lk} = sum_ab D_ij[b, a] W[a, l, b, k]
        Q = np.einsum("ijba,albk->jlik", D, W4, optimize=True).reshape(d * d, d * d)
        Q = (Q + Q.conj().T) / 2
        _, vecs = np.linalg.eigh(Q)
        A = vecs[:, -1].reshape(d, d)
    return 0.5 * best, used


def half_diamond_unitary(U, V):
    """sin of half the shortest arc holding the eigenphases of U^dag V, or 1 when no arc under pi does."""
    ph = np.sort(np.angle(np.linalg.eigvals(U.conj().T @ V)))
    gaps = np.diff(np.concatenate([ph, [ph[0] + 2 * np.pi]]))
    span = 2 * np.pi - gaps.max()
    return 1.0 if span >= np.pi else math.sin(span / 2)


def sdp_check():
    """The SDP against the closed form, on pairs of unitaries on 2 and 4 qubits."""
    rng = np.random.default_rng(370)
    for n in (2,):
        d = 1 << n
        A = rng.normal(size=(d, d)) + 1j * rng.normal(size=(d, d))
        H = (A + A.conj().T) / 2
        for scale in (1e-3, 1e-2, 0.3):
            U, V = np.eye(d), expm(-1j * scale * H)
            t0 = time.perf_counter()
            s = half_diamond(superop_unitary(U), superop_unitary(V), d)
            store("sdp-check", qubits=n, scale=scale, sdp=s, closed=half_diamond_unitary(U, V),
                  bounds=half_diamond_bounds(superop_unitary(U), superop_unitary(V), d),
                  search=half_diamond_search(superop_unitary(U), superop_unitary(V), d)[0],
                  seconds=round(time.perf_counter() - t0, 1))
    # a channel pair: a unitary step against the same step with dephasing, on 2 qubits
    d = 4
    A = rng.normal(size=(d, d)) + 1j * rng.normal(size=(d, d))
    H = (A + A.conj().T) / 2
    for gamma in (0.01, 0.1):
        L1 = liouvillian(H, 2, gamma)
        S1 = expm(0.3 * L1)
        S2 = superop_unitary(expm(-0.15j * H)) @ expm(0.3 * dephasing_generator(2, gamma)) @ superop_unitary(
            expm(-0.15j * H))
        store("sdp-check-channel", qubits=2, gamma=gamma, sdp=half_diamond(S1, S2, d),
              bounds=half_diamond_bounds(S1, S2, d), search=half_diamond_search(S1, S2, d)[0])
    # the search against the closed form on 4 qubits, where no SDP was run
    d = 16
    A = rng.normal(size=(d, d)) + 1j * rng.normal(size=(d, d))
    H = (A + A.conj().T) / 2
    for scale in (1e-3, 1e-2):
        U, V = np.eye(d), expm(-1j * scale * H)
        store("search-check", qubits=4, scale=scale, closed=half_diamond_unitary(U, V),
              search=half_diamond_search(superop_unitary(U), superop_unitary(V), d))


def dephasing_groups(task):
    import baselines
    return [[(p, float(c)) for p, c in g] for g in baselines.split_terms(
        [(p, float(c)) for p, c in task["terms"] if set(p) != {"I"}], "even-odd")]


def formula_channel(groups, n, t, steps, formula, gamma, where):
    """The superoperator of the formula: unitary factors for the groups, the dephasing at position `where`."""
    from kit import formulas
    from hamiltonian import hamiltonian_matrix
    gens = [hamiltonian_matrix(n, g) for g in groups]
    k_deph = None
    if gamma is not None:
        k_deph = where
        gens.insert(where, None)
    D = dephasing_generator(n, gamma) if gamma is not None else None
    S = np.eye(1 << (2 * n), dtype=complex)
    U = np.eye(1 << n, dtype=complex)
    for k, dt in formulas.schedule(len(gens), t, steps, formula):
        if k == k_deph:
            S = expm(dt * D) @ S
        else:
            F = expm(-1j * dt * gens[k])
            S = superop_unitary(F) @ S
            U = F @ U
    return S, U


def rotations_a_step(groups, formula):
    from kit import formulas
    sched = formulas.schedule(len(groups), 1.0, 1, formula)
    return sum(len(groups[k]) for k, _ in sched)


def estimated_t(rotations):
    return rotations * (3 * math.log2(rotations / (EPS / 2)) + 4)


def fewest(err_of, target, hi=64):
    """Fewest steps with err_of(steps) <= target, by doubling then bisection, assuming the error falls with steps."""
    lo, r = 0, 1
    seen = {}
    while True:
        seen[r] = err_of(r)
        if seen[r] <= target:
            break
        lo, r = r, 2 * r
        if r > hi:
            return None, seen
    hi_ = r
    while hi_ - lo > 1:
        mid = (lo + hi_) // 2
        seen[mid] = err_of(mid)
        lo, hi_ = (lo, mid) if seen[mid] <= target else (mid, hi_)
    return hi_, seen


def dephasing(gammas, formulas_, wheres):
    """r_U and r_C as the criteria define them. Half the diamond norm at 4 qubits is taken between its lower and its
    upper bound (half_diamond_bounds), each giving its own fewest steps; the unitary task's also by the closed form."""
    from hamiltonian import hamiltonian_matrix
    task = chain4()
    n, t, d = 4, float(task["t"]), 16
    groups = dephasing_groups(task)
    H = hamiltonian_matrix(n, [(p, float(c)) for p, c in task["terms"]])
    U_t = expm(-1j * t * H)
    budget = 0.49 * EPS  # the formula's half of 0.98 epsilon; the words take the other half
    for formula in formulas_:
        rot = rotations_a_step(groups, formula)
        uni = functools.lru_cache(None)(lambda r: formula_channel(groups, n, t, r, formula, None, 0)[1])
        r_u, seen_u = fewest(lambda r: half_diamond_unitary(uni(r), U_t), budget)
        bounds_u = {k: half_diamond_bounds(superop_unitary(uni(int(k))), superop_unitary(U_t), d) for k in seen_u}
        r_u_up, _ = fewest(lambda r: half_diamond_bounds(superop_unitary(uni(r)), superop_unitary(U_t), d)[1], budget)
        store("dephasing-unitary", formula=formula, steps=r_u, steps_upper_bound=r_u_up,
              errors={str(k): v for k, v in seen_u.items()}, bounds={str(k): v for k, v in bounds_u.items()},
              rotations_a_step=rot, t_estimate=round(estimated_t(r_u * rot)))
        for gamma, where in itertools.product(gammas, wheres):
            T = expm(t * liouvillian(H, n, gamma))
            t0 = time.perf_counter()
            ch = functools.lru_cache(None)(lambda r: half_diamond_bounds(
                formula_channel(groups, n, t, r, formula, gamma, where)[0], T, d))
            se = functools.lru_cache(None)(lambda r: half_diamond_search(
                formula_channel(groups, n, t, r, formula, gamma, where)[0], T, d)[0])
            r_c, seen_c = fewest(se, budget)
            r_lo, seen_lo = fewest(lambda r: ch(r)[0], budget)
            r_up, seen_up = fewest(lambda r: ch(r)[1], budget)
            store("dephasing-channel", formula=formula, gamma=gamma, where=where, steps=r_c, steps_lower=r_lo,
                  steps_upper=r_up, searched={str(k): v for k, v in seen_c.items()},
                  t_estimate=round(estimated_t(r_c * rot)),
                  bounds={str(k): ch(k) for k in sorted(set(seen_lo) | set(seen_up))},
                  at_unitary_steps=se(r_u),
                  unitary_circuit_alone=half_diamond_bounds(superop_unitary(uni(r_u)), T, d),
                  rotations_a_step=rot, t_estimate_lower=round(estimated_t(r_lo * rot)),
                  t_estimate_upper=round(estimated_t(r_up * rot)), seconds=round(time.perf_counter() - t0))


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["census", "gn-tune", "gn-work", "gn-bound-tune", "sdp-check", "dephasing"])
    ap.add_argument("--sites", type=int, default=3)
    ap.add_argument("--build", nargs="+", default=list(BUILDS))
    ap.add_argument("--ancillas", type=int, nargs="+", default=[0])
    ap.add_argument("--max-steps", type=int, default=16)
    ap.add_argument("--t", type=float, default=None, help="the 100-qubit task's time; by default the 12-qubit rule's")
    ap.add_argument("--order", nargs="+", default=["4"])
    ap.add_argument("--middle", type=int, nargs="+", default=[0])
    ap.add_argument("--expansion", type=int, default=4)
    ap.add_argument("--cap", type=int, default=240_000_000)
    ap.add_argument("--max-work", type=int, default=60_000_000)
    ap.add_argument("--windows", type=int, default=None)
    ap.add_argument("--gamma", type=float, nargs="+", default=[0.1, 0.5])
    ap.add_argument("--formula", nargs="+", default=["S2", "S4"])
    ap.add_argument("--where", type=int, nargs="+", default=[0, 3])
    a = ap.parse_args()
    if a.command == "census":
        census()
    elif a.command == "gn-tune":
        gn_tune(a.sites, a.build, a.ancillas, a.max_steps)
    elif a.command in ("gn-work", "gn-bound-tune"):
        t = a.t if a.t is not None else gn_task(3)[1]["spectral_rule_t"]
        orders = [int(o) if o.isdigit() else o for o in a.order]
        gn_bound("work" if a.command == "gn-work" else "tune", t, orders, a.middle, a.expansion, a.cap, a.windows,
                 a.max_work)
    elif a.command == "sdp-check":
        sdp_check()
    else:
        dephasing(a.gamma, a.formula, a.where)


if __name__ == "__main__":
    main()
