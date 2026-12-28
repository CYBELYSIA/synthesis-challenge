"""Every verification runs with one BLAS thread, in the main process and in workers (verify/blas_threads.py, #429)."""

import json
import pathlib
import sys

import pytest

import blas_threads
import verify
import worker_pool

ROOT = pathlib.Path(__file__).resolve().parent.parent
CHEAP = "baseline-h2-4q-parity-ancillas"
# An exact entry whose float figures moved in their last bits with the BLAS threads before #429.
SENSITIVE = "hubbard-2x2-8q-ffft-hamming-weight"

linux_openblas = pytest.mark.skipif(not sys.platform.startswith("linux"), reason="the hold finds OpenBLAS on Linux")


def _counts_in_a_worker(_):
    import numpy  # noqa: F401
    import scipy.linalg  # noqa: F401
    return blas_threads.thread_counts()


def _receipt_in_a_worker(path):
    return verify.verify_submission_dir(path)


def _strip(receipt):
    out = json.loads(json.dumps(receipt))
    out.pop("verify_seconds", None)
    for m in out.get("members", {}).values():
        m.pop("verify_seconds", None)
    return out


@pytest.fixture
def many_threads():
    """Every OpenBLAS of this process at two threads, as in a process started with a thread per core."""
    import numpy  # noqa: F401
    import scipy.linalg  # noqa: F401
    libs = blas_threads._loaded_openblas()
    if len(libs) < 2:
        pytest.skip("numpy's and scipy's OpenBLAS are not both found")
    saved = [get() for get, _ in libs]
    for _, put in libs:
        put(2)
    if blas_threads.thread_counts() != [2] * len(libs):
        pytest.skip("this machine runs OpenBLAS with one thread only")
    yield libs
    for (_, put), n in zip(libs, saved):
        put(n)


@linux_openblas
def test_a_verification_in_this_process_holds_every_openblas_to_one_thread(many_threads, monkeypatch):
    seen = {}
    import scipy.linalg
    expm, search = scipy.linalg.expm, verify.phase_invariant_isometry_error

    def recording_expm(*a, **kw):
        seen["target"] = blas_threads.thread_counts()
        return expm(*a, **kw)

    def recording_search(*a, **kw):
        seen["search"] = blas_threads.thread_counts()
        return search(*a, **kw)

    monkeypatch.setattr(scipy.linalg, "expm", recording_expm)
    monkeypatch.setattr(verify, "phase_invariant_isometry_error", recording_search)
    monkeypatch.setattr(verify, "_TARGET_UNITARY_CACHE", {})
    receipt = verify.verify_submission_dir(ROOT / "submissions" / CHEAP)
    assert receipt["passed"]
    n = len(many_threads)
    # target_unitary runs expm on scipy's OpenBLAS; the rest of the circuit's check runs on numpy's.
    assert seen == {"target": [1] * n, "search": [1] * n}
    assert blas_threads.thread_counts() == [2] * n  # restored after
    with blas_threads.OneThread():
        with blas_threads.OneThread():
            assert blas_threads.thread_counts() == [1] * n
        assert blas_threads.thread_counts() == [1] * n
    assert blas_threads.thread_counts() == [2] * n


@linux_openblas
def test_a_worker_starts_with_one_thread():
    counts = list(worker_pool.map_in_processes(_counts_in_a_worker, [0], 1))[0]
    assert len(counts) >= 2 and set(counts) == {1}


@linux_openblas
def test_a_receipt_is_the_same_in_this_process_with_many_threads_as_in_a_worker(many_threads):
    path = ROOT / "submissions" / SENSITIVE
    here = verify.verify_submission_dir(path)
    there = list(worker_pool.map_in_processes(_receipt_in_a_worker, [path], 1))[0]
    assert here["passed"] and _strip(here) == _strip(there)
