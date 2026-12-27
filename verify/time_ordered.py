"""The target of a time-dependent task: the time-ordered exponential of a driven Hamiltonian, with a bound on its error.

A task with a `drive` has H(t) = sum of its `terms` + sum over the drive of a cos(phase + frequency t) P, from t = 0 to
its `t`, and its target is U = T exp(-i int_0^t H(s) ds). Every driven string P is diagonal (I and Z only), so the
drive at any two times commutes, which keeps the arithmetic below simple; the static terms are any Pauli strings.

The integrator takes `steps` equal steps of length h. On each:

  1. The drive is replaced by its Taylor polynomial of degree `degree` in the time since the step's start. By Duhamel's
     formula the propagators differ by at most the integral of ||H(s) - H_p(s)||, and the Lagrange remainder of the
     cosine gives that integral in closed form (`drive` below). Proven.
  2. The propagator of that polynomial Hamiltonian is its Taylor series in time, computed by the exact recursion
     (m + 1) U_{m+1} = -i (H_0 U_m + sum_j D_j U_{m-j}), cut after `order` terms. Its tail is bounded by a scalar
     majorant of the norms (`series` below). Proven.
  3. Rounding: a forward-error estimate of the recursion in IEEE double (gamma_k bounds in the Frobenius norm, the
     drive's coefficients within a few ulps of libm's cosine). Stated, not proven, because it trusts libm and numpy's
     summation to behave as the gamma_k model says.

`propagator` returns U and the three parts; their sum is the bound recorded in the task file as
`target_error_bound`. Only numpy and scipy are imported, as everywhere in the verifier.
"""

import math

import numpy as np

U64 = 2.0 ** -53  # unit roundoff of IEEE double


def gamma(k):
    return k * U64 / (1 - k * U64)


def drive_problem(task):
    """Why the task's drive is malformed, or None."""
    drive, n = task.get("drive"), task["system_qubits"]
    if not isinstance(drive, list) or not drive:
        return "the drive must be a non-empty list of [pauli, amplitude, phase, frequency]"
    for row in drive:
        if not (isinstance(row, list) and len(row) == 4 and isinstance(row[0], str) and len(row[0]) == n
                and set(row[0]) <= {"I", "Z"} and set(row[0]) != {"I"}
                and all(isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x) for x in row[1:])):
            return f"drive term {row!r} is not [a diagonal Pauli string on {n} qubits, amplitude, phase, frequency]"
    integ = task.get("integrator")
    if not (isinstance(integ, dict) and set(integ) == {"steps", "degree", "order"}
            and all(isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= 4096 for v in integ.values())):
        return "the integrator must give steps, degree and order as integers from 1 to 4096"
    return None


def _diagonal(n, pauli):
    """The diagonal of a Z string, big-endian: qubit 0 is the most significant bit."""
    x = np.arange(1 << n)
    out = np.ones(1 << n)
    for q, ch in enumerate(pauli):
        if ch == "Z":
            out *= 1.0 - 2.0 * ((x >> (n - 1 - q)) & 1)
    return out


