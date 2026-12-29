"""Verifier for the arithmetic track.

Ranks reversible circuits over {X, CNOT, AND, AND_UNC} that compute a
fixed-point function or modular arithmetic map of a basis-state input into a
clean output register, with every ancilla returned to 0 on every input.

Gate set:
  X q          NOT on qubit q
  CNOT c t     t ^= c
  AND a b t    t = a AND b; target t must be 0 on every input (Gidney 4-T AND)
  AND_UNC a b t  target t must equal a AND b on every input; t becomes 0

Because X and CNOT permute basis states, AND on a clean target produces
|a, b, ab> with no phase, and AND_UNC on a target holding f = ab produces
no phase (measurement outcome m cancels (-1)^(m f) (-1)^(m ab)), verifying
every basis input with bit-parallel Python integers is exact on superpositions.

Zero external dependencies: exact integer bounds for rsqrt and mod_mul, and
50-digit pure-stdlib Decimal series for arcsin(e^(-z/2)).
"""

import decimal
import functools
import math
import re

MAGIC = "synthesis-arithmetic 1"
KIND = "arithmetic"
TRACK = "arithmetic"

ARITY = {"X": 1, "CNOT": 2, "AND": 3, "AND_UNC": 3}

_TASK_RE = re.compile(r"^task ([a-z0-9][a-z0-9._-]*)$")
_QUBITS_RE = re.compile(r"^qubits ([1-9][0-9]*)$")
_INDEX_RE = re.compile(r"^(?:0|[1-9][0-9]*)$")
_RANGE_RE = re.compile(r"^(0|[1-9][0-9]*)\.\.(0|[1-9][0-9]*)$")


class Refused(ValueError):
    """Raised when an arithmetic entry is malformed or exceeds structural rules."""


def _parse_qubits_spec(label, line):
    if not line.startswith(f"{label} "):
        raise Refused(f"expected '{label} <lo>..<hi>' or qubit list, got {line!r}")
    rest = line[len(label) + 1:].strip()
    m = _RANGE_RE.fullmatch(rest)
    if m:
        lo, hi = int(m.group(1)), int(m.group(2))
        if hi < lo:
            raise Refused(f"{label}: empty range {lo}..{hi}")
        return list(range(lo, hi + 1))
    parts = rest.split()
    if not parts or not all(_INDEX_RE.fullmatch(p) for p in parts):
        raise Refused(f"{label}: invalid qubit list {rest!r}")
    qs = [int(p) for p in parts]
    if len(set(qs)) != len(qs):
        raise Refused(f"{label}: duplicate qubit")
    return qs


def _fmt(qs):
    """A register as the canonical text writes it: lo..hi for consecutive qubits, else the indices one space apart."""
    qs = [int(q) for q in qs]
    if qs == list(range(qs[0], qs[-1] + 1)):
        return f"{qs[0]}..{qs[-1]}"
    return " ".join(str(q) for q in qs)


def format_circuit(task_id, n_qubits, inp, out, ops):
    """Serialize an arithmetic circuit into canonical synthesis-arithmetic 1 text."""
    lines = [
        MAGIC,
        f"task {task_id}",
        f"qubits {n_qubits}",
        f"input {_fmt(list(inp))}",
        f"output {_fmt(list(out))}",
        "ops",
    ]
    for op in ops:
        lines.append(" ".join(str(x) for x in op))
    return "\n".join(lines) + "\n"


