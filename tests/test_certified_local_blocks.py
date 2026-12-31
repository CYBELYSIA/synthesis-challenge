"""Local blocks in verify/certified.py ("synthesis-formula 2", issue 340), against the trusted functions.

The file has one spelling; structure() refuses what the format does not allow before any work; the dense block
check of verify/local_blocks.py is a proven upper bound that is tight to rounding, also near 1e-9, where the Gram form
of the dense verifier's phase search loses digits; the certificate bounds the exact error of the whole assembled
circuit, ancillas included; the work is counted before anything is computed; and a formula without blocks is
judged exactly as before.
"""

import math
import pathlib
import random
import sys

import mpmath
import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spikes"))
import baselines as b  # noqa: E402
import certified  # noqa: E402
import certified_blocks as cb  # noqa: E402
import hostile  # noqa: E402
import local_blocks  # noqa: E402
import verify  # noqa: E402

SYNTH = b.GridSynth()


def small(model, ancillas=3, eps=0.05):
    task = cb.heisenberg_task(6, 0.4, eps=eps) if model == "heisenberg" else cb.hubbard_task(6, 0.97, eps=eps)
    task.update(max_ancillas=ancillas, check="bound", track="lattice-evolution", role="headline")
    return task


def spike_entry(model, steps=2, precision=1e-4, ancillas=None, order=4):
    task = small(model)
    e = cb.build(task, SYNTH, order=order, grouping=b.CERTIFIED_GROUPING[task["model"]], middle=2, steps=steps,
                 precision=precision, ancillas=ancillas)
    return task, e


def formula_of(model, **kw):
    task, e = spike_entry(model, **kw)
    f = cb.to_formula(e)
    text = certified.dumps(task["id"], f)
    return task, e, certified.parse(text, "test")["formula"], text


def bond_block(c=0.0123, precision=1e-9):
    return certified.Block(*_spike_to_block(cb.heisenberg_bond_block({"XX": c, "YY": c, "ZZ": c}, SYNTH, precision)))


def _spike_to_block(blk):
    terms = sorted((*cb.local_masks(p), c) for p, c in blk.terms)
    return blk.n, blk.m, terms, blk.gates


# --- the format ---

@pytest.mark.parametrize("model", ["heisenberg", "hubbard"])
def test_a_block_formula_has_one_spelling(model):
    task, _, f, text = formula_of(model)
    assert text.startswith(certified.MAGIC_BLOCKS + "\n")
    assert certified.dumps(task["id"], f) == text
    assert f.has_blocks() and any(p for p in f.placements)
    lines = text.split("\n")
    first_place = next(i for i, line in enumerate(lines) if line.startswith("place "))
    block_line = next(i for i, line in enumerate(lines) if line.startswith("block "))
    second_spellings = {
        "a coefficient not in its shortest form": text.replace(lines[block_line + 1],
                                                               lines[block_line + 1] + "0", 1),
        "a block's terms out of order": _swap_block_terms(lines),
        "a placement before a term": _place_before_term(lines),
        "a block placed out of the order of its definition": _swap_first_blocks(text, f, task),
        "a trailing space": text.replace(lines[first_place], lines[first_place] + " ", 1),
    }
    for what, bad in second_spellings.items():
        if bad is None:
            continue
        with pytest.raises(ValueError):
            certified.parse(bad, what)


def _swap_block_terms(lines):
    for i, line in enumerate(lines):
        if line.startswith("term ") and lines[i + 1].startswith("term "):
            out = list(lines)
            out[i], out[i + 1] = out[i + 1], out[i]
            return "\n".join(out)
    return None


def _place_before_term(lines):
    for i, line in enumerate(lines):
        if line.startswith("place ") and i + 1 < len(lines) and lines[i + 1] and lines[i + 1][0] in "XYZ":
            out = list(lines)
            out[i], out[i + 1] = out[i + 1], out[i]
            return "\n".join(out)
    for i, line in enumerate(lines):
        if line == "factor" and lines[i + 1][:1] in "XYZ" and lines[i + 2].startswith("place "):
            out = list(lines)
            out[i + 1], out[i + 2] = out[i + 2], out[i + 1]
            return "\n".join(out)
    return None


