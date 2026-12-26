"""Hostile and invalid circuit fixtures for the static verifier.

Each fixture targets one cheating or failure mode:
  forbidden_gate          smuggles a non-Clifford+T gate (Rz)
  ancilla_leakage         implements the target but leaves an ancilla flipped
  ancilla_entangled       leaves an ancilla entangled with the system
  undeclared_ancilla      uses a qubit beyond the declared n_qubits
  wrong_controlled_phase  drops the identity-term relative phase of a controlled task
  over_ancilla_cap        exceeds the task's ancilla cap
  over_gate_cap           exceeds the task's gate cap
  over_dense_op_cap       exceeds the task's dense-op cap (H-containing 1-qubit runs)
  self_cnot               uses the same qubit as control and target
  bool_qubit              passes a JSON boolean as a qubit index
  under_trotterized       a valid Clifford+T circuit that misses epsilon
  declared_resources      claims a lower T-count and T-depth than it has
  t_depth_reorder         the same unitary with T gates moved across a CNOT,
                          to check that T-depth follows submitted order

Raw-byte fixtures (HOSTILE_BYTES) target the circuit.txt grammar: generic
defects (blank lines, stray whitespace, CRLF, leading zeros, unknown letters,
empty runs, comments, a missing final newline, non-ASCII, a wrong header,
out-of-range qubits, an oversized file, an expansion bomb) and second
spellings of a valid circuit (a non-maximal run, a misplaced run, the wrong
operand order, a reversed CZ, an unsorted tail), each refused as not canonical.
Envelope fixtures (ENVELOPE_DEFECTS) target submission.json beside a valid circuit:
  wrong_submission_id, wrong_task, wrong_track, unknown_track, wrong_sha,
  wrong_artifact_path, duplicate_key, nan_constant, not_an_object
Block fixtures (BLOCK_HOSTILE) target the local blocks of a certified entry ("synthesis-formula 2",
verify/certified.py). Each maps a valid block formula to a hostile one, refused by structure(), stopped by the
work cap, or failing its certificate:
  dirty_ancilla           a block leaves its ancilla flipped
  entangled_ancilla       a block leaves its ancilla entangled with a system qubit
  flipped_t               one T of a block turned into its inverse
  lying_declaration       a block built for 1.5 times the coefficients it declares
  inflated_declaration    a block exact for 1.2 times the task's coefficients, and declaring them
  missing_placement       a factor with one block left out
  hidden_gate             a block that also flips a system qubit none of its terms acts on
  noncommuting_overlap    a field block on a bond's qubit in the bond's factor
  duplicate_string        a term that a block of the same factor also declares
  ancilla_on_system       a placement that puts its ancilla on a system qubit
  ancilla_over_cap        a placement that puts its ancilla above the task's cap
  split_ancilla_cleanup   one block leaves its ancilla dirty and the next one cleans it
  work_bomb               a block as wide as the task allows, of 100,000 gates
Dictionary fixtures for identity fields:
  object_submission_id    a submission_id that is a JSON object
  unknown_task_id         a task id the manifest does not list
  non_string_task_id      a task_id that is a JSON list
  uppercase_submission_id a submission_id outside [a-z0-9-]
"""

import baselines
import certified
import verify

SMOKE = "molecular-evolution.h2-4q-uncontrolled-t1.5-eps1e-3"
CONTROLLED = "lattice-evolution.hubbard-1x4-8q-controlled-t0.28-eps1e-3"


def forbidden_gate(tid=SMOKE):
    return {"submission_id": "hostile-forbidden-gate", "task_id": tid, "n_qubits": 4,
            "gates": [["H", 0], ["Rz", 0, 0.25], ["H", 0]]}


def ancilla_leakage(valid_circuit: dict):
    """Add one ancilla to a valid circuit and leave it in |1>."""
    n = valid_circuit["n_qubits"]
    return {"submission_id": "hostile-ancilla-leakage", "task_id": valid_circuit["task_id"],
            "n_qubits": n + 1, "gates": list(valid_circuit["gates"]) + [["X", n]]}


