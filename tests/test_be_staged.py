"""The staged check of block-encoding recipes, verify/be_staged.py, against the gate-by-gate check it speeds up.

The reference is `block_encoding.certify` on the plain gate list the recipe builds: the check step 3 merged,
which walks every operation. Both must give the same verdicts, the same figures and the same built SHA-256,
and derive the same operator within their two allowances. Each lookup's proof must refuse a lookup whose
operations are not its table.
"""

import functools
import math
import pathlib
import sys

import numpy as np
import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "spikes"))
sys.path.insert(0, str(ROOT / "verify"))
import be_recipe as br  # noqa: E402
import be_recipe_writer as bw  # noqa: E402
import be_staged as bs  # noqa: E402
import block_encoding as be  # noqa: E402
import double_factorization as df  # noqa: E402


# Select-swap block bits forced on every lookup, so that the swap networks and their inverses are exercised.
SWAPS = {"outer": 1, "inner": 2, "angles": 2}


@functools.cache
def recipe(n, mu, b, c=20, swap="clean", forced=False):
    h, g = df.hydrogen_chain(n)
    layout, data, alpha, f0, _ = bw.recipe(h, g, mu, mu, b, c, swap=swap)
    if forced:
        layout = {**layout, "lookups": {k: [v, swap] for k, v in SWAPS.items()}}
    return layout, data, alpha, f0, h, g


def both(n, mu, b, delta, swap="clean", data=None, alpha_factor=1.0, forced=False):
    layout, data0, alpha, f0, h, g = recipe(n, mu, b, swap=swap, forced=forced)
    data = data or data0
    alpha *= alpha_factor
    dec = bw.declaration(alpha, f0)
    target = be.Integrals(h, g, traceless=True)
    shift = {"f": (f0, 0, 0), "electrons": n, "value": f0, "o": None}
    ops = []
    roles = br.build(layout, data, ops.append)
    c = {**roles, "ops": ops}
    try:
        old = be.certify(c, target, alpha, delta, shift=shift, keep=True)
        old_figures, old_sha = be.resources(c), be.built_sha256("x", c, dec)
    except be.Refused as e:
        old, old_figures, old_sha = str(e), None, None
    try:
        new, figures, sha, _ = bs.certify_recipe(layout, data, target, alpha, delta, task_id="x", declaration=dec,
                                                 shift=shift, keep=True)
    except be.Refused as e:
        new, figures, sha = str(e), None, None
    return (old, old_figures, old_sha), (new, figures, sha)


# --- the same verdicts, figures and operators ---

@pytest.mark.parametrize("n, mu, b, delta, swap, forced", [
    (2, 6, 10, 0.05, "clean", False), (2, 6, 10, 0.05, "clean", True), (2, 4, 8, 0.05, "kept", True),
    (4, 8, 12, 0.03, "clean", False), (4, 8, 12, 0.03, "kept", True), (6, 10, 14, 0.02, "clean", False),
    (8, 12, 16, 0.02, "clean", False)])
def test_the_staged_check_agrees_with_the_walk(n, mu, b, delta, swap, forced):
    (old, of, osha), (new, nf, nsha) = both(n, mu, b, delta, swap, forced=forced)
    assert new["passed"] == old["passed"]
    assert nf == of and nsha == osha
    for k in ("label_bits", "flags", "blocks", "rotations", "reflection", "qubits", "word_error", "pg_error", "leakage"):
        assert new[k] == old[k], k
    # The staged batches round in other orders: the bounds agree to their allowances, the staged one is not lower
    # by more than the generic allowance.
    assert abs(new["bound"] - old["bound"]) <= new["rounding"] + old["rounding"]
    A, B = old["derived"], new["derived"]
    assert be.fermion_distance(A, B)[0] <= 10 * (A.err + B.err) + 1e-12
    assert new["mpmath_recheck"] is None or new["mpmath_recheck"]["bound"] <= new["bound"] + 1e-12