def _swap_first_blocks(text, f, task):
    if len(f.blocks) < 2:
        return None
    blocks = [f.blocks[1], f.blocks[0]] + f.blocks[2:]
    placements = [[(1 - k if k < 2 else k, s, a) for k, s, a in p] for p in f.placements]
    g = certified.Formula(f.steps, f.order, f.factors, blocks, placements)
    return certified.dumps(task["id"], g)


def test_what_the_grammar_refuses():
    task, _, f, text = formula_of("heisenberg")
    lines = text.split("\n")
    g = next(i for i, line in enumerate(lines) if line.startswith("gates "))
    j = next(i for i, line in enumerate(lines) if line.startswith("block "))
    n = int(lines[j].split()[1])
    k = next(i for i in range(j + 1, len(lines)) if lines[i].startswith(("block ", "factor")))

    def edit(at, line):
        out = list(lines)
        out[at] = line
        return "\n".join(out)
    cases = {
        "a gate outside the block": edit(g, lines[g] + " H:9"),
        "a CNOT on one qubit": edit(g, lines[g] + " CNOT:1:1"),
        "a gate not in the set": edit(g, lines[g] + " RZ:0"),
        "two spaces": edit(g, lines[g].replace(" ", "  ", 1)),
        "a block too wide": edit(j, "block 6 5"),
        "a term on an ancilla": edit(j + 1, f"term Z{n} 0.5"),
        "an unused block": "\n".join(lines[:j] + ["block 1 0", "term Z0 0.25", "gates T:0"] + lines[j:]),
        "a block twice": "\n".join(lines[:k] + lines[j:k] + lines[k:]),
        "version 1 with blocks": text.replace(certified.MAGIC_BLOCKS, certified.MAGIC, 1),
        "version 2 without blocks": certified.dumps(task["id"], certified.Formula(
            f.steps, f.order, [[(0, 1, 0.5, "T")]])).replace(certified.MAGIC, certified.MAGIC_BLOCKS, 1),
        "a placement of a block not defined": text[:-1] + f"\nplace {len(f.blocks)} 0 -\n",
    }
    for what, bad in cases.items():
        with pytest.raises(ValueError):
            certified.parse(bad, what)


def test_a_formula_without_blocks_is_judged_as_before():
    task = small("heisenberg")
    f = b.certified_formula(task, SYNTH, order=4, grouping=b.CERTIFIED_GROUPING[task["model"]], middle=2, steps=2,
                            precision=1e-4)
    text = certified.dumps(task["id"], f)
    assert text.startswith(certified.MAGIC + "\n")
    g = certified.parse(text, "v1")["formula"]
    assert not g.has_blocks() and g.placements == [[] for _ in g.factors]
    cert = certified.certify(g, task)
    assert set(cert) == {"formula_bound", "word_error", "certified_error", "work"}
    res = certified.resources(g, 6)
    assert res["ancillas"] == 0 and res["logical_qubits"] == 6 and "placements" not in res


# --- structure ---

def _structure_error(task, f):
    try:
        certified.structure(f, task)
    except ValueError as e:
        return str(e)
    return None


