# Paired half-tables for Pauli-orbit sampling

## Approach

The circuit samples signed Pauli operators grouped by a 16-element symmetry group, using uniform Hadamard-prepared labels. This follows the alias-sampled Pauli LCU of `baseline-be-h4-chain-8q-pauli-lcu` and the symmetry orbits, allowed shifts and linear compression of Boolean tables in `h4-chain-pauli-orbits` by @CYBELYSIA ([submission](https://github.com/unitaryfoundation/synthesis-challenge/tree/335e0f574dea675dad7fca09e9479fd24a42639b/submissions/h4-chain-pauli-orbits), [note](https://github.com/unitaryfoundation/synthesis-challenge/blob/335e0f574dea675dad7fca09e9479fd24a42639b/notes/h4-chain-pauli-orbits.md)); both are from this repository under its [Apache-2.0 license](https://github.com/unitaryfoundation/synthesis-challenge/blob/335e0f574dea675dad7fca09e9479fd24a42639b/LICENSE). The shift, weights, representatives, lookup table and gates below were computed for this entry from the task Hamiltonian; no table or gate sequence was copied from that entry.

The 32 address values are split into 16 mixed rows and 16 pure rows paired with them. All 11 nonlinear monomials of the four low address bits give a 4-bit lookup shared by both halves; four controlled corrections change it in the pure half.

For this set of representatives, the even- and odd-spin phase twists commute and run together (3 + 2 ANDs), followed by the spin swap S (7 ANDs) and the orbital reversal combined with S (6 ANDs). All symmetry signs are Clifford Z and CZ gates. For example, the S term satisfies `s*a*b = s*a + a*(s*(a+b))` over GF(2), where `s*(a+b)` is already computed by the spin swap. The remaining signs of U and D likewise use the products already computed for those twists. Linear parities are exposed by reversible in-place CNOT/X changes, with high-numbered scratch qubits only when needed.

## What was searched

The entry is `instance_specific`: the shift, integer weights, representatives, row order and lookup structure were fitted to this Hamiltonian.

- **Shift and weights.** The Pauli expansion of the task Hamiltonian and its allowed shifts gave 51 symmetry orbits. A linear program minimized the L1 norm over nine reversal-symmetric shift parameters. Five rounds alternated single-unit transfers between integer weights summing to 512 (among the first 35 orbits) and Powell minimization of alpha and the shift. Each candidate was scored by the spectral norm of the four 64×64 parity blocks, with tolerance 0.01 Ha. The result has 22 active orbits.
- **Earlier lookup circuits.** Randomized alias tables and address permutations (seeds 123, 42, 7, 2026, 2027, 2028, 2029, 2030 and 777 in different runs) were scored by the symmetry cost, the affine rank of the selection differences and the dimension of the lookup functions. A 4,000-trial run with seed 2030 produced the 45-AND earlier circuit listed below.
- **Final table.** Sixteen fixed pairs of orbits define the mixed rows; each was paired with a pure row, as listed below. Representatives could differ between rows and were restricted to those with `x & 0xaa` in `{0x00, 0x0a, 0x28, 0x22}`. A deterministic branch-and-bound search (no random seed) enumerated, for each pair, the possible differences between representatives, branching on the smallest remaining set. It sought affine rank 6 for the selection differences and then a rank-4 linear space for the pure-half corrections. The first solution satisfying both was number 238 (zero-based index 237) among the selection bases enumerated. Rows were then stably sorted by the parity of `k`, even first, so that the least significant bit of `k` is address bit 3. The final choices below are fixed and need no search.

## Dead ends

- Restricting the 512-weight fit to the largest 16, 17, 18 and 19 orbits gave spectral errors of 0.01896, 0.01432, 0.01467 and 0.01206 Ha, respectively, all above 0.01 Ha. A fit with weights summing to 256 ended at 0.01708 Ha.
- The first complete circuit used 55 forward ANDs (440 T); its parallel version had T-depth 24 and 102 qubits. A later 45-AND parallel circuit had T-depth 26 and 80 qubits.
- During the final construction, verified versions with 47 and 45 forward ANDs had T-depths 26 and 22, respectively. The submitted version has 44 forward ANDs, 71 qubits and T-depth 22. Reusing an auxiliary qubit in it saved one qubit (70) but raised T-depth to 24, so the 44-AND, 71-qubit version was kept.
- The selection search found no affine rank of 5 or less for the fixed orbit pairs and restricted representative sets described above. Affine rank 6 is therefore minimal only for those edges and sets; there is no proof of a global minimum.

## Tools and compute

- `agent_model`: GPT-6.3 Astra
- `agent_harness`: Codex, OpenAI API, Grok Bot

Grok Bot computed the shift and weights and wrote the early search and circuit scripts; gpt-6.3-astra through the OpenAI API was consulted on the derivation and synthesis; Codex with GPT-6.3 Astra, starting from those results and the quadratic phase identities, found the final table and wrote the final generator. The weight fit used Python, NumPy 2.4.6 and SciPy 1.17.1 (HiGHS and Powell); verification also used mpmath 1.3.0. The final generator is deterministic and uses only the Python standard library and the repository code. Runs under Grok Bot used at most two threads on a shared Linux machine; the final circuit was regenerated and checked there with Python 3.12.16; the final search and generation were originally run with Python 3.13.7 on Windows. Total CPU time was not recorded.

## Reproduction

**Task:** `block-encoding.h4-chain-sto3g-8q-delta1e-2` (suite 0.18.0). The source is unpublished and there is no recipe; the final data and the deterministic construction are given here.

**Normalization and shift.** The declaration written into the circuit is:

```json
{"alpha":3.453383773620739,"family":"parallel-orbits","parameters":{"coin_bits":4},"shift":{"f":[0.3238230752648413,5.364138691074369e-05,0.0],"f_at_electrons":0.32403764081248426,"o":{"constant":0.6242105241139824,"one_body":[[-0.08380403520580533,0.00928019455436631,-0.0019209678087585605,-0.002414259170322486],[0.00928019455436631,-0.2392440990740855,0.012376583763924628,-0.0019209678087585605],[-0.0019209678087585605,0.012376583763924628,-0.2392440990740855,0.00928019455436631],[-0.002414259170322486,-0.0019209678087585605,0.00928019455436631,-0.08380403520580533]]}}}
```

**Encoding.** A signed Pauli is an integer `x + 256*z + 65536*p`, applying `(-1)^p X^x Z^z`. Block qubits 0–3: low address `i`; 4: half `h`; 5–8: coin (little-endian); 9, 10, 11, 12: controls of U, D, S and R◦S. System qubits are 13–20. Qubits 21–64 store the 44 products, and 65–70 are temporary.

**Orbits.** Indices below are zero-based. Each orbit is the closure under U, D, S and R defined in the script at the end of this section.

| Orbit | Weight | Sign | x | z | Size |
|---:|---:|:---:|---|---|---:|
| 0 | 179 | - | 0x05 | 0x02 | 8 |
| 1 | 99 | - | 0x14 | 0x08 | 4 |
| 2 | 49 | + | 0x00 | 0x03 | 2 |
| 3 | 39 | + | 0x11 | 0x0e | 8 |
| 4 | 32 | + | 0x00 | 0x0c | 2 |
| 5 | 30 | - | 0x00 | 0x04 | 4 |
| 6 | 20 | + | 0x00 | 0x06 | 4 |
| 7 | 18 | + | 0x00 | 0x05 | 4 |
| 8 | 11 | - | 0x00 | 0x11 | 4 |
| 9 | 11 | - | 0x00 | 0x12 | 4 |
| 10 | 4 | - | 0x41 | 0x3e | 4 |
| 11 | 3 | + | 0x0f | 0x03 | 8 |
| 12 | 3 | + | 0x11 | 0x06 | 8 |
| 13 | 2 | - | 0x05 | 0x42 | 8 |
| 14 | 2 | - | 0x05 | 0x82 | 8 |
| 15 | 2 | + | 0x11 | 0x0a | 8 |
| 16 | 2 | + | 0x3c | 0x0c | 4 |
| 17 | 2 | - | 0x1e | 0x06 | 16 |
| 18 | 1 | - | 0x00 | 0x14 | 2 |
| 19 | 1 | + | 0x1b | 0x00 | 16 |
| 20 | 1 | + | 0x14 | 0x00 | 8 |
| 21 | 1 | + | 0x41 | 0x3c | 8 |

The weights sum to 512.

**Final rows.** The 16 rows are listed in increasing order of the low address `i` (the first eight have even `k`, the last eight odd `k`). At address `i`, the label applies `b` if the coin is at least `16-k`, and `a` otherwise. At address `i+16`, it always applies `c`. Thus each row contributes `16-k`, `k` and 16 units to the corresponding orbits, before the symmetry controls act uniformly. The orbit column gives the orbits of `a`, `b` and `c`.

| i | a | b | c | k | Orbits | (a XOR b) low 16 | (a XOR c) low 16 |
|---:|---|---|---|---:|---|---|---|
| 0 | 0x03828 | 0x00300 | 0x03828 | 2 | 1, 2, 1 | 0x3b28 | 0x0000 |
| 1 | 0x11000 | 0x05000 | 0x11000 | 2 | 5, 7, 5 | 0x4000 | 0x0000 |
| 2 | 0x1040a | 0x00a11 | 0x0c000 | 2 | 0, 15, 2 | 0x0e1b | 0xc40a |
| 3 | 0x03844 | 0x13e41 | 0x11028 | 4 | 3, 10, 1 | 0x0605 | 0x286c |
| 4 | 0x00e0a | 0x04e0a | 0x00e0a | 2 | 0, 14, 0 | 0x4000 | 0x0000 |
| 5 | 0x13e22 | 0x1243c | 0x10814 | 2 | 3, 16, 1 | 0x1a1e | 0x3636 |
| 6 | 0x00705 | 0x04705 | 0x00705 | 2 | 0, 13, 0 | 0x4000 | 0x0000 |
| 7 | 0x00e0a | 0x13f2d | 0x00e0a | 2 | 0, 17, 0 | 0x3127 | 0x0000 |
| 8 | 0x00600 | 0x14800 | 0x00c00 | 11 | 6, 9, 4 | 0x4e00 | 0x0a00 |
| 9 | 0x07050 | 0x03c41 | 0x0a000 | 1 | 0, 21, 7 | 0x4c11 | 0xd050 |
| 10 | 0x00600 | 0x11400 | 0x00c00 | 1 | 6, 18, 4 | 0x1200 | 0x0a00 |
| 11 | 0x01c14 | 0x14400 | 0x01c14 | 11 | 1, 8, 1 | 0x5814 | 0x0000 |
| 12 | 0x00300 | 0x13c27 | 0x00300 | 1 | 2, 19, 2 | 0x3f27 | 0x0000 |
| 13 | 0x00e0a | 0x1060f | 0x00e0a | 3 | 0, 11, 0 | 0x0805 | 0x0000 |
| 14 | 0x13e22 | 0x11711 | 0x10814 | 3 | 3, 12, 1 | 0x2933 | 0x3636 |
| 15 | 0x00705 | 0x12828 | 0x00705 | 1 | 0, 20, 0 | 0x2f2d | 0x0000 |

**Correction and selection bases.** For row `i`, the low 16 bits satisfy:

- Pure-half correction: `a XOR c` is the XOR of `correction[j]` over the set bits `j` of `correction coordinates[i]`. This correction is applied when `h=1`.
- Selection: `a XOR b` is `0x3b28` XOR the selection vectors chosen by the set bits of `selection coordinates[i]`. It is applied when `flag=1`.

```text
correction = [0xc40a, 0x286c, 0x3636, 0x0a00]
correction coordinates = [0, 0, 1, 2, 0, 4, 0, 0, 8, 15, 8, 0, 0, 0, 4, 0]
selection = [0x7b28, 0x3533, 0x3d2d, 0x2136, 0x0a0f, 0x7528]
selection coordinates = [0, 1, 2, 4, 1, 8, 1, 16, 32, 54, 14, 60, 49, 37, 45, 10]
```

**Lookup.** A lookup of a list of 16 values uses its algebraic normal form. In the list below, q0–q3 hold the four linear terms; q21–q26 hold q0q1, q0q2, q0q3, q1q2, q1q3, q2q3; q28–q32 hold q0q1q2, q0q1q3, q0q2q3, q1q2q3 and q0q1q2q3.

**Comparison.** With carry `t=0` before bit 0, compute `t = k_j XOR ((k_j XOR t) AND (k_j XOR coin_j))` for `j=0,1,2,3`. The stored wires encode this carry up to linear terms, as the script shows. `flag = (1 + h) AND t` equals 1 exactly when `h=0` and the coin is at least `16-k`.

**Layers.** Each line is one layer. `target = left & right`; `+` is XOR, q followed by a number is a qubit and an isolated `1` is the constant one. Products are assigned consecutive target qubits.

```text
Layer 1 (4-bit quadratic monomials and first carry): 21 = (q0) & (q1) ; 22 = (q0) & (q2) ; 23 = (q0) & (q3) ; 24 = (q1) & (q2) ; 25 = (q1) & (q3) ; 26 = (q2) & (q3) ; 27 = (q3) & (q3+q5)
Layer 2 (Remaining monomials): 28 = (q21) & (q2) ; 29 = (q21) & (q3) ; 30 = (q26) & (q0) ; 31 = (q26) & (q1) ; 32 = (q21) & (q26)
Layer 3 (Pure-half correction and second carry): 33 = (q4) & (q1+q21+q22+q24+q25+q29+q30+q32) ; 34 = (q4) & (q21+q22+q29+q30+q31+q32) ; 35 = (q4) & (q22+q23+q28+q29+q31+q32) ; 36 = (q4) & (q3+q22+q23+q26+q28+q31) ; 37 = (q3+q21+q23+q25+q26+q27+q28+q29+q32+1) & (q6+q21+q23+q25+q26+q28+q29+q32+1)
Layer 4 (Third carry): 38 = (q23+q25+q26+q37+1) & (q7+q21+q28+q29+q32)
Layer 5 (Fourth carry): 39 = (q3+q21+q23+q25+q26+q28+q29+q30+q31+q32+q38) & (q3+q8+q23+q25+q26+q30+q31)
Layer 6 (Mixed-half enable): 40 = (q4+1) & (q3+q23+q25+q26+q30+q31+q39)
Layer 7 (Affine selection): 41 = (q40) & (q1+q23+q24+q25+q26+q28+q29+q30+q31) ; 42 = (q40) & (q1+q21+q22+q24+q25+q26+q28+q29+q31+q32) ; 43 = (q40) & (q21+q22+q26+q28+q30+q31+q32) ; 44 = (q40) & (q0+q2+q3+q23+q26+q28) ; 45 = (q40) & (q0+q2+q21+q26+q29+q31) ; 46 = (q40) & (q1+q3+q24+q30+q31)
Layer 8 (U and D): 47 = (q9) & (q24+q28+q31+q41) ; 48 = (q9) & (q21+q24+q31+q34+q43) ; 49 = (q9) & (q23+q30+q35+q41+q43) ; 50 = (q10) & (q1+q2+q21+q25+q26+q29+q30+q31+q33+q42) ; 51 = (q10) & (q0+q3+q23+q24+q30+q31+q32+q33+q34+q40+q44)
Layer 9 (S): 52 = (q11) & (q1+q2+q21+q24+q25+q26+q28+q29+q30+q33+q41+q42) ; 53 = (q11) & (q0+q3+q21+q23+q30+q32+q33+q40+q43+q44) ; 54 = (q11) & (q0+q1+q2+q3+q21+q24+q25+q26+q29+q30+q32+q34+q35+q40+q41+q42+q43+q44) ; 55 = (q11) & (q2+q3+q23+q31+q32+q36+q41+q42+q44+q45+q47+q50) ; 56 = (q11) & (q0+q2+q10+q22+q29+q32+q33+q36+q40+q42+q44+q48+q51) ; 57 = (q11) & (q0+q10+q21+q22+q28+q34+q44+q45+q46+q49+q50+q51) ; 58 = (q11) & (q21+q28+q29+q32+q34+q35+q41+q45+q46+q47+q48+q49)
Layer 10 (R composed with S): 59 = (q12) & (q21+q23+q24+q30+q31+q34+q35+q41+q53+q54) ; 60 = (q12) & (q1+q2+q21+q25+q26+q29+q30+q31+q33+q42+q53+q54) ; 61 = (q12) & (q21+q24+q26+q29+q30+q33+q34+q40+q41+q42+q44+q45+q46+q48+q49+q55+q58) ; 62 = (q12) & (q2+q3+q21+q26+q28+q33+q34+q36+q40+q45+q50+q53+q54+q55+q58) ; 63 = (q12) & (q0+q1+q2+q3+q11+q21+q22+q24+q25+q28+q30+q32+q33+q34+q44+q45+q48+q49+q56+q57) ; 64 = (q12) & (q0+q1+q3+q11+q21+q22+q23+q25+q29+q31+q34+q35+q36+q40+q41+q42+q44+q46+q50+q53+q54+q56+q57)
```

**Exact construction.** The following script includes every phase gate and the reversible linear-parity schedule needed to rebuild the circuit byte for byte. Save it as a file and run it from the root of the repository at `335e0f5` (or `c8b4360`); it writes `h4-reto-44-rebuilt.txt` in the current directory. The circuit uses no rotations. Its SHA-256 is `15831501589dbf25048c11fde20e27ad22d5ea7881ae874e5d87523a1e645bbd`.

```python
import sys
from pathlib import Path
from itertools import product,combinations
raw="""179:-:05:02:8  99:-:14:08:4  49:+:00:03:2  39:+:11:0e:8
32:+:00:0c:2  30:-:00:04:4  20:+:00:06:4  18:+:00:05:4
11:-:00:11:4  11:-:00:12:4  4:-:41:3e:4  3:+:0f:03:8
3:+:11:06:8  2:-:05:42:8  2:-:05:82:8  2:+:11:0a:8
2:+:3c:0c:4  2:-:1e:06:16  1:-:00:14:2  1:+:1b:00:16
1:+:14:00:8  1:+:41:3c:8"""
def swap(x):return (x&85)*2+(x&170)//2
def rev(x):return int(f'{x:08b}'[::-1],2)
def sym(v,i):
 x,z,p=v&255,v>>8&255,v>>16
 if i<2:
  m=x&(85<<i);z^=m;p^=m.bit_count()//2
 if i==2:
  p^=(x&(x>>1)&85).bit_count();z=swap(z)^x;x=swap(x)
 if i==3:
  p^=x.bit_count()//2;z=rev(z^x);x=rev(x)
 return x+256*z+65536*(p%2)
W=[]; O=[]
for row in raw.split():
 w,p,x,z,n=row.split(':');W.append(int(w));o={int(x,16)+256*int(z,16)+65536*(p=='-')}
 for i in range(4):o|={sym(v,i) for v in o}
 assert len(o)==int(n)
 O.append(sorted(o))
sys.path.insert(0,str(Path.cwd()/'verify'))
import block_encoding as be
T=[(14376, 768, 14376, 2), (69632, 20480, 69632, 2), (66570, 2577, 49152, 2), (14404, 81473, 69672, 4), (3594, 19978, 3594, 2), (81442, 74812, 67604, 2), (1797, 18181, 1797, 2), (3594, 81709, 3594, 2), (1536, 83968, 3072, 11), (28752, 15425, 40960, 1), (1536, 70656, 3072, 1), (7188, 82944, 7188, 11), (768, 80935, 768, 1), (3594, 67087, 3594, 3), (81442, 71441, 67604, 3), (1797, 75816, 1797, 1)]
def rows():
 w=[0]*22
 for a,b,c,k in T:
  for x,t in [(a,16-k),(b,k),(c,16)]:
   w[next(i for i,o in enumerate(O) if x in o)]+=t
  yield a,b,c,k
 assert w==W
def bit(i):return 1<<i
def ids(x):
 while x:
  t=x&-x;yield t.bit_length()-1;x^=t
def xor(L):
 x=0
 for y in L:x^=y
 return x
def trans(L,n):return [sum(bit(i) for i,x in enumerate(L) if x>>j&1) for j in range(n)]
def indep(L):
 B={};out=[];m=[]
 for x in L:
  y=x;t=0
  while y:
   i=y.bit_length()-1
   if i not in B:
    out.append(x);t^=bit(len(out)-1);B[i]=y,t;t=bit(len(out)-1);break
   z,a=B[i];y^=z;t^=a
  m.append(t)
 return out,m
ops=[];undo=[];nq=21;C=bit(100)
def apply(M):ops.extend(M);undo.extend(M)
def expose(L,last):
 # Change coordinates so each desired parity occupies one wire.
 M=[];p=[];scratch=70
 L=L.copy()
 for j,x in enumerate(L):
  avail=x&~(sum(bit(q) for q in p)|C)
  if avail:q=next(ids(avail))
  else:q=scratch;scratch-=1
  assert scratch>=last-1,(q,last)
  p.append(q)
  delta=x&~bit(q)
  for a in ids(delta):M.append(('X',q) if a==100 else ('CNOT',a,q))
  for k in range(j+1,len(L)):
   if L[k]&bit(q):L[k]^=delta
 return M,p
def layer(pairs):
 global nq
 L=sum(([a,b] for a,b in pairs),[])
 N=nq+len(pairs)
 M,p=expose(L,N)
 apply(M)
 apply([('AND',p[2*j],p[2*j+1],nq+j) for j in range(len(pairs))])
 apply(M[::-1])
 out=list(map(bit,range(nq,N)));nq=N

 return out
def phase(*args):
 M,p=expose(list(args),nq)
 ops.extend(M+[('Z' if len(p)==1 else 'CZ',*p)]+M[::-1])
def mul(s,L):
 B,m=indep([x&~C for x in L])
 T=layer([(s,x) for x in B])
 return [xor(T[i] for i in ids(t))^(s if x&C else 0) for t,x in zip(m,L)]
addr=list(map(bit,range(4)));h=bit(4);u,d,s,r=map(bit,range(9,13))
mon={0:C,**{bit(i):x for i,x in enumerate(addr)}}
def extend(pairs,extra=[]):
 mon.update(zip([i|j for i,j in pairs],layer([(mon[i],mon[j]) for i,j in pairs]+extra)))
extend(list(combinations([1,2,4,8],2)),[(addr[3],addr[3]^bit(5))])
extend([(3,4),(3,8),(12,1),(12,2),(3,12)])
def lut(L,n):
 L=list(L)
 for b in [1,2,4,8]:
  for i in range(16):
   if i&b:L[i]^=L[i^b]
 return [xor(mon[i] for i in ids(t)) for t in trans(L,n)]
a,b,j,k=map(list,zip(*rows()))
base=lut(a,17);pure=lut([x^y for x,y in zip(a,j)],17);dif=lut([x^y for x,y in zip(a,b)],17)
L=lut(k,4)
assert L[0]==addr[3]
t=L[0]^bit(27)
B,m=indep([x&~C for x in pure[:16]])
l=L[1]
J=layer([(h,x) for x in B]+[(l^t,l^bit(6))])
P=[xor(J[i] for i in ids(q))^(h if x&C else 0) for q,x in zip(m,pure)]
t=l^J[-1]
for i,l in enumerate(L[2:],2):
 t=l^layer([(l^t,l^bit(5+i))])[0]
flag=layer([(h^C,t)])[0]
Q=mul(flag,dif[:16])
phase(base[16]);phase(h,pure[16]);phase(flag,dif[16])
X=[x^y^z for x,y,z in zip(base,P,Q)]
x,z=X[:8],X[8:]
# U,D
A0,m0=indep([a&~C for a in x[::2]]);A1,m1=indep([a&~C for a in x[1::2]])
T=layer([(u,i) for i in A0]+[(d,i) for i in A1])
for b,m in enumerate([m0,m1]):
 for i,t in enumerate(m):
  y=xor(T[j+b*len(A0)] for j in ids(t))^([u,d][b] if x[2*i+b]&C else 0);z[2*i+b]^=y
  for j in range(i):phase(y,x[2*j+b])
# S
y=[x[i]^x[i+1] for i in range(0,8,2)]
t=mul(s,y+[z[i]^z[i+1]^x[i] for i in range(0,8,2)])
for i in range(4):
 a=2*i;phase(x[a],s^t[i])
 x[a]^=t[i];x[a+1]^=t[i];z[a]^=t[4+i];z[a+1]^=t[4+i]^t[i]
# Rorb
pairs=[(0,6),(1,7),(2,4),(3,5)]
T=mul(r,[x[i]^x[j] for i,j in pairs]+[z[i]^z[j]^y[j//2] for i,j in pairs])
D=T[0]^T[1];phase(D);phase(r^D,y[0]^y[1])
for k,(i,j) in enumerate(pairs):
 x[i]^=T[k];x[j]^=T[k];z[i]^=T[k+4];z[j]^=T[k+4]^D
B,m=indep(z+x)
M,p=expose(B,nq)
apply(M)
ops.append(('SCOPE',tuple(p)))
for i,t in enumerate(m):
 for l in ids(t):ops.append(('CZ' if i<8 else 'CNOT',p[l],13+i%8))
ops.append(('ENDSCOPE',))
H=[('H',i) for i in range(13)]
circ=dict(n=71,block=list(range(13)),system=list(range(13,21)),pg=[],ops=H+ops+be.inverse_ops(undo)+H)

a,b,c,d,e,f=-0.08380403520580533,0.00928019455436631,-0.0019209678087585605,-0.002414259170322486,-0.2392440990740855,0.012376583763924628
dec=dict(alpha=3.453383773620739,family='parallel-orbits',parameters=dict(coin_bits=4),shift=dict(f=[0.3238230752648413,5.364138691074369e-05,0.0],f_at_electrons=0.32403764081248426,o=dict(constant=0.6242105241139824,one_body=[[a,b,c,d],[b,e,f,c],[c,f,e,b],[d,c,b,a]])))
out=Path('h4-reto-44-rebuilt.txt')
out.write_bytes(be.dumps('block-encoding.h4-chain-sto3g-8q-delta1e-2',circ,dec).encode('ascii'))
```


## Results and tradeoffs

The official verifier certifies a spectral error of 0.0098406354 Ha (limit 0.01 Ha), with zero leakage, rechecked with mpmath. The circuit uses 44 forward ANDs and 44 inverse ANDs, giving 352 T; T-depth is 22 and there are 71 logical qubits. With alpha = 3.453383773620739, alpha × T = 1,215.59.

| Entry on main at 335e0f5 | alpha × T | T-depth | Logical qubits |
|---|---:|---:|---:|
| `baseline-be-h4-chain-8q-df-plain` | 130,960.90 | 6,244 | 163 |
| `baseline-be-h4-chain-8q-pauli-lcu` | 79,267.93 | 5,227 | 78 |
| `baseline-be-h4-chain-8q-df-reflected` | 36,649.64 | 2,311 | 159 |
| `h4-chain-pauli-orbits` | 1,242.08 | 30 | 74 |
| This entry | 1,215.59 | 22 | 71 |

Relative to the four entries for this task on `main` at `335e0f5`, this circuit is better on all three ranked axes. Against `h4-chain-pauli-orbits`, it reduces alpha × T by 2.13%, T-depth by 26.67% and logical qubits by 3. The alpha × T reduction is smaller than 5%, and the normalization itself is slightly larger (3.45338 versus 3.45022 Ha). The gains come from sharing the 4-bit lookup, reducing selection from 9 to 6 ANDs, computing signs without extra ANDs and overlapping independent products and parities.

Replaying the current frontier rules gives a **record** that moves the Pareto frontier, not a **significant record**. The significance frontier consists of baselines and previous significant records; the baseline with the fewest qubits uses 78, which is more than this entry's 71, so no eligible witness exists.

Author: Salvador Torres Gomis (@Sasatds, ORCID 0009-0005-7941-3127, contact@stgomis.com).
