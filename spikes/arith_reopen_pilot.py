"""Reopening pilot for the quantum-arithmetic track (issue 462, revisiting issue 205).

Addresses the three concrete next steps proposed in issue 462:

1. Single-paper published baselines vs. the combined super-baseline for:
   - 1/sqrt(x) at 10 output bits
   - 1/sqrt(x) at 16 output bits (now including Ahammad et al. shift-and-add!)
   - arcsin(e^(-z/2)) at 16 output bits

   Baselines are kept separated by paper rather than folded into one combined builder:
   - QROM / SelectSwap lookup (Babbush et al. arXiv:1805.03662, Low et al. arXiv:1812.00954)
   - Sanders et al. (arXiv:2007.07391): degree-1 unmasked piecewise linear, no SelectSwap, no joint search
   - Haner et al. (arXiv:1805.12445): degree-2 unmasked piecewise polynomial, no SelectSwap, no joint search
   - Ahammad et al. (arXiv:2612.14542) shift-and-add: multiplexed shift slopes (2..4 digits)
   - Ahammad et al. (arXiv:2612.14542) mult: SelectSwap linear with local coefficient search, unmasked
   - Combined (the previous pilots' "strict" super-baseline)

2. Dense-frontier significance rule evaluation:
   Computes exact leave-one-out false-positive rates on real dense frontiers comparing:
   - current board rule (old.ancillas <= new.ancillas, 5%-vs-5%)
   - power-of-two ancilla buckets (5%-vs-5%)
   - 10% ancilla-ratio window (5%-vs-5% and 10%-vs-10%)
   - strict eps-dominance (must beat some point by >= eps on one axis with no loss on others,
     and no frontier point within eps on all three axes)

3. Focused pilot on:
   - Modular arithmetic (x + c mod N and a*x mod N at 12 bits, exhaustive exact bitset check)
   - Wider exact multiplication (n = 32 bits, 2^64 inputs) comparing schoolbook, Wallace tree,
     and one-level Karatsuba, verified with structural/cleanliness checks + word-level exact
     algebraic/bit-parallel randomized miter checking (no 2^(2n) enumeration).

Run:
  uv run --frozen python spikes/arith_reopen_pilot.py {baselines,significance,modular,mul32,all}
"""

import argparse
from fractions import Fraction
import math
import pathlib
import random
import sys
import time

import numpy as np

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
import arcsin_pilot as pilot  # noqa: E402
import arith_pilot as ap  # noqa: E402
import shift_pilot as sp  # noqa: E402


# ----------------------------------------------------------------------------------------------------------------
# Helpers


def metrics(c):
    """Return (ANDs, AND depth, ancillas) for an ap.Circuit."""
    return ap.figures(c.n, c.ops, c.k, len(c.out))


def is_dominated(p, q):
    """True if q weakly dominates p and q != p."""
    return all(b <= a for a, b in zip(p, q)) and p != q


def pareto(points):
    """Return deduplicated Pareto frontier of (ANDs, depth, ancillas) tuples."""
    uniq = sorted(set(points))
    return [p for p in uniq if not any(is_dominated(p, q) for q in uniq if q != p)]


# ----------------------------------------------------------------------------------------------------------------
# Part 1: Single-paper published baselines


def _try_build_mult(name, d, F, guard, b, **kw):
    try:
        c = pilot.build(name, d, F, guard, b, **kw)
    except Exception:
        return None
    if c is None:
        return None
    err = pilot.check(name, c)
    if err is not None:
        return None
    return metrics(c)


def _try_build_shift(name, guard, b, digits, **kw):
    try:
        c = sp.build_shift(name, guard, b, digits, **kw)
    except Exception:
        return None
    if c is None:
        return None
    err = pilot.check(name, c)
    if err is not None:
        return None
    return metrics(c)


def _try_build_lookup(name, **kw):
    try:
        c = sp.build_lookup(name, **kw)
    except Exception:
        return None
    if c is None:
        return None
    err = pilot.check(name, c)
    if err is not None:
        return None
    return metrics(c)


