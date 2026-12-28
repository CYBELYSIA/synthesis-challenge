"""Every verification runs with one BLAS thread, so that a receipt does not depend on the cores it ran on.

The last bits of what OpenBLAS computes depend on how many threads split a product or a factorization, so a
receipt's float figures (achieved_error, its bounds, the drift, the phase) differed in their last digits between a
run in the main process, with one thread per core, and one in a worker of verify/worker_pool.py, with one thread:
issue #429. `OneThread` holds every OpenBLAS loaded in the process, numpy's and scipy's, to one thread while a
verification runs and restores the counts after. verify.py wraps each entry point in it (`one_thread`), and
target_unitary, which loads scipy, with scipy's OpenBLAS loaded first; the certified path (certified.py,
local_blocks.py) uses it too.

The thread count an OpenBLAS starts with is read from the environment when it is loaded, so setting
OPENBLAS_NUM_THREADS after numpy is imported changes nothing; this calls openblas_set_num_threads on each library
instead. The libraries are found in /proc/self/maps, so the hold applies on Linux, where the board, the sweep and
the weekly reverify run; elsewhere it is a no-op, and worker_pool.py's workers still start with one thread from
their environment. One thread does not make two processors agree: OpenBLAS picks its kernels by processor, so the
last bits can still differ between runners. board_memo.py's audit compares those float figures with a tolerance.
"""

import functools

# The number of BLAS threads a verification runs with. This file is a verifier file, hashed whole into every memo key
# (site/board_memo.py), so a change here recomputes every receipt.
THREADS = 1

_PREFIXES = (("scipy_", "64_"), ("scipy_", ""), ("", "64_"), ("", ""))
_CACHE = {}  # path -> (get, set), or None for a library without them


def _loaded_openblas():
    """[(get, set)] for each OpenBLAS loaded in this process, found by path in /proc/self/maps."""
    import ctypes
    try:
        with open("/proc/self/maps") as maps:
            paths = sorted({line.split()[-1] for line in maps if "openblas" in line.lower() and "/" in line})
    except OSError:
        return []
    found = []
    for path in paths:
        if path in _CACHE:
            if _CACHE[path] is not None:
                found.append(_CACHE[path])
            continue
        _CACHE[path] = None
        try:
            lib = ctypes.CDLL(path)
        except OSError:
            continue
        for prefix, suffix in _PREFIXES:
            get = getattr(lib, f"{prefix}openblas_get_num_threads{suffix}", None)
            put = getattr(lib, f"{prefix}openblas_set_num_threads{suffix}", None)
            if get is not None and put is not None:
                _CACHE[path] = (get, put)
                found.append(_CACHE[path])
                break
    return found


def thread_counts():
    """The thread count of each OpenBLAS loaded in this process (for the tests)."""
    return [get() for get, _ in _loaded_openblas()]


class OneThread:
    """Every OpenBLAS loaded in this process held to THREADS threads, and restored after; nests.

    `scipy` loads scipy.linalg first, and with it scipy's own OpenBLAS, which would otherwise be loaded midway
    through a verification with a thread per core.
    """

    def __init__(self, scipy=False):
        self.scipy = scipy

    def __enter__(self):
        import numpy  # noqa: F401  (loads numpy's OpenBLAS, so that it can be found)
        if self.scipy:
            import scipy.linalg  # noqa: F401
        self.saved = []
        for get, put in _loaded_openblas():
            self.saved.append((put, get()))
            put(THREADS)
        return self

    def __exit__(self, *exc):
        for put, n in reversed(self.saved):
            put(n)


def one_thread(fn=None, *, scipy=False):
    """`fn` run under OneThread(scipy): a verifier entry point, or a function that loads scipy itself."""
    def wrap(fn):
        @functools.wraps(fn)
        def wrapper(*args, **kwargs):
            with OneThread(scipy=scipy):
                return fn(*args, **kwargs)
        return wrapper
    return wrap if fn is None else wrap(fn)
