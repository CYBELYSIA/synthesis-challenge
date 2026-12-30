"""Calibrate each task's caps against the 60 s verification budget.

The verifier's cost has three parts, measured separately per task at its
worst-case width (target qubits plus the full ancilla cap):

  - per monomial gate: CNOT, CZ and 1-qubit runs without H only update an
    index permutation and integer phases, at O(2^n) cost;
  - per dense op: a 1-qubit run containing H folds the pending permutation and
    phases into the dense state and applies a 2x2 matrix, a few full passes
    over the 2^n x 2^n_target array. Measured with a permutation and phases
    pending before every H, the worst case;
  - the error computation on its slowest path, the extended phase search that a
    circuit close to epsilon can force (clear passes and clear failures are
    settled faster, by the eigenphase upper bound or the certified lower bound).

A cap on gates alone must assume every other gate is a dense op. The script
reports that gate cap, and also the dense-op cap that fits the budget together
with the task's draft gate cap. The `dense_ops` count is exact and deterministic:
the number of maximal runs of 1-qubit gates on one qubit (no two-qubit gate on
that qubit in between) that contain an H.

The official caps are measured on the pinned GitHub Actions `ubuntu-24.04`
runner, never on a workstation or the cluster. Whether a run happened there is
read from the runner's environment (`GITHUB_ACTIONS`, `RUNNER_ENVIRONMENT`,
`ImageOS`), never declared on the command line, and the output JSON records
the runner image and its version, since `ubuntu-24.04` is a moving image.

The script exits 1, after printing a `::error::` line for each, when a task's
draft dense-op cap does not fit the budget with its draft gate cap, unless the
cap is held at a merged entry: no higher than the most dense ops of a committed
circuit at that width (under submissions/), rounded up to a multiple of 10. A
cap is never lowered below a merged entry, which would make it fail. Each row
records that count, and calibration/slowest_caps.py the cap the rule gives.

Members of a family are measured like tasks. A family entry is verified one
member after another within one 10-minute pull-request check, so the script also
adds up each family's worst case at its draft caps, and fails if that is over
--family-budget. For a task over Clifford+Rz the gate streams use RZ instead of T.

A task checked by a bound (verify/certified.py) has no circuit to time. Its cap
is on the units of work the bound may take, so the script runs a fourth-order
formula over the task's own terms, expanded to the highest order, until it
reaches the draft cap, and times that. It reports the work a second buys and
the cap that fits --bound-budget with 20% to spare.

A task with "target": "time-ordered" adds the time its target takes to integrate (verify/time_ordered.py) to the
error computation, since the verifier integrates it once per run.

A task with "mixtures": true adds the work of its mixtures (verify/mixtures.py): the 2x2 product of every letter of
every element, and per mixture its polar factor and its delta. On a simulated task every letter counts towards the
gate cap and every mixture sits in a dense op, so the worst case adds the gate cap times the cost of a letter and
the dense-op cap times the cost of a mixture. On a task checked by a bound the letters are limited only by the size
cap of the file, one byte a letter at most, and the worst case adds that many letters.

A block-encoding task (verify/block_encoding.py, issue 381) has caps on its built operations, its label bits and
its qubits. Its check costs about the same per operation for entries of one kind, so the script times every
committed baseline of the task, through the verifier, and takes the slowest seconds per operation. A gate list
can also hold up to the grammar's 1,000,000 operations on labels of up to the label-bit cap, so it times the walk
of classical gates on labels of that width too. The cap on operations is the one that fits --block-budget with
20% to spare at the slower of the two.

    python calibration/calibrate_caps.py [--budget 60] [--family-budget 480] [--only TEXT] [--out caps.json]
"""

import argparse
import functools
import json
import os
import pathlib
import platform
import time

import numpy as np

import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "verify"))
import certified  # noqa: E402
import mixtures  # noqa: E402
import verify  # noqa: E402