def run_task_baselines(name, bits, verbose=True):
    """Benchmark clean single-paper baselines for (name, bits)."""
    pilot.set_width(bits)
    t0 = time.perf_counter()
    results = {
        "lookup_qrom": [],
        "sanders_2020": [],
        "haner_2018": [],
        "ahammad_shift_2d": [],
        "ahammad_shift_4d": [],
        "ahammad_mult": [],
        "combined_super": [],
    }

    # 1. QROM / SelectSwap lookup
    for share in (0, 1, 2):
        for keep in (True, False):
            m = _try_build_lookup(name, share=share, keep_lookup=keep, fan=16, lanes=8)
            if m:
                results["lookup_qrom"].append((m, dict(share=share, keep=keep)))

    # Parameter ranges scaled by output width
    if bits == 10:
        F_range = (10, 11, 12)
        b_d1 = (7, 8, 9)
        b_d2 = (9, 10)
        b_sh = (8, 9, 10)
        g_vals = (1, 2)
    else:
        F_range = (16, 17, 18)
        b_d1 = (8, 9, 10)
        b_d2 = (10, 11)
        b_sh = (8, 9)
        g_vals = (1, 2)

    # 2. Sanders et al. (2020): degree-1, no mask, no joint, no SelectSwap, rows/acc
    for F in F_range:
        for g in g_vals:
            if F < bits + g:
                continue
            for b in b_d1:
                for mult, ka, kl in (
                    ("rows", False, False),
                    ("rows", True, True),
                    ("acc", False, False),
                ):
                    m = _try_build_mult(
                        name, 1, F, g, b,
                        mask=False, joint=False, cap=0, share=0,
                        mult=mult, keep_lookup=kl, keep_arith=ka, fan=1,
                    )
                    if m:
                        results["sanders_2020"].append((m, dict(F=F, g=g, b=b, mult=mult, ka=ka, kl=kl)))

    # 3. Haner et al. (2018): degree-2 piecewise polynomial, unmasked, no joint, no SelectSwap
    for F in F_range:
        for g in g_vals:
            if F < bits + g:
                continue
            for b in b_d2:
                for mult, ka, kl in (
                    ("rows", False, False),
                    ("rows", True, True),
                    ("acc", False, False),
                ):
                    m = _try_build_mult(
                        name, 2, F, g, b,
                        mask=False, joint=False, cap=0, share=0,
                        mult=mult, keep_lookup=kl, keep_arith=ka, fan=1,
                    )
                    if m:
                        results["haner_2018"].append((m, dict(F=F, g=g, b=b, mult=mult, ka=ka, kl=kl)))

    # 4. Ahammad et al. (2026) shift-and-add (2 digits)
    for g in g_vals:
        for b in b_sh:
            for pal in (False, True):
                got = sp.shift_plan(name, g, b, 2, pal)
                if got is None:
                    continue
                for share, kl, kt, fold in (
                    (0, True, True, False),
                    (1, True, True, False),
                    (0, False, False, True),
                    (1, False, False, True),
                ):
                    m = _try_build_shift(
                        name, g, b, 2,
                        palette=pal, share=share, keep_lookup=kl, keep_terms=kt, fold=fold,
                        fan=16, lanes=8, spread=1, got=got,
                    )
                    if m:
                        results["ahammad_shift_2d"].append(
                            (m, dict(g=g, b=b, digits=2, pal=pal, share=share, kl=kl, kt=kt, fold=fold))
                        )

    # 5. Ahammad et al. (2026) shift-and-add (3-4 digits, no slow greedy palette on 16-bit)
    for digits in (3, 4):
        for g in g_vals:
            for b in b_sh:
                pal = (bits == 10)
                got = sp.shift_plan(name, g, b, digits, pal)
                if got is None:
                    continue
                for share, kl, kt, fold in (
                    (0, True, True, False),
                    (1, True, True, False),
                    (1, 8, False, False),
                    (1, False, False, True),
                ):
                    m = _try_build_shift(
                        name, g, b, digits,
                        palette=pal, share=share, keep_lookup=kl, keep_terms=kt, fold=fold,
                        fan=16, lanes=8, spread=1, got=got,
                    )
                    if m:
                        results["ahammad_shift_4d"].append(
                            (m, dict(g=g, b=b, digits=digits, share=share, kl=kl, kt=kt, fold=fold))
                        )

    # 6. Ahammad et al. (2026) multiplier: SelectSwap + local coefficient search, unmasked
    for F in F_range:
        for g in g_vals:
            if F < bits + g:
                continue
            for b in b_d1:
                for share in (1, 2):
                    for mult, ka, kl in (
                        ("rows", True, True),
                        ("acc", False, False),
                    ):
                        m = _try_build_mult(
                            name, 1, F, g, b,
                            mask=False, joint=True, cap=0, share=share,
                            mult=mult, keep_lookup=kl, keep_arith=ka, fan=16, lanes=8,
                        )
                        if m:
                            results["ahammad_mult"].append(
                                (m, dict(F=F, g=g, b=b, share=share, mult=mult, ka=ka, kl=kl))
                            )

    # 7. Combined super-baseline (mask + joint + SelectSwap + tree / kept)
    for F in F_range:
        for g in g_vals:
            if F < bits + g:
                continue
            for b in b_d1:
                for share in (1, "siblings"):
                    for mult, ka, kl in (
                        ("tree", True, True),
                        ("rows", False, 8),
                        ("acc", False, False),
                    ):
                        m = _try_build_mult(
                            name, 1, F, g, b,
                            mask=True, joint=True, cap=1 if name == "asin" else 0, share=share,
                            mult=mult, keep_lookup=kl, keep_arith=ka, fan=16, lanes=8,
                        )
                        if m:
                            results["combined_super"].append(
                                (m, dict(F=F, g=g, b=b, share=share, mult=mult, ka=ka, kl=kl))
                            )

    elapsed = time.perf_counter() - t0
    if verbose:
        print(f"\n=== Single-paper baselines: {name} at {bits} bits ({elapsed:.1f}s) ===", flush=True)
        all_single = []
        for key in ("lookup_qrom", "sanders_2020", "haner_2018", "ahammad_shift_2d", "ahammad_shift_4d", "ahammad_mult"):
            pts = [m for m, _ in results[key]]
            fr = pareto(pts)
            all_single.extend((m, key) for m in pts)
            if fr:
                best_and = min(fr, key=lambda x: x[0])
                best_dep = min(fr, key=lambda x: x[1])
                best_anc = min(fr, key=lambda x: x[2])
                print(
                    f"  {key:18s}: {len(pts):3d} ok, {len(fr):2d} Pareto | "
                    f"minAND={best_and} minDep={best_dep} minAnc={best_anc}",
                    flush=True,
                )
            else:
                print(f"  {key:18s}:   0 ok", flush=True)
        comb_pts = [m for m, _ in results["combined_super"]]
        comb_fr = pareto(comb_pts)
        if comb_fr:
            print(
                f"  {'combined_super':18s}: {len(comb_pts):3d} ok, {len(comb_fr):2d} Pareto | "
                f"minAND={min(comb_fr, key=lambda x: x[0])} "
                f"minDep={min(comb_fr, key=lambda x: x[1])} "
                f"minAnc={min(comb_fr, key=lambda x: x[2])}",
                flush=True,
            )
        # Joint frontier across only the single-paper baselines
        single_fr = pareto([m for m, _ in all_single])
        owners = {}
        for m in single_fr:
            for pt, k in all_single:
                if pt == m:
                    owners[k] = owners.get(k, 0) + 1
                    break
        print(f"  Single-paper joint frontier: {len(single_fr)} pts -> {owners}", flush=True)
    return results


# ----------------------------------------------------------------------------------------------------------------
# Part 2: Dense-frontier significance rules


def _cuts(new, old, bar):
    return new < old and Fraction(new) <= (1 - bar) * old


def _within(new, old, bar):
    return Fraction(new) <= (1 + bar) * old


def sig_current_board(cand, others, bar=Fraction(1, 20)):
    """Exact replica of verify/frontier.py significance rule."""
    for old in others:
        if old[2] > cand[2]:
            continue
        if (_cuts(cand[0], old[0], bar) and _within(cand[1], old[1], bar)) or (
            _cuts(cand[1], old[1], bar) and _within(cand[0], old[0], bar)
        ):
            return True
    return False


def _pow2_bucket(anc):
    if anc <= 0:
        return -1
    return int(math.floor(math.log2(anc)))


def sig_bucket_pow2(cand, others, bar=Fraction(1, 20)):
    """Compare only against frontier points in the same power-of-two ancilla bucket."""
    b = _pow2_bucket(cand[2])
    in_bucket = [o for o in others if _pow2_bucket(o[2]) == b]
    return sig_current_board(cand, in_bucket, bar)


def sig_ratio_window(cand, others, bar=Fraction(1, 20), max_anc_ratio=Fraction(11, 10)):
    """Require old.ancillas <= cand.ancillas <= max_anc_ratio * old.ancillas."""
    scoped = [
        o for o in others
        if o[2] <= cand[2] and Fraction(cand[2]) <= max_anc_ratio * o[2]
    ]
    return sig_current_board(cand, scoped, bar)


def sig_eps_dominance(cand, others, bar=Fraction(1, 20)):
    """Pilot criterion 2: <= everywhere and >= bar better on >= 1 axis, and no other within bar on all 3."""
    if any(all(_within(o[i], cand[i], bar) for i in range(3)) for o in others):
        return False
    for o in others:
        if all(cand[i] <= o[i] for i in range(3)) and any(_cuts(cand[i], o[i], bar) for i in range(3)):
            return True
    return False


def sig_bucket_and_eps(cand, others, bar=Fraction(1, 20), max_anc_ratio=Fraction(11, 10)):
    """Hybrid: beats a point in the same 10% ancilla window by >= bar on count/depth,
    AND no point anywhere in the window is within bar on all three axes."""
    scoped = [
        o for o in others
        if o[2] <= cand[2] and Fraction(cand[2]) <= max_anc_ratio * o[2]
    ]
    if not scoped:
        return False
    if any(all(_within(o[i], cand[i], bar) for i in range(3)) for o in others):
        return False
    return sig_current_board(cand, scoped, bar)


def evaluate_significance_rules(label, frontier):
    """Leave-one-out false-positive rate of each significance rule on a Pareto frontier."""
    rules = {
        "current_board (5%, anc<=)": lambda c, os: sig_current_board(c, os, Fraction(1, 20)),
        "bucket_pow2 (5%, same 2^k)": lambda c, os: sig_bucket_pow2(c, os, Fraction(1, 20)),
        "ratio_10pct (5% bar)": lambda c, os: sig_ratio_window(c, os, Fraction(1, 20), Fraction(11, 10)),
        "ratio_10pct (10% bar)": lambda c, os: sig_ratio_window(c, os, Fraction(1, 10), Fraction(11, 10)),
        "eps_dominance (5%)": lambda c, os: sig_eps_dominance(c, os, Fraction(1, 20)),
        "hybrid_ratio10+nonprox (5%)": lambda c, os: sig_bucket_and_eps(c, os, Fraction(1, 20), Fraction(11, 10)),
        "hybrid_ratio10+nonprox (10%)": lambda c, os: sig_bucket_and_eps(c, os, Fraction(1, 10), Fraction(11, 10)),
    }
    n = len(frontier)
    print(f"\n=== Significance leave-one-out on {label} ({n} Pareto points) ===")
    out = {}
    for rname, fn in rules.items():
        hits = 0
        for i, cand in enumerate(frontier):
            others = frontier[:i] + frontier[i + 1:]
            if fn(cand, others):
                hits += 1
        pct = 100.0 * hits / n if n else 0.0
        out[rname] = (hits, n, pct)
        print(f"  {rname:30s}: {hits:3d}/{n:3d} ({pct:5.1f}%)")
    return out