def test_what_the_structure_check_refuses():
    task, _, f, _ = formula_of("heisenberg")
    assert _structure_error(task, f) is None
    k = next(i for i, p in enumerate(f.placements) if any(f.blocks[b].m for b, _, _ in p))
    i = next(i for i, (b, _, _) in enumerate(f.placements[k]) if f.blocks[b].m)
    blk, sys_q, anc_q = f.placements[k][i]

    def with_placement(p, extra=None):
        g = certified.Formula(f.steps, f.order, [list(x) for x in f.factors], f.blocks,
                              [list(x) for x in f.placements])
        g.placements[k][i] = p
        if extra:
            g.placements[k].append(extra)
        return g
    cases = {
        "an ancilla on a system qubit": with_placement((blk, sys_q, (sys_q[0],))),
        "an ancilla above the cap": with_placement((blk, sys_q, (6 + task["max_ancillas"],))),
        "two qubits of the block on one": with_placement((blk, (sys_q[0], sys_q[0]), anc_q)),
        "a system qubit above the task": with_placement((blk, (sys_q[0], 6), anc_q)),
        "too few ancillas": with_placement((blk, sys_q, ())),
        # The same bond placed again on qubits that share one: the strings repeat or fail to commute.
        "an overlapping placement": with_placement((blk, sys_q, anc_q), (blk, (sys_q[1], (sys_q[1] + 1) % 6), anc_q)),
    }
    for what, g in cases.items():
        assert _structure_error(task, g), what
    no_ancillas = dict(task, max_ancillas=0)
    assert "allows" in _structure_error(no_ancillas, f)
    capped = dict(task, max_terms=f.declared_terms() - 1)
    assert "declared terms" in _structure_error(capped, f)


def test_placements_that_share_a_qubit_must_commute_and_a_string_appears_once():
    task = small("heisenberg")
    bond = bond_block()
    z = certified.Block(1, 0, [(0, 1, 0.01)], [("T", 0)])
    x = certified.Block(1, 0, [(1, 0, 0.01)], [("H", 0), ("T", 0), ("H", 0)])
    zz = certified.Block(2, 0, [(0, 3, 0.02)], [("CNOT", 0, 1), ("T", 1), ("CNOT", 0, 1)])

    def f(blocks, placed, terms=()):
        return certified.Formula(1, 4, [list(terms)], blocks, [placed])
    # A bond and a Z field on one of its qubits do not commute: refused. A ZZ on a qubit next to it commutes with ZZ
    # but not with XX and YY: refused. Disjoint placements, or a field on another qubit, pass.
    assert "does not commute" in _structure_error(task, f([bond, z], [(0, (0, 1), (6,)), (1, (1,), ())]))
    assert "does not commute" in _structure_error(task, f([bond, zz], [(0, (0, 1), (6,)), (1, (1, 2), ())]))
    assert _structure_error(task, f([bond, z], [(0, (0, 1), (6,)), (1, (2,), ())])) is None
    # Two Z on one qubit commute, but the string would be in the factor twice.
    assert "twice" in _structure_error(task, f([z], [(0, (3,), ())], terms=[(0, 1 << 3, 0.5, "T")]))
    # A term line that does not commute with a placement on its qubit.
    assert "does not commute" in _structure_error(task, f([x], [(0, (3,), ())], terms=[(0, 1 << 3, 0.5, "T")]))
    # The strings of one block need not commute.
    assert _structure_error(task, f([bond], [(0, (2, 3), (6,))])) is None
    # A block's declared coefficients are capped.
    big = certified.Block(1, 0, [(0, 1, certified.MAX_BLOCK_NORM * 2)], [("T", 0)])
    assert "add up" in _structure_error(task, f([big], [(0, (0,), ())]))


# --- the dense check ---

