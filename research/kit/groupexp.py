"""Exponentials of commuting groups with one rotation per distinct eigenvalue (arXiv:2209.03478).

Mukhopadhyay, Wiebe and Zhang show that exp(-i t H), for H a sum of commuting Pauli strings, needs at most m
(controlled) rotations, with m the number of distinct non-zero eigenvalues of H up to sign: diagonalise H, mark the
basis states of each eigenvalue size in a clean ancilla, rotate once, unmark. This module builds that construction
where the marked set is simple enough to be cheap:

- a group is split into blocks of strings with X or Y on the same qubits (one double excitation, one hopping term);
- a block's phase phi(x) is tabulated after the kit's diagonalising Clifford, on the qubits its Z images touch;
- a constant shift s of phi is free (a global phase), or on a controlled task a phase of the control;
- each size |theta| of phi - s is one *piece* when its states form an affine subspace A and the sign there is
  (-1) to an affine function l: CNOTs make A a set of literals, 4-T logical ANDs (baselines._logical_and) write their
  AND into clean ancillas, and the piece is an Rz on that AND (l constant on A), or an Rz on l controlled by it
  (rotations.controlled, two axis words). On a controlled task the control is one more literal.

A block is built so only when every size is a piece within the ancillas, and when that has fewer T gates than the
block's ordinary circuit at the same precision; otherwise it keeps the ordinary one. The rule reads only the
strings, their coefficients and the precision. `exponential` has the signature of formulas.exponential, plus a
`shifts` list that collects the control phases a controlled task owes.
"""

import itertools
import math

import baselines as b
import numpy as np

from . import formulas, groups as grouping, rotations

TOL = 1e-12


def xy_mask(pauli):
    return tuple(q for q, ch in enumerate(pauli) if ch in "XY")


def blocks(group):
    """The group's terms, split by the qubits on which they have X or Y, in the order of first appearance."""
    out = {}
    for term in group:
        out.setdefault(xy_mask(term[0]), []).append(term)
    return list(out.values())


def phase_table(block):
    """(frame, support, phi): the diagonalising Clifford, the qubits its images touch, and phi over them.

    exp(-i dt sum c P) = frame^dag exp(-i dt phi(x)) frame, with x the bits of `support` (bit k of x is support[k]).
    """
    frame, images = grouping.diagonalise([p for p, _ in block])
    support = sorted({q for _, z in images for q, ch in enumerate(z) if ch == "Z"})
    where = {q: k for k, q in enumerate(support)}
    masks = [(sum(1 << where[q] for q, ch in enumerate(z) if ch == "Z"), s * c) for (_, c), (s, z) in zip(block, images)]
    phi = [math.fsum(c * (-1) ** bin(x & m).count("1") for m, c in masks) for x in range(1 << len(support))]
    return frame, support, phi


def _rref(rows, width):
    """Reduced row echelon form of augmented rows (mask, bit) over GF(2): [(mask, bit, pivot)]."""
    out = []
    for mask, bit in rows:
        for m, v, p in out:
            if mask >> p & 1:
                mask, bit = mask ^ m, bit ^ v
        if not mask:
            if bit:
                raise ValueError("inconsistent")
            continue
        p = mask.bit_length() - 1
        out = [(m ^ mask, v ^ bit, q) if m >> p & 1 else (m, v, q) for m, v, q in out]
        out.append((mask, bit, p))
    return out


def affine(points, width):
    """(x0, basis of the directions) if the set of ints `points` is an affine subspace of GF(2)^width, else None."""
    pts = sorted(points)
    if len(pts) & (len(pts) - 1):
        return None
    x0, basis = pts[0], []
    for p in pts:
        v = p ^ x0
        for w in basis:
            v = min(v, v ^ w)
        if v:
            basis.append(v)
    if 1 << len(basis) != len(pts):
        return None
    return x0, basis