@pytest.mark.parametrize("change", ["inner_keep", "basis", "coef_negative", "outer_alt", "alpha"])
def test_a_wrong_recipe_fails_both_checks(change):
    layout, data, alpha, f0, h, g = recipe(4, 8, 12)
    bad = {k: list(v) for k, v in data.items()}
    if change == "basis":
        bad["basis"][3] ^= 1 << 12
    elif change != "alpha":
        i = next(i for i, v in enumerate(bad[change]) if v)
        bad[change][i] ^= 1 << 7 if change == "inner_keep" else 1  # the top coin bit: a weight off by a half
    (old, _, _), (new, _, _) = both(4, 8, 12, 0.03, data=None if change == "alpha" else bad,
                                     alpha_factor=1.01 if change == "alpha" else 1.0)
    for r in (old, new):
        assert isinstance(r, str) or not r["passed"], change


# --- each lookup's proof ---

def tampered(monkeypatch, how, forced=True):
    """The H2 recipe's check with every lookup's operations changed by `how` (an op list -> op list)."""
    real = br.Lookup.ops

    def ops(self, fanouts=True):
        return how(self, list(real(self, fanouts)))
    monkeypatch.setattr(br.Lookup, "ops", ops)
    return both(2, 6, 10, 0.05, forced=forced)[1][0]


def test_a_leaf_that_misses_a_bit_is_refused(monkeypatch):
    def drop(L, ops):
        i = next((i for i, op in enumerate(ops) if op[0] == "FANOUT" and len(op[2]) > 1), None)
        if i is None:
            return ops
        return ops[:i] + [("FANOUT", ops[i][1], ops[i][2][1:])] + ops[i + 1:]
    assert "does not write the table" in tampered(monkeypatch, drop)


def test_a_leaf_on_the_wrong_word_is_refused(monkeypatch):
    def wrong(L, ops):
        if L.kind != "swap":
            return ops
        i = next((i for i, op in enumerate(ops) if op[0] == "FANOUT"), None)
        if i is None:
            return ops
        t = ops[i][2].copy()
        w0, w1 = L.words[0], L.words[1]
        t = np.array([w1[w0.index(q)] if q in w0 else w0[w1.index(q)] if q in w1 else q for q in t.tolist()])
        return ops[:i] + [("FANOUT", ops[i][1], t)] + ops[i + 1:]
    assert "does not write the table" in tampered(monkeypatch, wrong)


def test_a_broken_swap_network_is_refused(monkeypatch):
    def broken(L, ops):
        if L.kind != "swap" or not L.forward:
            return ops
        i = next(i for i, op in enumerate(ops) if op[0] == "AND" and op[3] == L.tmp)
        return ops[:i - 1] + ops[i + 4:]  # one controlled swap left out
    assert "word 0 does not hold" in tampered(monkeypatch, broken)


def test_a_leaf_with_a_wide_control_is_refused(monkeypatch):
    def wide(L, ops):
        i = next((i for i, op in enumerate(ops) if op[0] == "FANOUT"), None)
        if i is None or len(L.index) - L.s < 2:
            return ops
        top = L.index[0]
        return ops[:i] + [("FANOUT", top, ops[i][2])] + ops[i + 1:]
    assert "not one block number" in tampered(monkeypatch, wide, forced=False)


def test_a_stray_gate_in_a_lookup_is_refused(monkeypatch):
    def stray(L, ops):
        return ops + [("X", L.words[0][0])]
    got = tampered(monkeypatch, stray)
    assert isinstance(got, str) and ("does not belong" in got or "in a swap network" in got)


def test_a_select_swap_left_open_or_changed_is_refused(monkeypatch):
    real = bs.apply_lookup

    def changed(bits, p, L, opened, hide, unhide, where):
        if L.kind == "swap" and not L.forward:
            q = L.words[0][0]
            bits.v[q] = be.xor(bits.get(q), (0, 1))
        return real(bits, p, L, opened, hide, unhide, where)
    monkeypatch.setattr(bs, "apply_lookup", changed)
    _, (new, _, _) = both(2, 6, 10, 0.05, forced=True)
    assert "word 0 changed" in new