def parse(text):
    """Parse and structurally validate a synthesis-arithmetic 1 circuit string.

    Only the canonical spelling is accepted (`format_circuit`'s): every index in
    the form 0|[1-9][0-9]*, single spaces, a register as lo..hi when its qubits
    are consecutive, and one newline ending every line. So one circuit has one
    file, and the duplicate check, which compares files, sees a re-spelled copy.
    """
    if not text.endswith("\n"):
        raise Refused("the file must end with a newline")
    lines = text[:-1].split("\n")
    if len(lines) < 6:
        raise Refused("arithmetic entry needs at least 6 lines (header + ops)")
    if lines[0] != MAGIC:
        raise Refused(f"line 1: expected {MAGIC!r}")
    mt = _TASK_RE.fullmatch(lines[1])
    if not mt:
        raise Refused("line 2: expected 'task <task id>'")
    mq = _QUBITS_RE.fullmatch(lines[2])
    if not mq:
        raise Refused("line 3: expected 'qubits <count>'")
    n_qubits = int(mq.group(1))
    inp = _parse_qubits_spec("input", lines[3])
    out = _parse_qubits_spec("output", lines[4])
    if set(inp) & set(out):
        raise Refused("input and output registers overlap")
    if any(q < 0 or q >= n_qubits for q in inp + out):
        raise Refused("input or output qubit out of range")
    for label, qs, line in (("input", inp, lines[3]), ("output", out, lines[4])):
        if line != f"{label} {_fmt(qs)}":
            raise Refused(f"{label}: write it as {label} {_fmt(qs)!r}, the canonical form")
    if lines[5] != "ops":
        raise Refused("line 6: expected 'ops'")
    ops = []
    for lineno, line in enumerate(lines[6:], start=7):
        if not line:
            raise Refused(f"line {lineno}: unexpected blank line")
        parts = line.split(" ")
        gate = parts[0]
        arity = ARITY.get(gate)
        if arity is None or len(parts) != arity + 1:
            raise Refused(f"line {lineno}: malformed op {line!r}")
        if not all(_INDEX_RE.fullmatch(p) for p in parts[1:]):
            raise Refused(f"line {lineno}: qubit index must be a canonical non-negative integer in {line!r}")
        qs = tuple(int(p) for p in parts[1:])
        if any(q < 0 or q >= n_qubits for q in qs):
            raise Refused(f"line {lineno}: qubit out of range [0, {n_qubits})")
        if len(set(qs)) != len(qs):
            raise Refused(f"line {lineno}: repeated qubit in {line!r}")
        ops.append((gate, *qs))
    return {
        "kind": KIND,
        "task_id": mt.group(1),
        "n_qubits": n_qubits,
        "input": inp,
        "output": out,
        "ops": ops,
        "text": text,
    }


def _decimal_pi(dps=60):
    """Machin's formula for pi using stdlib Decimal, rounded to the caller's context."""
    return +_machin_pi(dps)


@functools.lru_cache(maxsize=None)
def _machin_pi(dps):
    """pi to dps + 10 digits by Machin's formula; computed once per dps, as the series takes about a second."""
    def _arctan(x):
        x2 = x * x
        term = x
        total = term
        k = 1
        while term:
            term = -term * x2
            add = term / (2 * k + 1)
            if add == 0:
                break
            total += add
            k += 1
        return total

    with decimal.localcontext() as ctx:
        ctx.prec = dps + 10
        one = decimal.Decimal(1)
        pi = 4 * (4 * _arctan(one / 5) - _arctan(one / 239))
    return pi


def _decimal_asin(u, pi_half, eps=None):
    """asin(u) for u in [0, 1] using power series near 0 and identity near 1.

    Without `eps` the series runs until its term underflows to 0, which takes
    some 10^5 to 10^6 terms; with it, until the term is under `eps`.
    """
    one = decimal.Decimal(1)
    if u == 0:
        return decimal.Decimal(0)
    if u == 1:
        return pi_half
    # For u > 1/sqrt(2), use asin(u) = pi/2 - asin(sqrt(1 - u^2)) for fast convergence. The argument then is under
    # 1/sqrt(2), so it recurses once. (A cut at 0.7 recursed without end for u in (0.7, sqrt(0.51)), where
    # sqrt(1 - u^2) is over 0.7 too; the bounds of the four tasks never call it there.)
    if u * u > decimal.Decimal("0.5"):
        return pi_half - _decimal_asin((one - u * u).sqrt(), pi_half, eps)
    u2 = u * u
    term = u
    total = term
    k = 0
    while True:
        k += 1
        term = term * u2 * (2 * k - 1) * (2 * k - 1) / ((2 * k) * (2 * k + 1))
        if term == 0 or (eps is not None and term < eps):
            break
        total += term
    return total