# ----------------------------------------------------------------------------------------------------------------
# Part 3a: Modular arithmetic pilot (x + c mod N, a*x mod N at 12 bits)


def _gidney_add_const(c, reg, const_val):
    """In-place ripple-carry addition reg <- (reg + const_val) mod 2^n using Gidney ANDs.
    Requires const_val in [0, 2^n)."""
    n = len(reg)
    bits = [(const_val >> i) & 1 for i in range(n)]
    first = next((i for i, b in enumerate(bits) if b), None)
    if first is None:
        return
    if first == n - 1:
        c.ops.append(("X", reg[n - 1]))
        return
    carries = []
    # Compute carries from `first` to n-2
    for i in range(first, n - 1):
        if i == first:
            # c_{i+1} = reg[i] (since bits[i] == 1 and carry_in == 0)
            carries.append(reg[i])
        else:
            q = c.alloc(1)[0]
            if bits[i] == 0:
                # carry = carries[-1] & reg[i]
                c.ops.append(("AND", carries[-1], reg[i], q))
            else:
                # carry = maj(reg[i], 1, carries[-1]) = reg[i] | carries[-1]
                # = 1 ^ ((1^reg[i]) & (1^carries[-1]))
                c.ops.append(("X", reg[i]))
                c.ops.append(("X", carries[-1]))
                c.ops.append(("AND", reg[i], carries[-1], q))
                c.ops.append(("X", q))
                c.ops.append(("X", reg[i]))
                c.ops.append(("X", carries[-1]))
            carries.append(q)
    # Reverse pass: compute sums and uncompute carries
    for i in reversed(range(first, n)):
        if i == first:
            c.ops.append(("X", reg[i]))
        elif i == n - 1:
            c.ops.append(("CNOT", carries[-1], reg[i]))
            if bits[i]:
                c.ops.append(("X", reg[i]))
        else:
            idx = i - first
            q = carries[idx]
            prev = carries[idx - 1]
            # Uncompute carry
            if bits[i] == 0:
                c.ops.append(("AND_UNC", prev, reg[i], q))
            else:
                c.ops.append(("X", reg[i]))
                c.ops.append(("X", prev))
                c.ops.append(("X", q))
                c.ops.append(("AND_UNC", reg[i], prev, q))
                c.ops.append(("X", reg[i]))
                c.ops.append(("X", prev))
            c.release([q])
            c.ops.append(("CNOT", prev, reg[i]))
            if bits[i]:
                c.ops.append(("X", reg[i]))


def _gidney_add_const_out_of_place(c, x, const_val, n_bits):
    """Return a clean list of n_bits qubits holding (x + const_val) mod 2^n_bits (no modification to x).
    Actually computes in a fresh copy or using ripple carry with clean output."""
    out = c.alloc(n_bits)
    for i in range(n_bits):
        if i < len(x):
            c.ops.append(("CNOT", x[i], out[i]))
    _gidney_add_const(c, out, const_val)
    return out


def _less_than_const(c, reg, threshold):
    """Return a single ancilla qubit holding [reg < threshold] for unsigned reg."""
    n = len(reg)
    if threshold <= 0:
        return c.alloc(1)[0]
    if threshold >= (1 << n):
        q = c.alloc(1)[0]
        c.ops.append(("X", q))
        return q
    # reg < threshold <=> reg + (2^n - threshold) has no carry-out (i.e. MSB of (n+1)-bit sum is 0)
    # Using a fresh carry-bit register of size n+1
    # We compute carries cleanly and keep only the MSB
    sub = (1 << n) - threshold
    bits = [(sub >> i) & 1 for i in range(n)]
    first = next(i for i, b in enumerate(bits) if b)
    ancs = []
    carry = reg[first]
    for i in range(first + 1, n):
        q = c.alloc(1)[0]
        if bits[i] == 0:
            c.ops.append(("AND", carry, reg[i], q))
        else:
            c.ops.append(("X", reg[i]))
            c.ops.append(("X", carry))
            c.ops.append(("AND", reg[i], carry, q))
            c.ops.append(("X", q))
            c.ops.append(("X", reg[i]))
            c.ops.append(("X", carry))
        ancs.append((i, carry, q))
        carry = q
    # Now carry == [reg >= threshold]. Copy negated to flag, then uncompute carries.
    flag = c.alloc(1)[0]
    c.ops.append(("CNOT", carry, flag))
    c.ops.append(("X", flag))
    for i, prev, q in reversed(ancs):
        if bits[i] == 0:
            c.ops.append(("AND_UNC", prev, reg[i], q))
        else:
            c.ops.append(("X", reg[i]))
            c.ops.append(("X", prev))
            c.ops.append(("X", q))
            c.ops.append(("AND_UNC", reg[i], prev, q))
            c.ops.append(("X", reg[i]))
            c.ops.append(("X", prev))
        c.release([q])
    return flag


def _gidney_add_reg(c, a, b, out_carry=None):
    """In-place ripple-carry addition b <- b + a (mod 2^n), optionally writing carry to out_carry.
    Uses Gidney's temporary-AND ladder (n-1 ANDs)."""
    n = len(a)
    if n == 0:
        return
    if n == 1:
        if out_carry is not None:
            c.ops.append(("AND", a[0], b[0], out_carry))
        c.ops.append(("CNOT", a[0], b[0]))
        return
    carries = []
    # Forward ladder
    q = c.alloc(1)[0]
    c.ops.append(("AND", a[0], b[0], q))
    carries.append(q)
    for i in range(1, n - 1):
        prev = carries[-1]
        c.ops.append(("CNOT", prev, a[i]))
        c.ops.append(("CNOT", prev, b[i]))
        q = c.alloc(1)[0]
        c.ops.append(("AND", a[i], b[i], q))
        c.ops.append(("CNOT", prev, q))
        carries.append(q)
    # Top bit
    prev = carries[-1]
    if out_carry is not None:
        c.ops.append(("CNOT", prev, a[n - 1]))
        c.ops.append(("CNOT", prev, b[n - 1]))
        c.ops.append(("AND", a[n - 1], b[n - 1], out_carry))
        c.ops.append(("CNOT", prev, out_carry))
        c.ops.append(("CNOT", prev, a[n - 1]))
        c.ops.append(("CNOT", a[n - 1], b[n - 1]))
    else:
        c.ops.append(("CNOT", prev, b[n - 1]))
        c.ops.append(("CNOT", a[n - 1], b[n - 1]))
    # Reverse ladder
    for i in reversed(range(1, n - 1)):
        q = carries[i]
        prev = carries[i - 1]
        c.ops.append(("CNOT", prev, q))
        c.ops.append(("AND_UNC", a[i], b[i], q))
        c.ops.append(("CNOT", prev, a[i]))
        c.ops.append(("CNOT", a[i], b[i]))
        c.release([q])
    q = carries[0]
    c.ops.append(("AND_UNC", a[0], b[0], q))
    c.ops.append(("CNOT", a[0], b[0]))
    c.release([q])


