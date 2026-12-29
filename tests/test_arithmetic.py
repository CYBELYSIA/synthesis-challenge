"""Tests for the arithmetic track verifier (verify/arithmetic.py) and eps-dominance frontier rule."""

from fractions import Fraction
import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verify"))

import arithmetic  # noqa: E402
import frontier  # noqa: E402
import verify  # noqa: E402


class TestArithmeticParser:
    def test_roundtrip_format_and_parse(self):
        ops = [("X", 0), ("CNOT", 0, 2), ("AND", 0, 1, 3), ("AND_UNC", 0, 1, 3)]
        text = arithmetic.format_circuit("arithmetic.mod-mul-12b", 4, [0, 1], [2], ops)
        parsed = arithmetic.parse(text)
        assert parsed["task_id"] == "arithmetic.mod-mul-12b"
        assert parsed["n_qubits"] == 4
        assert parsed["input"] == [0, 1]
        assert parsed["output"] == [2]
        assert parsed["ops"] == ops

    def test_rejects_overlap_and_bad_ops(self):
        bad_overlap = "synthesis-arithmetic 1\ntask arithmetic.mod-mul-12b\nqubits 4\ninput 0..1\noutput 1..2\nops\n"
        with pytest.raises(arithmetic.Refused, match="overlap"):
            arithmetic.parse(bad_overlap)

        bad_repeat = "synthesis-arithmetic 1\ntask arithmetic.mod-mul-12b\nqubits 4\ninput 0..1\noutput 2..2\nops\nCNOT 0 0\n"
        with pytest.raises(arithmetic.Refused, match="repeated qubit"):
            arithmetic.parse(bad_repeat)

    @pytest.mark.parametrize("bad_line", ["CNOT 03 2", "CNOT +3 2", "CNOT 1_0 2", "X 00"])
    def test_rejects_noncanonical_indices(self, bad_line):
        text = f"synthesis-arithmetic 1\ntask arithmetic.mod-mul-12b\nqubits 40\ninput 0..1\noutput 2..2\nops\n{bad_line}\n"
        with pytest.raises(arithmetic.Refused, match="canonical non-negative integer"):
            arithmetic.parse(text)

    BASE = "synthesis-arithmetic 1\ntask arithmetic.mod-mul-12b\nqubits 40\ninput 0..1\noutput 2..3\nops\nCNOT 36 3\n"

    @pytest.mark.parametrize("old,new", [
        ("CNOT 36 3", "CNOT 036 3"), ("CNOT 36 3", "CNOT +36 3"), ("CNOT 36 3", "CNOT 3_6 3"),
        ("CNOT 36 3", "CNOT  36 3"), ("CNOT 36 3", "CNOT 36 3 "), ("CNOT 36 3", "CNOT\t36 3"),
        ("CNOT 36 3", "CNOT 36 \u0663"), ("input 0..1", "input 0 1"), ("input 0..1", "input  0..1"),
        ("input 0..1", "input 0..1 "), ("output 2..3", "output 2 3"), ("qubits 40", "qubits 040"),
        ("ops\nCNOT 36 3\n", "ops\nCNOT 36 3"),
    ])
    def test_one_spelling_per_circuit(self, old, new):
        """A re-spelled copy of a circuit is refused, so it cannot reach the board under a new fingerprint."""
        assert arithmetic.parse(self.BASE)["ops"] == [("CNOT", 36, 3)]
        bad = self.BASE.replace(old, new)
        assert bad != self.BASE
        with pytest.raises(arithmetic.Refused):
            arithmetic.parse(bad)

    def test_canonical_register_lists_are_accepted(self):
        text = "synthesis-arithmetic 1\ntask arithmetic.mod-mul-12b\nqubits 6\ninput 0 2\noutput 3..4\nops\n"
        assert arithmetic.parse(text)["input"] == [0, 2]
        assert arithmetic.format_circuit("arithmetic.mod-mul-12b", 6, [0, 2], [3, 4], []) == text

    def test_verify_parse_circuit_text_dispatch(self):
        ops = [("CNOT", 0, 2)]
        raw = arithmetic.format_circuit("arithmetic.mod-mul-12b", 3, [0, 1], [2], ops).encode("ascii")
        parsed = verify.parse_circuit_text(raw, what="test.txt")
        assert parsed["kind"] == arithmetic.KIND


