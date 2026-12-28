"""Tests for spikes/arith_reopen_pilot.py (issue 462)."""

from fractions import Fraction
import pathlib
import sys

import numpy as np
import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent / "spikes"))
import arith_pilot as ap  # noqa: E402
import arith_reopen_pilot as rp  # noqa: E402


class TestParetoAndSignificance:
    def test_pareto_basic(self):
        pts = [(100, 50, 20), (100, 60, 25), (90, 60, 20), (110, 40, 30)]
        assert rp.pareto(pts) == [(90, 60, 20), (100, 50, 20), (110, 40, 30)]

    def test_current_board_allows_distant_ancilla_jump(self):
        # High-ancilla circuit easily clears 5%-vs-5% against a much smaller-ancilla point
        cand = (307, 42, 401)
        old = (350, 100, 300)
        assert rp.sig_current_board(cand, [old], Fraction(1, 20)) is True

    def test_ratio_window_blocks_distant_ancilla_jump(self):
        cand = (307, 42, 401)
        old = (350, 100, 300)
        assert rp.sig_ratio_window(cand, [old], Fraction(1, 20), Fraction(11, 10)) is False

    def test_bucket_pow2_blocks_cross_bucket(self):
        cand = (300, 50, 300)  # bucket 8 (256..511)
        old = (350, 100, 200)  # bucket 7 (128..255)
        assert rp.sig_bucket_pow2(cand, [old], Fraction(1, 20)) is False

    def test_eps_dominance_requires_strict_non_proximity(self):
        cand = (96, 100, 100)
        old = (100, 100, 100)
        assert rp.sig_eps_dominance(cand, [old], Fraction(1, 20)) is False
        cand_good = (90, 100, 100)
        assert rp.sig_eps_dominance(cand_good, [old], Fraction(1, 20)) is True


class TestModularArithmetic:
    @pytest.mark.parametrize("k,N,c", [(5, 29, 13), (6, 61, 37), (8, 251, 109)])
    def test_mod_add_const_exhaustive(self, k, N, c):
        x = np.arange(1 << k, dtype=np.int64)
        domain = x < N
        target = (x + c) % N
        for builder in (rp.build_mod_add_const_ripple, rp.build_mod_add_const_mux):
            circ = builder(k, c, N)
            err = ap.check(circ.n, circ.ops, circ.k, circ.out, target, target, domain)
            assert err is None, f"{builder.__name__} failed: {err}"

    @pytest.mark.parametrize("k,N,a", [(5, 29, 7), (6, 61, 23), (8, 251, 137)])
    def test_mod_mul_shift_add_exhaustive(self, k, N, a):
        x = np.arange(1 << k, dtype=np.int64)
        domain = x < N
        target = (a * x) % N
        circ = rp.build_mod_mul_shift_add(k, a, N)
        err = ap.check(circ.n, circ.ops, circ.k, circ.out, target, target, domain)
        assert err is None, f"shift_add failed: {err}"

    @pytest.mark.parametrize("w", [2, 3, 4])
    def test_mod_mul_windowed_exhaustive(self, w):
        k, N, a = 6, 61, 23
        x = np.arange(1 << k, dtype=np.int64)
        domain = x < N
        target = (a * x) % N
        circ = rp.build_mod_mul_windowed_clean(k, a, N, w=w)
        err = ap.check(circ.n, circ.ops, circ.k, circ.out, target, target, domain)
        assert err is None, f"windowed(w={w}) failed: {err}"


class TestMultipliers:
    @pytest.mark.parametrize("builder", [
        rp._schoolbook_mul_circuit,
        rp._wallace_mul_circuit,
        rp._karatsuba_mul_circuit_clean,
    ])
    def test_mul_4bit_exhaustive(self, builder):
        n = 4
        k = 2 * n
        xs = np.arange(1 << k, dtype=np.int64)
        target = (xs & ((1 << n) - 1)) * (xs >> n)
        circ = builder(n)
        err = ap.check(circ.n, circ.ops, circ.k, circ.out, target, target)
        assert err is None, f"{builder.__name__} failed at n=4: {err}"

    @pytest.mark.parametrize("builder", [
        rp._schoolbook_mul_circuit,
        rp._wallace_mul_circuit,
        rp._karatsuba_mul_circuit_clean,
    ])
    def test_mul_32bit_fuzz(self, builder):
        circ = builder(32)
        ok, err, _ = rp.verify_mul_structural_and_fuzz(circ, 32, trials=256, seed=7)
        assert ok, f"{builder.__name__} failed at n=32: {err}"

    def test_fault_injection_caught(self):
        circ = rp._schoolbook_mul_circuit(16)
        circ.ops.append(("X", circ.out[0]))
        ok, err, _ = rp.verify_mul_structural_and_fuzz(circ, 16, trials=64)
        assert not ok
        assert err is not None

    def test_dirty_and_target_caught(self):
        circ = ap.Circuit(8, 8)
        circ.ops.append(("X", circ.inp[0]))
        circ.ops.append(("AND", circ.inp[0], circ.inp[1], circ.inp[0]))
        ok, err, _ = rp.verify_mul_structural_and_fuzz(circ, 4, trials=16)
        assert not ok
        assert "not clean" in err