@functools.lru_cache(maxsize=None)
def _rsqrt_bounds(k, wout, shift_bits, tol):
    """Exact integer bounds for |Y - 2^(wout + shift_bits) / sqrt(X)| <= tol on 2^(k-2) < X < 2^k."""
    size = 1 << k
    num2 = 1 << (2 * (wout + shift_bits))
    lo = [0] * size
    hi = [0] * size
    domain = [False] * size
    low_x = 1 << (k - 2)
    for x in range(low_x + 1, size):
        domain[x] = True
        # Exact floor(sqrt(num2 / x)) = isqrt(num2 // x)
        q = num2 // x
        r = num2 % x
        root = math.isqrt(q)
        exact_int = (root * root == q and r == 0)
        if exact_int:
            lo[x] = root - tol
            hi[x] = root + tol
        else:
            # root < 2^S / sqrt(x) < root + 1
            lo[x] = (root + 1) - tol
            hi[x] = root + tol
    return tuple(lo), tuple(hi), tuple(domain)


@functools.lru_cache(maxsize=None)
def _arcsin_bounds(k, wout, tol):
    """Exact bounds for |Y - 2^(wout+1)/pi * arcsin(e^(-X/2^13))| <= tol on 0 <= X < 2^k.

    Uses float64 for speed (~0.05 s for 2^16 inputs) and falls back to 50-digit
    stdlib Decimal whenever a value lies within 1e-8 of an integer boundary.
    """
    size = 1 << k
    lo = [0] * size
    hi = [0] * size
    domain = [True] * size
    fscale = float(1 << (wout + 1)) / math.pi
    scale = decimal.Decimal(1 << (wout + 1))
    denom_x = decimal.Decimal(1 << 13)
    pi = None
    pi_half = None
    factor = None
    for x in range(size):
        if x == 0:
            exact0 = 1 << wout
            lo[0] = exact0 - tol
            hi[0] = exact0 + tol
            continue
        vf = fscale * math.asin(math.exp(-x / 8192.0))
        if abs(vf - round(vf)) < 1e-8:
            with decimal.localcontext() as ctx:
                ctx.prec = 50
                if pi is None:
                    pi = _decimal_pi(50)
                    pi_half = pi / 2
                    factor = scale / pi
                u = (-decimal.Decimal(x) / denom_x).exp()
                val = factor * _decimal_asin(u, pi_half)
                lo[x] = math.ceil(val - tol)
                hi[x] = math.floor(val + tol)
        else:
            lo[x] = math.ceil(vf - tol)
            hi[x] = math.floor(vf + tol)
    return tuple(lo), tuple(hi), tuple(domain)


@functools.lru_cache(maxsize=None)
def _mod_mul_bounds(k, a, N):
    """Exact bounds for Y = (a * X) mod N on 0 <= X < N."""
    size = 1 << k
    lo = [0] * size
    hi = [0] * size
    domain = [False] * size
    for x in range(N):
        domain[x] = True
        v = (a * x) % N
        lo[x] = v
        hi[x] = v
    return tuple(lo), tuple(hi), tuple(domain)


# Inputs whose float64 error is within this of the largest are recomputed in 50-digit Decimal. float64 puts each
# error within about 1e-9 of the true one (the arcsin's slope near z = 0 is the worst case), so the true worst input
# is always among them, and the maximum, taken over the Decimal values, is the same on every platform.
_WORST_MARGIN = 1e-6


def _exact_value(spec, x, pi):
    """The task's real function at input x, as a 50-digit Decimal, in output units (the units of its tolerance)."""
    fn = spec["function"]
    D = decimal.Decimal
    if fn == "rsqrt":
        return (D(1 << (2 * (spec["output_bits"] + spec["shift_bits"]))) / D(x)).sqrt()
    if fn == "arcsin":
        if x == 0:
            return D(1 << spec["output_bits"])
        u = (-D(x) / D(1 << 13)).exp()
        # The terms fall below 10^-70, under a 50-digit ulp of any asin here (e^(-x/2^13) >= e^(-8) for x < 2^16).
        return D(1 << (spec["output_bits"] + 1)) / pi * _decimal_asin(u, pi / 2, D(10) ** -70)
    raise ValueError(f"no real-valued function {fn!r}")


