"""The words of the phase gradient state, judged exactly (verify/block_encoding.py, `gradient_words`, step 7).

The check computes each word's matrix exactly in Z[omega] / sqrt(2)^k and encloses the overlaps in integer interval
arithmetic. These tests hold it to three things: it is never above the bound the check used to compute in doubles
(kept below as `in_doubles`), it is never below the value computed independently at 2,000 bits, and a wrong word is
still caught, alone and in a whole check.
"""

import math
import pathlib
import random
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spikes"))
sys.path.insert(0, str(ROOT / "verify"))
import be_recipe as br  # noqa: E402
import be_recipe_writer as bw  # noqa: E402
import block_encoding as be  # noqa: E402
import double_factorization as df  # noqa: E402
import mpmath  # noqa: E402
import numpy as np  # noqa: E402

ONE_QUBIT = ("H", "S", "Sdg", "T", "Tdg", "X", "Y", "Z")


def in_doubles(ops, pg):
    """The bound before the exact words: 2x2 products in doubles, with 8 u per entry and gate added under the sqrt."""
    u, pgs = be.UNIT, set(pg)
    before, after, gates, seen, in_block = {q: np.eye(2) for q in pg}, {q: np.eye(2) for q in pg}, [0, 0], set(), False
    for op in ops:
        in_block = op[0] == "BEGIN" or (in_block and op[0] != "END")
        hit = pgs & set(be.qubits_of(op))
        if in_block or not hit:
            seen |= hit
            continue
        side = after if seen else before
        side[op[1]] = be.MAT[op[0]] @ side[op[1]]
        gates[bool(seen)] += 1
    into = out = 1.0
    b = len(pg)
    for i, q in enumerate(pg):
        ideal = np.array([1, np.exp(-2j * math.pi / (1 << (i + 1)))]) * be.SQ
        into *= np.vdot(ideal, before[q][:, 0])
        out *= after[q][0] @ ideal
    errs = [8 * u * g + 16 * u * (b + 1) for g in gates]
    s = [math.sqrt(max(0.0, 1 - abs(c) ** 2) + 2 * e + 4 * u) * (1 + be.gamma(4)) for c, e in zip((into, out), errs)]
    return s[0], s[1], abs(1 - into * out) + sum(errs) + 4 * u


def reference(ops, pg, dps=600):
    """(s_in, s_out, |1 - overlap|) at about 2,000 bits, from mpmath matrices: an independent near-exact value."""
    mp = mpmath.mp
    with mpmath.workdps(dps):
        r = mp.sqrt(mp.mpf(1) / 2)
        w = mp.exp(1j * mp.pi / 4)
        M = {"H": [[r, r], [r, -r]], "X": [[0, 1], [1, 0]], "Z": [[1, 0], [0, -1]], "Y": [[0, -1j], [1j, 0]],
             "S": [[1, 0], [0, 1j]], "Sdg": [[1, 0], [0, -1j]], "T": [[1, 0], [0, w]], "Tdg": [[1, 0], [0, mp.conj(w)]]}
        M = {k: mp.matrix(v) for k, v in M.items()}
        pgs, seen, in_block = set(pg), set(), False
        before, after = {q: mp.eye(2) for q in pg}, {q: mp.eye(2) for q in pg}
        for op in ops:
            in_block = op[0] == "BEGIN" or (in_block and op[0] != "END")
            hit = pgs & set(be.qubits_of(op))
            if in_block or not hit:
                seen |= hit
                continue
            side = after if seen else before
            side[op[1]] = M[op[0]] * side[op[1]]
        into = out = mp.mpc(1)
        for i, q in enumerate(pg):
            e = mp.exp(-2j * mp.pi / 2 ** (i + 1))
            into *= (before[q][0, 0] + mp.conj(e) * before[q][1, 0]) * r
            out *= (after[q][0, 0] + after[q][0, 1] * e) * r
        return (mp.sqrt(max(mp.mpf(0), 1 - abs(into) ** 2)), mp.sqrt(max(mp.mpf(0), 1 - abs(out) ** 2)),
                abs(1 - into * out))