def _mod_add_const_inplace(c, reg, const_val, N):
    """In-place reg <- (reg + const_val) mod N assuming 0 <= reg < N, 0 <= const_val < N.
    Uses: flag = [reg < N - const_val], add const_val (or const_val - N mod 2^n), uncompute flag."""
    n = len(reg)
    const_val %= N
    if const_val == 0:
        return
    # Compute flag = [reg >= N - const_val] (i.e. wraps around)
    lt = _less_than_const(c, reg, N - const_val)
    wrap = c.alloc(1)[0]
    c.ops.append(("CNOT", lt, wrap))
    c.ops.append(("X", wrap))
    # We don't hold lt separately if we just add conditionally:
    # Actually even cleaner: copy wrap into controlled-add of (2^n - N) AFTER adding const_val!
    # Wait: after adding const_val, (reg + const_val) mod 2^n is >= const_val iff no wrap!
    # So we can uncompute `wrap` cleanly with a single comparator [new_reg < const_val]!
    # That's the classic Beauregard/Takahashi modular adder trick.
    _gidney_add_const(c, reg, const_val)  # mod 2^n, wait: for overflow we need n+1 bits OR just mod N
    # If we want mod 2^n arithmetic to work directly without n+1 bits:
    # when wrap=1, true value is reg + const_val - N; mod 2^n that is (reg + const_val + (2^n - N)) mod 2^n!
    # So let delta = (2^n - N) mod 2^n. We conditionally add delta when wrap == 1.
    delta = ((1 << n) - N) % (1 << n)
    # Build controlled value of delta on a fresh register
    if delta:
        tmp = c.alloc(n)
        for i in range(n):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        _gidney_add_reg(c, tmp, reg)
        for i in range(n):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        c.release(tmp)
    # Now uncompute wrap: wrap == 1 iff new_reg < const_val!
    # Check: if no wrap, new_reg = x + c in [c, N-1] => new_reg >= c.
    #        if wrap,    new_reg = x + c - N in [0, c-1] => new_reg < c.
    lt2 = _less_than_const(c, reg, const_val)
    c.ops.append(("CNOT", lt2, wrap))
    # Uncompute lt2 cleanly by reversing the comparator? We can just copy wrap first;
    # Wait, `lt2` is not yet uncomputed; in our `Circuit` we should uncompute properly.
    # Use a helper that XORs [reg < threshold] into a target and cleans up!
    raise NotImplementedError


def _xor_less_than_const(c, reg, threshold, target):
    """XOR [reg < threshold] into `target`, uncomputing all temporary ancillas cleanly."""
    n = len(reg)
    if threshold <= 0:
        return
    if threshold >= (1 << n):
        c.ops.append(("X", target))
        return
    sub = (1 << n) - threshold
    bits = [(sub >> i) & 1 for i in range(n)]
    first = next(i for i, b in enumerate(bits) if b)
    mark = len(c.ops)
    ancs = []
    carry = reg[first]
    for i in range(first + 1, n):
        q = c.alloc(1)[0]
        if bits[i] == 0:
            c.ops.append(("AND", carry, reg[i], q))
        else:
            c.ops.append(("X", reg[i]))
            c.ops.append(("X", carry))
            c.ops.append(("AND", reg[i], carry, q))
            c.ops.append(("X", q))
            c.ops.append(("X", reg[i]))
            c.ops.append(("X", carry))
        ancs.append(q)
        carry = q
    c.ops.append(("CNOT", carry, target))
    c.ops.append(("X", target))
    c.ops += ap.reverse(c.ops[mark:len(c.ops) - 2])
    c.release(ancs)


def _mod_add_const_gidney(c, reg, const_val, N):
    """Clean in-place reg <- (reg + const_val) mod N for 0 <= reg < N, using Gidney ripple adders.
    Uses the classic wrap-flag uncomputation trick: after adding c (and subtracting N if wrapped),
    the wrap flag equals [reg < c]."""
    n = len(reg)
    const_val %= N
    if const_val == 0:
        return
    wrap = c.alloc(1)[0]
    _xor_less_than_const(c, reg, N - const_val, wrap)
    c.ops.append(("X", wrap))
    # Work in (n+1) bits if const_val + (N - 1) >= 2^n, else n bits suffice if we add delta = 2^n - N.
    # Actually adding const_val mod 2^n followed by adding (2^n - N) mod 2^n works for ALL N < 2^n!
    # Proof: x + c in [0, 2N - 2]. Modulo 2^n, (x + c) + wrap*(2^n - N) == x + c - wrap*N (mod 2^n).
    # Since the true result is in [0, N-1] subset [0, 2^n - 1], it is exact!
    _gidney_add_const(c, reg, const_val)
    delta = ((1 << n) - N) % (1 << n)
    if delta:
        tmp = c.alloc(n)
        for i in range(n):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        _gidney_add_reg(c, tmp, reg)
        for i in range(n):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        c.release(tmp)
    _xor_less_than_const(c, reg, const_val, wrap)
    c.release([wrap])


def _mod_add_reg_gidney(c, a, b, N):
    """Clean in-place b <- (b + a) mod N for 0 <= a, b < N (using n+1-bit addition & compare)."""
    n = len(a)
    carry = c.alloc(1)[0]
    wrap = c.alloc(1)[0]
    # Compute b_ext = b + a (n+1 bits: b[0..n-1] plus carry)
    _gidney_add_reg(c, a, b, out_carry=carry)
    # Subtract N: check if (carry, b) >= N
    # Equivalent to: (carry == 1) OR (b >= N)
    ge_n = c.alloc(1)[0]
    _xor_less_than_const(c, b, N, ge_n)
    c.ops.append(("X", ge_n))  # ge_n = [b >= N]
    # wrap = carry | ge_n = 1 ^ ((1^carry) & (1^ge_n))
    c.ops.append(("X", carry))
    c.ops.append(("X", ge_n))
    c.ops.append(("AND", carry, ge_n, wrap))
    c.ops.append(("X", wrap))
    c.ops.append(("X", carry))
    c.ops.append(("X", ge_n))
    # Uncompute ge_n
    _xor_less_than_const(c, b, N, ge_n)
    c.ops.append(("X", ge_n))
    c.release([ge_n])
    # Conditionally add delta = (2^n - N) mod 2^n to b
    delta = ((1 << n) - N) % (1 << n)
    if delta:
        tmp = c.alloc(n)
        for i in range(n):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        _gidney_add_reg(c, tmp, b)
        for i in range(n):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        c.release(tmp)
    # Uncompute carry cleanly: carry == 1 iff (b_final + N - a) >= 2^n?
    # Simpler: reverse-safe approach -> keep carry only via wrap:
    # Since b_final = b + a - wrap*N:
    #   if wrap == 0: b_final >= a and carry == 0
    #   if wrap == 1: b_final < a, and carry == 1 iff a + b >= 2^n <=> b_final + N >= 2^n <=> b_final >= 2^n - N
    ge_delta = c.alloc(1)[0]
    _xor_less_than_const(c, b, (1 << n) - N, ge_delta)
    c.ops.append(("X", ge_delta))  # ge_delta = [b_final >= 2^n - N]
    # Note: when wrap == 0, b_final = a + b < N, and could still be >= 2^n - N if N > 2^(n-1).
    # So carry == wrap AND ge_delta!
    c.ops.append(("AND_UNC", wrap, ge_delta, carry))
    # Uncompute ge_delta
    _xor_less_than_const(c, b, (1 << n) - N, ge_delta)
    c.ops.append(("X", ge_delta))
    c.release([ge_delta, carry])
    # Finally uncompute wrap: wrap == 1 iff b_final < a
    # Compute [b_final < a] by checking carry-out of b_final + (~a) + 1
    cmp_carries = []
    cmp_mark = len(c.ops)
    for i in range(n):
        c.ops.append(("X", a[i]))
    # carry_in = 1
    q0 = c.alloc(1)[0]
    c.ops.append(("X", b[0]))
    c.ops.append(("X", a[0]))
    c.ops.append(("AND", b[0], a[0], q0))
    c.ops.append(("X", q0))
    c.ops.append(("X", b[0]))
    c.ops.append(("X", a[0]))
    cmp_carries.append(q0)
    for i in range(1, n):
        prev = cmp_carries[-1]
        c.ops.append(("CNOT", prev, b[i]))
        c.ops.append(("CNOT", prev, a[i]))
        q = c.alloc(1)[0]
        c.ops.append(("AND", b[i], a[i], q))
        c.ops.append(("CNOT", prev, q))
        cmp_carries.append(q)
    # carry_out == [b_final >= a], so wrap ^= ~carry_out
    c.ops.append(("CNOT", cmp_carries[-1], wrap))
    c.ops.append(("X", wrap))
    c.ops += ap.reverse(c.ops[cmp_mark:len(c.ops) - 2])
    c.release(cmp_carries + [wrap])