def constraints(x0, basis, width):
    """Rows (mask, bit) with A = {x : popcount(mask & x) = bit mod 2 for each row}, in reduced echelon form."""
    rows = []
    for mask in range(1, 1 << width):
        if all(bin(mask & v).count("1") % 2 == 0 for v in basis):
            reduced = mask
            for m, _, p in rows:
                if reduced >> p & 1:
                    reduced ^= m
            if reduced:
                rows = _rref([(m, v) for m, v, _ in rows] + [(mask, bin(mask & x0).count("1") % 2)], width)
        if len(rows) == width - len(basis):
            break
    return rows


def character(x0, basis, sign):
    """(l, c) with sign(x) = (-1)^(l.x + c) on A = x0 + span(basis), or None. sign maps x to +1 or -1."""
    s0 = sign(x0)
    values = [0 if sign(x0 ^ v) == s0 else 1 for v in basis]
    for subset in range(1 << len(basis)):  # the sign must be a character on the directions
        v, parity = 0, 0
        for i, w in enumerate(basis):
            if subset >> i & 1:
                v, parity = v ^ w, parity ^ values[i]
        if (0 if sign(x0 ^ v) == s0 else 1) != parity:
            return None
    width = max([x0.bit_length(), *(w.bit_length() for w in basis), 1])
    l = next(m for m in range(1 << width)
             if all(bin(m & w).count("1") % 2 == v for w, v in zip(basis, values)))  # the lightest such l
    return l, (0 if s0 > 0 else 1) ^ (bin(l & x0).count("1") % 2)


def pieces(phi, width, shift):
    """[(rows, l, c, theta)] for phi - shift, one per size, or None if a size is not a piece."""
    sizes = {}
    for x, v in enumerate(phi):
        v -= shift
        if abs(v) > TOL:
            sizes.setdefault(round(abs(v), 10), []).append(x)
    out = []
    for theta, points in sizes.items():
        found = affine(points, width)
        if found is None:
            return None
        x0, basis = found
        sign = lambda x: 1 if phi[x] - shift > 0 else -1  # noqa: E731
        chi = character(x0, basis, sign)
        if chi is None:
            return None
        out.append((constraints(x0, basis, width), chi[0], chi[1], abs(phi[x0] - shift)))
    return out


def _and_ladder(literals, ancillas):
    """(gates, qubit): the AND of the literal qubits written into clean ancillas, and the qubit that holds it."""
    if len(literals) == 1:
        return [], literals[0]
    if len(literals) - 1 > len(ancillas):
        raise ValueError("not enough ancillas")
    gates, top = b._logical_and(literals[0], literals[1], ancillas[0]), ancillas[0]
    for k, q in enumerate(literals[2:], start=1):
        gates += b._logical_and(top, q, ancillas[k])
        top = ancillas[k]
    return gates, top


def piece_gates(piece, dt, support, synth, precision, ancillas, offset, control):
    """exp(-i dt theta (-1)^(l.x + c)) on the states of A, and nothing elsewhere (up to a global phase)."""
    rows, l, c, theta = piece
    qubit = lambda k: support[k] + offset  # noqa: E731
    network = []
    for mask, _, p in rows:  # bit p of x now holds the row's parity
        network += [["CNOT", qubit(k), qubit(p)] for k in range(len(support)) if k != p and mask >> k & 1]
    for mask, bit, p in rows:
        if l >> p & 1:
            l, c = l ^ mask, c ^ bit
    target = None
    if l:
        j = l.bit_length() - 1
        network += [["CNOT", qubit(k), qubit(j)] for k in range(len(support)) if k != j and l >> k & 1]
        target = qubit(j)
    flips = [["X", qubit(p)] for _, bit, p in rows if not bit]
    literals = [qubit(p) for _, _, p in rows] + ([control] if control is not None else [])
    alpha = dt * theta * (-1) ** c
    if target is None:
        if not literals:
            return []  # a constant phase on every state
        ladder, top = _and_ladder(literals, list(ancillas))
        core = rotations.plain([(top, -alpha)], synth, precision)  # exp(-i alpha |1><1|) up to a global phase
    elif not literals:
        ladder, core = [], rotations.plain([(target, 2 * alpha)], synth, precision)
    else:
        ladder, top = _and_ladder(literals, list(ancillas))
        core = rotations.controlled([(target, 2 * alpha)], top, synth, precision)
    pre = network + flips + ladder
    return pre + core + b._inverse(pre)