def propagator(task):
    """(U, parts): the target and the parts of the bound on ||U - U_exact||_2, with their sum as parts["bound"]."""
    import scipy.sparse as sp
    from hamiltonian import hamiltonian_matrix

    problem = drive_problem(task)
    if problem:
        raise ValueError(f"{task['id']}: {problem}")
    n, T = task["system_qubits"], float(task["t"])
    integ = task["integrator"]
    steps, P, M = integ["steps"], integ["degree"], integ["order"]
    d = 1 << n
    h = T / steps
    static = [(p, float(c)) for p, c in task["terms"]]
    H0 = hamiltonian_matrix(n, static)
    H0 = sp.csr_matrix(np.real(H0) if not np.any(np.imag(H0)) else H0)
    nnz_row = int(np.max(np.diff(H0.indptr)))
    g0 = float(np.max(np.asarray(abs(H0).sum(axis=1)).ravel()))  # ||H0||_2 <= its largest row sum (Gershgorin)
    lam_static = math.fsum(abs(c) for _, c in static)
    h0_round = gamma(len(static) + 1) * lam_static  # entries of H0 summed in double: a Hermitian perturbation
    g0 = g0 * (1 + 4 * U64) + h0_round
    rows = task["drive"]
    amp = np.array([float(a) for _, a, _, _ in rows])
    phase = np.array([float(p) for _, _, p, _ in rows])
    freq = np.array([float(w) for _, _, _, w in rows])
    Z = np.array([_diagonal(n, p) for p, _, _, _ in rows])  # (K, d)
    fact = np.array([math.factorial(j) for j in range(P + 1)], dtype=float)
    # Proven part 1: sum over the drive of |a| w^(P+1) h^(P+2) / (P+2)!, per step.
    drive_step = math.fsum(abs(a) * abs(w) ** (P + 1) for a, w in zip(amp, freq)) * h ** (P + 2) / math.factorial(P + 2)
    drive = steps * drive_step + T * h0_round
    series = rounding = 0.0
    U = np.eye(d, dtype=np.complex128)
    K = len(rows)
    for k in range(steps):
        t0 = k * h
        theta = phase + freq * t0
        c, s = np.cos(theta), np.sin(theta)
        cyc = np.array([c, -s, -c, s])  # j-th derivative of cos(theta + w tau) / w^j at tau = 0
        coef = np.array([amp * freq ** j / fact[j] * cyc[j % 4] for j in range(P + 1)])  # (P+1, K)
        # Estimate: libm's cosine within 2 ulps, theta rounded at |theta| u, w^j / j! within (j + 2) u.
        coef_err = np.array([np.abs(amp * freq ** j / fact[j]) @ ((np.abs(theta) + 2) * 2 * U64 + (j + 3) * U64)
                             for j in range(P + 1)])
        D = coef @ Z  # (P+1, d)
        a = np.abs(coef).sum(axis=1)
        coef_err = coef_err + gamma(K) * a
        rounding += math.fsum(coef_err[j] * h ** (j + 1) / (j + 1) for j in range(P + 1))  # Duhamel, as part 1
        a = a * (1 + 2 * U64) + coef_err
        a[0] += g0
        # Proven part 2: v_m = u_m h^m with (m+1) v_{m+1} = sum_j b_j v_{m-j}, b_j = a_j h^(j+1), majorises
        # ||U_m|| h^m / ||U_start||. Past `order` M, take r = 1/4 and C the largest v_m r^-m over the last P + 1
        # terms. If beta = sum_j b_j r^-(j+1) / (M + 1) <= 1, induction gives v_m <= C r^m for every m > M, so
        # the tail is at most C r^(M+1) / (1 - r).
        b = a * h ** np.arange(1, P + 2)
        B = float(b.sum()) * (1 + 1e-12)
        v = [1.0]
        for m in range(M):
            v.append(math.fsum(b[j] * v[m - j] for j in range(min(m, P) + 1)) / (m + 1) * (1 + (P + 3) * U64))
        r = 0.25
        beta = math.fsum(b[j] * r ** -(j + 1) for j in range(P + 1)) / (M + 1) * (1 + 1e-12)
        if beta > 1:
            raise ValueError(f"{task['id']}: the integrator's order {M} is too low for its step")
        C = max(v[m] * r ** -m for m in range(max(0, M - P), M + 1))
        start = 1.0 + drive + series + rounding  # ||U_start||_2
        series += C * r ** (M + 1) / (1 - r) * start
        # The recursion, U_{m+1} = (-i / (m+1)) (H0 U_m + sum_j D_j U_{m-j}).
        # Row x of the drive's part is sum_i D_i(x) U_{m-i}[x, :]: one small product per row, so terms are kept
        # as terms[x, m, :].
        terms = np.empty((d, M + 1, d), dtype=np.complex128)
        terms[:, 0, :] = U
        Dt = np.ascontiguousarray(D.T).astype(np.complex128)  # (d, P+1)
        fro = [float(np.linalg.norm(U))]
        inject = 0.0
        for m in range(M):
            j = min(m, P) + 1
            acc = H0 @ terms[:, m, :]
            acc += np.matmul(Dt[:, None, j - 1::-1], terms[:, m - j + 1:m + 1, :])[:, 0, :]
            terms[:, m + 1, :] = acc * (-1j / (m + 1))
            fro.append(float(np.linalg.norm(terms[:, m + 1, :])))
            local = g0 * fro[m] + math.fsum(a[i] * fro[m - i] for i in range(j))
            inject += h ** (m + 1) * gamma(nnz_row + j + 3) * local / (m + 1)
        new = terms[:, M, :].copy()
        for m in range(M - 1, -1, -1):  # Horner
            new *= h
            new += terms[:, m, :]
        u_h = math.exp(B)  # sum_m v_m <= exp(B), the majorant's value at h
        rounding += (u_h * inject + gamma(2 * M + 2) * math.fsum(h ** m * f for m, f in enumerate(fro))) * (1 + 1e-9)
        U = new
    return U, {"drive": drive, "series": series, "rounding_estimate": rounding,
               "bound": drive + series + rounding}