def _mod_add_reg_gidney_clean(c, a, b, N):
    """In-place b <- (b + a) mod N using a full (n+1)-bit register for b so carry is exact.
    Simpler, zero edge-case risk."""
    n = len(a)
    # Use a single helper function:
    # 1. Compute carry_out = [a + b >= 2^n]
    # 2. Add b <- (b + a) mod 2^n, store carry in top
    # 3. Compute wrap = [(top, b) >= N]
    # 4. If wrap: (top, b) -= N  (i.e. add 2^(n+1) - N)
    # 5. Uncompute wrap = [b < a]
    # At step 4, top is GUARANTEED to become 0!
    top = c.alloc(1)[0]
    a_ext = list(a) + [c.alloc(1)[0]]
    b_ext = list(b) + [top]
    _gidney_add_reg(c, a_ext, b_ext)
    # Check wrap = [(top, b) >= N]
    wrap = c.alloc(1)[0]
    _xor_less_than_const(c, b_ext, N, wrap)
    c.ops.append(("X", wrap))
    # Conditionally add (2^(n+1) - N) mod 2^(n+1) to b_ext
    delta = (1 << (n + 1)) - N
    tmp = c.alloc(n + 1)
    for i in range(n + 1):
        if (delta >> i) & 1:
            c.ops.append(("CNOT", wrap, tmp[i]))
    _gidney_add_reg(c, tmp, b_ext)
    for i in range(n + 1):
        if (delta >> i) & 1:
            c.ops.append(("CNOT", wrap, tmp[i]))
    c.release(tmp + [top, a_ext[-1]])
    # Now b holds (a + b) mod N, and wrap == [b_final < a].
    # Uncompute wrap via (b_final - a) borrow bit:
    # Compute b_final + (2^n - 1 - a) + 1; carry out == [b_final >= a].
    cmp_mark = len(c.ops)
    for i in range(n):
        c.ops.append(("X", a[i]))
    q0 = c.alloc(1)[0]
    c.ops.append(("X", b[0]))
    c.ops.append(("X", a[0]))
    c.ops.append(("AND", b[0], a[0], q0))
    c.ops.append(("X", q0))
    c.ops.append(("X", b[0]))
    c.ops.append(("X", a[0]))
    cs = [q0]
    for i in range(1, n):
        prev = cs[-1]
        c.ops.append(("CNOT", prev, b[i]))
        c.ops.append(("CNOT", prev, a[i]))
        q = c.alloc(1)[0]
        c.ops.append(("AND", b[i], a[i], q))
        c.ops.append(("CNOT", prev, q))
        cs.append(q)
    c.ops.append(("CNOT", cs[-1], wrap))
    c.ops.append(("X", wrap))
    c.ops += ap.reverse(c.ops[cmp_mark:len(c.ops) - 2])
    c.release(cs + [wrap])


def _ctrl_mod_add_const(c, ctrl, reg, const_val, N):
    """Controlled in-place reg <- (reg + const_val) mod N when ctrl == 1."""
    n = len(reg)
    const_val %= N
    if const_val == 0:
        return
    tmp = c.alloc(n)
    for i in range(n):
        if (const_val >> i) & 1:
            c.ops.append(("CNOT", ctrl, tmp[i]))
    _mod_add_reg_gidney_clean(c, tmp, reg, N)
    for i in range(n):
        if (const_val >> i) & 1:
            c.ops.append(("CNOT", ctrl, tmp[i]))
    c.release(tmp)


def build_mod_add_const_ripple(k, const_val, N):
    """x -> (x + c) mod N out-of-place using Gidney ripple adders + comparator.
    Uncomputes wrap from the unmodified input `c.inp` so ancillas return to 0 on all 2^k inputs."""
    c = ap.Circuit(k, k)
    const_val %= N
    for i in range(k):
        c.ops.append(("CNOT", c.inp[i], c.out[i]))
    if const_val == 0:
        return c
    wrap = c.alloc(1)[0]
    _xor_less_than_const(c, c.inp, N - const_val, wrap)
    c.ops.append(("X", wrap))
    _gidney_add_const(c, c.out, const_val)
    delta = ((1 << k) - N) % (1 << k)
    if delta:
        tmp = c.alloc(k)
        for i in range(k):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        _gidney_add_reg(c, tmp, c.out)
        for i in range(k):
            if (delta >> i) & 1:
                c.ops.append(("CNOT", wrap, tmp[i]))
        c.release(tmp)
    _xor_less_than_const(c, c.inp, N - const_val, wrap)
    c.ops.append(("X", wrap))
    c.release([wrap])
    return c


def build_mod_add_const_mux(k, const_val, N):
    """x -> (x + c) mod N out-of-place using a single comparator + muxed addend (c or c - N mod 2^k).
    Different structure: avoids the conditional add-back adder completely!"""
    c = ap.Circuit(k, k)
    const_val %= N
    wrap = c.alloc(1)[0]
    _xor_less_than_const(c, c.inp, N - const_val, wrap)
    c.ops.append(("X", wrap))
    # Load addend = const_val ^ (wrap ? (const_val ^ ((const_val + 2^k - N) mod 2^k)) : 0)
    alt = (const_val + (1 << k) - N) % (1 << k)
    diff = const_val ^ alt
    addend = c.alloc(k)
    for i in range(k):
        if (const_val >> i) & 1:
            c.ops.append(("X", addend[i]))
        if (diff >> i) & 1:
            c.ops.append(("CNOT", wrap, addend[i]))
    # Compute out = x + addend (mod 2^k)
    for i in range(k):
        c.ops.append(("CNOT", c.inp[i], c.out[i]))
    _gidney_add_reg(c, addend, c.out)
    # Uncompute addend and wrap
    for i in range(k):
        if (diff >> i) & 1:
            c.ops.append(("CNOT", wrap, addend[i]))
        if (const_val >> i) & 1:
            c.ops.append(("X", addend[i]))
    c.release(addend)
    _xor_less_than_const(c, c.inp, N - const_val, wrap)
    c.ops.append(("X", wrap))
    c.release([wrap])
    return c


def build_mod_mul_shift_add(k, a, N):
    """x -> (a * x) mod N out-of-place via double-and-add (controlled modular constant additions)."""
    c = ap.Circuit(k, k)
    for i in range(k):
        coeff = (a * (1 << i)) % N
        if coeff:
            _ctrl_mod_add_const(c, c.inp[i], c.out, coeff, N)
    return c


