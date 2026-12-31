# Quadratic interpolation and signed phase sums for H4

## Approach

I obtained 51 forward ANDs and 51 unitarily reversed ANDs on block-encoding.h4-chain-sto3g-8q-delta1e-2. The cost is 408 T gates, T-depth 8, 84 logical qubits and alpha times T of 1750.55862752. The verified bound on the error is 0.00999500243402 Ha.

The Pauli convention is (-1)^p X^x Z^z, with Z applied first. The 15 Hadamard labels provide a six-bit address, four symmetry bits and five phase bits. For each of 62 active addresses I prescribe a signed Pauli representative and a weight w in 1 through 16. The symmetry bits toggle the Z mask by the up and down spin sectors of X, exchange spins and reflect orbitals. Orbital reflection is spin exchange followed by the full reversal. The implementation retains all sign changes.

Use the five individual phase bits and the four monomials with binary masks 3, 12, 15 and 31. Bit zero denotes the first phase bit. For each of the 64 addresses, select an XOR of these nine features. The absolute signed sum on all 32 phase inputs is 2w. If the signed sum is negative, include a scalar phase correction on that address. The two unused addresses have weight zero. The program stores the five-bit monomial masks in coin and the nine-bit selection words in ch. Splitting a weight of 30 as 15 + 15 eliminated the need to fit 14 and made the smaller feature set sufficient. I grouped addresses using the three independent live address functions that vanish on the rows of weight 16. I searched for a three-dimensional binary subspace of feature selections and a linear map from the groups to cosets. Each coset must realize all magnitudes required by its group. Choosing the selection inside each coset then costs three new product directions modulo existing signals. A two-dimensional space cannot supply the five distinct magnitudes required at group zero for this particular grouping. Averaging over the address and phase bits gives a coefficient w/1024 before the orbit average. I used 818 units of absolute mass over 22 signed orbits. I searched scales in the quotient by continuous shift directions, then used extreme eigenvectors of sector matrices to add linear constraints on the residual. I checked the final scale and shift with the official verifier.

## Search and dead ends

I put 16, 8, 4, 2 and 2 copies of heavy representatives in the first half of the grid. In the second half I assigned the other 30 representatives to addresses 33 through 63, leaving 48 free. The first free position is 32. For each of the four low address bits I found a subset of 16 representatives with prescribed mask XOR, canceling the corresponding moment of the first half. I selected these subsets by solving binary linear systems and successively splitting the cells of the preceding partitions in half, allowing for the missing two positions. This gives degree-at-most-four interpolation on the 62 required positions. I also intersected the allowed representative sets with affine hyperplanes until the signed mask data without the sign bit fit a ten-dimensional space. I searched over orientations and over subsets of the quadratic monomials on the six address bits. For a fixed left factor, finding a right factor whose product lies in the span of live and desired signals is a binary linear system. Solving this on the 62 active rows gave a second-layer basis for the mask functions. The 3 additional phase selector directions are separately fitted on all 64 addresses.

For each symmetry monomial I used the Boolean expansion of the transformed masks. Each required output is a matrix of address and symmetry coefficients. Rank-one terms are products, and I also searched for products shared between output coordinates. I formed the sign as a quadratic polynomial in live signals, including the phase terms used for attenuation. The circuit exposes the required control parities by linear changes of coordinates, applies the system Paulis, then uncomputes the temporary controls and products.

I searched for alternate products inside the current span on the active addresses. Dropping whole hyperplanes of unnecessary directions while retaining the outputs removed a number of symmetry products. The final phase is solved again after the basis change.

The first layer can use some future third-layer targets as clean copy wires. They are restored before their ANDs. Reusing next-layer targets gave T-depth 12 in an earlier experiment because the gadget starts with a T gate on the target. Skipping one layer avoided that dependency.

An earlier nine-bit address design took 159 forward ANDs at depth eight. Moving part of the selection to phases reduced the lookup cost. This method trades normalization against gate count. I have no optimality certificate.

## Attribution and compute

AI assistance: GPT-6.3 Astra via Codex. The idea of orbit sampling comes from @CYBELYSIA in submissions/h4-chain-pauli-orbits/ and notes/h4-chain-pauli-orbits.md. The endpoint description in notes/h8-chain-pauli-orbits.md by the same author also informed this design. The task data, reference material and validator are from Unitary Foundation, Synthesis Challenge, c8b43601b9950216fc59bb3be1073ff06f495fcb, Apache-2.0. No other participant's table or gate sequence was used. This additional search used short low-priority CPU runs on Windows with Python 3.13.7 and no GPU. The prior shift fit used NumPy 2.4.6 and SciPy 1.17.1.

## Reproduction

Save this program and run python generar.py h4-cosets-51-8-84 circuit.txt with an unused destination. Only the standard library is needed. The compressed JSON contains R, the selected addresses with X, signed representative x + 256z + 65536p, weight and two Z toggles, L for the products by layer, V for the 16 output parities and v for phase pairs. Bit zero of each parity mask is the constant and bits 1 to 15 are the labels. Later bits are products in creation order. The generator needs no random seeds and checks SHA-256 e0d28a9dd4e34935f1cd7acf6b194d2237bd404e600de488b0a6d698ea47737b.

~~~python
"""Three- and four-layer Boolean circuits for the H4 chain. Standard Python only."""
import base64,json,sys,hashlib,zlib
from functools import reduce
from operator import xor
from pathlib import Path
def bit(i):return 1<<i
def ids(x):
 while x:
  t=x&-x;yield t.bit_length()-1;x^=t