HERE = pathlib.Path(__file__).parent.resolve()
ROOT = HERE.parent
TWO_QUBIT = ("CNOT", "CZ")


def _sim_seconds(n, n_tgt, circ):
    gates = [(verify.Rz(g[2]), (g[1],)) if g[0] == "RZ" else (g[0], tuple(g[1:])) for g in circ["gates"]]
    t0 = time.perf_counter()
    _, _, cost = verify.simulate_isometry(n, n_tgt, gates)
    return time.perf_counter() - t0, cost


def _error_seconds(task, U, n):
    """Slowest error computation: the extended phase search on a near-identity isometry."""
    dim_tgt = 1 << task["target_qubits"]
    V = np.zeros((1 << n, dim_tgt), dtype=np.complex128)
    idx = np.arange(dim_tgt) << (n - task["target_qubits"])
    V[idx, np.arange(dim_tgt)] = 1.0
    t0 = time.perf_counter()
    verify.phase_invariant_isometry_error(V, idx, U)  # no shortcuts: extended search
    return time.perf_counter() - t0


def _rotation(task, q):
    """One non-Clifford gate of the task's gate set on qubit q."""
    return ["RZ", q, 0.3] if verify.task_gate_set(task) == verify.CLIFFORD_RZ else ["T", q]


def monomial_stream(task, n, n_gates):
    gates, k = [], 0
    while len(gates) < n_gates:
        a, b = k % n, (k + 1) % n
        gates += [["CNOT", a, b], _rotation(task, b), ["CZ", b, a]]
        k += 1
    return {"submission_id": "cal-monomial", "task_id": task["id"], "n_qubits": n, "gates": gates[:n_gates]}


def dense_stream(task, n, n_dense):
    gates = []
    for k in range(n_dense):
        a, b = k % n, (k + 1) % n
        gates += [["H", a], ["CNOT", a, b], _rotation(task, b)]
    return {"submission_id": "cal-dense", "task_id": task["id"], "n_qubits": n, "gates": gates}