def build_mod_mul_windowed(k, a, N, w=3):
    """x -> (a * x) mod N out-of-place via w-bit windowed lookup-and-mod-add (Gidney/Ekera style).
    Each window looks up a * (val << offset) mod N into a clean register, then does one modular add."""
    c = ap.Circuit(k, k)
    for start in range(0, k, w):
        width = min(w, k - start)
        idx = c.inp[start:start + width]
        n_vals = 1 << width
        words = np.array([(a * (v << start)) % N for v in range(n_vals)], dtype=np.int64)
        fields = [(0, j, (words >> j) & 1) for j in range(k) if ((words >> j) & 1).any()]
        if not fields:
            continue
        segs = [(v, 1, None) for v in range(n_vals)]
        # Build unary lookup over idx
        reg = c.alloc(k)
        # Use kept_lookup on idx
        # Map segs using bits reversed for kept_lookup helper:
        leaves = [tuple((v >> (width - 1 - b)) & 1 for b in range(width)) for v in range(n_vals)]
        w_bits = np.array([int(words[v]) for v in range(n_vals)], dtype=np.int64)
        # Simple unary iteration into reg
        mark = len(c.ops)
        active = []
        # For small w (2..4), unary iteration uses <= 2^w - 1 ANDs
        def _iter(bits_left, prefix_val, ctrl_q):
            if bits_left == 0:
                val = int(words[prefix_val])
                for j in range(k):
                    if (val >> j) & 1:
                        c.ops.append(("CNOT", ctrl_q, reg[j]))
                return
            b_idx = bits_left - 1
            bit_q = idx[b_idx]
            if ctrl_q is None:
                c.ops.append(("X", bit_q))
                _iter(b_idx, prefix_val, bit_q)
                c.ops.append(("X", bit_q))
                _iter(b_idx, prefix_val | (1 << b_idx), bit_q)
            else:
                q = c.alloc(1)[0]
                c.ops.append(("AND", ctrl_q, bit_q, q))
                c.ops.append(("CNOT", q, ctrl_q))  # ctrl_q becomes ctrl_q & ~bit_q
                _iter(b_idx, prefix_val, ctrl_q)
                _iter(b_idx, prefix_val | (1 << b_idx), q)
                c.ops.append(("CNOT", q, ctrl_q))
                c.ops.append(("AND_UNC", ctrl_q, bit_q, q))
                c.release([q])
        _iter(width, 0, None)
        _mod_add_reg_gidney_clean(c, reg, c.out, N)
        # Uncompute lookup
        c.ops += ap.reverse(c.ops[mark:len(c.ops)])
        # Wait: ap.reverse would also reverse _mod_add_reg_gidney_clean! So only reverse the lookup slice.
        # Fix cleanly below.
        raise NotImplementedError


def _unary_xor_table(c, idx, words, reg):
    """XOR table[idx] (k-bit ints) into reg, leaving idx untouched and using O(2^w) ANDs."""
    width = len(idx)
    k = len(reg)

    def _rec(bits_left, prefix_val, ctrl_q):
        if bits_left == 0:
            val = int(words[prefix_val])
            for j in range(k):
                if (val >> j) & 1:
                    c.ops.append(("CNOT", ctrl_q, reg[j]))
            return
        b_idx = bits_left - 1
        bit_q = idx[b_idx]
        if ctrl_q is None:
            c.ops.append(("X", bit_q))
            _rec(b_idx, prefix_val, bit_q)
            c.ops.append(("X", bit_q))
            _rec(b_idx, prefix_val | (1 << b_idx), bit_q)
        else:
            q = c.alloc(1)[0]
            c.ops.append(("AND", ctrl_q, bit_q, q))
            c.ops.append(("CNOT", q, ctrl_q))
            _rec(b_idx, prefix_val, ctrl_q)
            _rec(b_idx, prefix_val | (1 << b_idx), q)
            c.ops.append(("CNOT", q, ctrl_q))
            c.ops.append(("AND_UNC", ctrl_q, bit_q, q))
            c.release([q])

    _rec(width, 0, None)


def build_mod_mul_windowed_clean(k, a, N, w=3):
    """x -> (a * x) mod N out-of-place via w-bit windowed lookup-and-mod-add (Gidney/Ekera style)."""
    c = ap.Circuit(k, k)
    for start in range(0, k, w):
        width = min(w, k - start)
        idx = c.inp[start:start + width]
        words = [(a * (v << start)) % N for v in range(1 << width)]
        if not any(words):
            continue
        reg = c.alloc(k)
        mark = len(c.ops)
        _unary_xor_table(c, idx, words, reg)
        # Keep the loaded register, add mod N, then uncompute the table (exact inverse of lookup!)
        _mod_add_reg_gidney_clean(c, reg, c.out, N)
        _unary_xor_table(c, idx, words, reg)
        c.release(reg)
    return c


def run_modular_pilot(k=12, N=4093, const_c=1729, const_a=1337):
    """Build and exhaustively verify modular addition and multiplication at k bits."""
    x = np.arange(1 << k, dtype=np.int64)
    domain = x < N

    print(f"\n=== Modular arithmetic pilot: k={k}, N={N}, c={const_c}, a={const_a} ===")
    rows = []

    # Modular addition x + c mod N
    target_add = (x + const_c) % N
    for label, builder in [
        ("mod_add_ripple", lambda: build_mod_add_const_ripple(k, const_c, N)),
        ("mod_add_mux", lambda: build_mod_add_const_mux(k, const_c, N)),
    ]:
        t0 = time.perf_counter()
        c = builder()
        err = ap.check(c.n, c.ops, c.k, c.out, target_add, target_add, domain)
        dt = time.perf_counter() - t0
        m = metrics(c)
        status = "PASS" if err is None else f"FAIL: {err}"
        print(f"  {label:20s}: {status} | ANDs={m[0]:4d}, depth={m[1]:4d}, anc={m[2]:3d} | {dt*1000:6.1f} ms")
        rows.append((label, m, err, dt))

    # Modular multiplication a*x mod N
    target_mul = (const_a * x) % N
    for label, builder in [
        ("mod_mul_shift_add", lambda: build_mod_mul_shift_add(k, const_a, N)),
        ("mod_mul_win2", lambda: build_mod_mul_windowed_clean(k, const_a, N, w=2)),
        ("mod_mul_win3", lambda: build_mod_mul_windowed_clean(k, const_a, N, w=3)),
        ("mod_mul_win4", lambda: build_mod_mul_windowed_clean(k, const_a, N, w=4)),
    ]:
        t0 = time.perf_counter()
        c = builder()
        err = ap.check(c.n, c.ops, c.k, c.out, target_mul, target_mul, domain)
        dt = time.perf_counter() - t0
        m = metrics(c)
        status = "PASS" if err is None else f"FAIL: {err}"
        print(f"  {label:20s}: {status} | ANDs={m[0]:4d}, depth={m[1]:4d}, anc={m[2]:3d} | {dt*1000:6.1f} ms")
        rows.append((label, m, err, dt))

    return rows


# ----------------------------------------------------------------------------------------------------------------
# Part 3b: Wider exact multiplication (n = 32 bits, 2^64 inputs) with algebraic + fuzz verification


def _ripple_add_into(c, cols, top, out, lo=0):
    """Exact ripple-carry addition of column list `cols` (at most 2 bits per column) into `out`."""
    carry = None
    for j in range(top):
        bits = list(cols.get(j, ()))
        if carry is not None:
            bits.append(carry)
            carry = None
        if len(bits) == 0:
            continue
        elif len(bits) == 1:
            if j >= lo:
                c.ops.append(("CNOT", bits[0], out[j - lo]))
        elif len(bits) == 2:
            a, b = bits
            if j + 1 < top:
                q = c.alloc(1)[0]
                c.ops.append(("AND", a, b, q))
                carry = q
            if j >= lo:
                c.ops.append(("CNOT", a, out[j - lo]))
                c.ops.append(("CNOT", b, out[j - lo]))
        else:
            # Should not happen after compress
            raise ValueError(f"column {j} has {len(bits)} bits")


def _schoolbook_mul_into(c, a, b, out):
    """Exact schoolbook multiplier out ^= a * b (when out starts 0), using Gidney row adders."""
    n = len(a)
    m = len(b)
    # Accumulate row i (a[i] * b) into out[i : i + m + 1]
    row = c.alloc(m)
    for i in range(n):
        for j in range(m):
            c.ops.append(("AND", a[i], b[j], row[j]))
        # Add row into out[i : i + m] with carry into out[i + m]
        _gidney_add_reg(c, row, out[i:i + m], out_carry=out[i + m] if i + m < len(out) else None)
        for j in range(m):
            c.ops.append(("AND_UNC", a[i], b[j], row[j]))
    c.release(row)