def _mp_matrix(blk):
    """The block's clean-ancilla isometry S and e^{-i H_b} in 40-digit arithmetic, qubit q on bit q."""
    mpmath.mp.dps = 40
    w, n = blk.n + blk.m, blk.n
    K, N = 1 << w, 1 << n
    S = mpmath.zeros(K, N)
    for j in range(N):
        S[j, j] = 1
    r = mpmath.sqrt(mpmath.mpf(1) / 2)
    t = mpmath.exp(1j * mpmath.pi / 4)
    for g in blk.gates:
        new = mpmath.zeros(K, N)
        for row in range(K):
            for col in range(N):
                a = S[row, col]
                if a == 0:
                    continue
                q = g[1]
                bit = row >> q & 1
                name = g[0]
                if name == "H":
                    new[row & ~(1 << q), col] += r * a
                    new[row | (1 << q), col] += (r if not bit else -r) * a
                    continue
                target, f = row, 1
                if name == "X":
                    target = row ^ (1 << q)
                elif name == "Y":
                    target, f = row ^ (1 << q), (1j if not bit else -1j)
                elif name == "Z":
                    f = -1 if bit else 1
                elif name == "S":
                    f = 1j if bit else 1
                elif name == "Sdg":
                    f = -1j if bit else 1
                elif name == "T":
                    f = t if bit else 1
                elif name == "Tdg":
                    f = mpmath.conj(t) if bit else 1
                elif name == "CNOT":
                    target = row ^ ((row >> q & 1) << g[2])
                elif name == "CZ":
                    f = -1 if (row >> q & 1) and (row >> g[2] & 1) else 1
                new[target, col] += f * a
        S = new
    H = mpmath.zeros(N, N)
    for x, z, c in blk.terms:
        for j in range(N):
            sign = -1 if bin(z & j).count("1") % 2 else 1
            H[j ^ x, j] += c * (1j ** bin(x & z).count("1")) * sign
    V = mpmath.expm(-1j * H)
    return S, V


def _mp_distance(blk):
    """min over the phase of ||S - e^{i phi} [V; 0]||_2, to many digits, by a golden-section search."""
    S, V = _mp_matrix(blk)
    K, N = S.rows, S.cols

    def err(phi):
        D = S.copy()
        e = mpmath.exp(1j * phi)
        for i in range(N):
            for j in range(N):
                D[i, j] -= e * V[i, j]
        G = D.H * D
        return mpmath.sqrt(max(abs(v) for v in mpmath.eigh(G, eigvals_only=True)))
    tr = sum(mpmath.conj(V[i, j]) * S[i, j] for i in range(N) for j in range(N))
    best, phi0 = min((err(p), p) for p in [mpmath.arg(tr)] + [2 * mpmath.pi * i / 64 for i in range(64)])
    width = min(3 * best, 2 * mpmath.pi / 64) + mpmath.mpf("1e-12")
    lo, hi = phi0 - width, phi0 + width
    k = (mpmath.sqrt(5) - 1) / 2
    a, b2 = hi - k * (hi - lo), lo + k * (hi - lo)
    fa, fb = err(a), err(b2)
    for _ in range(60):
        if fa < fb:
            hi, b2, fb = b2, a, fa
            a = hi - k * (hi - lo)
            fa = err(a)
        else:
            lo, a, fa = a, b2, fb
            b2 = lo + k * (hi - lo)
            fb = err(b2)
    return float(min(fa, fb, best))


def _random_block(rng, n, m, gates, terms, scale):
    w = n + m
    gs = []
    for _ in range(gates):
        r = rng.random()
        if r < 0.3:
            gs.append((rng.choice(["T", "Tdg"]), rng.randrange(w)))
        elif r < 0.5:
            gs.append(("H", rng.randrange(w)))
        elif r < 0.7 and w > 1:
            a, c = rng.sample(range(w), 2)
            gs.append((rng.choice(["CNOT", "CZ"]), a, c))
        else:
            gs.append((rng.choice(["S", "Sdg", "X", "Y", "Z"]), rng.randrange(w)))
    keys = set()
    while len(keys) < terms:
        x, z = rng.randrange(1 << n), rng.randrange(1 << n)
        if x | z:
            keys.add((x, z))
    return certified.Block(n, m, [(x, z, rng.uniform(-scale, scale)) for x, z in sorted(keys)], gs)