def words(b, delta, *, spoil=None):
    """The ops of a gradient state on qubits 1..b, prepared by `double_factorization.gradient`, one block that uses
    the register, and the same words undone; `spoil(prep) -> prep` changes the preparation only."""
    pg = list(range(1, b + 1))
    prep = df.gradient(pg, delta)
    if spoil:
        prep = spoil(prep)
    return prep + [("BEGIN",), ("CNOT", 0, pg[-1]), ("END",)] + df.undo(df.gradient(pg, delta)), pg


CASES = [(1, 1e-3), (2, 1e-3), (3, 1e-3), (6, 1e-4), (12, 1e-5), (20, 1e-6), (28, 1e-7)]


@pytest.mark.parametrize("b, delta", CASES)
def test_the_exact_words_are_never_above_the_doubles_and_never_below_the_value(b, delta):
    ops, pg = words(b, delta)
    got = be.gradient_words(ops, pg, b + 1)[:3]
    old = in_doubles(ops, pg)
    ref = reference(ops, pg)
    for g, o, r in zip(got, old, ref):
        assert g <= o
        assert g >= r  # a proven upper bound: never below the value
        assert g - r <= 1e-15 * r + 1e-35  # one ulp up, and the 2^-256 grid under a square root
    if delta <= 1e-7:
        # Where the old allowance dominated: sqrt(2 e) was far above the words' real error.
        assert got[0] < 0.5 * old[0] and got[1] < 0.5 * old[1]


def test_words_that_prepare_the_state_exactly_leave_no_error():
    # Qubits 0 to 2 of the register need phases -1, -i and omega^-1: exactly H Z, H Sdg and H Tdg.
    ops, pg = words(3, 1e-3)
    s_in, s_out, d, rest = be.gradient_words(ops, pg, 4)
    assert s_in < 1e-35 and s_out < 1e-35 and d < 1e-35  # the 2^-256 grid under a square root
    assert [op for _, op in rest] == [("BEGIN",), ("CNOT", 0, 3), ("END",)]


def test_random_words_match_the_reference():
    rng = random.Random(381)
    for trial in range(20):
        b = rng.randint(1, 6)
        pg = list(range(b))
        prep = [(rng.choice(ONE_QUBIT), q) for q in pg for _ in range(rng.randint(0, 60))]
        unprep = [(rng.choice(ONE_QUBIT), q) for q in pg for _ in range(rng.randint(0, 60))]
        ops = prep + [("BEGIN",), ("X", pg[0]), ("END",)] + unprep
        got = be.gradient_words(ops, pg, b)[:3]
        for g, r, o in zip(got, reference(ops, pg), in_doubles(ops, pg)):
            assert r <= g <= r * (1 + 1e-15) + 1e-35 and g <= o, trial