def _gl(c):
    """Every invertible c x c matrix over GF(2), as tuples of row masks."""
    rows = range(1, 1 << c)
    for m in itertools.product(rows, repeat=c):
        basis = []
        for v in m:
            for w in basis:
                v = min(v, v ^ w)
            if not v:
                break
            basis.append(v)
        else:
            yield m


def _apply(matrix, v):
    """matrix . v over GF(2): bit k of the result is the parity of row k with v."""
    return sum((bin(r & v).count("1") % 2) << k for k, r in enumerate(matrix))


def _path_ops(points, c, control):
    """AND computations and uncomputations of a ladder that visits `points` (literal bit vectors) in order."""
    total = len(points) and 2 * (c - 1)
    for u, v in zip(points, points[1:]):
        diff = u ^ v
        low = min(max(k + control - 1, 0) for k in range(c) if diff >> k & 1)  # the lowest level a flip reaches
        total += 2 * (c + control - 2 - low)
    return total


_PLANS = {}


def plan(points, width, control):
    """(matrix, order, ops): a change of literals and an order of the points with the fewest AND operations.

    The literals of a ladder are the control (if any) and then `width` parities; flipping a literal of level h costs
    the uncomputation and recomputation of the levels above h only, because the AND at level h itself is updated by
    one CNOT (AND(a, not l) = a XOR AND(a, l)).
    """
    key = (tuple(points), width, control)
    if key not in _PLANS:
        orders = list(itertools.permutations(range(len(points)))) if len(points) <= 5 else [tuple(range(len(points)))]
        matrices = list(_gl(width)) if width <= 4 else [tuple(1 << k for k in range(width))]
        best = None
        for m in matrices:
            image = [_apply(m, x) for x in points]
            for order in orders:
                ops = _path_ops([image[i] for i in order], width, int(control))
                if best is None or ops < best[2]:
                    best = (m, order, ops)
        _PLANS[key] = best
    return _PLANS[key]


def _linear_cnots(matrix, qubits):
    """CNOTs on `qubits` that map the values v to matrix . v, by Gaussian elimination."""
    rows, ops = list(matrix), []
    for col in range(len(rows)):
        pivot = next(r for r in range(col, len(rows)) if rows[r] >> col & 1)
        if pivot != col:
            rows[col] ^= rows[pivot]
            ops.append((col, pivot))
        for r in range(len(rows)):
            if r != col and rows[r] >> col & 1:
                rows[r] ^= rows[col]
                ops.append((r, col))
    # E_k ... E_1 matrix = 1, so matrix = E_1 ... E_k: apply E_k first. E (r, s) adds value s into r.
    return [["CNOT", qubits[s], qubits[r]] for r, s in reversed(ops)]