def _float_value(spec, x):
    """The task's real function at input x in float64, for the screen of measured_error."""
    if spec["function"] == "rsqrt":
        return math.sqrt(float(1 << (2 * (spec["output_bits"] + spec["shift_bits"]))) / x)
    if x == 0:
        return float(1 << spec["output_bits"])
    return float(1 << (spec["output_bits"] + 1)) / math.pi * math.asin(math.exp(-x / 8192.0))


def measured_error(task, outputs):
    """The worst |y(x) - f(x)| over the domain, in the units of the task's tolerance, and an input attaining it.

    `outputs` is {x: y} for every input x of the domain. f is the task's function
    before rounding: 2^(w + shift) / sqrt(x) for rsqrt, 2^(w + 1) / pi * arcsin(e^(-x / 2^13))
    for arcsin, and (a * x) mod N for mod_mul, whose error is an exact integer.
    The real-valued ones are screened in float64 and the inputs near the
    largest recomputed in 50-digit Decimal (`_WORST_MARGIN`), so the figure is
    the true maximum rounded once to float64. Returns (error as a float, x), or
    (0.0, None) for an empty domain.
    """
    spec = task["spec"]
    if not outputs:
        return 0.0, None
    if spec["function"] == "mod_mul":
        a, n = spec["multiplier"], spec["modulus"]
        err, x = max((abs(y - (a * x) % n), -x) for x, y in outputs.items())
        return float(err), -x
    screen = {x: abs(y - _float_value(spec, x)) for x, y in outputs.items()}
    top = max(screen.values())
    with decimal.localcontext() as ctx:
        ctx.prec = 50
        pi = _decimal_pi(50) if spec["function"] == "arcsin" else None
        err, x = max((abs(decimal.Decimal(outputs[x]) - _exact_value(spec, x, pi)), -x)
                     for x, e in screen.items() if e >= top - _WORST_MARGIN)
    return float(err), -x


def targets(task):
    """Return (lo, hi, domain) tuples for an arithmetic task."""
    spec = task["spec"]
    fn = spec["function"]
    k = spec["input_bits"]
    if fn == "rsqrt":
        return _rsqrt_bounds(k, spec["output_bits"], spec["shift_bits"], spec["tolerance"])
    if fn == "arcsin":
        return _arcsin_bounds(k, spec["output_bits"], spec["tolerance"])
    if fn == "mod_mul":
        return _mod_mul_bounds(k, spec["multiplier"], spec["modulus"])
    raise ValueError(f"unknown arithmetic function: {fn!r}")


def index_bits(k):
    """Bit i of the input, over all 2^k inputs, as one 2^k-bit integer per bit (LSB first)."""
    size, out = 1 << k, []
    for i in range(k):
        h = 1 << i
        pat, width = ((1 << h) - 1) << h, 2 * h
        while width < size:
            pat |= pat << width
            width *= 2
        out.append(pat)
    return out


def run_bits(n_qubits, ops, inp):
    """Simulate all 2^k inputs in parallel. Returns qubit bitsets or an error string."""
    k = len(inp)
    full_mask = (1 << (1 << k)) - 1
    b = [0] * n_qubits
    for idx_val, q in zip(index_bits(k), inp):
        b[q] = idx_val
    for i, op in enumerate(ops):
        gate = op[0]
        if gate == "X":
            q = op[1]
            b[q] = (~b[q]) & full_mask
        elif gate == "CNOT":
            c, t = op[1], op[2]
            b[t] ^= b[c]
        elif gate == "AND":
            a, bq, t = op[1], op[2], op[3]
            if b[t]:
                return f"op {i}: AND target {t} is not clean on every input"
            b[t] = b[a] & b[bq]
        else:  # AND_UNC
            a, bq, t = op[1], op[2], op[3]
            if b[t] != (b[a] & b[bq]):
                return f"op {i}: AND_UNC target {t} does not equal qubit {a} AND qubit {bq} on every input"
            b[t] = 0
    return b