class TestArithmeticVerifier:
    def _tiny_task(self):
        return {
            "id": "arithmetic.tiny-mod-mul",
            "track": "arithmetic",
            "role": "scored",
            "max_ops": 100,
            "max_qubits": 16,
            "spec": {
                "function": "mod_mul",
                "input_bits": 2,
                "output_bits": 2,
                "multiplier": 2,
                "modulus": 3,
                "tolerance": 0,
            },
        }

    def test_exact_tiny_mod_mul_pass_and_faults(self):
        task = self._tiny_task()
        # x in {0, 1, 2}: 2*0%3=0, 2*1%3=2, 2*2%3=1 -> swap bits of x!
        ops_good = [("CNOT", 0, 3), ("CNOT", 1, 2)]
        text_good = arithmetic.format_circuit(task["id"], 4, [0, 1], [2, 3], ops_good)
        r = arithmetic.check_entry(text_good, task)
        assert r["passed"] is True
        assert r["resources"] == {"and_count": 0, "and_depth": 0, "ancillas": 0}

        # Flip one output bit -> caught
        text_wrong = arithmetic.format_circuit(task["id"], 4, [0, 1], [2, 3], ops_good + [("X", 2)])
        r_wrong = arithmetic.check_entry(text_wrong, task)
        assert r_wrong["passed"] is False
        assert "wrong output" in r_wrong["reason"]

        # Unreset ancilla -> caught
        text_anc = arithmetic.format_circuit(task["id"], 5, [0, 1], [2, 3], ops_good + [("X", 4)])
        r_anc = arithmetic.check_entry(text_anc, task)
        assert r_anc["passed"] is False
        assert "ancilla" in r_anc["reason"]

        # Dirty AND target -> caught
        text_dirty = arithmetic.format_circuit(task["id"], 5, [0, 1], [2, 3], ops_good + [("X", 4), ("AND", 0, 1, 4)])
        r_dirty = arithmetic.check_entry(text_dirty, task)
        assert r_dirty["passed"] is False
        assert "not clean" in r_dirty["reason"]

        # Bad AND_UNC -> caught
        text_bad_unc = arithmetic.format_circuit(task["id"], 5, [0, 1], [2, 3], ops_good + [("AND_UNC", 0, 1, 4)])
        r_bad_unc = arithmetic.check_entry(text_bad_unc, task)
        assert r_bad_unc["passed"] is False
        assert "AND_UNC" in r_bad_unc["reason"]

    def test_rsqrt_and_arcsin_bounds_exactness(self):
        lo_r, hi_r, dom_r = arithmetic.targets({
            "spec": {"function": "rsqrt", "input_bits": 16, "output_bits": 16, "shift_bits": 7, "tolerance": 1}
        })
        assert sum(dom_r) == 49151
        assert lo_r[16385] <= 65534 <= hi_r[16385]

        lo_a, hi_a, dom_a = arithmetic.targets({
            "spec": {"function": "arcsin", "input_bits": 16, "output_bits": 16, "tolerance": 1}
        })
        assert sum(dom_a) == 65536
        assert lo_a[0] <= 65535 <= hi_a[0]

    def test_suite_loads_four_arithmetic_tasks(self):
        suite = verify.load_suite()
        assert "arithmetic" in suite["tracks"]
        arith_tasks = [t["id"] for t in suite["tasks"] if t["track"] == "arithmetic"]
        assert set(arith_tasks) == {
            "arithmetic.rsqrt-10b",
            "arithmetic.rsqrt-16b",
            "arithmetic.arcsin-16b",
            "arithmetic.mod-mul-12b",
        }


class TestArithmeticEpsDominance:
    def _entry(self, sid, ands, depth, anc):
        return {
            "submission_id": sid,
            "passed": True,
            "resources": {"and_count": ands, "and_depth": depth, "ancillas": anc},
        }

    def test_blocks_distant_ancilla_tradeoff(self):
        old = self._entry("old", 350, 100, 300)
        cand = self._entry("cand", 307, 42, 401)
        v = frontier.significance_verdict(cand, [old], Fraction(1, 20))
        assert v["is_significant"] is False

    def test_blocks_close_point_within_bar(self):
        old = self._entry("old", 100, 100, 100)
        cand = self._entry("cand", 96, 100, 100)
        v = frontier.significance_verdict(cand, [old], Fraction(1, 20))
        assert v["is_significant"] is False

    def test_accepts_weak_dominance_with_bar_cut(self):
        old = self._entry("old", 100, 100, 100)
        cand = self._entry("cand", 94, 100, 100)
        v = frontier.significance_verdict(cand, [old], Fraction(1, 20))
        assert v["is_significant"] is True
        assert v["witness"] == "old"
        assert v["advances_by"] == ["and_count"]
