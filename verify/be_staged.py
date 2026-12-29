"""The staged check of a block-encoding recipe: the proof of `block_encoding.certify`, fast at FeMoco size.

Trusted code. `block_encoding.certify` walks a gate list one operation at a time, holding every work qubit
as a function of all 2^V labels. On a FeMoco recipe that is 184 million operations on 2^21-bit integers:
hours, and 17 GB if the list is held. Almost all of those operations are the lookups' CNOTs. This module
checks the same circuit with the same theorem, but takes each lookup as one stage:

1. **The circuit is still built and counted gate by gate.** `be_recipe.build(..., items=True)` emits each
   lookup as one item. Its operations are expanded exactly once, in order, and every one of them goes to
   `Feed`, which counts T per use, T-depth, qubits and gates by the pinned rule of `block_encoding.Figures`
   and hashes the canonical gate-list text. A leaf's CNOTs arrive as one FANOUT, which `Feed` counts and
   hashes as its CNOTs. So the figures and `built_sha256` are those of the plain gate list (tested).
2. **Each lookup is proven on the operations it expands to** (`prove`), never on what the builder meant:
   - the unary iteration is run on cubes (conjunctions of index literals), which proves that every
     FANOUT's control is 1 exactly when the index reads one block number j, that the work qubits end at 0
     and the index is restored, and that each AND and its inverse meets its precondition;
   - the bits each leaf flips are read back and compared with the table, which is compared with the
     declared data, word by word;
   - the swap network of a select-swap is run symbolically for every value of its low index bits, each
     bit a sum over GF(2) of the words' bits: this proves that word 0 ends holding the word the low bits
     select, that every AND and its inverse meets its precondition for every table, and that the inverse
     network, run on what the forward one left, restores every word and clears every junk qubit.
3. **The walk applies what was proven.** A lookup's word 0 becomes table[index] for every label at once,
   from the index qubits' functions of the label. The other words of a select-swap and its kept junk are
   locked as hidden until the inverse stage, which must find the index and word 0 as the forward stage
   left them. Everything else, the comparisons, the reflection, the adders, the frame and the Paulis, is
   walked by `block_encoding.Walk` and `Scope` as before.
4. **The operator is composed in batches** (`reflected_operator`), with the same formulas as
   `block_encoding.reflected_operator` for the fermion form: each label's rotation is a product of plane
   rotations, checked to be an orbital rotation per spin, and only the rows the Paulis need are rotated,
   all labels at once; the averages and their products are matrix products over the outer labels. The
   rounding of each batch is bounded as in `block_encoding`, with Higham's gamma for each sum of products.

The tests run both checks on H2 to H8 recipes and require the same verdicts and operators within the
two allowances, and that each check refuses the same broken recipes.
"""

import hashlib
import math

import numpy as np

import be_recipe as br
import block_encoding as be
from block_encoding import UNIT, Refused, gamma, need, up

FULL = np.uint64(0xFFFFFFFFFFFFFFFF)


# --- 1. the figures and the SHA-256 of the built gate list, as it streams ---

class Feed:
    """`block_encoding.Figures` and `built_sha256` at once, on operations that may be FANOUTs."""

    def __init__(self, pg, n, header, cap=None):
        self.pg, self.in_block, self.cap = set(pg), False, cap
        self.depth = np.zeros(n, dtype=np.int64)
        self.t_use = self.t_grad = self.gates = self.ands = self.and_uncs = self.ops = 0
        self.sha = hashlib.sha256()
        self.num = [b"%d" % q for q in range(n)]
        for line in header:
            self.sha.update(line.encode() + b"\n")

    def fanout(self, c, targets):
        m = len(targets)
        self.ops += m
        need(self.cap is None or self.ops <= self.cap, "more operations than the task's cap")
        self.gates += m
        d = self.depth
        run = np.maximum.accumulate(np.concatenate(([d[c]], d[targets])))
        d[targets] = run[1:]
        d[c] = run[-1]
        pre = b"CNOT %d " % c
        num = self.num
        self.sha.update(pre + (b"\n" + pre).join([num[t] for t in targets.tolist()]) + b"\n")

    def op(self, op):
        name = op[0]
        if name == "FANOUT":
            return self.fanout(op[1], op[2])
        self.ops += 1
        need(self.cap is None or self.ops <= self.cap, "more operations than the task's cap")
        self.sha.update(be.op_line(op).encode() + b"\n")
        self.in_block = name == "BEGIN" or (self.in_block and name != "END")
        if name in be.MARKS:
            return
        word = name in be.ONE_QUBIT and op[1] in self.pg and not self.in_block
        self.ands += name in ("AND", "AND_UNC")
        self.and_uncs += name == "AND_UNC"
        depth = self.depth
        for g, qs in be.expand([op]):
            self.gates += 1
            is_t = g in ("T", "Tdg")
            if word:
                self.t_grad += is_t
            elif len(qs) == 1:
                self.t_use += is_t
                if is_t:
                    depth[qs[0]] += 1
            else:
                d = max(depth[qs[0]], depth[qs[1]])
                depth[qs[0]] = depth[qs[1]] = d

    def result(self, n):
        return {"t_per_use": self.t_use, "t_depth": int(self.depth.max(initial=0)), "logical_qubits": n,
                "gradient_t_count": self.t_grad, "t_count": self.t_use + self.t_grad, "and_gadgets": self.ands,
                "and_unc_gadgets": self.and_uncs, "expanded_gates": self.gates, "operations": self.ops}


# --- 2. one lookup, proven on its operations ---

def _cube_and(a, b):
    if a is None or b is None:
        return None
    (ca, va), (cb, vb) = a, b
    if (va ^ vb) & ca & cb:
        return None
    return ca | cb, va | vb