# --- the numbers ---

def test_the_fast_trigonometry_is_the_definition():
    rng = np.random.default_rng(5)
    for bits in (3, 16, 28, 33, 48):
        v = np.concatenate([rng.integers(0, 1 << bits, 500), [0, 1, (1 << bits) // 4, (1 << bits) // 2,
                                                                3 * (1 << bits) // 4, (1 << bits) - 1]])
        c, s = br.cos_sin_many(v, bits)
        assert [(a, b) for a, b in zip(c.tolist(), s.tolist())] == [br.cos_sin(int(x), bits) for x in v]
    for b in (3, 16, 25, 40):
        y, x = rng.normal(size=500), rng.normal(size=500)
        y[:3], x[3:6], y[6] = 0, 0, -0.0
        assert br.quantised_atan2_many(y, x, b).tolist() == [br.quantised_atan2(float(p), float(q), b)
                                                             for p, q in zip(y, x)]


def test_the_fast_derivation_is_the_reference():
    rng = np.random.default_rng(7)
    for n, T, c, b in ((4, 5, 20, 16), (6, 3, 28, 25)):
        layout = {"orbitals": n, "bases": T, "basis_bits": c, "angle_bits": b}
        data = {"basis": rng.integers(0, 1 << c, T * n * (n - 1) // 2).tolist()}
        assert br.derived_angles(layout, data, chunk=2) == br.derived_angles_reference(layout, data)


def test_the_exact_sums_are_exact():
    from fractions import Fraction
    rng = np.random.default_rng(3)
    x = rng.normal(size=3000) * 10.0 ** rng.integers(-40, 40, 3000)
    M, E = be.exact_sum(x)
    assert Fraction(M) * Fraction(2) ** E == sum(Fraction(v) for v in x)
    M, E = be.exact_sum(x, True)
    assert Fraction(M) * Fraction(2) ** E == sum(Fraction(v) ** 2 for v in x)


def test_the_row_sums_bound_the_exact_sums():
    from fractions import Fraction
    rng = np.random.default_rng(4)
    a = np.abs(rng.normal(size=(20, 37))) * 10.0 ** rng.integers(-5, 5, (20, 37))
    mp = be.MpSums()
    got = mp.abs_sums(a)
    for row, v in zip(a, got):
        exact = sum(Fraction(x) for x in row)
        assert Fraction(str(v)) >= exact * (1 - Fraction(1, 2 ** 100)) and float(v) <= float(exact) * (1 + 1e-20)
    fl = be.FloatSums.fros(a)
    for row, v in zip(a, fl):
        assert v >= math.sqrt(float(sum(Fraction(x) ** 2 for x in row)))


def test_the_batched_product_bound_is_the_bound_of_each_triple():
    rng = np.random.default_rng(6)
    for n in (3, 5):
        M = rng.normal(size=(n * n, n * n)) * 1e-3
        for R in (be.FloatSums, be.MpSums()):
            U, sv, Vt = np.linalg.svd(M)
            res, shadow = be._residual(M, U, sv, Vt)
            one = R.sum(R.lift(s) * be.centred_ub(U[:, i].reshape(n, n), R) * be.centred_ub(Vt[i].reshape(n, n), R)
                        for i, s in enumerate(sv.tolist()))
            rest = R.abs_sum(res) + R.lift(be.gamma(len(sv) + 2)) * R.abs_sum(shadow) * R.lift(1 + be.gamma(len(sv) + 2))
            want = float(R.raise_(one + rest, 4))
            got = float(be.product_ub(M, n, R))
            assert want <= got <= want * (1 + 1e-13)
        be.release_svds()


def test_the_feed_counts_and_hashes_the_plain_gate_list():
    layout, data, alpha, f0, h, g = recipe(2, 6, 10)
    dec = bw.declaration(alpha, f0)
    ops, items = [], []
    roles = br.build(layout, data, ops.append)
    br.build(layout, data, items.append, items=True)
    c = {**roles, "ops": ops}
    feed = bs.Feed(roles["pg"], roles["n"], be.lines("x", {**roles, "ops": []}, dec))
    for op in items:
        for o in (op[1].ops() if op[0] == "LOOKUP" else [op]):
            feed.op(o)
    assert feed.result(roles["n"]) == be.resources(c)
    assert feed.sha.hexdigest() == be.built_sha256("x", c, dec)
    assert [o for op in items for o in (br.expand_fanouts(op[1].ops()) if op[0] == "LOOKUP" else [op])] == ops


# --- the track, wired into the verifier ---

def test_a_baseline_verifies_through_the_verifier_and_ranks_on_the_track_axes():
    import frontier
    import verify
    d = ROOT / "submissions" / "baseline-be-h4-chain-8q-df-reflected"
    r = verify.verify_submission_dir(d)
    assert r["passed"] and r["track_id"] == "block-encoding" and r["baseline"], r.get("reason")
    assert r["block_encoding"]["entry_form"] == "recipe" and r["block_encoding"]["check"] == "staged"
    assert frontier.objectives(r["resources"]) == ("alpha_x_t", "t_depth", "logical_qubits")
    assert r["resources"]["alpha_x_t"] == r["resources"]["alpha"] * r["resources"]["t_per_use"]
    assert r["error"]["achieved_error"] <= r["error"]["delta_target"]


def test_the_caps_of_a_circuit_file_follow_its_kind():
    import verify
    recipe_head, gates_head = (br.MAGIC + "\ntask x\n").encode(), (be.MAGIC + "\ntask x\n").encode()
    assert verify.circuit_cap(recipe_head) == 16 * 1024 * 1024 == br.MAX_FILE_BYTES
    assert verify.circuit_cap(gates_head) == 8 * 1024 * 1024 == be.MAX_FILE_BYTES
    with pytest.raises(ValueError, match="over the 8388608-byte cap"):
        verify.parse_circuit_text(gates_head + b"X 0\n" * (2 * 1024 * 1024))
    import check_pre_commit
    assert (check_pre_commit.BLOCK_MAGIC, check_pre_commit.RECIPE_MAGIC) == (be.MAGIC, br.MAGIC)
    assert check_pre_commit.MAX_RECIPE_BYTES == br.MAX_FILE_BYTES


def test_a_task_refuses_a_shift_it_does_not_allow():
    task = {"id": "x", "system_qubits": 4, "electrons": 2, "shift": {"polynomial": False, "one_body": True}}
    dec = {"shift": {"f": [0.1, 0.2, 0.0], "f_at_electrons": 0.5}}
    with pytest.raises(be.Refused, match="no f1 N"):
        be.task_shift(dec, task)
    assert be.task_shift({"shift": {"f": [0.1, 0, 0], "f_at_electrons": 0.1}}, task)["value"] == 0.1


def test_the_unique_two_body_integrals_expand_to_the_eightfold_tensor():
    import verify
    rng = np.random.default_rng(8)
    n = 5
    g = rng.normal(size=(n,) * 4)
    for perm in ((1, 0, 2, 3), (0, 1, 3, 2), (2, 3, 0, 1)):
        g = (g + g.transpose(perm)) / 2
    p, q, a, b = verify.eightfold_index(n)
    assert len(a) == (n * (n + 1) // 2) * (n * (n + 1) // 2 + 1) // 2
    assert np.array_equal(verify.eightfold(g[p[a], q[a], p[b], q[b]], n), g)
    with pytest.raises(RuntimeError, match="unique two-body"):
        verify.eightfold(np.zeros(3), n)


def test_the_femoco_target_is_the_reiher_active_space():
    import verify
    task, _ = verify.load_task("block-encoding.femoco-reiher-108q-delta1e-2")
    t = verify.block_encoding_target(task)
    assert t.h.shape == (54, 54) and t.g.shape == (54,) * 4 and task["electrons"] == 54
    assert np.array_equal(t.h, t.h.T) and np.array_equal(t.g, t.g.transpose(2, 3, 0, 1))