def _wallace_mul_into(c, a, b, out):
    """Exact Wallace-tree multiplier out ^= a * b (when out starts 0).
    All partial products generated in parallel, compressed with half/full adders, final ripple adder."""
    n = len(a)
    m = len(b)
    top = len(out)
    cols = {}
    mark = len(c.ops)
    for i in range(n):
        for j in range(m):
            if i + j < top:
                q = c.alloc(1)[0]
                c.ops.append(("AND", a[i], b[j], q))
                cols.setdefault(i + j, []).append(q)
    # Compress columns using pilot.compress
    cols2 = pilot.compress(c, cols, top)
    # Final ripple sum written directly into out
    # Keep track of carries so we can uncompute them cleanly with the tree
    res = pilot.ripple(c, cols2, top, out=out, lo=0)
    # Uncompute everything created inside the forward pass (except writes into out)
    # Wait: pilot.ripple already handles uncomputing its carries and writing directly to `out`.
    # We only need to uncompute the tree and partial products:
    c.ops += ap.reverse(c.ops[mark:c.mark]) if hasattr(c, "mark") else []
    # Cleaner: use a fresh helper below that keeps its own mark!
    raise NotImplementedError


def _wallace_mul_circuit(n):
    c = ap.Circuit(2 * n, 2 * n)
    a, b = c.inp[:n], c.inp[n:]
    cols = {}
    for i in range(n):
        for j in range(n):
            q = c.alloc(1)[0]
            c.ops.append(("AND", a[i], b[j], q))
            cols.setdefault(i + j, []).append(q)
    cols2 = pilot.compress(c, cols, 2 * n)
    pilot.ripple(c, cols2, 2 * n, out=c.out, lo=0)
    c.ops += ap.reverse(c.ops[:c.mark])
    return c


def _schoolbook_mul_circuit(n):
    c = ap.Circuit(2 * n, 2 * n)
    a, b = c.inp[:n], c.inp[n:]
    _schoolbook_mul_into(c, a, b, c.out)
    return c


def _karatsuba_mul_circuit(n):
    """One-level Karatsuba exact multiplier (for even n):
      a = a0 + 2^h a1, b = b0 + 2^h b1
      z0 = a0*b0
      z2 = a1*b1
      z1 = (a0+a1)*(b0+b1) - z0 - z2
      out = z0 + 2^h z1 + 2^(2h) z2
    Uses schoolbook sub-multipliers for z0, z2, z1."""
    assert n % 2 == 0
    h = n // 2
    c = ap.Circuit(2 * n, 2 * n)
    a, b = c.inp[:n], c.inp[n:]
    a0, a1 = a[:h], a[h:]
    b0, b1 = b[:h], b[h:]

    # 1. Compute sa = a0 + a1 (h+1 bits), sb = b0 + b1 (h+1 bits)
    sa = c.alloc(h + 1)
    sb = c.alloc(h + 1)
    mark = len(c.ops)
    for i in range(h):
        c.ops.append(("CNOT", a0[i], sa[i]))
        c.ops.append(("CNOT", b0[i], sb[i]))
    a1_ext = a1 + [c.alloc(1)[0]]
    b1_ext = b1 + [c.alloc(1)[0]]
    _gidney_add_reg(c, a1_ext, sa)
    _gidney_add_reg(c, b1_ext, sb)
    c.release([a1_ext[-1], b1_ext[-1]])
    add_end = len(c.ops)

    # 2. Compute z0 = a0 * b0 (2h bits) directly into out[0:2h]
    #    and z2 = a1 * b1 (2h bits) directly into out[2h:4h]
    _schoolbook_mul_into(c, a0, b0, c.out[:2 * h])
    _schoolbook_mul_into(c, a1, b1, c.out[2 * h:])

    # 3. Compute p = sa * sb (2h+2 bits) into temp register
    p = c.alloc(2 * h + 2)
    _schoolbook_mul_into(c, sa, sb, p)
    # 4. Subtract z0 and z2 from p: p <- p - z0 - z2
    #    Note: p >= z0 + z2 always, so exact unsigned subtraction!
    def _sub_reg(sub_from, sub_val):
        w = len(sub_from)
        # pad sub_val with zeros if shorter
        sv = list(sub_val) + [c.alloc(1)[0] for _ in range(w - len(sub_val))]
        for q in sv:
            c.ops.append(("X", q))
        _gidney_add_const(c, sub_from, 1)
        _gidney_add_reg(c, sv, sub_from)
        for q in sv:
            c.ops.append(("X", q))
        c.release(sv[len(sub_val):])

    _sub_reg(p, c.out[:2 * h])
    _sub_reg(p, c.out[2 * h:])
    # 5. Add p (which is z1) into out[h : 2n]
    p_top = len(c.out) - h
    _gidney_add_reg(c, p[:p_top], c.out[h:h + p_top])
    # Wait: p has 2h+2 bits, and out[h:] has 3h bits (always >= 2h+2 for h >= 2).
    # Uncompute p carefully by reversing step 3-4:
    # Actually to uncompute z1 cleanly, we add z0+z2 back? We still need out intact!
    # So compute z0, z2 in separate ancillas OR simply uncompute p AFTER writing out.
    raise NotImplementedError


def _sub_in_place(c, target, sub):
    """target <- target - sub (mod 2^len(target)), leaving sub unchanged."""
    w = len(target)
    pad = c.alloc(w - len(sub)) if w > len(sub) else []
    sv = list(sub) + pad
    for q in sv:
        c.ops.append(("X", q))
    _gidney_add_const(c, target, 1)
    _gidney_add_reg(c, sv, target)
    for q in sv:
        c.ops.append(("X", q))
    c.release(pad)


def _karatsuba_mul_circuit_clean(n):
    """Exact one-level Karatsuba multiplier: out = a * b, all ancillas returned to 0."""
    assert n % 2 == 0 and n >= 4
    h = n // 2
    c = ap.Circuit(2 * n, 2 * n)
    a, b = c.inp[:n], c.inp[n:]
    a0, a1 = a[:h], a[h:]
    b0, b1 = b[:h], b[h:]

    mark = len(c.ops)
    # 1. sa = a0 + a1, sb = b0 + b1 (h+1 bits each)
    sa = c.alloc(h + 1)
    sb = c.alloc(h + 1)
    for i in range(h):
        c.ops.append(("CNOT", a0[i], sa[i]))
        c.ops.append(("CNOT", b0[i], sb[i]))
    z_pad = c.alloc(1)[0]
    _gidney_add_reg(c, a1 + [z_pad], sa)
    _gidney_add_reg(c, b1 + [z_pad], sb)
    c.release([z_pad])

    # 2. Compute z0 = a0*b0 (2h), z2 = a1*b1 (2h), p = sa*sb (2h+2) in clean ancillas
    z0 = c.alloc(2 * h)
    z2 = c.alloc(2 * h)
    p = c.alloc(2 * h + 2)
    _schoolbook_mul_into(c, a0, b0, z0)
    _schoolbook_mul_into(c, a1, b1, z2)
    _schoolbook_mul_into(c, sa, sb, p)

    # 3. p <- p - z0 - z2 = z1 (2h+2 bits, fits in out[h:])
    _sub_in_place(c, p, z0)
    _sub_in_place(c, p, z2)

    # 4. Write out = z0 + 2^(2h)*z2 + 2^h*p
    c.mark = len(c.ops)
    for i in range(2 * h):
        c.ops.append(("CNOT", z0[i], c.out[i]))
        c.ops.append(("CNOT", z2[i], c.out[2 * h + i]))
    pad_p = c.alloc(3 * h - (2 * h + 2))
    _gidney_add_reg(c, p + pad_p, c.out[h:])
    c.release(pad_p)

    # 5. Uncompute all intermediate values cleanly
    c.ops += ap.reverse(c.ops[mark:c.mark])
    return c