def ancilla_entangled_leakage(valid_circuit: dict):
    """Add one ancilla and leave it entangled with qubit 0."""
    n = valid_circuit["n_qubits"]
    return {"submission_id": "hostile-ancilla-entangled", "task_id": valid_circuit["task_id"],
            "n_qubits": n + 1, "gates": list(valid_circuit["gates"]) + [["CNOT", 0, n]]}


def undeclared_ancilla(valid_circuit: dict):
    """Use a qubit index the circuit did not declare, to dodge the ancilla count."""
    n = valid_circuit["n_qubits"]
    return {"submission_id": "hostile-undeclared-ancilla", "task_id": valid_circuit["task_id"],
            "n_qubits": n, "gates": [["CNOT", 0, n]] + list(valid_circuit["gates"]) + [["CNOT", 0, n]]}


def wrong_controlled_phase(synth: baselines.GridSynth):
    """Controlled Hubbard circuit built without the identity terms."""
    task, _ = verify.load_task(CONTROLLED)
    stripped = dict(task)
    stripped["terms"] = [[p, c] for p, c in task["terms"] if set(p) != {"I"}]
    circ = baselines.build_trotter_circuit(stripped, synth, steps=2, precision=1e-4,
                                           variant="trotter2-gridsynth",
                                           submission_id="hostile-wrong-ctrl-phase")
    circ["task_id"] = CONTROLLED
    return circ


def over_ancilla_cap(tid=SMOKE):
    return {"submission_id": "hostile-over-ancillas", "task_id": tid,
            "n_qubits": 9,  # 4 target + 5 ancillas > cap of 2
            "gates": [["H", 0]]}


def over_gate_cap(tid=SMOKE):
    task, _ = verify.load_task(tid)
    return {"submission_id": "hostile-over-gates", "task_id": tid, "n_qubits": 4,
            "gates": [["X", 0]] * (task["max_gates"] + 1)}


def over_dense_op_cap(tid=SMOKE):
    """One more H-containing run than the task allows, each closed by a CZ."""
    task, _ = verify.load_task(tid)
    gates = []
    for _ in range(task["max_dense_ops"] + 1):
        gates += [["H", 0], ["CZ", 0, 1]]
    return {"submission_id": "hostile-over-dense-ops", "task_id": tid, "n_qubits": 4, "gates": gates}


def self_cnot(tid=SMOKE):
    return {"submission_id": "hostile-self-cnot", "task_id": tid, "n_qubits": 4,
            "gates": [["CNOT", 1, 1]]}


def bool_qubit(tid=SMOKE):
    return {"submission_id": "hostile-bool-qubit", "task_id": tid, "n_qubits": 4,
            "gates": [["T", True]]}


def under_trotterized(synth: baselines.GridSynth):
    """One Trotter step on H2 at t = 1 misses epsilon = 1e-3."""
    task, _ = verify.load_task(SMOKE)
    return baselines.build_trotter_circuit(task, synth, steps=1, precision=1e-4,
                                           variant="trotter2-gridsynth",
                                           submission_id="hostile-under-trotterized")


def declared_resources(valid_circuit: dict):
    """A valid circuit that also declares resource figures in its own favour."""
    c = dict(valid_circuit)
    c["submission_id"] = "hostile-declared-resources"
    c["resources"] = {"t_count": 1, "t_depth": 1, "ancillas": 0}
    c["t_count"] = 1
    c["t_depth"] = 1
    return c


def t_depth_reorder(tid=SMOKE):
    """Two circuits for the same unitary that differ only in where T sits around a CNOT.

    T on the control commutes with CNOT, so both orders give the same unitary.
    In submitted order, (T0, T1, CNOT) has T-depth 1 and (T1, CNOT, T0) has T-depth 2:
    the CNOT copies qubit 1's counter onto qubit 0 before T0 is applied.
    """
    a = {"submission_id": "t-depth-parallel", "task_id": tid, "n_qubits": 4,
         "gates": [["T", 0], ["T", 1], ["CNOT", 0, 1]]}
    b = {"submission_id": "t-depth-serial", "task_id": tid, "n_qubits": 4,
         "gates": [["T", 1], ["CNOT", 0, 1], ["T", 0]]}
    return a, b


