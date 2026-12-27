"""Is SU(2) at j_max = 1/2 on the 3 x 3 x 3 hyperhoneycomb lattice ready as a task under the certified bound?

For `fieldnotes/2026-12-27-su2-hyperhoneycomb-3x3x3-pilot.md`, the retry of the 4 x 4 x 4 instance of
`fieldnotes/2026-12-27-gauge-3d-pilot.md`, which failed the term cap of 20,000. Not trusted code: nothing in
`verify/` imports it.

    uv run --frozen --group dev python spikes/su2_3x3x3.py census
    uv run --frozen --group dev python spikes/su2_3x3x3.py work
    uv run --frozen --group dev python spikes/su2_3x3x3.py work --grouping greedy

The expansion and the certified-bound measurement are those of `spikes/gauge_3d.py`, reused as they are:
`census` gives the qubits, terms and lambda_1 t, and `work` measures one step of Suzuki 2 and Suzuki 4 at
expansion orders 2 and 4 against the same 60,000,000-unit cap. Two groupings are measured: the spike's own,
greedy by X mask, and the generic greedy grouping of `baselines.commuting_groups`.
"""

import argparse
import os
import pathlib
import sys
import time

ROOT = pathlib.Path(os.environ.get("SYNTH_ROOT", pathlib.Path(__file__).resolve().parent.parent))
sys.path[:0] = [str(ROOT), str(ROOT / "spikes"), str(ROOT / "verify"), str(ROOT / "baselines")]
import baselines as b  # noqa: E402
import gauge_3d as g  # noqa: E402

SIZE = (3, 3, 3)
ORDERS = (2, 4)
EXPANSIONS = (2, 4)


def census():
    g.census([SIZE])


def work(grouping="gauge"):
    tk = g.su2_task(SIZE)
    print(f"SU(2) 3x3x3: {tk['target_qubits']} qubits, {len(tk['terms'])} terms, lambda_1 t "
          f"{tk['lambda1_t']:.4f}, grouping {grouping}, cap {g.MAX_WORK:,}", flush=True)
    original = g.su2_groups
    if grouping == "greedy":
        g.su2_groups = lambda t: b.commuting_groups([(p, float(c)) for p, c in t["terms"] if set(p) != {"I"}])
    try:
        for order in ORDERS:
            for expansion in EXPANSIONS:
                t0 = time.perf_counter()
                g.measure(tk, order, 1, expansion, g.MAX_WORK)
                print(f"  ({time.perf_counter() - t0:.0f} s)", flush=True)
    finally:
        g.su2_groups = original


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("command", choices=["census", "work"])
    ap.add_argument("--grouping", choices=["gauge", "greedy"], default="gauge")
    a = ap.parse_args()
    {"census": census, "work": lambda: work(a.grouping)}[a.command]()