def shared_gates(group, dt, support, synth, precision, ancillas, offset, control):
    """The pieces of one row space, under one ladder of ANDs that moves from piece to piece (see `plan`)."""
    rows = group[0][0]
    qubit = lambda k: support[k] + offset  # noqa: E731
    network = []
    for mask, _, p in rows:
        network += [["CNOT", qubit(k), qubit(p)] for k in range(len(support)) if k != p and mask >> k & 1]
    width, ctl = len(rows), int(control is not None)
    points = [sum(bit << k for k, (_, bit, _) in enumerate(piece[0])) for piece in group]
    matrix, order, _ = plan(points, width, control is not None)
    pivots = [qubit(p) for _, _, p in rows]
    gates = network + _linear_cnots(matrix, pivots)
    literals = ([control] if ctl else []) + pivots
    c = len(literals)
    if c - 1 > len(ancillas):
        raise ValueError("not enough ancillas")
    anc = list(ancillas)[:max(c - 1, 0)]

    def level_gates(h):  # the AND at level h, from the level below (or two literals) and the next literal
        return b._logical_and(literals[0] if h == 0 else anc[h - 1], literals[h + 1], anc[h])

    top = anc[-1] if anc else literals[0]
    pol = None
    for i in order:
        rows_i, l, cc, theta = group[i]
        want = _apply(matrix, points[i])  # literal k (after the control) must read bit k of want
        if pol is None:
            pol = want
            gates += [["X", pivots[k]] for k in range(width) if not want >> k & 1]
            for h in range(c - 1):
                gates += level_gates(h)
        elif want != pol:
            diff = want ^ pol
            flipped = [k + ctl for k in range(width) if diff >> k & 1]
            low = min(max(k - 1, 0) for k in flipped)
            if c == 1:
                gates += [["X", literals[k]] for k in flipped]
            else:
                for h in range(c - 2, low, -1):
                    gates += b._inverse(level_gates(h))
                at_low = [k for k in flipped if max(k - 1, 0) == low]
                if low == 0 and len(at_low) == 2:  # both inputs of the first AND: add 1 + a + b
                    gates += [["X", anc[0]], ["CNOT", literals[0], anc[0]], ["CNOT", literals[1], anc[0]]]
                elif low == 0 and at_low == [0]:
                    gates += [["CNOT", literals[1], anc[0]]]
                else:
                    gates += [["CNOT", literals[0] if low == 0 else anc[low - 1], anc[low]]]
                gates += [["X", literals[k]] for k in flipped]
                for h in range(low + 1, c - 1):
                    gates += level_gates(h)
            pol = want
        for mask, bit, p in rows_i:
            if l >> p & 1:
                l, cc = l ^ mask, cc ^ bit
        alpha = dt * theta * (-1) ** cc
        if l:
            j = l.bit_length() - 1
            parity = [["CNOT", qubit(k), qubit(j)] for k in range(len(support)) if k != j and l >> k & 1]
            gates += parity + rotations.controlled([(qubit(j), 2 * alpha)], top, synth, precision) + parity[::-1]
        else:
            gates += rotations.plain([(top, -alpha)], synth, precision)
    for h in range(c - 2, -1, -1):
        gates += b._inverse(level_gates(h))
    gates += [["X", pivots[k]] for k in range(width) if not pol >> k & 1]
    gates += _linear_cnots(matrix, pivots)[::-1] + network[::-1]
    return gates


def by_rows(found):
    """The pieces grouped by their row space (equal reduced rows), in order of first appearance."""
    out = {}
    for piece in found:
        out.setdefault(tuple((m, p) for m, _, p in piece[0]), []).append(piece)
    return list(out.values())


def estimate(found, ancillas, control, precision):
    """T gates of a block's pieces by the usual model, before any synthesis: 3 log2(1/p) per gridsynth word,
    2 log2(1/p) per axis word, 4 per logical AND or its uncomputation. None if the ancillas do not suffice."""
    bits = math.log2(1 / precision) if precision else 10.0
    total = 0.0
    for group in by_rows(found):
        width = len(group[0][0])
        literals = width + (control is not None)
        if literals - 1 > ancillas:
            return None
        if len(group) > 1 and literals >= 1:
            points = [sum(bit << k for k, (_, bit, _) in enumerate(piece[0])) for piece in group]
            total += 4 * plan(points, width, control is not None)[2]
        else:
            total += 8 * max(literals - 1, 0)
        for rows, l, c, _ in group:
            reduced = l
            for mask, _, p in rows:
                if reduced >> p & 1:
                    reduced ^= mask
            if reduced and literals:
                total += 4 * bits
            elif literals or reduced:
                total += 3 * bits
    return total


