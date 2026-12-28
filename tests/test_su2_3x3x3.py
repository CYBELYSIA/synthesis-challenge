"""spikes/su2_3x3x3.py: the 3 x 3 x 3 SU(2) instance is the pilot's smaller lattice, and its census is pinned."""

import pathlib
import sys

import pytest

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "spikes")]
su2 = pytest.importorskip("su2_3x3x3")


def test_the_3x3x3_instance_is_the_pilots_smaller_lattice():
    assert su2.SIZE == (3, 3, 3)
    tk = su2.g.su2_task(su2.SIZE)
    assert tk["target_qubits"] == 28
    assert len(tk["terms"]) == 15249
    assert abs(tk["lambda1_t"] - 491.1829) < 1e-3


def test_the_orders_are_the_criterias_and_the_grouping_partitions_the_terms():
    assert su2.ORDERS == (2, 4) and su2.EXPANSIONS == (2, 4)
    tk = su2.g.su2_task(su2.SIZE)
    groups = su2.g.su2_groups(tk)
    assert sum(len(g) for g in groups) == len(tk["terms"])
