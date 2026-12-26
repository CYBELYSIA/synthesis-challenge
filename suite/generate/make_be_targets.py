"""Writes the targets of the block-encoding tasks (track `block-encoding`, issue 381) as committed data.

A block-encoding task's target is its Hamiltonian as integrals, h_pq and (pq|rs) over spatial orbitals, which
`verify.block_encoding_target` reads into `block_encoding.Integrals`. Like the molecular Hamiltonians of
`make_hamiltonians.py`, they are generated once and committed, so no task depends on how this script's
numbers would come out on another machine.

Hydrogen chains: n atoms on a line, 1.0 angstrom apart, in STO-3G, with Loewdin (symmetric) orthogonal
orbitals, from the closed formulas for s Gaussians. Only the electronic part: no nuclear repulsion and no
constant, since an entry's declared shift f0 takes any constant (README, "The block-encoding track"). The
formulas are those of `hydrogen_chain` in `spikes/double_factorization.py`, which the fieldnotes of issue
381 used.

    python suite/generate/make_be_targets.py chains      # suite/hamiltonians/h{4,8}_chain_sto3g_integrals.json
"""

import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parents[2]
OUT = ROOT / "suite" / "hamiltonians"
CHAINS = (4, 8)
SPACING = 1.0  # angstrom
BOHR = 0.52917721092  # angstrom per bohr, as in the spike


def hydrogen_chain(n, spacing=SPACING):
    """(h, g) of n hydrogens in STO-3G, Loewdin orbitals, g[p, q, r, s] = (pq|rs). No constant."""
    from scipy.special import erf
    ex, co = np.array([3.42525091, 0.62391373, 0.16885540]), np.array([0.15432897, 0.53532814, 0.44463454])
    z = np.repeat(np.arange(n) * spacing / BOHR, 3)
    a = np.tile(ex, n)
    d = np.tile(co, n) * (2 * a / math.pi) ** 0.75
    owner = np.repeat(np.eye(n), 3, axis=0)
    p = a[:, None] + a
    mu, R2 = a[:, None] * a / p, (z[:, None] - z) ** 2
    P, K = (a[:, None] * z[:, None] + a * z) / p, np.exp(-mu * R2)

    def boys(t):
        t = np.maximum(t, 1e-14)
        return 0.5 * np.sqrt(math.pi / t) * erf(np.sqrt(t))
    S = (math.pi / p) ** 1.5 * K
    kinetic = mu * (3 - 2 * mu * R2) * S
    nuclear = sum(-2 * math.pi / p * K * boys(p * (P - c) ** 2) for c in z[::3])
    C = d[:, None] * owner
    s, t = C.T @ S @ C, C.T @ (kinetic + nuclear) @ C
    pf, Pf, w = p.ravel(), P.ravel(), (K * d[:, None] * d).ravel()
    pq = pf[:, None] + pf
    V = 2 * math.pi ** 2.5 / (pf[:, None] * pf * np.sqrt(pq)) * boys(pf[:, None] * pf / pq * (Pf[:, None] - Pf) ** 2)
    M = (np.einsum("ip,jq->ijpq", owner, owner).reshape(9 * n * n, n * n) * w[:, None])
    ev, evec = np.linalg.eigh(s)
    X = evec / np.sqrt(ev) @ evec.T
    g = (M.T @ V @ M).reshape((n,) * 4)
    return X @ t @ X, np.einsum("abcd,ap,bq,cr,ds->pqrs", g, X, X, X, X, optimize=True)


def symmetrised(h, g):
    """h made exactly symmetric and g exactly 8-fold symmetric, as the integrals of a real Hamiltonian are."""
    h = (h + h.T) / 2
    perms = [(0, 1, 2, 3), (1, 0, 2, 3), (0, 1, 3, 2), (1, 0, 3, 2), (2, 3, 0, 1), (3, 2, 0, 1), (2, 3, 1, 0),
             (3, 2, 1, 0)]
    g = sum(g.transpose(p) for p in perms) / 8
    return h, g


def chain_data(n):
    h, g = symmetrised(*hydrogen_chain(n))
    return {
        "model": "hydrogen_chain", "atoms": n, "electrons": n, "spacing_angstrom": SPACING, "basis": "STO-3G",
        "orbitals": n, "orbital_kind": "Loewdin (symmetric) orthogonalisation of the atomic 1s orbitals",
        "constant": 0.0,
        "note": "electronic part only, no nuclear repulsion; g[p, q, r, s] = (pq|rs), chemists' order, flattened row-major",
        "source": "closed formulas for s Gaussians, as hydrogen_chain in spikes/double_factorization.py",
        "one_body": [[float(x) for x in row] for row in h],
        "two_body": [float(x) for x in g.ravel()],
    }


def main(argv):
    if argv[1:] != ["chains"]:
        sys.exit(__doc__)
    for n in CHAINS:
        path = OUT / f"h{n}_chain_sto3g_integrals.json"
        path.write_text(json.dumps(chain_data(n), indent=1) + "\n")
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv)