def figures(n_qubits, ops, k, w):
    """Return (and_count, and_depth, ancillas).

    An AND places its three qubits one layer past the latest of them; a CNOT or
    AND_UNC brings its qubits to the latest of theirs. X is free.
    """
    layer = [0] * n_qubits
    ands = 0
    for op in ops:
        gate = op[0]
        if gate == "X":
            continue
        qs = op[1:]
        at = max(layer[q] for q in qs)
        if gate == "AND":
            ands += 1
            at += 1
        for q in qs:
            layer[q] = at
    return ands, (max(layer) if layer else 0), n_qubits - k - w


def check_entry(text, task):
    """Verify a synthesis-arithmetic 1 entry against `task`. Returns a receipt dict payload."""
    try:
        parsed = parse(text)
    except Refused as e:
        return {"passed": False, "reason": str(e)}

    spec = task["spec"]
    k = spec["input_bits"]
    w = spec["output_bits"]
    max_ops = task["max_ops"]
    max_qubits = task["max_qubits"]

    if parsed["task_id"] != task["id"]:
        return {"passed": False, "reason": f"task_id mismatch: got {parsed['task_id']!r}, want {task['id']!r}"}
    if parsed["n_qubits"] > max_qubits:
        return {"passed": False, "reason": f"qubits {parsed['n_qubits']} exceeds max_qubits {max_qubits}"}
    if len(parsed["ops"]) > max_ops:
        return {"passed": False, "reason": f"ops {len(parsed['ops'])} exceeds max_ops {max_ops}"}
    if len(parsed["input"]) != k:
        return {"passed": False, "reason": f"input width {len(parsed['input'])} != {k}"}
    if len(parsed["output"]) != w:
        return {"passed": False, "reason": f"output width {len(parsed['output'])} != {w}"}

    n_qubits = parsed["n_qubits"]
    inp = parsed["input"]
    out = parsed["output"]
    ops = parsed["ops"]

    and_count, and_depth, ancillas = figures(n_qubits, ops, k, w)
    resources = {
        "and_count": and_count,
        "and_depth": and_depth,
        "ancillas": ancillas,
    }

    b = run_bits(n_qubits, ops, inp)
    if isinstance(b, str):
        return {"passed": False, "reason": b, "resources": resources}

    expected_inp = index_bits(k)
    for idx_val, q in zip(expected_inp, inp):
        if b[q] != idx_val:
            return {"passed": False, "reason": f"input qubit {q} changed", "resources": resources}

    io_set = set(inp) | set(out)
    for q in range(n_qubits):
        if q not in io_set and b[q] != 0:
            return {"passed": False, "reason": f"ancilla qubit {q} not returned to 0", "resources": resources}

    lo, hi, domain = targets(task)
    size = 1 << k
    outputs = {}
    for x in range(size):
        if not domain[x]:
            continue
        y = 0
        for bit_pos, q in enumerate(out):
            if (b[q] >> x) & 1:
                y |= 1 << bit_pos
        outputs[x] = y
        if not (lo[x] <= y <= hi[x]):
            return {
                "passed": False,
                "reason": f"wrong output on input {x}: got {y}, accepted [{lo[x]}, {hi[x]}]",
                "resources": resources,
            }

    achieved, worst = measured_error(task, outputs)
    return {
        "passed": True,
        "reason": "verified exhaustively on all inputs",
        "resources": resources,
        "error": {
            "achieved_error": achieved,
            "worst_input": worst,
            "tolerance": spec.get("tolerance", 0),
            "domain_size": sum(domain),
            "checked_inputs": size,
            "certified": True,
        },
        "arithmetic": {
            "function": spec["function"],
            "input_bits": k,
            "output_bits": w,
            "op_count": len(ops),
            "qubits": n_qubits,
        },
    }