CASES = {
    "a one-qubit word at 1e-9": lambda: certified.Block(1, 0, [(0, 1, 0.0123)],
                                                        [(verify.LETTER_GATE[ch], 0) for ch in
                                                         "".join(verify.GATE_LETTER[g] for g in
                                                                 SYNTH.synthesize_rz(2 * 0.0123, 1e-9))]),
    "a bond on its AND at 1e-9": lambda: bond_block(0.0123, 1e-9),
    "a bond on its AND at 1e-3": lambda: bond_block(-0.21, 1e-3),
    "a random circuit far from its terms": lambda: _random_block(random.Random(3), 2, 1, 40, 3, 0.5),
    "a random circuit with two ancillas": lambda: _random_block(random.Random(5), 1, 2, 30, 2, 0.3),
}


@pytest.mark.parametrize("name", list(CASES))
def test_the_block_error_is_a_proven_bound_and_tight(name):
    blk = CASES[name]()
    with certified._OneThread():
        got = local_blocks.block_error(np, blk)
    exact = _mp_distance(blk)
    # The allowance for rounding is a few 1e-13 for a few hundred H and T gates, like word_slack for a word.
    assert exact <= got <= exact * (1 + 1e-6) + 1e-12, (exact, got)


def test_a_one_term_block_has_its_word_error():
    for c, precision in ((0.0123, 1e-9), (-0.3, 1e-5), (0.7, 1e-2)):
        word = "".join(verify.GATE_LETTER[g] for g in SYNTH.synthesize_rz(2 * c, precision))
        blk = certified.Block(1, 0, [(0, 1, c)], [(verify.LETTER_GATE[ch], 0) for ch in word])
        with certified._OneThread():
            got = local_blocks.block_error(np, blk)
        assert abs(got - certified.word_error(word, c)) <= 1e-12 + 1e-9 * got


def test_a_dirty_or_entangled_ancilla_costs_the_leak():
    blk = bond_block(0.05, 1e-6)
    flipped = certified.Block(blk.n, blk.m, blk.terms, blk.gates + (("X", 2),))
    entangled = certified.Block(blk.n, blk.m, blk.terms, blk.gates + (("CNOT", 0, 2),))
    with certified._OneThread():
        assert local_blocks.block_error(np, flipped) >= 1.0
        assert local_blocks.block_error(np, entangled) >= 0.7
    # A gate on a system qubit that no declared term acts on is an error too.
    lone = certified.Block(2, 0, [(0, 1, 0.01)], [("T", 0), ("X", 1)])
    with certified._OneThread():
        assert local_blocks.block_error(np, lone) >= 1.0


def test_the_simulation_is_the_verifiers():
    rng = random.Random(11)
    for n, m in ((1, 1), (2, 1), (3, 0), (2, 2)):
        blk = _random_block(rng, n, m, 60, 2, 0.2)
        re, im, _ = local_blocks.simulate(np, n, m, blk.gates)
        # verify.simulate_isometry numbers qubit 0 as the most significant bit; this module as the least.
        w = n + m
        rev = lambda j, bits: int(format(j, f"0{bits}b")[::-1], 2)  # noqa: E731
        S, idx, _ = verify.simulate_isometry(w, n, [(g[0], tuple(g[1:])) for g in blk.gates])
        mine = re + 1j * im
        ref = np.zeros_like(mine)
        for row in range(1 << w):
            for col in range(1 << n):
                ref[rev(row, w), rev(col, n)] = S[row, col]
        assert np.max(np.abs(mine - ref)) < 1e-12


def test_the_figures_of_a_block_are_the_verifiers():
    rng = random.Random(2)
    for n, m in ((1, 0), (2, 1), (4, 1), (3, 3)):
        blk = _random_block(rng, n, m, 200, 1, 0.1)
        want = verify.count_resources(n + m, m, [(g[0], tuple(g[1:])) for g in blk.gates])
        assert certified.block_figures(blk) == (want["t_count"], want["t_depth"])


def test_the_exponential_phases_are_exact_to_rounding():
    mpmath.mp.dps = 40
    for lam in (0.0, 1e-300, 0.37, -2.5, 63.9, math.pi, -math.pi / 2):
        got = local_blocks.unit_phase(lam)
        want = mpmath.exp(-1j * mpmath.mpf(lam))
        assert abs(got.real - float(want.real)) <= 2 ** -53 * abs(float(want.real)) + 1e-300
        assert abs(got.imag - float(want.imag)) <= 2 ** -53 * abs(float(want.imag)) + 1e-300