def lemma_gates(block, dt, synth, precision, ancillas=(), offset=0, control=None, shifts=None):
    """The block's exponential by the lemma, or None if some size is not a piece within the ancillas.

    Every shift in {0} and the values of phi is tried, and the one with the fewest T gates by `estimate` kept. On a controlled task
    the shift is appended to `shifts` as a phase dt * s that the control owes.
    """
    frame, support, phi = phase_table(block)
    if len(support) > 12:
        return None
    frame = [[g[0], *(q + offset for q in g[1:])] for g in frame]
    best, values = None, np.array(phi)
    for shift in sorted({0.0, *(round(v, 12) for v in phi)}, key=abs):
        sizes = np.round(np.abs(values - shift), 10)
        _, counts = np.unique(sizes[sizes > TOL], return_counts=True)
        if np.any(counts & (counts - 1)):
            continue  # a size whose states are not a power of two in number is not an affine subspace
        found = pieces(phi, len(support), shift)
        if found is None:
            continue
        cost = estimate(found, len(ancillas), control, precision)
        if cost is not None and (best is None or cost < best[0]):
            best = (cost, shift, found)
    if best is None:
        return None
    _, shift, found = best
    core = []
    for group in by_rows(found):
        literals = len(group[0][0]) + (control is not None)
        if len(group) > 1 and literals >= 1:
            core += shared_gates(group, dt, support, synth, precision, ancillas, offset, control)
        else:
            core += [g for piece in group
                     for g in piece_gates(piece, dt, support, synth, precision, ancillas, offset, control)]
    if control is not None and shifts is not None and abs(shift) > TOL:
        shifts.append(dt * shift)
    return frame + core + grouping.inverse(frame), len(found)


def exponential(group, t, synth, precision, *, layer=rotations.plain, ancillas=(), offset=0, control=None,
                shifts=None, stats=None):
    """exp(-i t sum c P) for a commuting group: the lemma on each block where it saves T gates, the rest as usual."""
    lemma, rest = [], []
    for block in blocks(group):
        ordinary = formulas.exponential(block, t, synth, precision, layer=layer, ancillas=ancillas, offset=offset,
                                        control=control)
        trial = []
        built = lemma_gates(block, t, synth, precision, ancillas, offset, control, trial)
        if built is not None and (isinstance(synth, rotations.ExactRz) or
                                  rotations.t_count(built[0]) < rotations.t_count(ordinary)):
            lemma += built[0]
            if shifts is not None:
                shifts.extend(trial)
            if stats is not None:
                stats["lemma_blocks"] = stats.get("lemma_blocks", 0) + 1
                stats["lemma_rotations"] = stats.get("lemma_rotations", 0) + built[1]
                stats["replaced_terms"] = stats.get("replaced_terms", 0) + len(block)
        else:
            rest += block
    if rest:
        lemma += formulas.exponential(rest, t, synth, precision, layer=layer, ancillas=ancillas, offset=offset,
                                      control=control)
        if stats is not None:
            stats["ordinary_terms"] = stats.get("ordinary_terms", 0) + len(rest)
    return lemma


def product(task, factors, synth, precision=None, *, layer=rotations.plain, ancillas=0, use_lemma=True, stats=None):
    """formulas.product with this module's exponential; a controlled task's shifts go to the identity rotation."""
    n, controlled = task["target_qubits"], bool(task["controlled"])
    kw = {"layer": layer, "ancillas": range(n, n + ancillas), "offset": int(controlled),
          "control": 0 if controlled else None}
    shifts, body = [], []
    for group, dt in factors:
        if use_lemma:
            body += exponential(group, dt, synth, precision, shifts=shifts, stats=stats, **kw)
        else:
            body += formulas.exponential(group, dt, synth, precision, **kw)
            if stats is not None:
                stats["ordinary_terms"] = stats.get("ordinary_terms", 0) + len(group)
    t, gates = float(task["t"]), []
    if task["controlled"]:
        identity = math.fsum(c for p, c in task["terms"] if set(p) == {"I"})
        gates += rotations.plain([(0, -identity * t - math.fsum(shifts))], synth, precision)
    once, _ = grouping.partition(task)
    if once:
        gates += formulas.exponential(once, t, synth, precision, **kw)
    return formulas.finish(task, gates + body, ancillas)


def circuit(task, synth, *, formula, steps, precision=None, groups=None, layer=rotations.plain, ancillas=0,
            use_lemma=True, stats=None):
    """formulas.circuit with the lemma on each block where it pays."""
    _, greedy = grouping.partition(task)
    groups = greedy if groups is None else groups
    factors = [(groups[k], dt) for k, dt in formulas.schedule(len(groups), float(task["t"]), steps, formula)]
    return product(task, factors, synth, precision, layer=layer, ancillas=ancillas, use_lemma=use_lemma, stats=stats)