def _cube_xor(a, b, where):
    """a XOR b for two cubes (sets given by fixed index bits), when the result is a cube: refused otherwise."""
    if a is None:
        return b
    if b is None:
        return a
    if a == b:
        return None
    (ca, va), (cb, vb) = a, b
    if ca == cb:
        diff = va ^ vb
        need(diff.bit_count() == 1, f"{where}: a XOR of two cubes that is not a cube")
        return ca & ~diff, va & ~diff  # two halves of one cube
    if ca & cb != ca:
        (ca, va), (cb, vb) = (cb, vb), (ca, va)
    need(ca & cb == ca and not (va ^ vb) & ca and (cb & ~ca).bit_count() == 1,
         f"{where}: a XOR of two cubes that is not a cube")
    extra = cb & ~ca  # b = a AND one more literal, so a XOR b = a AND its negation
    return ca | extra, va | (~vb & extra)


class Tables:
    """Each packed table checked once against the declared integers it was packed from."""

    def __init__(self):
        self.ok = {}

    def check(self, L):
        got = self.ok.get(id(L.packed))
        if got is not None and got[0] is L.packed and got[1] is L.data:
            return
        P, w = L.packed, L.w
        need(P.shape == (len(L.data), -(-w // 8)), "a lookup's table has the wrong shape")
        for row, x in zip(P, L.data):
            need(0 <= int(x) < 1 << w and int.from_bytes(row.tobytes(), "big") == int(x),
                 "a lookup's table differs from its data")
        self.ok[id(L.packed)] = (L.packed, L.data)


def prove(L, n, feed, tables, opened, where):
    """Proves one lookup item on the operations it expands to, sending each to `feed`. Raises Refused.

    `opened` maps the word 0 of each open select-swap to the symbolic state its forward stage left, which
    the proof of its inverse starts from.
    """
    need(isinstance(L, br.Lookup) and L.kind in ("unary", "swap"), f"{where}: not a lookup")
    k, s, w = len(L.index), L.s, L.w
    B = 1 << s
    need(w >= 1 and 0 <= s < k and (s == 0) == (L.kind == "unary"), f"{where}: a lookup of an unknown shape")
    need(len(L.words) == B and all(len(x) == w for x in L.words), f"{where}: the words do not match the layout")
    hi, lo = list(L.index[:k - s]), list(L.index[k - s:])
    kept = list(L.kept or [])
    tmp = [] if L.tmp is None else [L.tmp]
    need(not (kept and tmp) and (s == 0 or kept or tmp), f"{where}: a select-swap needs a clean qubit or kept junk")
    word_bits = [q for x in L.words for q in x]
    every = [*L.index, *word_bits, *kept, *L.work, *tmp]
    need(all(type(q) is int and 0 <= q < n for q in every) and len(set(every)) == len(every),
         f"{where}: the qubits of a lookup are out of range or repeated")
    need(len(L.work) == max(len(hi) - 1, 0), f"{where}: the unary iteration has the wrong work register")
    tables.check(L)
    code = np.full(n, -1, dtype=np.int64)
    code[np.array(word_bits, dtype=np.int64)] = np.arange(B * w)
    kh = len(hi)
    skeleton, swap_set = set(hi) | set(L.work), set(word_bits) | set(lo) | set(kept) | set(tmp)
    cube = {q: (1 << (kh - 1 - i), 1 << (kh - 1 - i)) for i, q in enumerate(hi)}
    for q in L.work:
        cube[q] = None
    leaves = {}
    sim = Swaps(L, lo, kept, tmp, opened, where) if s else None
    seen_unary = seen_swap = False
    full = (1 << kh) - 1
    for op in L.ops(fanouts=True):
        feed.op(op)
        name = op[0]
        if name == "FANOUT":
            c, targets = op[1], op[2]
            need(c in skeleton, f"{where}: a FANOUT from a qubit outside the index")
            need(not (L.forward and seen_swap), f"{where}: the leaves and the swaps are interleaved")
            seen_unary = True
            if s and not L.forward:
                sim.finish(False)
            v = cube[c]
            need(v is not None and v[0] == full, f"{where}: a leaf's control is not one block number")
            need(v[1] not in leaves, f"{where}: two leaves for one block number")
            leaves[v[1]] = targets
            continue
        qs = be.qubits_of(op)
        if all(q in skeleton for q in qs):
            need(not (L.forward and seen_swap), f"{where}: the unary iteration and the swaps are interleaved")
            seen_unary = True
            if s and not L.forward:
                sim.finish(False)
            if name == "X":
                need(qs[0] in hi, f"{where}: X on a work qubit of a unary iteration")
                c, v = cube[qs[0]]
                cube[qs[0]] = (c, v ^ c)
            elif name == "CNOT":
                need(qs[1] in L.work, f"{where}: a unary iteration writes its index")
                cube[qs[1]] = _cube_xor(cube[qs[1]], cube[qs[0]], where)
            elif name == "AND":
                need(qs[2] in L.work and cube[qs[2]] is None, f"{where}: AND target {qs[2]} is not clean")
                cube[qs[2]] = _cube_and(cube[qs[0]], cube[qs[1]])
            elif name == "AND_UNC":
                need(qs[2] in L.work and cube[qs[2]] == _cube_and(cube[qs[0]], cube[qs[1]]),
                     f"{where}: qubit {qs[2]} is not {qs[0]} AND {qs[1]}")
                cube[qs[2]] = None
            else:
                raise Refused(f"{where}: {name} in a unary iteration")
        elif s and all(q in swap_set for q in qs):
            need(not (not L.forward and seen_unary), f"{where}: the swaps and the unary iteration are interleaved")
            seen_swap = True
            sim.step(op)
        else:
            raise Refused(f"{where}: {name} on {qs} does not belong to the lookup")
    for i, q in enumerate(hi):
        need(cube[q] == (1 << (kh - 1 - i), 1 << (kh - 1 - i)), f"{where}: the index is not restored")
    need(all(cube[q] is None for q in L.work), f"{where}: a work qubit of the unary iteration is not 0")
    # The leaves are the table: block j flips bit i of word r exactly when data[j B + r] has it.
    items = len(L.data)
    blocks = -(-items // B)
    for j, targets in leaves.items():
        need(0 <= j < blocks, f"{where}: a leaf past the table")
        c = code[targets]
        need((c >= 0).all() and len(np.unique(c)) == len(c), f"{where}: a leaf flips a qubit outside the words, or twice")
        rows = np.arange(j * B, min(items, (j + 1) * B))
        got = np.zeros((B, w), dtype=np.uint8)
        got.flat[c] = 1
        need(not got[len(rows):].any() and np.array_equal(got[:len(rows)], br.table_bits(L.packed, w, rows)),
             f"{where}: the leaf of block {j} does not write the table")
    for j in set(range(blocks)) - set(leaves):
        need(not L.packed[j * B:(j + 1) * B].any(), f"{where}: block {j} of the table is not written")
    if s:
        sim.finish(True)


class Swaps:
    """The swap network of a select-swap, run for every value l of its low index bits at once.

    Each bit of a word, of the clean qubit or of a kept junk qubit holds a sum over GF(2) of the words'
    initial bits in its column, as a bit mask per l; the only nonlinear gates, ANDs with a low index bit,
    are linear once l is fixed. A gate that mixes two columns is refused, so one mask per column is exact.
    """

    def __init__(self, L, lo, kept, tmp, opened, where):
        self.L, self.where, self.opened = L, where, opened
        self.s, self.B, self.w = L.s, 1 << L.s, L.w
        size, self.nw = 1 << self.s, -(-self.B // 64)
        ell = np.arange(size)
        self.sel = {q: ((ell >> (self.s - 1 - m)) & 1).astype(np.uint64) for m, q in enumerate(lo)}
        self.junk = set(kept) | set(tmp)
        self.key = tuple(L.words[0])
        if L.forward:
            need(self.key not in opened, f"{where}: a select-swap is opened twice")
            self.val = {q: (i, self.symbol(r)) for r, word in enumerate(L.words) for i, q in enumerate(word)}
        else:
            rec = opened.get(self.key)
            need(rec is not None and rec[0] == (L.index, [list(x) for x in L.words], list(L.kept or []), L.s, L.w)
                 and np.array_equal(rec[1], L.packed), f"{where}: the inverse select-swap matches no open one")
            self.val = dict(rec[2])
        self.closed = False

    def symbol(self, r):
        m = np.zeros((1 << self.s, self.nw), dtype=np.uint64)
        m[:, r // 64] = np.uint64(1) << np.uint64(r % 64)
        return m

    def done(self, _):
        return self.closed

    def masked(self, c, v):
        if v is None:
            return None
        m = v[1] * self.sel[c][:, None]
        return (v[0], m) if m.any() else None

    def step(self, op):
        where, name, val = self.where, op[0], self.val
        qs = be.qubits_of(op)
        need(not self.closed, f"{where}: a swap after the unary iteration of an inverse select-swap")
        if name == "CNOT":
            a, b = qs
            need(a not in self.sel and b not in self.sel, f"{where}: a swap writes or copies an index bit")
            va, vb = val.get(a), val.get(b)
            if va is None:
                return
            if vb is None:
                val[b] = va
                return
            need(va[0] == vb[0], f"{where}: a swap mixes two columns of the words")
            x = va[1] ^ vb[1]
            if x.any():
                val[b] = (va[0], x)
            else:
                del val[b]
        elif name in ("AND", "AND_UNC"):
            c, q, t = qs
            need(c in self.sel and q not in self.sel and t in self.junk, f"{where}: a swap's AND has the wrong roles")
            want = self.masked(c, val.get(q))
            if name == "AND":
                need(t not in val, f"{where}: AND target {t} is not clean")
                if want is not None:
                    val[t] = want
            else:
                got = val.get(t)
                need((got is None and want is None) or (got is not None and want is not None and got[0] == want[0]
                                                        and np.array_equal(got[1], want[1])),
                     f"{where}: qubit {t} is not {c} AND {q}")
                val.pop(t, None)
        else:
            raise Refused(f"{where}: {name} in a swap network")

    def finish(self, end):
        """The checks after the swaps: at the end for a forward stage, before the leaves for an inverse."""
        if self.closed:
            return
        self.closed = True
        L, where, val = self.L, self.where, self.val
        if L.forward:
            diag = np.zeros((self.B, self.nw), dtype=np.uint64)
            for ell in range(self.B):
                diag[ell, ell // 64] = np.uint64(1) << np.uint64(ell % 64)
            for i, q in enumerate(L.words[0]):
                v = val.get(q)
                need(v is not None and v[0] == i and np.array_equal(v[1], diag),
                     f"{where}: word 0 does not hold the word the low index bits select")
            need(not any(q in val for q in ([L.tmp] if L.tmp is not None else [])), f"{where}: the clean qubit is not 0")
            self.opened[self.key] = ((L.index, [list(x) for x in L.words], list(L.kept or []), L.s, L.w), L.packed,
                                     dict(val))
        else:
            for r, word in enumerate(L.words):
                for i, q in enumerate(word):
                    v = val.get(q)
                    need(v is not None and v[0] == i and np.array_equal(v[1], self.symbol(r)),
                         f"{where}: the inverse swaps do not restore the words")
            need(not any(q in val for q in self.junk), f"{where}: the inverse swaps leave junk")
            del self.opened[self.key]


# --- 3. what a proven lookup does to the walk ---

def lookup_values(bits, L, p):
    """table[index] for every one of the 2^p inputs, as one `block_encoding.Bits` value per bit of word 0."""
    k = len(L.index)
    idx = np.zeros(1 << p, dtype=np.int64)
    for i, q in enumerate(L.index):
        idx |= be.to_array(bits.get(q), p).astype(np.int64) << (k - 1 - i)
    items = len(L.data)
    inside = idx < items
    safe = np.where(inside, idx, 0)
    pad = 8 * L.packed.shape[1] - L.w
    out = []
    for i in range(L.w):
        byte, bit = divmod(pad + i, 8)
        col = ((L.packed[:, byte] >> (7 - bit)) & 1).astype(np.uint8)
        v = col[safe] & inside
        out.append((p, int.from_bytes(np.packbits(v, bitorder="little").tobytes(), "little")))
    return out


def apply_lookup(bits, p, L, opened, hide, unhide, where):
    """Applies a proven lookup to `bits`. A select-swap's junk is hidden until its inverse finds word 0 and
    the index as it left them; a unary lookup XORs its table, so running it again clears its word."""
    word0 = L.words[0]
    for q in [*L.work, *([L.tmp] if L.tmp is not None else [])]:
        need(bits.get(q)[1] == 0, f"{where}: a work qubit of a lookup is not clean")
    if L.kind == "unary":
        for q, v in zip(word0, lookup_values(bits, L, p)):
            bits.v[q] = be.xor(bits.get(q), v)
        return
    junk = [q for x in L.words[1:] for q in x] + list(L.kept or [])
    key = tuple(word0)
    if L.forward:
        need(key not in opened, f"{where}: a select-swap is opened twice")
        for q in [*word0, *junk]:
            need(bits.get(q)[1] == 0, f"{where}: qubit {q} of a select-swap is not clean")
        vals = lookup_values(bits, L, p)
        for q, v in zip(word0, vals):
            bits.v[q] = v
        hide(junk)
        opened[key] = (L.index, [bits.get(q) for q in L.index], vals, junk)
        return
    rec = opened.pop(key, None)
    need(rec is not None and rec[0] == L.index and rec[3] == junk, f"{where}: the inverse select-swap matches no open one")
    need(all(be.same(bits.get(q), v) for q, v in zip(L.index, rec[1])), f"{where}: the index changed under a select-swap")
    need(all(be.same(bits.get(q), v) for q, v in zip(word0, rec[2])), f"{where}: word 0 changed under a select-swap")
    for q in word0:
        bits.v.pop(q, None)
    unhide(junk)


def lookup_qubits(L):
    return [*L.index, *(q for x in L.words for q in x), *(L.kept or []), *L.work,
            *([L.tmp] if L.tmp is not None else [])]


class StagedScope(be.Scope):
    """`block_encoding.Scope` with lookup items, and places that keep their rotation stack only."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.hidden, self.lookups = set(), {}

    def step(self, op, where):
        if op[0] == "LOOKUP":
            need(self.block is None, f"{where}: a lookup inside a rotation block")
            return self.lookup(op[1], where)
        need(not set(be.qubits_of(op)) & self.hidden, f"{where}: a gate on a select-swap's hidden junk")
        return super().step(op, where)

    def lookup(self, L, where):
        qs = lookup_qubits(L)
        need(not set(qs) & (set(self.sys) | set(self.pg)), f"{where}: a lookup on the system or the pg register")
        junk = set(q for x in L.words[1:] for q in x) | set(L.kept or [])
        others = set(qs) - junk if not L.forward else set(qs)
        need(not others & self.hidden, f"{where}: a lookup on hidden junk")
        self.touched.update(qs)
        apply_lookup(self.bits, self.k, L, self.lookups, self.hidden.update, self.hidden.difference_update, where)

    def close(self):
        need(not self.lookups and not self.hidden, "a select-swap is not undone in its scope")
        return super().close()

    def pauli(self, p, control):
        if control[1] == 0:
            return
        c = be.to_array(control, self.k).astype(np.uint64)
        stack = list(self.rot.stack)
        same_place = self.places and len(stack) == len(self.places[-1][0]) and all(
            a[:2] == b[:2] and (a[2] is b[2] or (a[2] == b[2]).all()) and (a[3] is b[3] or (a[3] == b[3]).all())
            for a, b in zip(stack, self.places[-1][0]))
        if not same_place:
            size = 1 << self.k
            self.places.append([stack, None, [np.zeros((self.words, size), dtype=np.uint64),
                                              np.zeros((self.words, size), dtype=np.uint64),
                                              np.zeros(size, dtype=np.int64)]])
        x, z, k = self.places[-1][2]
        px, pz = be._words(p[0], self.words), be._words(p[1], self.words)
        count = np.zeros(1 << self.k, dtype=np.int64)
        for w in range(self.words):
            if pz[w]:
                count += np.bitwise_count(x[w] & np.uint64(pz[w])).astype(np.int64)
        k += c.astype(np.int64) * (p[2] + 2 * count)
        for w in range(self.words):
            if px[w]:
                x[w] ^= c * np.uint64(px[w])
            if pz[w]:
                z[w] ^= c * np.uint64(pz[w])


class StagedWalk(be.Walk):
    """`block_encoding.Walk` with lookup items, applied as proven."""

    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self.lookups = {}

    def open_scope(self, qs, where):
        super().open_scope(qs, where)
        self.scope = StagedScope(self.c, qs, self.adders, self.proofs)

    def lookup(self, L, where):
        qs = lookup_qubits(L)
        need(not set(qs) & (self.system | self.pg), f"{where}: a lookup on the system or the pg register")
        for q in L.index:
            need(self.state.get(q) in (None, "open") and q not in self.coins and self.locked.get(q, "read") == "read",
                 f"{where}: a lookup's index {q} is a closed block qubit, a coin or hidden")
        junk = set(q for x in L.words[1:] for q in x) | set(L.kept or [])
        for q in set(qs) - set(L.index):
            need(q not in self.state and q not in self.coins, f"{where}: a lookup writes a block qubit or a coin")
            if L.forward or L.kind == "unary" or q not in junk:
                need(q not in self.locked, f"{where}: a lookup writes locked qubit {q}")
            else:
                need(self.locked.get(q) == "hidden", f"{where}: junk qubit {q} is not hidden")

        def hide(qubits):
            for q in qubits:
                self.locked[q] = "hidden"

        def unhide(qubits):
            for q in qubits:
                del self.locked[q]
        apply_lookup(self.bits, self.V, L, self.lookups, hide, unhide, where)

    def run(self):
        for i, op in self.ops:
            where, name = f"op {i}", op[0]
            if self.region is not None:
                kind, args, body, at = self.region
                need(name != "LOOKUP", f"{where}: a lookup inside a {kind} block")
                if name == "END" + kind:
                    self.region = None
                    (self.comparison if kind == "COMPARE" else self.reflection)(args, body, at)
                else:
                    need(name not in be.MARKS, f"{where}: {name} inside a {kind} block")
                    body.append(op)
                continue
            if name == "LOOKUP":
                (self.scope.step(op, where) if self.scope is not None else self.lookup(op[1], where))
            elif name in ("COMPARE", "REFLECT"):
                need(self.scope is None, f"{where}: a {name} block inside the scope")
                self.region = (name, op[1:], [], where)
            elif name in ("ENDCOMPARE", "ENDREFLECT"):
                raise Refused(f"{where}: {name} without its block")
            elif name == "SCOPE":
                self.open_scope(op[1], where)
            elif name == "ENDSCOPE":
                self.close_scope(where)
            elif self.scope is not None:
                self.scope.step(op, where)
            elif name == "H" and op[1] in self.state:
                self.hadamard(op[1], where)
            else:
                self.classical(op, where)
        need(not self.lookups, "a select-swap is not undone")
        need(self.region is None, "a COMPARE or REFLECT block is not closed")
        need(self.scope is None and len(self.halves) == self.epoch + 1, "the scope is not closed, or a half has none")
        need(not self.open, "a comparison is not undone")
        need(all(v == "done" for v in self.state.values()), "a block qubit lacks its two Hadamards")
        for q, v in self.bits.v.items():
            need(q in self.var or v[1] == 0, f"end of circuit: work qubit {q} is not 0")
        self.halves[-1][3] = self.bits.sign
        return self


# --- 4. the operator, in batches ---

class Half:
    """One half of the reflection as the batches need it: per scope input, its Pauli (a Z on one qubit, or
    none) and its rotation row; per distinct row, its angles and the error bound of `Rotations.matrix`."""

    def __init__(self, sc, N):
        self.sc, size = sc, 1 << sc.k
        need(len(sc.places) <= 1, "a half of a reflection puts Paulis at more than one place")
        self.q = np.full(size, -1, dtype=np.int64)
        self.kp = np.zeros(size, dtype=np.int64)
        self.entries = []
        if not sc.places:
            return
        stack, _, (x, z, k) = sc.places[0]
        self.kp = k % 4
        need(not x.any(), "the fermion form takes only Z strings at a rotated place")
        count = sum(np.bitwise_count(z[w]).astype(np.int64) for w in range(len(z)))
        need((count <= 1).all(), "the staged check takes a Z on at most one qubit at a rotated place")
        for w in range(len(z)):
            on = z[w] != 0
            self.q[on] = 64 * w + np.log2(z[w][on].astype(float)).astype(np.int64)
        need((self.q < N).all(), "a Z outside the system")
        self.entries = stack

    def planes(self):
        return tuple((a, b) for a, b, _, _ in self.entries)

    def row_keys(self, used, floats):
        """An integer matrix whose equal rows are equal rotations, over the inputs `used`: each entry's integer
        angle, and its float angle's bits where `floats` says some half has one there."""
        cols = []
        for (_, _, r, theta), f in zip(self.entries, floats):
            cols.append(r[used])
            if f:
                cols.append((theta[used] + 0.0).view(np.int64))
        if not cols:
            return np.zeros((len(used), 1), dtype=np.int64)
        return np.stack(cols, axis=1)


def orbital_planes(entries, N, where="a rotation"):
    """The kind-0 planes as spin-orbital pairs, after checking that the stack is an orbital rotation per spin:
    every plane joins two Majorana operators of the same kind and spin, and the kind-1 planes repeat the
    kind-0 ones in the same order with the same angles. Then O is R on each kind, and R keeps each spin."""
    k0 = [e for e in entries if e[0] % 2 == 0]
    k1 = [e for e in entries if e[0] % 2 == 1]
    for a, b, _, _ in entries:
        need(a % 2 == b % 2, f"{where} does not conserve the number of electrons, which the fermion form needs")
        need((a // 2) % 2 == (b // 2) % 2, f"{where} mixes the two spins")
    need(len(k0) == len(k1) and all(
        (e[0] // 2, e[1] // 2) == (f[0] // 2, f[1] // 2) and (e[2] is f[2] or np.array_equal(e[2], f[2]))
        and (e[3] is f[3] or np.array_equal(e[3], f[3])) for e, f in zip(k0, k1)),
        f"{where} does not conserve the number of electrons, which the fermion form needs")
    return [(a // 2, b // 2, r, theta) for a, b, r, theta in k0]


def rotated_rows(rows_angles, planes, qs, N):
    """Row q of R for each (rotation, q): R = G_m ... G_1, so the row is e_q G_m ... G_1, taken from the
    last plane back. angles[g, e] is plane e's angle for rotation g; cos and sin from libm, as `matrix`."""
    P = len(qs)
    V = np.zeros((P, N))
    V[np.arange(P), qs] = 1.0
    if not planes:
        return V
    values, inv = np.unique(rows_angles, return_inverse=True)
    inv = inv.reshape(rows_angles.shape)
    cos = np.array([math.cos(t) for t in values.tolist()])
    sin = np.array([math.sin(t) for t in values.tolist()])
    for e in range(len(planes) - 1, -1, -1):
        i, j = planes[e]
        c, s = cos[inv[:, e]], sin[inv[:, e]]
        vi, vj = V[:, i].copy(), V[:, j].copy()
        V[:, i] = vi * c - vj * s
        V[:, j] = vi * s + vj * c
    return V


class Units:
    """The rotated Paulis of both halves: for each (rotation, qubit) pair its row, rho and error."""

    def __init__(self, halves, N, n):
        self.N, self.n = N, n
        planes = [h.planes() for h in halves]
        orbital = [orbital_planes(h.entries, N) for h in halves]
        used = [np.flatnonzero(h.q >= 0) for h in halves]
        self.row = [np.full(1 << h.sc.k, -1, dtype=np.int64) for h in halves]
        if planes[0] == planes[1]:  # one numbering for both halves, so that equal rotations get equal ids
            floats = [any(h.entries[e][3].any() for h in halves) for e in range(len(planes[0]))]
            keys = [h.row_keys(u, floats) for h, u in zip(halves, used)]
            uk, inv = np.unique(np.concatenate(keys), axis=0, return_inverse=True)
            inv = inv.ravel()
            self.row[0][used[0]] = inv[:len(used[0])]
            self.row[1][used[1]] = inv[len(used[0]):]
        else:
            offset = 0
            for h in (0, 1):
                floats = [e[3].any() for e in halves[h].entries]
                uk, inv = np.unique(halves[h].row_keys(used[h], floats), axis=0, return_inverse=True)
                self.row[h][used[h]] = inv.ravel() + offset
                offset += uk.shape[0]
        self.G = G = int(max(r.max(initial=-1) for r in self.row)) + 1
        # One representative input per rotation, from the first half that has it, and its angles.
        reps = np.full(G, -1, dtype=np.int64)
        rep_of = np.zeros(G, dtype=np.int64)
        for h in (1, 0):
            r = self.row[h]
            on = np.flatnonzero(r >= 0)
            reps[r[on]] = on
            rep_of[r[on]] = h
        self.per_half, self.err = {}, np.zeros(G)
        for h in (0, 1):
            gs = np.flatnonzero(rep_of == h)
            if not len(gs):
                continue
            unit = halves[h].sc.rot.unit

            def angles(entries):
                if not entries:
                    return np.zeros((len(gs), 0))
                return np.stack([theta[reps[gs]] - 2 * math.pi * r[reps[gs]] / unit for _, _, r, theta in entries], axis=1)
            # The error of `Rotations.matrix` counts every plane of the stack, both kinds.
            e = be.step_error(angles(halves[h].entries), halves[h].sc.rot.float_merges).sum(axis=1) * 1.02
            self.per_half[h] = (gs, angles(orbital[h]), [(i, j) for i, j, _, _ in orbital[h]], e)
            self.err[gs] = e
        need((self.err < 0.01).all(), "a basis rotation too long for the error analysis")

    def rows(self, gq):
        """Rows of R for an array of (rotation, qubit) pairs, as a (len, N) array."""
        V = np.zeros((len(gq), self.N))
        for h, (gs, A, pl, _) in self.per_half.items():
            pos = np.full(self.G, -1, dtype=np.int64)
            pos[gs] = np.arange(len(gs))
            take = np.flatnonzero(pos[gq[:, 0]] >= 0)
            if len(take):
                V[take] = rotated_rows(A[pos[gq[take, 0]]], pl, gq[take, 1], self.N)
        return V


def _ub(values):
    """math.fsum of nonnegative doubles, raised to bound the exact sum."""
    values = np.asarray(values, dtype=float).ravel()
    return up(math.fsum(values.tolist()), 4) if values.size else 0.0


def one_body_sum(coef, gq, units, n, N):
    """sum_p coef_p F_p^dag Z_q F_p over pairs p = (rotation, qubit; q = -1 for no Z), as a `Fermion`.

    Z_q = 1 - 2 n_q and F^dag n_q F = sum_ab R_qa R_qb a_a^dag a_b, so the constant gets coef and the one-body
    part -2 coef r r^T, with r row q of R. Bounds per pair, for a Z on one qubit (the only Paulis `Half` admits),
    with rho = sqrt(n) (1 + e) a bound on the l1 norm of the computed row (it has n entries, one spin, and is
    within e of a unit vector): norm |coef|; coefficients |coef| + 2 |coef| rho^2; and error 4 sqrt(n) e rho |coef|,
    as ||r_e r_e^T - r r^T||_1 <= (||r_e||_1 + ||r||_1) ||r_e - r||_1 <= 2 rho sqrt(n) e, each a_a^dag a_b of norm
    at most 1. (`FermionForm.rotated` bounds any Z string of up to two qubits, with rho^4 terms for the two-body
    part, which is far looser at 54 orbitals.) The matrix product sums P products of three roundings, complex: at
    most gamma_(2P + 4N + 16) of the coefficients' l1 norm.
    """
    out = be.Fermion(N)
    coef = np.asarray(coef, dtype=complex)
    out.c = complex(coef.sum())
    rot = gq[:, 1] >= 0
    a = np.abs(coef)
    if rot.any():
        V = units.rows(gq[rot])
        X = (V.T * (-2 * coef[rot])) @ V
        out.h = X.astype(complex)
        e = units.err[gq[rot, 0]]
        rho = math.sqrt(n) * (1 + e)
        L_rot = a[rot] * (1 + 2 * rho ** 2)
        E_rot = a[rot] * (4 * math.sqrt(n) * e * rho)
    else:
        L_rot = E_rot = np.zeros(0)
    out.nrm = _ub(a)
    out.L = up(_ub(L_rot) + _ub(a[~rot]), 4)
    out.err = up(_ub(E_rot) + gamma(2 * len(coef) + 4 * N + 16) * out.L + UNIT * _ub(a[~rot]), 4)
    return out


def reflected_operator(walk, F):
    """`block_encoding.reflected_operator` in the fermion form, in batches (see the module docstring)."""
    need(not F.majorana, "the staged check uses the fermion form")
    N, n = F.N, F.N // 2
    (sc1, sel1, ph1, sg1), (sc2, sel2, ph2, sg2) = walk.halves
    V, s = walk.V, walk.reflect["s"]
    W, W1, W2 = walk.weights()
    s1, s2 = 1 - 2.0 * be.to_array(sg1, V), 1 - 2.0 * be.to_array(sg2, V)
    halves = [Half(sc1, N), Half(sc2, N)]
    units = Units(halves, N, n)
    q1, q2, r1, r2 = halves[0].q, halves[1].q, units.row[0], units.row[1]

    # E[V2 V1], over the pairs of inputs the labels reach (as `block_encoding.reflected_operator`).
    nz = np.flatnonzero(W)
    k2 = sc2.k
    key = sel1[nz] << k2 | sel2[nz]
    pairs, inv = np.unique(key, return_inverse=True)
    i1, i2 = pairs >> k2, pairs & ((1 << k2) - 1)
    w = np.bincount(inv.ravel(), (W * s1 * s2)[nz]) * ph1[i1] * ph2[i2]
    w = w * np.array([1, 1j, -1, -1j])[(halves[0].kp[i1] + halves[1].kp[i2]) % 4]
    a1, a2 = q1[i1], q2[i2]
    both = (a1 >= 0) & (a2 >= 0)
    need((r1[i1][both] == r2[i2][both]).all(), "the two halves rotate one label differently, which needs the Majorana form")
    need((a1[both] == a2[both]).all(), "the staged check takes a Z on one qubit for the two halves together")
    g = np.where(a1 >= 0, r1[i1], r2[i2])
    q = np.where(both, -1, np.where(a1 >= 0, a1, a2))
    g = np.where(q >= 0, g, -1)
    gq = np.stack([g, q], axis=1)
    ug, ginv = np.unique(gq, axis=0, return_inverse=True)
    delta = one_body_sum(np.bincount(ginv.ravel(), w.real, len(ug)) + 1j * np.bincount(ginv.ravel(), w.imag, len(ug)),
                         ug, units, n, N)

    # E_o[E[V2] E[V1]]: for each outer label o, the two averages and their product.
    outer, reflected = 0, set(walk.reflected(walk.reflect["inner"]))
    for i in range(V):
        if i not in reflected:
            outer |= 1 << i
    cls = np.arange(1 << V) & outer
    oc, oinv = np.unique(cls, return_inverse=True)
    oinv = oinv.ravel()
    p1 = np.bincount(oinv, W1, len(oc))
    p2 = np.bincount(oinv, W2, len(oc))
    live = np.flatnonzero(p1 != 0)
    need((np.abs(p1[live] - p2[live]) <= 1e-12 * p1[live]).all(), "the two halves see different laws of the outer label")
    prod = averages_product(oinv, len(oc), live, p1, [(W1 * s1, sel1, ph1, halves[0], r1), (W2 * s2, sel2, ph2,
                                                                                           halves[1], r2)], units, n, N)
    total = F.zero()
    F.add_into(total, delta, s)
    F.add_into(total, prod, -2 * s)
    return total


def averages_product(oinv, C, live, p1, sides, units, n, N, chunk=256):
    """sum over outer labels o of (1 / p1(o)) E[V2](o) E[V1](o), as `FermionForm.product` and `add_into`."""
    per = []
    for weights, sel, ph, half, row in sides:
        on = np.flatnonzero(weights)
        size = 1 << half.sc.k
        key = oinv[on] * size + sel[on]
        uk, kinv = np.unique(key, return_inverse=True)
        a = np.bincount(kinv.ravel(), weights[on]) * ph[uk % size]
        j = uk % size
        a = a * np.array([1, 1j, -1, -1j])[half.kp[j]]
        qq = half.q[j]
        gq = np.stack([np.where(qq >= 0, row[j], -1), qq], axis=1)
        o_of = uk // size  # sorted, as np.unique sorts its keys
        per.append((a, gq, np.searchsorted(o_of, np.arange(C + 1))))
    keep = np.zeros(C, dtype=bool)
    keep[live] = True
    out = be.Fermion(N)
    out.h = np.zeros((N, N), dtype=complex)
    X = {(s, t): np.zeros((n * n, n * n), dtype=complex) for s in (0, 1) for t in (0, 1)}
    nrm = L = err = 0.0
    g = gamma(N + 4)
    for start in range(0, len(live), chunk):
        block = live[start:start + chunk]
        ops = []
        for a, gq, at in per:
            ops.append([one_body_sum(a[at[o]:at[o + 1]], gq[at[o]:at[o + 1]], units, n, N) for o in block.tolist()])
        wts = 1.0 / p1[block]
        A_, B_ = ops  # A from the first half, B from the second; the product is B A
        hA = np.stack([x.h for x in A_])
        hB = np.stack([x.h for x in B_])
        cA = np.array([x.c for x in A_])
        cB = np.array([x.c for x in B_])
        for x in (*A_, *B_):
            be._spin_blocks(x.h, "an averaged operator")
        out.c += complex(np.sum(wts * cB * cA))
        out.h += np.einsum("o,oab->ab", wts * cB, hA) + np.einsum("o,oab->ab", wts * cA, hB) + \
            np.einsum("o,oab,obc->ac", wts, hB, hA, optimize=True)
        for s_ in (0, 1):
            for t in (0, 1):
                Bs = hB[:, s_::2, s_::2].reshape(len(block), -1)
                At = hA[:, t::2, t::2].reshape(len(block), -1)
                X[s_, t] += (Bs * wts[:, None]).T @ At
        for wo, a, b in zip(wts.tolist(), A_, B_):
            nrm += wo * a.nrm * b.nrm
            L += wo * 6 * a.L * b.L * (1 + g)
            err += wo * (b.err * (a.nrm + a.err) + b.nrm * a.err)
    out.X = {key: v.reshape(n, n, n, n) for key, v in X.items()}
    out.nrm = up(nrm, len(live) + 4)
    out.L = up(L, len(live) + 4)
    # Each product, and the sum over o, rounds: at most gamma_(2 (C + N) + 32) of 6 sum L_A L_B / p1, complex.
    out.err = up(err + gamma(2 * (len(live) + N) + 32) * out.L, len(live) + 4)
    return out


# --- 5. the whole recipe ---

def certify_recipe(layout, data, target, alpha, eps, *, task_id, declaration, shift=None, keep=False, log=None,
                   max_operations=None, max_label_bits=None):
    """`block_encoding.certify` for a recipe, staged. Returns (its result, the figures, built_sha256, the roles).

    log(stage), if given, is called after each stage, for measurements. max_operations caps the operations of
    the built gate list (each CNOT of a FANOUT is one), checked as they stream; max_label_bits the walk's labels.
    """
    log = log or (lambda stage: None)
    need(isinstance(target, be.Integrals), "the staged check needs the target as integrals")
    angles = br.derived_angles(layout, data)
    log("derive angles")
    items = []
    roles = br.build(layout, data, items.append, angles, items=True)
    log("build the items")
    n, block, system, pg = roles["n"], list(roles["block"]), list(roles["system"]), list(roles["pg"])
    circuit = {**roles, "ops": items}
    roles_ = [*block, *system, *pg]
    need(len(set(roles_)) == len(roles_) and all(0 <= q < n for q in roles_), "a qubit has two roles or is out of range")
    need(alpha > 0, "alpha out of range")
    ns = len(system)
    F = be.FermionForm(ns)
    feed = Feed(pg, n, be.lines(task_id, {**roles, "ops": []}, declaration), max_operations)
    tables, opened = Tables(), {}
    for i, op in enumerate(items):
        if op[0] == "LOOKUP":
            prove(op[1], n, feed, tables, opened, f"op {i}")
            continue
        need(all(0 <= q < n for q in be.qubits_of(op)), f"op {i}: qubit out of range")
        need(op[0] in be.GATES or op[0] in be.MARKS, f"op {i}: {op[0]} is not in the gate set")
        feed.op(op)
    need(not opened, "a select-swap is not undone")
    log("expand, count, hash and prove the lookups")
    s_in, s_out, d_overlap, ops = be.gradient_words(items, pg, n)
    need(any(op[0] == "SCOPE" for _, op in ops), "a recipe's circuit has a SCOPE")
    walk = StagedWalk(circuit, ops, "auto", {})
    need(max_label_bits is None or walk.V <= max_label_bits, f"{walk.V} label bits, more than the task's cap")
    walk.run()
    log("walk")
    V, R, reflect = walk.V, walk.R, walk.reflect
    need(reflect is not None, "the staged check takes a circuit with the reflection")
    W, W1, W2 = walk.weights()
    halves = [(walk.halves[h][0], *be._half_weights(walk.halves[h], Wh, V)) for h, Wh in ((0, W1), (1, W2))]
    got = reflected_operator(walk, F)
    log("compose the operator")
    dist = sum(float(p @ sc.rot.dist) for sc, _, p in halves) * 3
    worst = max(float(sc.rot.dist[p > 0].max()) for sc, _, p in halves)
    rotations = sum(sc.rot.count for sc, _, _ in halves)
    shift_value = None
    if shift is not None:
        f, N0 = tuple(shift["f"]), shift["electrons"]
        need(len(f) == 3 and all(math.isfinite(x) for x in f), "the shift's f needs three finite coefficients")
        shift_value = f[0] + f[1] * N0 + f[2] * N0 ** 2
        need(abs(shift_value - shift["value"]) <= 1e-9 * (1 + abs(shift_value)), "the declared value is not f(N0)")
    phase = max(float(np.abs(sc.rot.phase).max(initial=0.0)) for sc, _, _ in halves)
    blocks = sum(sc.blocks for sc, _, _ in halves)
    Kw = (1 << V) + 4 * R + 64 + int((blocks + 8) * (phase + 4))
    E_w = 3 * gamma(Kw) * got.nrm
    E_D = got.err
    dist_ub = up(dist, (1 << V) + 8)
    pg_error = d_overlap + s_in * s_out if pg else 0.0
    ctx = {"alpha": alpha, "eps": eps, "terms": target, "shift": shift, "ns": ns, "F": F, "got": got,
           "dense_up_to": 0, "N0": shift["electrons"] if shift is not None else None}
    parts = be._final(be.FloatSums, ctx)
    log("compare in doubles")
    allowance = alpha * (E_D + E_w)
    bound = up(parts["operator"] + allowance + alpha * (dist_ub + pg_error), 8)
    leak = up(alpha * (s_in + s_out), 4)
    passed = None if eps is None else bound <= eps and leak <= eps
    recheck = None
    if passed:
        mp = be.MpSums()
        mparts = be._final(mp, ctx)
        a_ = mp.lift(alpha)
        mbound = mparts["operator"] + a_ * (mp.lift(E_D) + mp.lift(E_w)) + a_ * (mp.lift(dist_ub) + mp.lift(pg_error))
        recheck = {"bound": float(mbound), "passed": bool(mbound <= mp.lift(eps))}
        passed = recheck["passed"]
        log("recheck in mpmath")
    be.release_svds()
    res = {"bound": bound, "operator_error": parts["operator"], "operator_plain": parts["plain"],
           "word_error": alpha * dist_ub, "word_error_worst_label": alpha * worst,
           "pg_error": alpha * pg_error, "leakage": leak, "rounding": allowance + parts["rounding"],
           "mpmath_recheck": recheck, "blocks": blocks, "rotations": rotations,
           "t_count": feed.t_use + feed.t_grad, "qubits": n, "labels": len(block),
           "label_bits": V, "flags": R, "form": "fermion", "reflection": reflect["s"],
           "shift_value": shift_value, "passed": passed, "check": "staged", **({"derived": got} if keep else {})}
    return res, feed.result(n), feed.sha.hexdigest(), roles