def max_dense_ops(n_gates, n_qubits):
    """The most dense ops a circuit of n_gates gates on n_qubits qubits can have.

    A dense op is a maximal run of 1-qubit gates containing an H, closed by a
    2-qubit gate on its qubit or by the end of the circuit. Each needs an H of
    its own; each 2-qubit gate closes at most two runs, and the end closes at
    most one per qubit. With k two-qubit gates the count is at most
    min(2k + n_qubits, n_gates - k), largest at k = (n_gates - n_qubits) / 3:
    (2 * n_gates + n_qubits) / 3. "H a; H b; CNOT a b", repeated, attains it.
    """
    return min(n_gates, (2 * n_gates + n_qubits) // 3)


def held_at(largest_entry):
    """The highest dense-op cap a merged entry with `largest_entry` dense ops holds: its count, up to a multiple of 10."""
    return -(-largest_entry // 10) * 10


def gate_cap_without_dense_cap(spare_seconds, per_dense, per_mono, n_qubits):
    """The largest gate cap that keeps the worst case within spare_seconds with no dense-op cap.

    Charges the worst mix: as many dense ops as max_dense_ops allows, the
    remaining gates as monomial gates.
    """
    lo, hi = 0, int(spare_seconds / per_mono) + 1
    while lo < hi:  # largest g with cost(g) <= spare
        g = (lo + hi + 1) // 2
        d = max_dense_ops(g, n_qubits)
        if d * per_dense + (g - d) * per_mono <= spare_seconds:
            lo = g
        else:
            hi = g - 1
    return lo


PINNED_IMAGE_OS = "ubuntu24"


def circuit_dense_ops(circuit):
    """verify.count_dense_ops of a parsed circuit.txt: an H or a mixture opens a dense op, as in the verifier."""
    gates = [(g[0], tuple(g[1:])) if g[0] in TWO_QUBIT else ("H" if g[0] == "MIX" else g[0], (g[1],))
             for g in circuit["gates"]]
    return verify.count_dense_ops(circuit["n_qubits"], gates)


_ENTRIES = {}


def entry_dense_ops(task_id, root=ROOT):
    """{total qubits: the most dense ops of a committed circuit for task_id at that width}, over submissions/.

    A circuit file names its task on its second line, so only the task's own circuits are parsed.
    """
    if task_id not in _ENTRIES:
        most, want = {}, f"task {task_id}\n".encode()
        for path in sorted((pathlib.Path(root) / "submissions").glob("*/circuit*.txt")):
            with open(path, "rb") as fh:
                head = fh.readline() + fh.readline()
            if not head.endswith(want):
                continue
            try:
                circuit = verify.parse_circuit_text(path.read_bytes())
            except ValueError:
                continue  # not a circuit (a formula) or malformed: the sweep judges it, not this script
            n = circuit["n_qubits"]
            most[n] = max(most.get(n, 0), circuit_dense_ops(circuit))
        _ENTRIES[task_id] = most
    return _ENTRIES[task_id]


def cpu_model():
    """The processor's model name, from /proc/cpuinfo where there is one: hosted runners differ in it."""
    try:
        for line in pathlib.Path("/proc/cpuinfo").read_text().splitlines():
            if line.startswith("model name"):
                return line.split(":", 1)[1].strip()
    except OSError:
        pass
    return platform.processor() or None


def bound_formula(task):
    """A fourth-order formula over the task's terms, in greedy commuting groups, with empty words."""
    groups = []
    for pauli, c in task["terms"]:
        x = sum(1 << q for q, ch in enumerate(pauli) if ch in "XY")
        z = sum(1 << q for q, ch in enumerate(pauli) if ch in "ZY")
        if not x | z:
            continue
        for g in groups:
            if not any(certified._anticommute(x, z, a, b) for a, b, _ in g):
                g.append((x, z, c * task["t"]))
                break
        else:
            groups.append([(x, z, c * task["t"])])
    p = 1 / (4 - 4 ** (1 / 3))
    factors = []
    for w in (p, p, 1 - 4 * p, p, p):
        for k in [*range(len(groups)), *reversed(range(len(groups)))]:
            factors.append([(x, z, c * w / 2, "") for x, z, c in groups[k]])
    return certified.Formula(1, certified.MAX_ORDER, factors)


def bound_seconds(task):
    """(seconds, units of work) of the bound on bound_formula, stopped at the task's draft cap."""
    formula = bound_formula(task)
    work = certified._Work(task["max_work"])
    start = time.perf_counter()
    try:
        certified.formula_bound([{(x, z): c for x, z, c, _ in f} for f in formula.factors],
                                certified.hamiltonian(task), formula.order, work)
    except certified.WorkCap:
        pass
    return time.perf_counter() - start, min(work.done, task["max_work"])


def patch_rate(task, nesting=4):
    """(seconds, units of work) of patch norms over the task's windows (verify/certified.py), or None without them.

    The operator is a nested commutator of the task's groups with its Hamiltonian, as local as a row of the
    expansion. The bound's work cap counts these units with the expansion's, so the cap that fits is set by the
    slower of the two rates.
    """
    windows = certified.patch_windows(task)
    if not windows:
        return None
    formula = bound_formula(task)
    H = certified.hamiltonian(task)
    op, work = dict(H), certified._Work(10 ** 15)
    for factor in formula.factors[:nesting]:
        B = {(x, z): c for x, z, c, _ in factor}
        nxt, _, _ = certified._commutator(B, op, certified._Work(10 ** 15), certified._weight(B))
        op = certified._add(nxt, H)[0]
    start = time.perf_counter()
    for _ in range(2):
        certified.patch_norm(op, windows, work)
    return time.perf_counter() - start, work.done


# (system qubits, ancillas, gates) of the blocks block_rate checks: from a bond on its AND to the widest allowed.
BLOCK_SHAPES = ((1, 0, 60), (2, 1, 300), (4, 1, 1000), (3, 3, 1000), (6, 2, 600), (5, 5, 400), (8, 1, 200), (8, 0, 300))


def calibration_block(rng, n, m, gates):
    """A random Clifford+T block of this shape, with random declared terms, for timing only."""
    import local_blocks  # noqa: F401  (verify/local_blocks.py, as certified.certify imports it)
    w, out = n + m, []
    names1, names2 = ("H", "S", "Sdg", "X", "Y", "Z", "T", "Tdg"), ("CNOT", "CZ")
    for _ in range(gates):
        if w > 1 and rng.random() < 0.3:
            a, b = (int(q) for q in rng.choice(w, size=2, replace=False))
            out.append((names2[int(rng.integers(2))], a, b))
        else:
            out.append((names1[int(rng.integers(8))], int(rng.integers(w))))
    keys = sorted({(int(rng.integers(1 << n)), int(rng.integers(1, 1 << n))) for _ in range(2 * n)})
    return certified.Block(n, m, [(x, z, float(rng.uniform(-0.2, 0.2))) for x, z in keys], out)


@functools.lru_cache(maxsize=1)
def block_rate():
    """(seconds, units of work) of the slowest shape in BLOCK_SHAPES, per unit, of the dense block check of
    verify/local_blocks.py. The bound's work cap counts these units with the expansion's, so the cap that fits is set
    by the slowest of the rates."""
    import local_blocks
    rng = np.random.default_rng(340)
    worst = None
    for n, m, gates in BLOCK_SHAPES:
        blk = calibration_block(rng, n, m, gates)
        units = local_blocks.block_cost(blk)
        start = time.perf_counter()
        local_blocks.block_errors([blk])
        seconds = time.perf_counter() - start
        if worst is None or seconds / units > worst[0] / worst[1]:
            worst = (seconds, units)
    return worst


def mixture_costs(n_mixtures=200, elements=4, length=250):
    """(seconds per letter, seconds per mixture) of the mixtures' part of a check: the letters' 2x2 products, then the
    polar factor and delta of each mixture, measured on mixtures of `elements` random words of `length` letters."""
    rng = np.random.default_rng(366)
    mixes = [mixtures.from_pairs([[int(rng.integers(1, 2 ** 40)), "".join(rng.choice(list("HSTt"), size=length))]
                                  for _ in range(elements)]) for _ in range(n_mixtures)]
    start = time.perf_counter()
    for m in mixes:
        for _, w in m:
            mixtures.matrix(w)
    letters = time.perf_counter() - start
    start = time.perf_counter()
    for m in mixes:
        W = verify.mixture_polar(m)
        mixtures.delta(tuple(complex(x) for x in W.ravel()), m)
        mixtures.slack(m)
    whole = time.perf_counter() - start
    per_letter = letters / (n_mixtures * elements * length)
    # The polar factor and delta compute every element's matrix again, so the rest is what a mixture adds on its own.
    return per_letter, max(whole - 2 * letters, 0.0) / n_mixtures


def be_baselines(tid):
    """The committed baselines of a block-encoding task: (id, circuit text), from circuit.txt or, for an entry that
    gives its artifact by hash (FeMoco), from the data release through verify.read_entry_circuit."""
    out = []
    for d in sorted((verify.ROOT / "submissions").glob("baseline-*")):
        raw_env = (d / verify.ENVELOPE_FILE).read_bytes()
        env = json.loads(raw_env)
        if env["task_ids"][0].partition("@")[0] == tid:
            raw = verify.read_entry_circuit(d, raw_env)
            if isinstance(raw, str):
                raise RuntimeError(f"{d.name}: {raw}")
            out.append((d.name, raw.decode("ascii")))
    return out


def walk_seconds_per_op(label_bits, n_ops=2000):
    """Seconds per classical gate of the gate-list walk on labels of `label_bits` bits, each a 2^bits-bit value."""
    import block_encoding as be
    m = label_bits
    block, work = list(range(m)), list(range(m, m + 8))
    ops = [("H", q) for q in block] + [("SCOPE", tuple(block[:1]))]
    body = [("CNOT", block[i % m], work[i % 8]) for i in range(n_ops)]
    walk_ops = [(i, op) for i, op in enumerate(ops[:-1] + body + body[::-1] + [("H", q) for q in block])]
    circuit = {"n": m + 10, "block": block, "system": [m + 8], "pg": [], "ops": []}
    w = be.Walk(circuit, [], "auto", {})
    w.K = w.V = m
    w.var = {q: i for i, q in enumerate(block)}
    w.state = {q: "closed" for q in block}
    t0 = time.perf_counter()
    for i, op in walk_ops:
        if op[0] == "H":
            w.hadamard(op[1], f"op {i}")
        else:
            w.classical(op, f"op {i}")
    return (time.perf_counter() - t0) / (2 * n_ops)


def be_row(task, budget):
    import block_encoding as be
    target = verify.block_encoding_target(task)
    timed, per_op = [], 0.0
    for sid, text in be_baselines(task["id"]):
        t0 = time.perf_counter()
        r = be.check_entry(text, task, target)
        seconds = time.perf_counter() - t0
        ops = r["resources"]["operations"]
        timed.append({"baseline": sid, "passed": r["passed"], "seconds": round(seconds, 2), "operations": ops,
                      "form": r["entry_form"]})
        per_op = max(per_op, seconds / ops)
    walk = walk_seconds_per_op(task["max_label_bits"])
    # A gate list holds at most the grammar's MAX_LINES operations, whatever the task's cap; past that, an entry is a
    # recipe, checked at the baselines' rate. (On the chains the cap is MAX_LINES, so this is the slower rate there.)
    lines = min(task["max_operations"], be.MAX_LINES)
    worst_list = walk * lines
    seconds = max(per_op * task["max_operations"], worst_list)
    within = int(0.8 * budget / max(per_op, walk)) if walk * lines > 0.8 * budget else int(0.8 * budget / per_op)
    return {"task": task["id"], "baselines": timed, "seconds_per_operation": per_op,
            "walk_seconds_per_operation_at_label_cap": walk, "label_bit_cap": task["max_label_bits"],
            "gate_list_seconds_at_caps": round(worst_list, 1), "draft_operation_cap": task["max_operations"],
            "seconds_at_draft_cap": round(seconds, 1), "operation_cap_within_budget": within,
            "draft_caps_fit": seconds <= budget and all(b["passed"] for b in timed)}


def runner_details(environ=None):
    """Where this run happened, read from the environment GitHub Actions sets."""
    env = os.environ if environ is None else environ
    return {
        "github_actions": env.get("GITHUB_ACTIONS") == "true",
        "runner_environment": env.get("RUNNER_ENVIRONMENT"),
        "runner_os": env.get("RUNNER_OS"),
        "runner_arch": env.get("RUNNER_ARCH"),
        "image_os": env.get("ImageOS"),
        "image_version": env.get("ImageVersion"),
    }


def is_pinned_runner(details):
    """True only on a GitHub-hosted runner of the pinned ubuntu-24.04 image."""
    return (details["github_actions"] and details["runner_environment"] == "github-hosted"
            and details["image_os"] == PINNED_IMAGE_OS)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--budget", type=float, default=60.0)
    ap.add_argument("--monomial-sample", type=int, default=30000)
    ap.add_argument("--dense-sample", type=int, default=300)
    ap.add_argument("--family-budget", type=float, default=480.0,
                    help="seconds for all members of a family together; the pull-request check stops at 600")
    ap.add_argument("--bound-budget", type=float, default=300.0,
                    help="seconds for the bound of a task that is checked by one; the pull-request check stops at 600")
    ap.add_argument("--block-budget", type=float, default=300.0,
                    help="seconds for a block-encoding entry at its task's caps; the pull-request check stops at 600")
    ap.add_argument("--heavy-budget", type=float, default=2400.0,
                    help="seconds for an entry of a task suite.json marks heavy_check (FeMoco), at its caps; CI checks "
                         "such an entry alone, in a step with a limit of 60 minutes (CONTRIBUTING.md, 'Time budget')")
    ap.add_argument("--heavy", choices=("skip", "only", "include"), default="skip",
                    help="the tasks suite.json marks heavy_check: left out (default), alone, or with the rest; "
                         "calibrate-caps.yml measures them in runs of their own")
    ap.add_argument("--only", default="", help="measure only the tasks and members whose id contains this text")
    ap.add_argument("--out", help="write the measurements as JSON")
    args = ap.parse_args(argv)

    suite = verify.load_suite()
    heavy = verify.heavy_task_ids(suite)
    rows, totals, bound_rows, be_rows = [], {}, [], []
    light = args.heavy != "only"
    per_letter, per_mixture = (mixture_costs() if light and any(t.get("mixtures") for t in suite["tasks"])
                               else (0.0, 0.0))
    blocks = block_rate() if light and any(t.get("check") == "bound" for t in suite["tasks"]) else None
    families = {m["task_id"]: f["id"] for f in suite.get("families", []) for m in f["members"]}
    for tid in [*(t["id"] for t in suite["tasks"]), *families]:
        if args.only not in tid or (args.heavy == "skip" and tid in heavy) or (args.heavy == "only" and tid not in heavy):
            continue
        task, _ = verify.load_task(tid)
        if task.get("track") == verify.ARITHMETIC_TRACK:
            # An arithmetic task is checked exhaustively over its inputs (verify/arithmetic.py), with no unitary to
            # build and no time to evolve: none of the rates below applies, so it is left out rather than crash.
            print(f"{tid}: arithmetic task, checked exhaustively; not calibrated here", flush=True)
            continue
        if task.get("track") == verify.BLOCK_ENCODING_TRACK:
            budget = args.heavy_budget if tid in heavy else args.block_budget
            row = {**be_row(task, budget), "budget_seconds": budget}
            be_rows.append(row)
            print(f"{tid}: {row['seconds_per_operation'] * 1e6:.2f} us per operation on its baselines, "
                  f"{row['walk_seconds_per_operation_at_label_cap'] * 1e6:.1f} us per walked gate at "
                  f"{row['label_bit_cap']} label bits | {row['seconds_at_draft_cap']} s at the operation cap "
                  f"{row['draft_operation_cap']} | cap within {budget:g} s with 20% to spare: "
                  f"{row['operation_cap_within_budget']} ({'fits' if row['draft_caps_fit'] else 'DOES NOT FIT'})",
                  flush=True)
            continue
        if task.get("check") == "bound":
            seconds, units = bound_seconds(task)
            # The mixtures' letters, at most one a byte of the largest file, each read twice (matrix, then delta).
            extra = 3 * per_letter * verify.MAX_CIRCUIT_BYTES if task.get("mixtures") else 0.0
            rate = expansion_rate = units / seconds
            patch = patch_rate(task)
            if patch:
                # The cap counts the windows' units with the expansion's: a cap's worth at the slower of the two rates.
                rate = min(expansion_rate, patch[1] / patch[0])
                seconds = max(seconds, task["max_work"] / rate)
            # And the blocks' units: an entry may spend its work on blocks instead.
            rate = min(rate, blocks[1] / blocks[0])
            seconds = max(seconds, task["max_work"] / rate)
            fits = int(0.8 * (args.bound_budget - extra) * rate)
            bound_rows.append({"task": tid, "draft_work_cap": task["max_work"], "work_done": units,
                               "seconds_at_draft_cap": round(seconds + extra, 1),
                               **({"mixture_seconds_at_size_cap": round(extra, 1)} if task.get("mixtures") else {}),
                               "work_units_per_second": round(rate),
                               **({"expansion_units_per_second": round(expansion_rate),
                                   "patch_units_per_second": round(patch[1] / patch[0]),
                                   "patch_seconds_measured": round(patch[0], 1)} if patch else {}),
                               "block_units_per_second": round(blocks[1] / blocks[0]),
                               "work_cap_within_budget": fits,
                               "draft_work_cap_fits": seconds + extra <= args.bound_budget})
            seconds += extra
            print(f"{tid}: bound stopped at {units} units of work | {rate:.0f} units/s"
                  f"{f' (expansion {expansion_rate:.0f}, windows {patch[1] / patch[0]:.0f})' if patch else ''}"
                  f" (blocks {blocks[1] / blocks[0]:.0f}) | "
                  f"{seconds:.1f} s at the cap | cap within {args.bound_budget:g} s, with 20% to spare: {fits} "
                  f"(draft {task['max_work']}: {'fits' if seconds <= args.bound_budget else 'DOES NOT FIT'})", flush=True)
            continue
        t_target = time.perf_counter()
        U = verify.target_unitary(task)
        # A driven task's target is integrated in time (verify/time_ordered.py), once per verification: that counts.
        t_target = time.perf_counter() - t_target if task.get("target") == "time-ordered" else 0.0
        caps = task["max_dense_ops"]
        # One dense-op cap is measured at full width; a list has one cap per ancilla count.
        widths = [(task["max_ancillas"], caps)] if isinstance(caps, int) else list(enumerate(caps))
        worst = 0.0
        entries = entry_dense_ops(task["id"])
        for n_anc, draft in widths:
            n = task["target_qubits"] + n_anc
            t_base = _error_seconds(task, U, n) + t_target
            t_mono, c_mono = _sim_seconds(n, task["target_qubits"], monomial_stream(task, n, args.monomial_sample))
            assert c_mono["dense_ops"] == 0
            t_dense, c_dense = _sim_seconds(n, task["target_qubits"], dense_stream(task, n, args.dense_sample))
            assert c_dense["dense_ops"] == args.dense_sample

            per_mono = t_mono / args.monomial_sample
            per_dense = max(t_dense - 2 * args.dense_sample * per_mono, 0.0) / args.dense_sample
            spare = args.budget - t_base
            gate_cap_alone = gate_cap_without_dense_cap(spare, per_dense, per_mono, n)
            # A mixture's letters each count towards the gate cap, and each mixture sits in a dense op.
            mix_letter, mix_each = (3 * per_letter, per_mixture) if task.get("mixtures") else (0.0, 0.0)
            dense_cap = int((spare - task["max_gates"] * (per_mono + mix_letter)) / (per_dense + mix_each))
            seconds = t_base + task["max_gates"] * (per_mono + mix_letter) + draft * (per_dense + mix_each)
            worst = max(worst, seconds)
            # One cap for every width is held by an entry at any width; a list's cap only by one at its own.
            largest = (max(entries.values(), default=0) if isinstance(caps, int) else entries.get(n, 0))
            rows.append({
                "task": task["id"], "family": families.get(tid), "ancillas": n_anc, "total_qubits": n,
                "error_computation_worst_s": round(t_base, 3),
                "per_monomial_gate_us": round(per_mono * 1e6, 2),
                "per_dense_op_ms": round(per_dense * 1e3, 3),
                "draft_gate_cap": task["max_gates"],
                "gate_cap_without_dense_cap": gate_cap_alone,
                "dense_op_cap_with_draft_gate_cap": dense_cap,
                "draft_dense_op_cap": draft,
                "draft_dense_op_cap_fits": draft <= dense_cap,
                "largest_entry_dense_ops": largest,
                "draft_dense_op_cap_held": draft > dense_cap and draft <= held_at(largest),
                **({"per_mixture_letter_us": round(3 * per_letter * 1e6, 3), "per_mixture_ms": round(per_mixture * 1e3, 3)}
                   if task.get("mixtures") else {}),
                "worst_case_s_at_draft_caps": round(seconds, 1),
            })
            print(f"{task['id']}: {n} qubits | error computation (worst) {t_base:.2f} s | "
                  f"{per_mono * 1e6:.1f} us/monomial gate | {per_dense * 1e3:.2f} ms/dense op | "
                  f"gate cap alone {gate_cap_alone} | dense-op cap with {task['max_gates']} gates: {dense_cap} "
                  f"(draft {draft}: {'fits' if draft <= dense_cap else 'DOES NOT FIT'})",
                  flush=True)
        if tid in families:
            totals[families[tid]] = totals.get(families[tid], 0.0) + worst
    for fid, total in totals.items():
        print(f"{fid}: {total:.0f} s in the worst case for all measured members, "
              f"{'within' if total <= args.family_budget else 'OVER'} the {args.family_budget:g} s family budget", flush=True)
    runner = runner_details()
    if args.out:
        pathlib.Path(args.out).write_text(json.dumps({
            "budget_seconds": args.budget,
            "machine": platform.machine(), "processor": platform.processor(),
            "python": platform.python_version(), "cpu_model": cpu_model(), "pinned_runner": is_pinned_runner(runner),
            "runner": runner, "family_budget_seconds": args.family_budget, "family_worst_case_s": totals,
            "bound_budget_seconds": args.bound_budget, "bound_rows": bound_rows,
            "block_budget_seconds": args.block_budget, "heavy_budget_seconds": args.heavy_budget, "heavy": args.heavy, "block_rows": be_rows,
            "rows": rows}, indent=1) + "\n")
    for r in rows:
        if r["draft_dense_op_cap_held"]:
            print(f"::warning::{r['task']} ({r['ancillas']} ancillas): draft dense-op cap {r['draft_dense_op_cap']} "
                  f"is over the {r['dense_op_cap_with_draft_gate_cap']} that fits the {args.budget:g} s budget, "
                  f"held at a merged entry with {r['largest_entry_dense_ops']} dense ops", flush=True)
    misfits = [r for r in rows if not r["draft_dense_op_cap_fits"] and not r["draft_dense_op_cap_held"]]
    for r in misfits:
        print(f"::error::{r['task']}: draft dense-op cap {r['draft_dense_op_cap']} does not fit the "
              f"{args.budget:g} s budget with the draft gate cap {r['draft_gate_cap']} "
              f"(at most {r['dense_op_cap_with_draft_gate_cap']})", flush=True)
    over = [f for f, total in totals.items() if total > args.family_budget]
    for fid in over:
        print(f"::error::{fid}: the members together take {totals[fid]:.0f} s in the worst case, over the "
              f"{args.family_budget:g} s family budget", flush=True)
    slow = [r for r in bound_rows if not r["draft_work_cap_fits"]]
    for r in slow:
        print(f"::error::{r['task']}: the bound takes {r['seconds_at_draft_cap']} s at the draft work cap "
              f"{r['draft_work_cap']}, over the {args.bound_budget:g} s budget (at most {r['work_cap_within_budget']})",
              flush=True)
    unfit = [r for r in be_rows if not r["draft_caps_fit"]]
    for r in unfit:
        print(f"::error::{r['task']}: {r['seconds_at_draft_cap']} s at the draft operation cap "
              f"{r['draft_operation_cap']}, over the {r['budget_seconds']:g} s budget, or a baseline fails "
              f"(at most {r['operation_cap_within_budget']})", flush=True)
    return 1 if misfits or over or slow or unfit else 0


if __name__ == "__main__":
    sys.exit(main())