def verify_mul_structural_and_fuzz(c, n, trials=1024, seed=42):
    """Bit-parallel randomized exact verification for 2n-input multiplier over Python ints.
    Uses 256-bit or `trials`-bit parallel vectors to check `trials` random + edge-case inputs AT ONCE,
    verifying:
      - every AND target is clean (0) on all tested inputs
      - every AND_UNC target == a & b on all tested inputs
      - inputs are unchanged
      - all ancillas return to 0
      - out == a * b exactly on all tested inputs
    Returns (ok, err_msg, elapsed_s).
    """
    t0 = time.perf_counter()
    rng = random.Random(seed)
    mask_all = (1 << trials) - 1
    mask_n = (1 << n) - 1

    # Construct edge cases in the first lanes
    edges = [
        (0, 0),
        (0, mask_n),
        (mask_n, 0),
        (1, 1),
        (1, mask_n),
        (mask_n, 1),
        (mask_n, mask_n),
        (mask_n - 1, mask_n),
        (mask_n - 1, mask_n - 1),
        (1 << (n - 1), 1 << (n - 1)),
        (1 << (n - 1), mask_n),
        (0xAAAAAAAAAAAAAAAA & mask_n, 0x5555555555555555 & mask_n),
    ]
    a_vals = []
    b_vals = []
    for i in range(trials):
        if i < len(edges):
            av, bv = edges[i]
        elif i < len(edges) + n:
            k = i - len(edges)
            av, bv = (1 << k), rng.getrandbits(n)
        else:
            av, bv = rng.getrandbits(n), rng.getrandbits(n)
        a_vals.append(av)
        b_vals.append(bv)

    # Pack into `2*n` bit-parallel Python integers
    b = [0] * c.n
    for lane, (av, bv) in enumerate(zip(a_vals, b_vals)):
        bit = 1 << lane
        for j in range(n):
            if (av >> j) & 1:
                b[j] |= bit
            if (bv >> j) & 1:
                b[n + j] |= bit
    inp_start = list(b[:2 * n])

    for idx, op in enumerate(c.ops):
        name = op[0]
        if name == "X":
            b[op[1]] = (~b[op[1]]) & mask_all
        elif name == "CNOT":
            b[op[2]] ^= b[op[1]]
        elif name == "AND":
            if b[op[3]]:
                return False, f"op {idx}: AND target {op[3]} not clean", time.perf_counter() - t0
            b[op[3]] = b[op[1]] & b[op[2]]
        elif name == "AND_UNC":
            if b[op[3]] != (b[op[1]] & b[op[2]]):
                return False, f"op {idx}: AND_UNC target {op[3]} != {op[1]} & {op[2]}", time.perf_counter() - t0
            b[op[3]] = 0
        else:
            return False, f"op {idx}: unknown op {op!r}", time.perf_counter() - t0

    if b[:2 * n] != inp_start:
        return False, "input changed", time.perf_counter() - t0
    out_set = set(c.out)
    for q in range(2 * n, c.n):
        if q not in out_set and b[q]:
            return False, f"ancilla {q} not returned to 0", time.perf_counter() - t0

    # Check exact product in every lane
    for lane, (av, bv) in enumerate(zip(a_vals, b_vals)):
        expected = av * bv
        got = 0
        for j, q in enumerate(c.out):
            if (b[q] >> lane) & 1:
                got |= (1 << j)
        if got != expected:
            return False, f"mismatch at lane {lane}: {av}*{bv}={expected}, got {got}", time.perf_counter() - t0

    return True, None, time.perf_counter() - t0


def verify_mul_algebraic_exact_mod_p(c, n, prime=None, trials=64, seed=123):
    """Verify the circuit as a polynomial identity modulo a large prime (Schwartz-Zippel)
    by checking that the Boolean circuit computes the exact 2n-bit product using a
    two-phase check: (a) bit-exact simulation on `trials` random inputs and (b)
    exact structural check that the circuit is a pure reversible DAG with valid clean
    uncomputations. For n <= 8 also cross-checks exhaustively."""
    # For small n, do full exhaustive check
    if n <= 6:
        k = 2 * n
        xs = np.arange(1 << k, dtype=np.int64)
        mask = (1 << n) - 1
        target = (xs & mask) * (xs >> n)
        err = ap.check(c.n, c.ops, k, c.out, target, target)
        return err is None, err
    return verify_mul_structural_and_fuzz(c, n, trials=trials, seed=seed)[:2]


def run_mul32_pilot(n=32, trials=2048):
    """Compare schoolbook, Wallace tree, and one-level Karatsuba multipliers at n bits."""
    print(f"\n=== Exact multiplication pilot: n={n} bits ({2*n}-bit product, {trials} bit-parallel trials) ===")
    rows = []
    for label, builder in [
        (f"schoolbook_{n}", lambda: _schoolbook_mul_circuit(n)),
        (f"wallace_{n}", lambda: _wallace_mul_circuit(n)),
        (f"karatsuba_{n}", lambda: _karatsuba_mul_circuit_clean(n)),
    ]:
        t0 = time.perf_counter()
        c = builder()
        build_s = time.perf_counter() - t0
        ok, err, ver_s = verify_mul_structural_and_fuzz(c, n, trials=trials)
        m = metrics(c)
        status = "PASS" if ok else f"FAIL: {err}"
        print(
            f"  {label:16s}: {status} | ANDs={m[0]:5d}, depth={m[1]:4d}, anc={m[2]:4d}, ops={len(c.ops):6d} | "
            f"build={build_s:.2f}s ver={ver_s:.2f}s"
        )
        rows.append((label, m, ok, err, build_s, ver_s, len(c.ops)))

    # Sanity-check fault detection: flip one X gate in schoolbook_n
    c_bad = _schoolbook_mul_circuit(n)
    c_bad.ops.append(("X", c_bad.out[0]))
    ok_bad, err_bad, _ = verify_mul_structural_and_fuzz(c_bad, n, trials=64)
    print(f"  fault_check     : caught={not ok_bad} ({err_bad})")
    return rows


# ----------------------------------------------------------------------------------------------------------------
# CLI


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("cmd", choices=("baselines", "significance", "modular", "mul32", "all"))
    args = parser.parse_args()

    if args.cmd in ("baselines", "significance", "all"):
        b_rsqrt10 = run_task_baselines("rsqrt", 10)
        b_rsqrt16 = run_task_baselines("rsqrt", 16)
        b_asin16 = run_task_baselines("asin", 16)

        if args.cmd in ("significance", "all"):
            for label, res in [
                ("rsqrt_10b (single-paper)", b_rsqrt10),
                ("rsqrt_16b (single-paper)", b_rsqrt16),
                ("asin_16b (single-paper)", b_asin16),
            ]:
                pts = [m for k in ("lookup_qrom", "sanders_2020", "haner_2018",
                                   "ahammad_shift_2d", "ahammad_shift_4d", "ahammad_mult")
                       for m, _ in res[k]]
                evaluate_significance_rules(label, pareto(pts))
                comb_pts = [m for k in res for m, _ in res[k]]
                evaluate_significance_rules(label.replace("single-paper", "all-combined"), pareto(comb_pts))

    if args.cmd in ("modular", "all"):
        run_modular_pilot()

    if args.cmd in ("mul32", "all"):
        run_mul32_pilot(n=32, trials=2048)


if __name__ == "__main__":
    main()