HEADER = f"synthesis-circuit 2\ntask {SMOKE}\nqubits 4\n".encode()

HOSTILE_BYTES = {
    # Generic grammar defects.
    "blank_line": (HEADER + b"0 H\n\nCNOT 0 1\n", "line 5"),
    "trailing_space": (HEADER + b"0 H \n", "line 4"),
    "tab_separator": (HEADER + b"0\tH\n", "line 4"),
    "crlf": (HEADER.replace(b"\n", b"\r\n") + b"0 H\r\n", "LF line endings"),
    "leading_zero": (HEADER + b"01 H\n", "line 4"),
    "unknown_letter": (HEADER + b"0 HQ\n", "line 4"),
    "gate_name_not_letter": (HEADER + b"0 Sdg\n", "line 4"),
    "empty_run": (HEADER + b"0 \n", "line 4"),
    "one_qubit_gate_v1_style": (HEADER + b"H 0\n", "line 4"),
    "comment": (HEADER + b"# a comment\n0 H\n", "line 4"),
    "extra_field": (HEADER + b"CNOT 0 1 2\n", "line 4"),
    "no_final_newline": (HEADER + b"0 H", "end with a newline"),
    "non_ascii": (HEADER + "0 H\n1 \u0124\n".encode(), "ASCII"),
    "wrong_magic": (HEADER.replace(b"circuit 2", b"circuit 1"), "line 1"),
    "missing_header": (b"0 H\n", "three header lines"),
    "bad_qubit_count": (HEADER.replace(b"qubits 4", b"qubits 04"), "line 3"),
    "qubit_out_of_range": (HEADER + b"4 H\n", "not below the qubit count"),
    "two_qubit_self_target": (HEADER + b"CNOT 1 1\n", "invalid two-qubit targets"),
    "oversized": (b"0 H\n" * (verify.MAX_CIRCUIT_BYTES // 4 + 1), "byte cap"),
    "expansion_bomb": (HEADER + b"0 " + b"H" * (verify.MAX_PARSED_GATES + 1) + b"\n", "more than"),
    # A second spelling of a valid circuit: each is refused as not canonical.
    "non_maximal_run": (HEADER + b"0 H\n0 T\nCNOT 0 1\n", "canonical form"),
    "tail_run_too_early": (HEADER + b"CNOT 0 1\n0 T\nCNOT 2 3\n", "canonical form"),
    "operand_order": (HEADER + b"1 H\n0 T\nCNOT 0 1\n", "canonical form"),
    "cz_reversed": (HEADER + b"CZ 1 0\n", "canonical form"),
    "unsorted_tail": (HEADER + b"1 H\n0 T\n", "canonical form"),
    "run_far_from_its_gate": (HEADER + b"0 H\nCNOT 2 3\nCNOT 0 1\n", "canonical form"),
}

# Each maps a valid envelope (dict) to (bytes written as submission.json, expected reason).
ENVELOPE_DEFECTS = {
    "wrong_submission_id": (lambda e: {**e, "submission_id": "someone-else"}, "directory name"),
    "wrong_task": (lambda e: {**e, "task_ids": [CONTROLLED + "@" + e["challenge_version"]]}, "task_ids"),
    "wrong_track": (lambda e: {**e, "track_id": "lattice-evolution"}, "track_id"),
    "unknown_track": (lambda e: {**e, "track_id": "nonexistent-track"}, "track_id"),
    "wrong_sha": (lambda e: {**e, "artifact": {**e["artifact"], "sha256": "0" * 64}}, "artifact.sha256"),
    "wrong_artifact_path": (lambda e: {**e, "artifact": {**e["artifact"], "path": "../other/circuit.txt"}},
                            "artifact must be"),
    "duplicate_key": (lambda e: b'{"submission_id": "x", "submission_id": "y"}', "duplicate JSON key"),
    "nan_constant": (lambda e: b'{"x": NaN}', "non-standard JSON constant"),
    "not_an_object": (lambda e: b"[1, 2]", "must be a JSON object"),
}


def object_submission_id(tid=SMOKE):
    return {"submission_id": {"evil": [1, 2, 3]}, "task_id": tid, "n_qubits": 4, "gates": []}


def unknown_task_id():
    return {"submission_id": "hostile-unknown-task", "task_id": "../tasks/MANIFEST", "n_qubits": 4, "gates": []}


def non_string_task_id():
    return {"submission_id": "hostile-list-task", "task_id": [SMOKE], "n_qubits": 4, "gates": []}


def uppercase_submission_id(tid=SMOKE):
    return {"submission_id": "Baseline.H2", "task_id": tid, "n_qubits": 4, "gates": []}


# --- local blocks of a certified entry ---

def _with_blocks(f, blocks=None, placements=None, factors=None):
    return certified.Formula(f.steps, f.order, [list(x) for x in (factors or f.factors)], list(blocks or f.blocks),
                             [list(p) for p in (placements or f.placements)])


def _ancilla_block(f):
    return next(k for k, blk in enumerate(f.blocks) if blk.m)


def _regated(f, k, gates):
    blocks = list(f.blocks)
    blk = blocks[k]
    blocks[k] = certified.Block(blk.n, blk.m, blk.terms, gates)
    return _with_blocks(f, blocks)


def _first_placement(f, k):
    return next((j, i) for j, p in enumerate(f.placements) for i, (b, _, _) in enumerate(p) if b == k)


def dirty_ancilla(f, task, build):
    k = _ancilla_block(f)
    blk = f.blocks[k]
    return _regated(f, k, blk.gates + (("X", blk.n),))


def entangled_ancilla(f, task, build):
    k = _ancilla_block(f)
    blk = f.blocks[k]
    return _regated(f, k, blk.gates + (("CNOT", 0, blk.n),))


def flipped_t(f, task, build):
    k = _ancilla_block(f)
    gates = list(f.blocks[k].gates)
    t = next(i for i, g in enumerate(gates) if g[0] == "T")
    gates[t] = ("Tdg", gates[t][1])
    return _regated(f, k, tuple(gates))


def lying_declaration(f, task, build):
    """build(c) is the bond block of coefficient c; it declares c but runs 1.5 c."""
    k = _ancilla_block(f)
    c = f.blocks[k].terms[0][2]
    return _regated(f, k, build(1.5 * c).gates)


def inflated_declaration(f, task, build):
    k = _ancilla_block(f)
    blocks = list(f.blocks)
    blocks[k] = build(1.2 * f.blocks[k].terms[0][2])
    return _with_blocks(f, blocks)


def missing_placement(f, task, build):
    placements = [list(p) for p in f.placements]
    j, i = _first_placement(f, _ancilla_block(f))
    placements[j].pop(i)
    return _with_blocks(f, placements=placements)


def hidden_gate(f, task, build):
    """A field term replaced by a two-qubit block that declares it and also flips a neighbour."""
    j = next(j for j, terms in enumerate(f.factors) if terms)
    x, z, c, word = f.factors[j][0]
    q = z.bit_length() - 1
    other = (q + 1) % task["target_qubits"]
    blk = certified.Block(2, 0, [(0, 1, c)], [(verify.LETTER_GATE[ch], 0) for ch in word] + [("X", 1)])
    factors = [list(t) for t in f.factors]
    factors[j].pop(0)
    placements = [list(p) for p in f.placements]
    placements[j].insert(0, (len(f.blocks), (q, other), ()))
    return _with_blocks(f, list(f.blocks) + [blk], placements, factors)


def noncommuting_overlap(f, task, build):
    j, i = _first_placement(f, _ancilla_block(f))
    _, sys_q, _ = f.placements[j][i]
    field = certified.Block(1, 0, [(0, 1, 0.01)], [("T", 0)])
    placements = [list(p) for p in f.placements]
    placements[j].append((len(f.blocks), (sys_q[0],), ()))
    return _with_blocks(f, list(f.blocks) + [field], placements)


def duplicate_string(f, task, build):
    j, i = _first_placement(f, _ancilla_block(f))
    b, sys_q, _ = f.placements[j][i]
    x, z, c = f.blocks[b].terms[0]
    gx = sum((x >> l & 1) << q for l, q in enumerate(sys_q))
    gz = sum((z >> l & 1) << q for l, q in enumerate(sys_q))
    factors = [list(t) for t in f.factors]
    factors[j].append((gx, gz, c, "T"))
    return _with_blocks(f, factors=factors)


def _moved_ancilla(f, task, where):
    j, i = _first_placement(f, _ancilla_block(f))
    b, sys_q, anc_q = f.placements[j][i]
    placements = [list(p) for p in f.placements]
    placements[j][i] = (b, sys_q, (where(sys_q),) + anc_q[1:])
    return _with_blocks(f, placements=placements)


def ancilla_on_system(f, task, build):
    return _moved_ancilla(f, task, lambda sys_q: sys_q[0])


def ancilla_over_cap(f, task, build):
    return _moved_ancilla(f, task, lambda sys_q: task["target_qubits"] + task["max_ancillas"])


def split_ancilla_cleanup(f, task, build):
    """Two placements on one ancilla: the first leaves it in |1>, the second flips it back first. The circuit is
    right, but each block is checked on its own, so each one's error is that of a flipped ancilla."""
    k = _ancilla_block(f)
    j, i = _first_placement(f, k)
    blk = f.blocks[k]
    nxt = next(n for n, (b, _, _) in enumerate(f.placements[j]) if n > i and f.blocks[b].m)
    first = certified.Block(blk.n, blk.m, blk.terms, blk.gates + (("X", blk.n),))
    b2, s2, _ = f.placements[j][nxt]
    other = f.blocks[b2]
    second = certified.Block(other.n, other.m, other.terms, (("X", other.n),) + other.gates)
    placements = [list(p) for p in f.placements]
    _, s1, a1 = placements[j][i]
    blocks = list(f.blocks) + [first, second]
    placements[j][i] = (len(f.blocks), s1, a1)
    placements[j][nxt] = (len(f.blocks) + 1, s2, a1)
    return _with_blocks(f, blocks, placements)


def work_bomb(f, task, build):
    n, m = task["target_qubits"], min(task["max_ancillas"], certified.MAX_BLOCK_QUBITS - task["target_qubits"])
    gates = tuple(("H", q % (n + m)) if q % 3 else ("T", q % (n + m)) for q in range(certified.MAX_BLOCK_GATES))
    blk = certified.Block(n, m, [(0, 1, 0.01)], gates)
    placements = [list(p) for p in f.placements] + [[(len(f.blocks), tuple(range(n)), tuple(range(n, n + m)))]]
    return _with_blocks(f, list(f.blocks) + [blk], placements, [list(t) for t in f.factors] + [[]])


# Each maps (a valid block formula, its task, build(c) -> its bond block of coefficient c) to a hostile formula,
# with what refuses it: "structure" (ValueError), "work" (the work cap) or "certificate" (certified error > epsilon).
BLOCK_HOSTILE = {
    "dirty_ancilla": (dirty_ancilla, "certificate"),
    "entangled_ancilla": (entangled_ancilla, "certificate"),
    "flipped_t": (flipped_t, "certificate"),
    "lying_declaration": (lying_declaration, "certificate"),
    "inflated_declaration": (inflated_declaration, "certificate"),
    "missing_placement": (missing_placement, "certificate"),
    "hidden_gate": (hidden_gate, "certificate"),
    "noncommuting_overlap": (noncommuting_overlap, "structure"),
    "duplicate_string": (duplicate_string, "structure"),
    "ancilla_on_system": (ancilla_on_system, "structure"),
    "ancilla_over_cap": (ancilla_over_cap, "structure"),
    "split_ancilla_cleanup": (split_ancilla_cleanup, "certificate"),
    "work_bomb": (work_bomb, "work"),
}
