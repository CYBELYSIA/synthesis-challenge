# Method summary

## Approach

`h4-reto-d10-91q` reduces the T-depth of the Pauli-orbit block encoding for the H4 chain (`block-encoding.h4-chain-sto3g-8q-delta1e-2`, $\delta = 10^{-2}$ Ha) to **10** using **$k = 4$ forward `AND` layers** plus 4 inverse `ANDDG` layers ($\text{T-depth} = 2(k + 1) = 10$, $-66.7\%$ vs `h4-chain-pauli-orbits` [30] and $-54.5\%$ vs `h4-reto-44` [22, open PR #580, unmerged]). It uses the same one-body electron-number shift, $\alpha = 3.453383773620739$, 22 Pauli-orbit weights, and 4-bit coin comparison as `h4-reto-44`, achieving the same certified spectral error $0.0098406354$ Ha $< 0.01$ Ha and zero leakage, while cutting the forward `AND` count to **67** (`T = 536`, `alpha x T = 1851.01`) and the logical width to **91 qubits**.

With a 4-bit coin and odd thresholds ($k_i = 1$), the comparison predicate `flag = (~h) & (coin >= 16 - k_i)` has GF(2) degree 5 and takes 3 forward `AND` layers. To complete the entire encoding in **4 forward `AND` layers** (`[14, 13, 20, 20]` = 67 `AND`s, 91 qubits), we transform the branch difference into a 14-dimensional orbit-closed mask space before applying the coin and shift the final selection into Layer 4:

1. **Layers 1-2 (14 + 13 `AND`s):** Build the full 16-dimensional 4-bit address span (6 degree-2 products in Layer 1 and 5 degree-3/4 products in Layer 2), the first two stages of the coin comparator tree, the symmetry control products (`sr, su, sd, ru, rd, uh, sru, srd`), and 6 early products of symmetry controls with table columns.
2. **Layer 3 (20 `AND`s, 3 scratch copies):** Compute `flag` in parallel with the remaining 19 control-by-column products, forming the 52-dimensional coin-independent space `S` needed to synthesize the base and orbit-transformed branch differences.
3. **Layer 4 (20 `AND`s, 0 scratch copies):** Split out the 6 remaining `(s, r, sr)` ANF corrections of the base and compute all 14 shifted final-selection products `(flag ^ g_i) & y_i` in parallel — absorbing base corrections directly into each shifted control — with randomized Boolean-alias packing (`expand`, seed 64) to minimize scratch copies, followed by Clifford-only quadratic phase gates (`Z`/`CZ`, zero T-depth) and exact uncomputation.

## What was searched

The decomposition, 16-row table, early product schedule, final selection basis, and alias-packing seed are fitted to this task (`training_regime: "instance_specific"`):

- **Shift and weights:** Inherited unchanged from `h4-reto-44` (open PR #580, unmerged; 22 active orbits summing to 512, $\alpha = 3.453383773620739$, certified error $0.0098406354$ Ha).
- **4-layer table and product schedule:** Reordering the 16 rows and choosing a 14-dimensional orbit-closed coordinate basis for the branch differences allowed advancing 6 products into Layer 2 and compressing the 4-layer schedule from 74 `AND`s (95 qubits) down to **67 `AND`s (91 qubits)** via paired product combining `(c ^ q)(e ^ t)` and shifted final selection `(flag ^ g) & y`.
- **Width check on Layer 3:** For this 67-`AND` schedule, Layer 4 packs with 0 scratch copies while Layer 3 uses 3 scratch copies (`21 + 67 + 3 = 91` qubits). We probed 24 additional alias-packing seeds with 60 iterations on Layer 3; all 24 achieved the same maximum rank 37 on the 40 Layer-3 inputs (3 copies), confirming 91 qubits as the minimum width found for this exact 67-`AND` schedule at `T-depth = 10` (90 qubits overlaps Layer-3 scratch with Layer-4 outputs and raises `T-depth` to 12).

## Dead ends

- **90 qubits with this 67-`AND` schedule:** Reusing qubit 87 between Layer-3 scratch and Layer-4 output raises `T-depth` from 10 to 12.
- **Low-qubit (`<= 77` qubits) depth-10 circuits:** In our 4-layer construction without intermediate uncomputation, the 21 base wires plus 67 `AND` outputs already occupy 88 qubits before adding the 3 Layer-3 scratch copies (91 total). We do not know whether a `T-depth = 10` circuit with `<= 77` qubits exists under a different decomposition or uncomputation strategy.

## Tools and compute

- **Agent model:** `GPT-6.3 Astra` (Codex built this 67-`AND`, 91-qubit depth-10 circuit; the shift and weights come from `h4-reto-44` [open PR #580, unmerged], where `gpt-6.3-astra` was also consulted via the OpenAI API; Grok Bot proposed the parallel-layer exploration and performed independent reproduction, the Layer-3 width probe, and official verification).
- **Libraries:** Python 3.12 with the repository's unmodified `verify/block_encoding.py`, `verify/verify.py`, `verify/frontier.py`, NumPy, SciPy, and mpmath.
- **Compute:** Under 20 CPU-minutes for synthesis and verification on a shared Linux box (capped at 2 threads, `nice -n 15`).
- **Attribution:** Builds on the Pauli-orbit framework of `h4-chain-pauli-orbits` (@CYBELYSIA, Apache-2.0) and shares the shift and weights of `h4-reto-44` (@Sasatds, open PR #580, unmerged).

## Reproduction

Save the self-contained script below as `reproduce.py` and run `python3 reproduce.py <repo_root> circuit.txt` (where `<repo_root>` is a checkout of this repository). It imports only `verify/block_encoding.py`, writes `circuit.txt` (53,164 bytes) with exact SHA-256 `6e48e2651414834dc766c9edae853773fd3f3c89d104d164751aa376042e4fed`, and verifies with `python3 verify/verify.py submissions/h4-reto-d10-91q`.

```python
#!/usr/bin/env python3
"""Self-contained builder for h4-reto-d10-91q. Usage: python3 reproduce.py <repo_root> [out.txt]"""
import hashlib, pathlib, sys
from collections import Counter
from functools import reduce
from itertools import combinations
from operator import xor
from random import Random

repo = pathlib.Path(sys.argv[1]) if len(sys.argv) > 1 else pathlib.Path(".")
out_path = pathlib.Path(sys.argv[2]) if len(sys.argv) > 2 else pathlib.Path("circuit.txt")
sys.path.insert(0, str(repo / "verify"))
import block_encoding as be

ONE = 65535
X4 = [43690, 52428, 61680, 65280]
all32 = (1 << 32) - 1
ALL = (1 << 8192) - 1
INPUTS = [sum(1 << j for j in range(8192) if j >> i & 1) for i in range(13)]
C = 1 << 220

T = [
    (67604, 768, 67604, 12), (1280, 73728, 1280, 14), (29264, 28752, 768, 14), (28752, 29008, 28752, 2),
    (97348, 32577, 67604, 4), (1797, 3132, 1797, 2), (1797, 2577, 1797, 2), (97348, 18552, 67604, 2),
    (2304, 69888, 3072, 11), (3594, 69915, 3594, 1), (2304, 70656, 3072, 1), (67604, 10260, 67604, 1),
    (97348, 89156, 67604, 3), (28752, 48705, 66560, 1), (66570, 67087, 66570, 3), (768, 73984, 768, 11),
]
POOL_ENC = [
    ((4294901760, 65535), 13712, (0, 0), 0), ((4294967295, 41120), 8929, (0, 0), 0),
    ((4294967295, 61680), 16754, (0, 0), 0), ((4294967295, 65280), 6322, (0, 0), 0),
    ((4294967295, 65280), 18248, (0, 0), 0), ((4294967295, 61680), 7089, (0, 0), 0),
    ((4294967295, 43690), 96, (0, 0), 0), ((4294967295, 52428), 16896, (0, 0), 0),
    ((4294901760, 65535), 1284, (0, 0), 0), ((4294967295, 61680), 259, (0, 0), 0),
    ((4294967295, 61680), 8236, (0, 0), 0), ((4294967295, 61680), 8769, (0, 0), 0),
    ((4294967295, 43690), 6289, (0, 0), 0), ((4294967295, 43690), 25136, (0, 0), 0),
    ((4294967295, 61440), 25136, (0, 0), 0), ((4294967295, 65280), 109, (0, 0), 0),
    ((4294967295, 65280), 25136, (0, 0), 0), ((4294901760, 65535), 19304, (0, 0), 0),
    ((4294967295, 61440), 6367, (0, 0), 0), ((4294967295, 3084), 160, (4294967295, 41120), 16593),
    ((4294967295, 49344), 160, (4294967295, 2570), 16593), ((4294967295, 65280), 771, (4294967295, 43520), 25136),
    ((4294967295, 43690), 10253, (4294901760, 43690), 12436), ((4294967295, 43690), 10253, (4294967295, 41120), 16593),
    ((4294967295, 160), 25136, (4294967295, 61440), 31105),
]
SEL_ENC = [
    (0, 328, (0, 0)), (0, 521, (0, 0)), (0, 776, (0, 0)), (0, 417, (0, 0)), (0, 418, (0, 0)),
    (0, 2062, (0, 0)), (0, 13368, (0, 0)), (0, 9544, (815005696, 65535)), (24, 15923, (815005696, 21845)),
    (57344, 1352, (0, 0)), (57353, 3210, (0, 0)), (5888, 3295, (0, 0)), (30488, 116, (0, 0)), (6912, 2048, (0, 0)),
]
CEARLY, OFFSET, SEED, NQ = 6, 33041, 64, 91

def dec_big(cm):
    ch, m = cm
    return sum(ch << (32 * i) for i in ids(m))

def swap(x): return (x & 85) * 2 + (x & 170) // 2
def rev(x): return int(f"{x:08b}"[::-1], 2)
def sym(v, i):
    x, z, p = v & 255, v >> 8 & 255, v >> 16
    if i < 2: m = x & (85 << i); z ^= m; p ^= m.bit_count() // 2
    if i == 2: p ^= (x & (x >> 1) & 85).bit_count(); z = swap(z) ^ x; x = swap(x)
    if i == 3: p ^= x.bit_count() // 2; z = rev(z ^ x); x = rev(x)
    return x + 256 * z + 65536 * (p % 2)
def orb(v, l):
    for i in range(3):
        if l >> i & 1: v = sym(v, i)
    if l & 8: v = sym(sym(v, 2), 3)
    return v & 65535
def signed(x, mask):
    for i in range(3):
        if mask >> i & 1: x = sym(x, i)
    if mask & 8: x = sym(sym(x, 2), 3)
    return x

def bit(i): return 1 << i
def ids(x):
    while x: t = x & -x; yield t.bit_length() - 1; x ^= t
def xs(it): return reduce(xor, it, 0)
def pick(L, m): return xs(L[i] for i in ids(m))
def tr(L, n=16): return [sum(((v >> j) & 1) << i for i, v in enumerate(L)) for j in range(n)]
def cols(T_):
    A, B, J, K = zip(*T_)
    return A, [x ^ j for x, j in zip(A, J)], [x ^ y for x, y in zip(A, B)], K
def basis(l):
    b = []
    for x in l:
        for y in b: x = min(x, x ^ y)
        if x: b.append(x)
    return b

class Span:
    def __init__(self, l=()):
        self.b = {}; self.g = []
        for x in l: self.add(x)
    def red(self, x):
        m = 0
        while x:
            k = x.bit_length()
            if k not in self.b: break
            y, j = self.b[k]; x ^= y; m ^= j
        return x, m
    def add(self, x):
        y, m = self.red(x)
        if not y: return False
        self.b[y.bit_length()] = y, m ^ (1 << len(self.g)); self.g.append(x); return True
    def __contains__(self, x): return not self.red(x)[0]
    def __call__(self, x):
        y, m = self.red(x)
        if y: raise ValueError(hex(x))
        return m
    def lin(self): return (pick(self.g, m) for m in range(1 << len(self.g)))

def products():
    W = Span([ONE] + X4); res = []
    for _ in range(2):
        L = [pick(W.g[1:], i) for i in sorted(range(1, 1 << (len(W.g) - 1)), key=int.bit_count)]
        pairs = []
        for x, y in combinations(L, 2):
            if W.add(x & y):
                pairs.append((x, y))
                if len(W.g) == 16: break
        res.append(pairs)
    return res, W

def tree_choices(T_, small):
    m = [sum((min(w, 16 - w) == i) << j for j, (*_, w) in enumerate(T_)) for i in range(6)]
    ca = next(x for x in small.lin() if (x & 255) == m[4])
    cb = next(x for x in small.lin() if (x & m[4]) == m[4] and (x & 65280) == (m[3] ^ m[5]))
    return ca, cb

def reps(A):
    F = [[orb(x, i) for x in A] for i in range(16)]
    for b in (1, 2, 4, 8):
        for i in range(16):
            if i & b: F[i] = [x ^ y for x, y in zip(F[i], F[i ^ b])]
    return F

def lift(v): return v * ((1 << 512) - 1) // 65535
def form(truth, mask): return sum(truth << (32 * i) for i in range(16) if (i & mask) == mask)

def setup(T_):
    A, p, d, k = cols(T_); C0 = [t[2] for t in T_]
    ph = [(x & 65535) | ((w > 8) << 16) for x, w in zip(p, k)]
    base = [orb(x, j) for j in range(16) for x in list(A) + C0]
    diff = [orb(x, j) for j in range(16) for x in d + d]
    F = reps(d)
    st3 = Span(lift(1 << j) for j in range(16)); st3.add(form(ONE << 16, 0))
    for x in tr(ph, 17): st3.add(form(x << 16, 0))
    for i, z in enumerate(F):
        if not any(z) and i not in (0, 1, 2, 4, 8, 12): continue
        st3.add(form(all32, i))
        for x in tr(z): st3.add(form(x * 65537, i))
    for i, m in enumerate((85, 170)):
        for x in tr([a & m for a in A]): st3.add(form(x * 65537, i + 1))
        for x in tr([a & m for a in p]): st3.add(form(x << 16, i + 1))
        if any(a & m for a in p): st3.add(form(ONE << 16, i + 1))
    M = Span(diff)
    return st3, tr([M(a) for a in base], 14), tr([M(a) for a in diff], 14)

def splitout(S, A):
    B = Span(S.g); Q = []; groups = []; M = [0] * 14
    for k in (4, 8, 12):
        start = len(Q)
        for ia, a in enumerate(A):
            M0 = (1 << 128) - 1
            t0, t1, t2, t3 = a & M0, (a >> 128) & M0, (a >> 256) & M0, a >> 384
            y = [0, t1 ^ t0, t2 ^ t0, t3 ^ t1 ^ t2 ^ t0][k // 4]
            z = [0, (y << 128) ^ (y << 384), (y << 256) ^ (y << 384), y << 384][k // 4]
            if B.add(z): Q.append(z)
            M[ia] ^= (B(z) >> len(S.g))
        groups.append(((1 << len(Q)) - 1) ^ ((1 << start) - 1))
    return Q, M, groups

def deriv(T_):
    A, p, d, k = cols(T_); F = reps(d)
    keys = [i for i in range(1, 16) if any(F[i])]
    dirs = [[v ^ row[0] for v in row] for row in [F[i] for i in keys]]
    ct = Counter(); cand = Span()
    for n in range(1, 1 << len(keys)):
        ct[n] = len(basis([xs(row[t] for i, row in enumerate(dirs) if n >> i & 1) for t in range(16)]))
    for n, _ in sorted(ct.items(), key=lambda z: (z[1], z[0].bit_count())): cand.add(n)
    for k, x in enumerate(cand.g):
        yield [keys[q] for q in range(len(keys)) if cand(1 << q) >> k & 1], [xs(F[keys[p]][i] for p in ids(x)) for i in range(16)]

def planbase(T_):
    A, p, d, k = cols(T_); F = reps(d)
    ph = [(x & 65535) | ((w > 8) << 16) for x, w in zip(p, k)]
    pr = [m for m in (5, 6, 9, 10) if any(F[m])]; ps = [m for m in (13, 14) if any(F[m])]
    uhl = [l for l, m in zip((1, 2), (85, 170)) if any(x & m for x in p)]
    S = Span(lift(1 << j) for j in range(16)); S.add(form(ONE << 16, 0))
    for key in [1, 2, 4, 8, 12] + pr + ps: S.add(form(all32, key))
    for key in uhl: S.add(form(ONE << 16, key))
    G = [(form(ONE << 16, 0), tr(ph, 17))]
    for i, m in enumerate((85, 170)):
        G.append((form(all32, i + 1), tr([v & m for v in A])))
        if i + 1 in uhl: G.append((form(ONE << 16, i + 1), tr([v & m for v in p])))
    G += [(xs(form(all32, j) for j in key), tr(col)) for key, col in deriv(T_)]
    return S, G

def values(ops):
    v = [0] * 221; v[:13] = INPUTS; v[220] = ALL
    for g, *q in ops:
        if g == "X": v[q[0]] ^= ALL
        elif g == "CNOT": v[q[1]] ^= v[q[0]]
        elif g == "AND": v[q[2]] = v[q[0]] & v[q[1]]
    return v

class Space:
    def __init__(self, v, upto):
        self.v = v; self.b = {}; self.inputs = [220, *range(13), *range(21, upto)]
        for i in self.inputs: self.add(v[i], 1 << i)
    def add(self, x, t):
        m, z = self.red(x, t)
        if m: self.b[m.bit_length()] = (m, z)
        return not m, z
    def red(self, x, t=0):
        while x:
            k = x.bit_length()
            if k not in self.b: break
            y, m = self.b[k]; x ^= y; t ^= m
        return x, t
    def aliases(self, y):
        giv = self.b.copy(); ch = []
        for i in self.inputs:
            ok, z = self.add(pick(self.v, y) & self.v[i], 1 << (i + 221))
            if ok:
                a, m = z >> 221, z & ((1 << 221) - 1)
                if a != C: ch.append((a, m))
        self.b = giv; return ch

def packed(L, v, nq):
    W = Space(v, nq); B = Span([w & ~C for c, w in L])
    alt = [W.aliases(y) for c, y in L]; out = L.copy(); off = [0] * len(L)
    for i in sorted(range(len(L)), key=lambda i: len(alt[i])):
        c, w = L[i]
        for a, m in [(0, 0)] + alt[i]:
            if B.add((c ^ a) & ~C): out[i] = (c ^ a, w); off[i] = m; break
    return out, off

def expand(L, v, nq, tries, seed):
    rnd = Random(seed); sp = Space(v, nq); cache = {}
    def unit(a):
        if a not in cache: cache[a] = sp.aliases(a)
        return cache[a]
    def walk(p):
        a, b, z = p
        if rnd.getrandbits(1): a, b = b, a
        for _ in range(rnd.randrange(1, 5)):
            opt = unit(b)
            if opt:
                for _ in range(1 + rnd.randrange(min(3, len(opt)))):
                    c, w = rnd.choice(opt); a ^= c; z ^= w
            a, b = b, a
        return a, b, z
    orig = [(x, y, 0) for x, y in L]; base, off = packed(L, v, nq)
    state = [(a, b, z) for (a, b), z in zip(base, off)]
    span = lambda st: Span(t & ~C for a, b, z in st for t in (a, b))
    fit = lambda st: (len(span(st).g), -sum(a.bit_count() + b.bit_count() + z.bit_count() for a, b, z in st))
    score = fit(state); best = state.copy()
    for rs in range(tries):
        for j in rnd.sample(range(len(L)), len(L)):
            B = span(state[:j] + state[j + 1:])
            def valf(t):
                x, y, z = t; u, w = x & ~C, y & ~C
                n = 2 if u not in B and w not in B and (u ^ w) not in B else 1 if u not in B or w not in B else 0
                return n, -x.bit_count() - y.bit_count() - z.bit_count()
            ch = [state[j], orig[j]] + [walk(rnd.choice([state[j], orig[j]])) for _ in range(12)]
            state[j] = max(ch, key=(lambda p: (valf(p)[0], rnd.random())) if rs % 4 == 3 else valf)
        sc = fit(state)
        if sc > score: best = state.copy(); score = sc
        if score[0] == 2 * len(L): break
    return [(a, b) for a, b, z in best], [z for a, b, z in best]

def indep(L):
    B = {}; out = []; m = []
    for x in L:
        y = x; t = 0
        while y:
            i = y.bit_length() - 1
            if i not in B: out.append(x); t ^= bit(len(out) - 1); B[i] = y, t; t = bit(len(out) - 1); break
            z, a = B[i]; y ^= z; t ^= a
        m.append(t)
    return out, m

ops = []; undo = []; nq = 21; allw = []
def apply(M): ops.extend(M); undo.extend(M)
def expose(L, last):
    M = []; p = []; scratch = NQ - 1; L = L.copy()
    for j, x in enumerate(L):
        avail = x & ~(sum(bit(q) for q in p) | C)
        if avail: q = next(ids(avail))
        else: q = scratch; scratch -= 1
        p.append(q); delta = x & ~bit(q)
        for a in ids(delta): M.append(("X", q) if a == 220 else ("CNOT", a, q))
        for k in range(j + 1, len(L)):
            if L[k] & bit(q): L[k] ^= delta
    return M, p

def layer(pairs):
    global nq
    shift = [0] * len(pairs)
    if nq + len(pairs) > 34:
        pairs, shift = expand(pairs, values(ops), nq, 25 if nq >= 45 else 4, SEED)
    L = sum(([a, b] for a, b in pairs), []); N = nq + len(pairs)
    M, p = expose(L, N); apply(M)
    apply([("AND", p[2 * j], p[2 * j + 1], nq + j) for j in range(len(pairs))])
    apply(M[::-1]); out = [bit(i) ^ m for i, m in zip(range(nq, N), shift)]; nq = N; allw.extend(out)
    return out

def phase(*args):
    if args == (C,): ops.extend([("X", 0), ("Z", 0)] * 2); return
    M, p = expose(list(args), nq); ops.extend(M + [("Z" if len(p) == 1 else "CZ", *p)] + M[::-1])

addr = list(map(bit, range(4))); h = bit(4); u, d, s, r = map(bit, range(9, 13))
a, b, j, k = map(list, zip(*T))
layers, _ = products(); V = Span([ONE] + X4); lines = [C] + addr
val = lambda t: pick(lines, V(t))
def lookup_part(pairs, extra):
    out = layer([(val(x), val(y)) for x, y in pairs] + extra)
    for (x, y), z in zip(pairs, out): V.add(x & y); lines.append(z)
    return out[len(pairs):]

K = tr([min(t, 16 - t) for t in k], 4); L0 = val(K[0])
A, P, D, _ = cols(T); F = reps(D)
pr = [12] + [m for m in (5, 6, 9, 10) if any(F[m])]; ps = [m for m in (13, 14) if any(F[m])]
uhl = [l for l, m in zip((1, 2), (85, 170)) if any(x & m for x in P)]
mon = {1: u, 2: d, 4: s, 8: r}
first = lookup_part(layers[0], [(L0, L0 ^ bit(5)), (C ^ h, bit(8)), (bit(6), bit(7))] +
                    [tuple(mon[1 << i] for i in ids(q)) for q in pr] + [(mon[q], h) for q in uhl])
mon.update(zip(pr, first[3:])); uh = dict(zip(uhl, first[3 + len(pr):]))
ca, cb = tree_choices(T, V); before, G = planbase(T)
def cwire(x):
    p = Span(); kl = []
    for key, phys in [(0, h), *mon.items()]:
        if p.add(form(ONE << 16, 0) if key == 0 else form(all32, key)): kl.append(phys)
    for key, phys in uh.items():
        if p.add(form(ONE << 16, key)): kl.append(phys)
    return pick(kl, p(x))

ref = Span(before.g)
for c0, Lcol in G:
    for col in Lcol: ref.add(c0 & form(col * 65537, 0))
pool = [(dec_big(c), t, dec_big(e), q) for c, t, e, q in POOL_ENC]
join = lambda pr_: (cwire(pr_[0]) ^ val(pr_[3]), cwire(pr_[2]) ^ val(pr_[1]))
second = lookup_part(layers[1], [(first[0] ^ bit(6) ^ val(ca), first[2] ^ val(cb))] +
                     [(mon[12], mon[q - 12]) for q in ps] + [join(p) for p in pool[:CEARLY]])
mon.update(zip(ps, second[1:]))
L2 = val(OFFSET); ov = sum((int(t > 8) << i) for i, t in enumerate(k))
out = layer([(first[1], second[0] ^ L2)] + [join(p) for p in pool[CEARLY:]])

def no_coin(x):
    z = 0
    for i in range(16):
        blk = (x >> (512 * i)) & ((1 << 512) - 1); ch = blk & all32
        if blk != ch * ((1 << 512) - 1) // all32: return None
        z |= ch << (32 * i)
    return z

v = values(ops); S = Span(); src = []
for t in [C, *[1 << i for i in range(13)], *allw]:
    y = no_coin(pick(v, t))
    if y is not None and S.add(y): src.append(t)
wire = lambda x: pick(src, S(x))
_, At, Dt = setup(T)
flag = out[0] ^ val(ov) ^ wire(form(ov << 16, 0))
Q, _, g = splitout(ref, At)
solution = [(w, i, dec_big(ps_)) for w, i, ps_ in SEL_ENC]
fourth = []; rem = Span()
for mask, ctl in zip(g, (s, r, mon[12])):
    for w, i, _ in solution:
        ww = w & mask
        if rem.add(ww):
            a0 = (pick(Q, ww) >> 384) & ((1 << 128) - 1)
            fourth.append((ctl, wire(a0 * ((1 << 512) - 1) // ((1 << 128) - 1))))
select = []; outbasis = Span()
for w, i, ps_ in solution:
    outbasis.add(i); m = pick(At, i) ^ pick(Q, w); y = pick(Dt, i) ^ ps_
    temp = Span(S.g); mult = []
    for t, phys in zip(S.g, src):
        if temp.add(t & y): mult.append(phys)
    sh = temp(m); off = pick(src, sh & ((1 << len(src)) - 1)); ctl = flag ^ pick(mult, sh >> len(src))
    select.append((off, rem(w), len(fourth))); fourth.append((ctl, wire(y)))

final = layer(fourth)
dirs = [off ^ pick(final, m) ^ final[j] for off, m, j in select]
outcols = [pick(dirs, outbasis(1 << j)) for j in range(14)]
Dspace = Span((signed(x ^ y, ctrl) & 65535) for ctrl in range(16) for x, y, c0, k0 in T)
xz = [xs(t for t, w in zip(outcols, Dspace.g) if w >> i & 1) for i in range(16)]
x, z = xz[:8], xz[8:]
v = values(ops); p = 0; f = pick(v, flag)
for n in range(8192):
    A0, B0, C0, _ = T[n & 15]
    p |= (signed(C0 if n & 16 else B0 if f >> n & 1 else A0, n >> 9) >> 16) << n

Vph = Span(); pairs = []; Lph = [220, *range(13), *range(21, nq)]
for i in Lph:
    if Vph.add(v[i]): pairs.append((1 << i,))
for i, jj in combinations(Lph, 2):
    if Vph.add(v[i] & v[jj]): pairs.append((1 << i, 1 << jj))
for q in ids(Vph(p)): phase(*pairs[q])

B, m = indep(z + x); M, pf = expose(B, nq); apply(M)
ops.append(("SCOPE", tuple(pf)))
for i, tv in enumerate(m):
    for l in ids(tv): ops.append(("CZ" if i < 8 else "CNOT", pf[l], 13 + i % 8))
ops.append(("ENDSCOPE",))
H = [("H", i) for i in range(13)]
circ = dict(n=NQ, block=list(range(13)), system=list(range(13, 21)), pg=[], ops=H + ops + be.inverse_ops(undo) + H)

a_, b_, c_, d_, e_, f_ = -0.08380403520580533, 0.00928019455436631, -0.0019209678087585605, -0.002414259170322486, -0.2392440990740855, 0.012376583763924628
DEC = dict(alpha=3.453383773620739, family="parallel-orbits", parameters=dict(coin_bits=4), shift=dict(
    f=[0.3238230752648413, 5.364138691074369e-05, 0.0], f_at_electrons=0.32403764081248426,
    o=dict(constant=0.6242105241139824, one_body=[[a_, b_, c_, d_], [b_, e_, f_, c_], [c_, f_, e_, b_], [d_, c_, b_, a_]])))
data = be.dumps("block-encoding.h4-chain-sto3g-8q-delta1e-2", circ, DEC).encode("ascii")
out_path.write_bytes(data)
print(hashlib.sha256(data).hexdigest(), len(data))
```

## Results and tradeoffs

- **Verified resources (`verify/verify.py`):** `T = 536` (67 `AND` + 67 `ANDDG`), `alpha x T = 1851.0137`, **`T-depth = 10`**, `logical_qubits = 91` (all 91 actively used, within the 2000-qubit cap), certified spectral error `0.0098406354 Ha` (within `0.01 Ha`), `leakage = 0.0`, `mpmath_recheck.passed = true`.
- **Frontier impact (`verify/frontier.py` replay, 5% bar):** Qualifies as a **`significant_record`** (`board_advancing = True`, advancing on `alpha_x_t` and `t_depth`) both against `main` alone and when replayed behind `h4-reto-44` (open PR #580, unmerged). Compared to the two baselines on `main`, it reduces `alpha x T` by 42.8x and `T-depth` by 522.7x vs `baseline-be-h4-chain-8q-pauli-lcu` (`alpha x T = 79267.93`, `T-depth = 5227`, 78 qubits), and reduces `alpha x T` by 19.8x, `T-depth` by 231.1x, and width by 68 qubits vs `baseline-be-h4-chain-8q-df-reflected` (`alpha x T = 36649.64`, `T-depth = 2311`, 159 qubits).
- **Tradeoff:** Compared to `h4-chain-pauli-orbits` on `main` (`alpha x T = 1242.08`, `T-depth = 30`, 74 qubits), this entry costs **1.49x** the `alpha x T` and uses **91 qubits vs 74** to cut `T-depth` by 66.7% (from 30 to 10). Compared to `h4-reto-44` (open PR #580, unmerged; `alpha x T = 1215.59`, `T-depth = 22`, 71 qubits), it costs **1.52x** the `alpha x T` and uses **91 qubits vs 71** to cut `T-depth` by 54.5% (from 22 to 10), with zero padding qubits.
