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

FeMoco: the active space of Reiher et al. (arXiv:1605.03590), 54 orbitals and 54 electrons, from the FCIDUMP of
Zenodo record 17066718 (CC BY 4.0), file FeMoCo_reiher_dense.fcidump, with 1,103,355 unique (pq|rs). Its h and g are
written as an .npz (one_body, two_body_unique), with the FCIDUMP's SHA-256 recorded. The .npz is 8.5 MB, so it is
kept outside git (issue 484): it is named by its own SHA-256, uploaded to the `data` release, pinned in
suite/blobs.json, and the task names it by that hash ("target_data_sha256" in suite.json). CONTRIBUTING.md, "Adding a
large dataset", has the steps. The file is written to OUT_DIR as <sha256>.npz, never into the repository.

    python suite/generate/make_be_targets.py chains      # suite/hamiltonians/h{4,8}_chain_sto3g_integrals.json
    python suite/generate/make_be_targets.py femoco PATH/FeMoCo_reiher_dense.fcidump OUT_DIR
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


def read_fcidump(path):
    """(h, g, constant, orbitals, electrons) of an FCIDUMP with 8-fold symmetric real integrals."""
    text = pathlib.Path(path).read_text()
    head, body = text.split("&END", 1) if "&END" in text else text.split("/", 1)
    n = int(head.split("NORB=")[1].split(",")[0])
    electrons = int(head.split("NELEC=")[1].split(",")[0])
    h, g, constant = np.zeros((n, n)), np.zeros((n,) * 4), 0.0
    for line in body.split("\n"):
        f = line.split()
        if len(f) != 5:
            continue
        v, (p, q, r, s) = float(f[0]), (int(x) - 1 for x in f[1:])
        if p < 0:
            constant = v
        elif r < 0:
            h[p, q] = h[q, p] = v
        else:
            for a, b, c, d in ((p, q, r, s), (q, p, r, s), (p, q, s, r), (q, p, s, r)):
                g[a, b, c, d] = g[c, d, a, b] = v
    return h, g, constant, n, electrons


def femoco(path, out_dir):
    """h and the unique (pq|rs) in the order `verify.eightfold` reads, checked to expand back to g exactly."""
    import hashlib
    sys.path.insert(0, str(ROOT / "verify"))
    import verify
    h, g, constant, n, electrons = read_fcidump(path)
    p, q, a, b = verify.eightfold_index(n)
    unique = g[p[a], q[a], p[b], q[b]]
    if not np.array_equal(verify.eightfold(unique, n), g):
        raise RuntimeError("the integrals are not 8-fold symmetric")
    out = pathlib.Path(out_dir) / "femoco_reiher_integrals.npz"
    if ROOT in out.resolve().parents:
        raise SystemExit("write the .npz outside the repository: it is pinned by hash, never committed (issue 484)")
    np.savez_compressed(out, one_body=h, two_body_unique=unique, constant=np.array(constant),
                        electrons=np.array(electrons),
                        fcidump_sha256=np.array(hashlib.sha256(pathlib.Path(path).read_bytes()).hexdigest()))
    sha = hashlib.sha256(out.read_bytes()).hexdigest()
    named = out.with_name(f"{sha}.npz")
    out.rename(named)
    print(named, n, "orbitals", electrons, "electrons", named.stat().st_size, "bytes")


def main(argv):
    if argv[1:2] == ["femoco"] and len(argv) == 4:
        return femoco(argv[2], argv[3])
    if argv[1:] != ["chains"]:
        sys.exit(__doc__)
    for n in CHAINS:
        path = OUT / f"h{n}_chain_sto3g_integrals.json"
        path.write_text(json.dumps(chain_data(n), indent=1) + "\n")
        print(path.relative_to(ROOT))


if __name__ == "__main__":
    main(sys.argv)