def xs(it):return reduce(xor,it,0)
def pick(L,m):return xs(L[i] for i in ids(m))
class Span:
 def __init__(self,l=()):
  self.b={};self.g=[]
  for x in l:self.add(x)
 def red(self,x):
  m=0
  while x:
   k=x.bit_length()
   if k not in self.b:break
   y,j=self.b[k];x^=y;m^=j
  return x,m
 def add(self,x):
  y,m=self.red(x)
  if not y:return False
  self.b[y.bit_length()]=y,m^(1<<len(self.g))
  self.g.append(x)
  return True
 def __contains__(self,x):return not self.red(x)[0]
 def __call__(self,x):
  y,m=self.red(x)
  if y:raise ValueError((hex(x),hex(y),len(self.g)))
  return m
 def lin(self):return (pick(self.g,m) for m in range(1<<len(self.g)))
def inverse(raw):
 for op,*q in reversed(raw):
  yield ('AND_UNC'if op=='AND'else op,*q)
def circuit(L,V,pairs,width=None,legacy=False,N=13,reuse=False):
 nf=(N+8)+sum(map(len,L));copies=0;C=bit(2001)
 raw=[];ops=[]
 def keep(M):
  raw.extend(M);ops.extend(M)
 def expose(A,pos=None):
  nonlocal copies
  mask=0;phys=[];M=[];free=width-1 if width else (pos if reuse and pos else nf)
  for j,z in enumerate(A):
   av=z&~(mask|C)
   if av:q=(av&-av).bit_length()-1
   else:q=free;free+=(-1 if width else 1)
   phys.append(q);mask|=bit(q);delta=z&~bit(q)
   for i in ids(delta):M.append(('X',q)if i==2001 else ('CNOT',i,q))
   for k in range(j+1,len(A)):
    if A[k]&bit(q):A[k]^=delta
  copies=max(copies,free-nf)
  return phys,M
 wires=[C,*[bit(i)for i in range(N)]]
 now=(N+8)
 for layer in L:
  pv=[pick(wires,v)for p in layer for v in p]
  Q,M=expose(pv,now+len(layer) if reuse==2 else (nf-len(L[-1]) if len(L)==3 and now==N+8 else nf))
  keep(M)
  for j in range(len(layer)):
   keep([('AND',Q[j*2],Q[j*2+1],now)])
   wires.append(bit(now));now+=1
  keep(M[::-1])
  
 assert now==nf
 for i,j in pairs:
  x,y=(wires[k].bit_length()-1 for k in (i,j))
  if x==y==2001:ops.extend([('X',0),('Z',0)]*2)
  elif x==y or 2001 in (x,y):ops.append(('Z',min(x,y)))
  else:ops.append(('CZ',x,y))
 xz=[pick(wires,w)for w in V]
 idx=list(range(8,16))+list(range(8)) if legacy else range(16)
 B=Span(xz[i] for i in idx);m=[B(z)for z in xz]
 q,M=expose(B.g.copy());keep(M)
 ops.append(('SCOPE',tuple(q)))
 for k in list(range(8,16))+list(range(8)):
  for j in ids(m[k]):ops.append(('CZ'if k>=8 else 'CNOT',q[j],N+k%8))
 ops.append(('ENDSCOPE',))
 H=[('H',i)for i in range(N)]
 c=dict(n=width or nf+copies,block=list(range(N)),system=list(range(N,(N+8))),pg=[],ops=H+ops+list(inverse(raw))+H)
 return c

def render(c,decl):
 text=['synthesis-block-encoding 1','task block-encoding.h4-chain-sto3g-8q-delta1e-2','qubits '+str(c['n']),
       'declare '+json.dumps(decl,sort_keys=True,separators=(',',':'))]
 def emit(label,words):
  text.append(' '.join([label]+list(map(str,words))))
 for field in ('block','system','pg'):emit(field,c[field])
 for name,*qs in c['ops']:
  if name=='SCOPE':emit(name,qs[0])
  else:emit('ANDDG' if name=='AND_UNC' else name,qs)
 return ('\n'.join(text)+'\n').encode('ascii')
def parameters(sid):
 return json.loads(zlib.decompress(base64.b64decode(SETTINGS[sid])))
def build(sid):
 q,d=parameters(sid)
 c=circuit(q['L'],q['V'],q['v'],q.get('width'),q.get('legacy',False),q.get('N',13),2 if sid=='h4-pairs-59-12-97' else q.get('reuse',False))
 raw=render(c,d)
 assert hashlib.sha256(raw).hexdigest()==HASH[sid]
 return raw
SETTINGS={'h4-cosets-51-8-84': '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'}
HASH={'h4-cosets-51-8-84': 'e0d28a9dd4e34935f1cd7acf6b194d2237bd404e600de488b0a6d698ea47737b'}
if __name__=='__main__':
 sid=sys.argv[1] if len(sys.argv)>1 else next(iter(HASH))
 circuit_bytes=build(sid)
 if len(sys.argv)>2:
  with Path(sys.argv[2]).open('xb') as f:f.write(circuit_bytes)
 else:sys.stdout.buffer.write(circuit_bytes)
~~~

## Results

The forward layers have sizes [16, 13, 22]. All 84 qubits participate. The score uses alpha 4.29058487136619. The unmodified verifier accepts the candidate. A local replay after the entries on main gives significant_record. Actual placement depends on the merge order.