# --- the certificate ---

@pytest.mark.parametrize("model", ["heisenberg", "hubbard"])
@pytest.mark.parametrize("ancillas", [None, 1])
def test_the_certificate_bounds_the_exact_error_of_the_whole_circuit(model, ancillas):
    task, e, f, _ = formula_of(model, ancillas=ancillas, order=b.BM4, precision=1e-3)
    cert = certified.certify(f, task)
    exact = cb.exact_error(e, task)
    assert cert["certified_error"] >= exact
    assert cert["certified_error"] == pytest.approx(cb.certify(e, task)["certified_error"], rel=1e-6)
    res = certified.resources(f, 6)
    spike = cb.resources(e)
    assert (res["t_count"], res["t_depth"]) == (spike["t_count"], spike["t_depth"])
    assert res["ancillas"] == (cb.structure(e, task, 10 ** 6))


def test_blocks_lower_the_t_count_against_words_with_the_same_factors():
    task = small("heisenberg")
    grouping = b.CERTIFIED_GROUPING[task["model"]]
    plain = b.certified_formula(task, SYNTH, order=4, grouping=grouping, middle=2, steps=2, precision=1e-4)
    _, _, blocks, _ = formula_of("heisenberg", precision=1e-4)
    a, c = certified.certify(plain, task), certified.certify(blocks, task)
    # The same factors, their strings in another order, so the sums round differently.
    assert c["formula_bound"] == pytest.approx(a["formula_bound"], rel=1e-12)
    assert certified.resources(blocks, 6)["t_count"] < certified.resources(plain, 6)["t_count"]


def test_a_wrong_block_fails_the_certificate():
    task, e, f, _ = formula_of("heisenberg", precision=1e-4)
    good = certified.certify(f, task)["certified_error"]
    k = next(k for k, blk in enumerate(f.blocks) if blk.m)
    blk = f.blocks[k]
    t = next(i for i, g in enumerate(blk.gates) if g[0] == "T")
    gates = list(blk.gates)
    gates[t] = ("Tdg", gates[t][1])
    blocks = list(f.blocks)
    blocks[k] = certified.Block(blk.n, blk.m, blk.terms, gates)
    bad = certified.Formula(f.steps, f.order, f.factors, blocks, f.placements)
    assert certified.certify(bad, task)["certified_error"] > good + 0.01


def test_declared_terms_that_do_not_add_up_to_h_fail():
    task, e, f, _ = formula_of("heisenberg", precision=1e-4)
    good = certified.certify(f, task)
    k = next(k for k, blk in enumerate(f.blocks) if blk.m)
    blk = f.blocks[k]
    # A block that is exact for 1.2 times the task's coefficients, and says so: the formula bound grows.
    c = blk.terms[0][2] * 1.2
    scaled = certified.Block(*_spike_to_block(cb.heisenberg_bond_block({"XX": c, "YY": c, "ZZ": c}, SYNTH, 1e-4)))
    blocks = list(f.blocks)
    blocks[k] = scaled
    bad = certified.certify(certified.Formula(f.steps, f.order, f.factors, blocks, f.placements), task)
    assert bad["formula_bound"] > 3 * good["formula_bound"]
    # A factor with one placement left out.
    placements = [list(p) for p in f.placements]
    j = next(j for j, p in enumerate(placements) if p)
    placements[j].pop()
    left = certified.certify(certified.Formula(f.steps, f.order, f.factors, f.blocks, placements), task)
    assert left["certified_error"] > good["certified_error"] + 0.01


def test_the_blocks_count_towards_the_work_cap_before_any_is_computed(monkeypatch):
    task, _, f, _ = formula_of("heisenberg")
    cost = sum(local_blocks.block_cost(blk) for blk in f.blocks)
    monkeypatch.setattr(local_blocks, "block_error", lambda *a: pytest.fail("a block was computed"))
    with pytest.raises(certified.WorkCap):
        certified.certify(f, dict(task, max_work=cost - 1))