@pytest.mark.parametrize("change", ["T for Tdg", "a dropped gate", "a phase", "a near miss"])
def test_a_wrong_gradient_word_is_caught(change):
    b = 12

    def spoil(prep):
        prep = list(prep)
        q = b - 2  # register qubit 10, whose word is a long approximation
        idx = [i for i, op in enumerate(prep) if op[1] == q]
        if change == "T for Tdg":
            i = next(i for i, op in enumerate(prep) if op == ("Tdg", 3))
            prep[i] = ("T", 3)
        elif change == "a dropped gate":
            del prep[idx[len(idx) // 2]]
        elif change == "a phase":
            prep.insert(idx[-1] + 1, ("S", q))
        else:  # the word of 1e-3 where 1e-6 was asked
            prep = [op for op in prep if op[1] != q]
            prep[idx[0]:idx[0]] = [(g, q) for g in ["H"] + df.word(-2 * math.pi / (1 << (q + 1)), 1e-3)]
        return prep
    ops, pg = words(b, 1e-6, spoil=spoil)
    s_in, s_out, d, _ = be.gradient_words(ops, pg, b + 1)
    ref = reference(ops, pg)
    assert s_in >= ref[0] and d >= ref[2]
    assert s_in > 1e-5  # far above the 1e-6 words
    good = be.gradient_words(words(b, 1e-6)[0], pg, b + 1)
    assert s_in > 10 * good[0]


def test_the_register_may_not_be_used_once_it_is_unprepared():
    ops = [("H", 1), ("BEGIN",), ("CNOT", 0, 1), ("END",), ("H", 1), ("BEGIN",), ("CNOT", 0, 1), ("END",)]
    with pytest.raises(be.Refused, match="used after it is unprepared"):
        be.gradient_words(ops, [1], 2)
    # An after-word that is exactly the identity, such as H H, leaves the register prepared.
    ops = [("H", 1), ("Z", 1), ("BEGIN",), ("CNOT", 0, 1), ("END",), ("H", 1), ("H", 1), ("BEGIN",), ("CNOT", 0, 1),
           ("END",), ("Z", 1), ("H", 1)]
    s_in, s_out, d, _ = be.gradient_words(ops, [1], 2)
    assert max(s_in, s_out, d) < 1e-35


def test_the_interval_arithmetic_encloses():
    rng = random.Random(7)
    one, scale = be.Box.exact(1), 2 ** 256
    with mpmath.workdps(200):
        for _ in range(200):
            X, Y = (be.Box(lo, lo + rng.randint(0, 5)) for lo in (rng.randint(-3 * scale, 3 * scale) for _ in "xy"))
            for box, f in ((X * Y, lambda a, c: a * c), (X + Y, lambda a, c: a + c), (X - Y, lambda a, c: a - c)):
                for a in (X.lo, X.hi):
                    for c in (Y.lo, Y.hi):
                        v = f(mpmath.mpf(a) / scale, mpmath.mpf(c) / scale)
                        assert box.lo <= v * scale <= box.hi
            Z = (X * X + one).sqrt()
            for a in (X.lo, X.hi):
                assert Z.lo <= mpmath.sqrt((mpmath.mpf(a) / scale) ** 2 + 1) * scale <= Z.hi
        c, s = be.gradient_phases(30)[-1]
        t = mpmath.pi / 2 ** 29
        assert c.lo <= mpmath.cos(t) * scale <= c.hi and s.lo <= mpmath.sin(t) * scale <= s.hi
    assert c.hi - c.lo < 2 ** 20 and s.hi - s.lo < 2 ** 140  # sin from 1 - cos: still about 2^-120 wide


@pytest.mark.parametrize("staged", (False, True), ids=("walk", "staged"))
def test_a_wrong_gradient_word_fails_a_whole_check(staged):
    import be_staged as bs
    h, g = df.hydrogen_chain(4)
    layout, data, alpha, f0, _ = bw.recipe(h, g, 8, 8, 12, 20)
    dec = bw.declaration(alpha, f0)
    target = be.Integrals(h, g, traceless=True)
    shift = {"f": (f0, 0, 0), "electrons": 4, "value": f0, "o": None}

    def run(layout):
        if staged:
            return bs.certify_recipe(layout, data, target, alpha, 0.03, task_id="x", declaration=dec, shift=shift)[0]
        ops = []
        roles = br.build(layout, data, ops.append)
        return be.certify({**roles, "ops": ops}, target, alpha, 0.03, shift=shift)
    good = run(layout)
    assert good["passed"]
    words_ = list(layout["gradient"])
    words_[5] = words_[5] + "T"  # an extra T on register qubit 5: off by pi / 4
    bad = run({**layout, "gradient": words_})
    assert not bad["passed"] and bad["leakage"] > 0.03 > good["leakage"]