def test_a_block_entry_gets_a_receipt_with_its_ancillas():
    task, _, f, text = formula_of("hubbard", precision=1e-4)
    task["epsilon"] = 0.2
    circuit = verify.parse_circuit_text(text.encode())
    receipt = verify.verify_circuit(circuit, submission_id="blocks-test", task=task)
    assert receipt["passed"], receipt["reason"]
    assert receipt["resources"]["ancillas"] == 3 and receipt["resources"]["logical_qubits"] == 9
    assert receipt["error"]["block_error"] > 0 and receipt["error"]["certified"]
    assert "local block" in receipt["verification"]["method"]
    assert "ancilla" in receipt["verification"]["statement"]
    tight = dict(task, epsilon=receipt["error"]["achieved_error"] / 2)
    fail = verify.verify_circuit(circuit, submission_id="blocks-test", task=tight)
    assert not fail["passed"] and "blocks" in fail["reason"]


def test_the_suite_lets_the_100_qubit_tasks_place_blocks_with_50_ancillas():
    """50 on the tasks of 96 and 100 qubits, the open kagome lattice with them; 0 on the 36-qubit lattice."""
    suite = verify.load_suite()
    for t in suite["tasks"]:
        if t.get("check") != "bound":
            continue
        task, _ = verify.load_task(t["id"])
        assert task["max_ancillas"] == (50 if task["target_qubits"] in (96, 100) else 0), t["id"]
        assert "local blocks" in t["scenario"]


# --- the red team (tests/hostile.py) ---

@pytest.fixture(scope="module")
def valid_blocks():
    task, _, f, _ = formula_of("heisenberg", order=b.BM4, precision=1e-4)
    task = dict(task, epsilon=0.02, max_work=50_000_000)
    assert certified.certify(f, task)["certified_error"] <= task["epsilon"] / 1.5

    def build(c):
        return bond_block(c, 1e-4)
    return task, f, build


@pytest.mark.parametrize("name", sorted(hostile.BLOCK_HOSTILE))
def test_a_hostile_block_entry_is_refused(name, valid_blocks):
    task, f, build = valid_blocks
    make, by = hostile.BLOCK_HOSTILE[name]
    bad = make(f, task, build)
    if by == "structure":
        with pytest.raises(ValueError):
            certified.structure(bad, task)
        return
    certified.structure(bad, task)
    if by == "work":
        with pytest.raises(certified.WorkCap):
            certified.certify(bad, task)
        return
    cert = certified.certify(bad, task)
    assert cert["certified_error"] > task["epsilon"], cert


def test_the_cli_writes_the_one_spelling_of_a_block_formula(tmp_path):
    import json
    sys.path.insert(0, str(ROOT / "cli"))
    import synth
    task, _, f, text = formula_of("hubbard")
    name, data = synth.recipe_input(f)
    path = tmp_path / name
    path.write_text(json.dumps(data))
    assert name == "formula.json" and synth._input_text(task, path) == text
    # Blocks given out of their order of first use, terms of a block in any order, placements before terms: the
    # same file.
    order = list(range(len(data["blocks"])))[::-1]
    data["blocks"] = [dict(data["blocks"][k], terms=data["blocks"][k]["terms"][::-1]) for k in order]
    where = {k: i for i, k in enumerate(order)}
    data["factors"] = [[dict(it, block=where[it["block"]]) for it in factor if isinstance(it, dict)]
                       + [it for it in factor if not isinstance(it, dict)] for factor in data["factors"]]
    path.write_text(json.dumps(data))
    assert synth._input_text(task, path) == text
    data["blocks"][0]["gates"] = []
    path.write_text(json.dumps(data))
    with pytest.raises(SystemExit, match="formula_input.schema.json"):
        synth._input_text(task, path)
