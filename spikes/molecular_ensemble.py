"""Could six molecules at 10 qubits make one family, scored over molecules? For fieldnotes/2026-12-27-molecular-ensemble-family-pilot.md.

    <chem>/bin/python spikes/molecular_ensemble.py molecules [NAME ...]   build, check and save the members (minutes)
    python spikes/molecular_ensemble.py census [NAME ...]                spectra, times, exact-rotation step counts (minutes)
    python spikes/molecular_ensemble.py structure                        gates, dense ops and T of every method (minutes)
    python spikes/molecular_ensemble.py tune NAME METHOD                 tune one circuit through the verifier (minutes)
    python spikes/molecular_ensemble.py report                           the saved circuits, member by member

<chem> is an environment with the pinned PySCF 2.15.0 and OpenFermion 1.8.1 of the `generate` extra, as for
spikes/beh2_task.py. `molecules` writes the terms to $ENSEMBLE_DIR (default: a folder named ensemble under the user cache directory),
one JSON file per member. They are not committed. Every other command refuses a file whose terms do not have the
SHA-256 pinned in TERMS_SHA256, once it is filled in.

Methods, all general: S2 and S4 are second- and fourth-order Suzuki over greedy commuting groups in file order, each
term its own Pauli gadget; L and P are the two-rate layered formula of `baselines.py --layered`, with single and with
paired rotations, tuned without ancillas and rebuilt with 1 and 2, as `--layered` does.
"""

import hashlib
import json
import math
import os
import pathlib
import sys
from unittest import mock

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / d) for d in ("verify", "baselines", "spikes")]

DATA = pathlib.Path(os.environ.get("ENSEMBLE_DIR", pathlib.Path.home() / ".cache/synthesis-challenge/ensemble"))
RESULTS = ROOT / "spikes" / os.environ.get("ENSEMBLE_RESULTS", "molecular_ensemble_results.txt")
TIME_FACTOR = float(os.environ.get("ENSEMBLE_TIME_FACTOR", "1.0"))
N, EPSILON, DECIMALS, TRUNCATION = 10, 1e-3, 9, 1e-10
CAPS = {"max_ancillas": 2, "max_gates": 400_000, "max_dense_ops": [4600, 1900, 730]}


def _bent(a, b, r, angle):
    """Atom a at the origin, two atoms b in the yz plane at distance r, symmetric about z (C2v, C2 along z)."""
    h = math.radians(angle / 2)
    return [(a, (0.0, 0.0, 0.0)), (b, (0.0, r * math.sin(h), r * math.cos(h))), (b, (0.0, -r * math.sin(h), r * math.cos(h)))]


def _nh3(r=1.012, angle=106.67):
    """N at the origin, C3 along -z, one H in the xz plane."""
    # The angle between the C3 axis and a bond, from the H-N-H angle: cos(HNH) = 1 - 3/2 sin^2(beta).
    beta = math.asin(math.sqrt(2.0 / 3.0 * (1.0 - math.cos(math.radians(angle)))))
    return [("N", (0.0, 0.0, 0.0))] + [("H", (r * math.sin(beta) * math.cos(2 * math.pi * k / 3),
                                              r * math.sin(beta) * math.sin(2 * math.pi * k / 3), -r * math.cos(beta)))
                                       for k in range(3)]


def _ch4(r=1.087):
    a = r / math.sqrt(3.0)
    return [("C", (0.0, 0.0, 0.0))] + [("H", (sx * a, sy * a, sx * sy * a)) for sx, sy in ((1, 1), (-1, -1), (1, -1), (-1, 1))]


def _h2co(rco=1.205, rch=1.111, hch=116.133):
    h = math.radians(hch / 2)
    return [("O", (0.0, 0.0, rco)), ("C", (0.0, 0.0, 0.0)),
            ("H", (0.0, rch * math.sin(h), -rch * math.cos(h))), ("H", (0.0, -rch * math.sin(h), -rch * math.cos(h)))]


# name: geometry (CCCBDB experimental equilibrium values, read on 2026-12-27), frozen orbitals, active orbitals, electrons.
# Orbitals are counted in order of RHF energy from 0.
MEMBERS = {
    "lih": ([("Li", (0.0, 0.0, 0.0)), ("H", (0.0, 0.0, 1.595))], [0], [1, 2, 3, 4, 5], 2),
    "hf": ([("F", (0.0, 0.0, 0.0)), ("H", (0.0, 0.0, 0.917))], [0], [1, 2, 3, 4, 5], 8),
    "h2o": (_bent("O", "H", 0.958, 104.4776), [0, 1], [2, 3, 4, 5, 6], 6),
    "nh3": (_nh3(), [0], [1, 2, 3, 4, 5], 8),
    "ch4": (_ch4(), [0], [1, 2, 3, 4, 8], 8),  # 2a1, 1t2 and 3a1, which lies above the empty 2t2 in STO-3G
    "h2co": (_h2co(), [0, 1, 2, 3, 4], [5, 6, 7, 8, 9], 6),
}
TERMS_SHA256 = {  # from `molecules`, so that later commands check the same data
    "lih": "9e9e1c04b056a0186a289f539980593319e79bf26b8fee6bfaadc173fd4229c2",
    "hf": "a0a08023661a1fb830c23a734220f755ba789a77264ebbacee40b44f1c3b2019",
    "h2o": "a8ab50fc3cc353a94a5edbe01e3b5cb41c111565389a76e238e65c18138bd301",
    "nh3": "2ec68b085187eac3e3a7ddaf48be2ca405efca78271278e2401fa1663e2f65e8",
    "ch4": "cfd65f8616002e4c07ca5bfba837e4ec8c932d30ac84e7ce66370a6fa57d7a91",
    "h2co": "ee25634f3d74e678afa003ee7f83e90e880f69a51dffb21872de63183ba1f4f1",
}


def terms_sha256(terms):
    return hashlib.sha256(json.dumps([[p, c] for p, c in terms]).encode()).hexdigest()


# --- members, with PySCF and OpenFermion ---

def _rhf(mol, guess):
    from pyscf import scf
    mf = scf.RHF(mol)
    mf.conv_tol, mf.conv_tol_grad, mf.init_guess = 1e-14, 1e-11, guess
    mf.max_cycle = 300
    mf.kernel()
    if not mf.converged:  # finish with second-order steps from where DIIS stopped
        dm = mf.make_rdm1()
        mf = scf.RHF(mol).newton()
        mf.conv_tol, mf.conv_tol_grad = 1e-14, 1e-11
        mf.kernel(dm0=dm)
    if not mf.converged:
        raise RuntimeError("RHF did not converge")
    return mf


def build_member(name, guess="minao"):
    """(unrounded terms, state for finish). The checks in the state are criterion (a)."""
    import openfermion as of
    from pyscf import ao2mo, gto, mcscf, scf

    atoms, core, active, electrons = MEMBERS[name]
    mol = gto.M(atom=atoms, unit="Angstrom", basis="sto-3g", symmetry=True, verbose=0)
    mf = _rhf(mol, guess)
    irrep_of = dict(zip(mol.irrep_id, mol.irrep_name))
    irreps = [irrep_of[i] for i in scf.hf_symm.get_orbsym(mol, mf.mo_coeff)]
    e = mf.mo_energy
    checks = {"group": mol.groupname, "topgroup": mol.topgroup, "guess": guess, "rhf": float(mf.e_tot)}
    # Degenerate sets: none split by the active space, and each with distinct irreps.
    sets, i = [], 0
    while i < len(e):
        j = i
        while j + 1 < len(e) and e[j + 1] - e[i] < 1e-6:
            j += 1
        sets.append(list(range(i, j + 1)))
        i = j + 1
    act = set(active)
    checks["sets_whole"] = all(set(s) <= act or not set(s) & act for s in sets)
    checks["degenerate_irreps_distinct"] = all(len({irreps[k] for k in s}) == len(s) for s in sets if set(s) <= act)
    # The least distance in energy between an active orbital and one that is not.
    checks["frontier_gap"] = round(float(min(abs(e[a] - e[j]) for a in active for j in range(len(e)) if j not in act)), 6)
    # Signs: the largest atomic-orbital coefficient of each active orbital is made positive.
    C, labels = mf.mo_coeff.copy(), [x.strip() for x in mol.ao_labels()]
    phase = []
    for k in active:
        col = np.abs(C[:, k])
        top = int(np.argmax(col))
        second = np.sort(col)[-2]
        if col[top] < 0.1 or col[top] - second < 1e-6:
            raise RuntimeError(f"{name}: orbital {k} has no clear largest coefficient to fix its sign")
        C[:, k] *= np.sign(C[top, k])
        phase.append(labels[top])
    checks["phase_ao"] = phase
    checks["active_irreps"] = [irreps[k] for k in active]
    nmo = C.shape[1]
    hcore = C.T @ mf.get_hcore() @ C
    eri = ao2mo.restore(1, ao2mo.kernel(mol, C), nmo)
    e_core = mol.energy_nuc() + sum(2.0 * hcore[c, c] for c in core)
    e_core += sum(2.0 * eri[c, c, d, d] - eri[c, d, d, c] for c in core for d in core)
    h1 = hcore.copy()
    for c in core:
        h1 += 2.0 * eri[:, :, c, c] - eri[:, c, c, :]
    h1 = h1[np.ix_(active, active)]
    g = eri[np.ix_(active, active, active, active)]
    one, two = of.chem.molecular_data.spinorb_from_spatial(h1, np.asarray(g.transpose(0, 2, 3, 1), order="C"))
    op = of.jordan_wigner(of.InteractionOperator(e_core, one, 0.5 * two))
    terms = {}
    for term, coeff in op.terms.items():
        if abs(coeff.imag) > 1e-12:
            raise RuntimeError(f"{name}: complex coefficient on {term}")
        chars = ["I"] * N
        for q, p in term:
            chars[q] = p
        terms["".join(chars)] = terms.get("".join(chars), 0.0) + float(coeff.real)
    return terms, (mf, active, electrons, checks)


def finish(name, raw, other, state):
    """Round the terms of one run, at the most places from DECIMALS down at which no coefficient of either run is
    closer to a rounding boundary than twice the runs' largest difference or 1e-12, so that both round alike."""
    from pyscf import mcscf
    mf, active, electrons, checks = state
    atoms, core = MEMBERS[name][0], MEMBERS[name][1]
    if set(raw) != set(other):
        raise RuntimeError(f"{name}: the two runs give different Pauli strings")
    spread = max(abs(raw[p] - other[p]) for p in raw)
    checks["largest_difference_between_runs"] = spread
    margin = max(1e-12, 2 * spread)
    for places in range(DECIMALS, DECIMALS - 4, -1):
        if all(abs(abs(c) * 10 ** places - math.floor(abs(c) * 10 ** places) - 0.5) >= margin * 10 ** places
               for c in (*raw.values(), *other.values())):
            break
    else:
        raise RuntimeError(f"{name}: a coefficient is too close to a rounding boundary at every number of places tried")
    checks["decimals"] = places
    terms = raw
    kept = sorted((p, round(c, places)) for p, c in terms.items() if abs(round(c, places)) >= TRUNCATION)
    checks["same_terms_from_atom_guess"] = kept == sorted((p, round(c, places)) for p, c in other.items()
                                                          if abs(round(c, places)) >= TRUNCATION)
    cas = mcscf.CASCI(mf, len(active), electrons)
    cas.fcisolver.conv_tol = 1e-12
    e_casci = float(cas.kernel(cas.sort_mo([k + 1 for k in active], base=1))[0])
    checks["casci_minus_unrounded"] = e_casci - float(np.linalg.eigvalsh(
        _sector_block(dense(sorted(raw.items())), electrons))[0])
    # The tolerance of suite/generate/make_hamiltonians.py for rounded data: 1e-10 plus half a unit in the last place
    # for every term.
    checks["rounding_tolerance"] = 1e-10 + 0.5 * len(kept) * 10.0 ** -places
    H = dense(kept)
    bits = (np.arange(1 << N)[:, None] >> np.arange(N)[::-1]) & 1
    up, down = bits[:, 0::2].sum(axis=1), bits[:, 1::2].sum(axis=1)
    sector = np.where((up == electrons // 2) & (down == electrons // 2))[0]
    e_sector = float(np.linalg.eigvalsh(H[np.ix_(sector, sector)])[0])
    checks["casci_minus_sector"] = e_casci - e_sector
    # RHF stability against real RHF rotations (internal), for information.
    try:
        mo_i = mf.stability(external=False, verbose=0)
        mo_i = mo_i[0] if isinstance(mo_i, tuple) else mo_i
        checks["rhf_internally_stable"] = bool(np.allclose(np.abs(mo_i.T @ mf.get_ovlp() @ mf.mo_coeff), np.eye(len(mf.mo_energy)), atol=1e-6))
    except Exception as exc:  # noqa: BLE001 - reported, not fatal
        checks["rhf_internally_stable"] = f"not run: {exc}"
    record = {"name": name, "geometry": [[a, list(xyz)] for a, xyz in atoms], "basis": "sto-3g", "frozen": core,
              "active": active, "active_irreps": checks["active_irreps"], "electrons": electrons, "decimals": places,
              "casci_energy": e_casci, "terms": [[p, c] for p, c in kept]}
    return record, checks


def _sector_block(H, electrons):
    bits = (np.arange(1 << N)[:, None] >> np.arange(N)[::-1]) & 1
    up, down = bits[:, 0::2].sum(axis=1), bits[:, 1::2].sum(axis=1)
    sector = np.where((up == electrons // 2) & (down == electrons // 2))[0]
    return H[np.ix_(sector, sector)]


def dense(terms):
    sys.path.insert(0, str(ROOT / "verify"))
    from hamiltonian import hamiltonian_matrix
    return hamiltonian_matrix(N, [(p, float(c)) for p, c in terms])


def molecules(*names):
    DATA.mkdir(parents=True, exist_ok=True)
    for name in names or MEMBERS:
        raw, state = build_member(name, "minao")
        other, _ = build_member(name, "atom")
        rec, checks = finish(name, raw, other, state)
        checks["sha256"] = terms_sha256(rec["terms"])
        checks["terms"] = len(rec["terms"])
        print(name, json.dumps(checks), flush=True)
        (DATA / f"{name}.json").write_text(json.dumps(rec))


# --- everything below needs only the locked environment ---

def load(name):
    d = json.loads((DATA / f"{name}.json").read_text())
    terms = [(p, c) for p, c in d["terms"]]
    if name in TERMS_SHA256 and terms_sha256(terms) != TERMS_SHA256[name]:
        raise ValueError(f"{name}: the saved terms are not the pinned ones")
    return terms


def spectral_time(terms):
    w = np.linalg.eigvalsh(dense(terms))
    return TIME_FACTOR * float(f"{math.pi / (w[-1] - w[0]):.2g}"), float(w[-1] - w[0])


def task(name):
    terms = load(name)
    t, _ = spectral_time(terms)
    return {"id": f"pilot-ensemble-{name}", "track": "molecular-evolution", "model": f"pilot_{name}", "system_qubits": N,
            "target_qubits": N, "controlled": False, "t": t, "epsilon": EPSILON, "terms": [list(x) for x in terms], **CAPS}


METHODS = {"S2": ("file-2", "plain"), "S4": ("file-4", "plain"), "L": ("rate2", "single"), "P": ("rate2", "pair")}


def formula(terms, t, kind, steps):
    import baselines as b
    import group_circuits as gc
    import n2_task
    body = [x for x in terms if set(x[0]) != {"I"}]
    if kind == "rate2":
        return gc.two_rate_schedule(body, t, steps)
    groups = b.commuting_groups(body)
    return groups, n2_task.merged(b.suzuki_schedule(len(groups), t, steps, int(kind.split("-")[1])))


def census(*names):
    import n2_task
    for name in names or MEMBERS:
        terms = load(name)
        t, spread = spectral_time(terms)
        lam = sum(abs(c) for p, c in terms if set(p) != {"I"})
        print(f"{name}: {len(terms)} terms, spread {spread:.6f}, t {t}, lambda1 t {lam * t:.4f}", flush=True)
        for kind in ("file-2", "file-4", "rate2"):
            groups, _ = formula(terms, t, kind, 1)
            exact = n2_task.Exact(N, t, terms, groups)
            row = []
            for steps in range(1, 13):
                _, schedule = formula(terms, t, kind, steps)
                err, rot = exact.error(schedule), sum(len(groups[g]) for g, _ in schedule)
                row.append((steps, float(f"{err:.3e}"), rot))
                if err < 2.5e-4:
                    break
            print(f"  {kind}: {len(groups)} groups; (steps, exact error, rotations) {row}", flush=True)


def build(terms, t, method, steps, ancillas, precision, synth=None):
    import baselines as b
    import group_circuits as gc
    kind, layout = METHODS[method]
    synth, words = synth or b.GridSynth(), {}
    exact = isinstance(synth, b.ExactRz)
    groups, schedule = formula(terms, t, kind, steps)

    def single(angle, q, multiple=1):
        return [[x, q] for x in synth.synthesize_rz(multiple * angle, precision)]

    def word(axis):
        if axis not in words:
            words[axis] = b._axis_word(axis, synth, precision)
        return words[axis]

    def pair(turns):
        return [x for q, a in turns for x in single(a, q)] if exact else gc.parity_controlled(turns, word, b._inverse_word)

    gates = []
    if layout == "plain":
        for g, dt in schedule:
            for p, c in (x for layer in b.disjoint_layers(groups[g]) for x in layer):
                gates += b.pauli_gadget(p, 2.0 * c * dt, synth, precision, balanced_tree=True)
    else:
        made = [gc.Group(g, N, pairing=layout == "pair", ancillas=ancillas) for g in groups]
        for g, dt in schedule:
            gates += made[g].gates(dt, single, pair)
    gates = b.peephole_circuit(N + ancillas, gates)
    return {"submission_id": "pilot", "task_id": "pilot", "n_qubits": N + ancillas,
            "gates": [["RZ", x[1], x[0][1]] if isinstance(x[0], tuple) else x for x in gates]}


# Fewest steps of each method on each member with exact rotations, at or below 0.98 epsilon, from `census`, and one more
# for S2 on NH3, whose single step is 6% over epsilon.
STEPS = {"S2": {"lih": 1, "hf": 2, "h2o": 2, "nh3": 2, "ch4": 1, "h2co": 2}, "S4": dict.fromkeys(MEMBERS, 1),
         "L": {"lih": 1, "hf": 2, "h2o": 2, "nh3": 1, "ch4": 1, "h2co": 2}}
STEPS["P"] = STEPS["L"]
KIND = {"S2": "file-2", "S4": "file-4", "L": "rate2", "P": "rate2"}


def _fewest_steps(terms, t, meth):
    import n2_task
    groups, _ = formula(terms, t, KIND[meth], 1)
    exact = n2_task.Exact(N, t, terms, groups)
    for s in range(1, 13):
        _, sched = formula(terms, t, KIND[meth], s)
        if exact.error(sched) <= 0.98 * EPSILON:
            return s
    return 12


def structure():
    """Each method at its fewest steps, with the precision that n2_task.estimate assumes, checked by
    validate_circuit_structure against the caps and counted. No error is computed: the rows are not verified circuits."""
    import n2_task
    import verify
    suite = verify.load_suite()
    for meth in ("S2", "S4", "L", "P"):
        for m in MEMBERS:
            tk = task(m)
            terms = [tuple(x) for x in tk["terms"]]
            s = _fewest_steps(terms, tk["t"], meth)
            groups, sched = formula(terms, tk["t"], KIND[meth], s)
            err = n2_task.Exact(N, tk["t"], terms, groups).error(sched)
            rot = sum(len(groups[g]) for g, _ in sched)
            prec = math.sqrt(n2_task.LIMIT ** 2 - err ** 2) / (1.2 * math.sqrt(rot))
            for anc in ((0, 1, 2) if meth in ("L", "P") else (0,)):
                c = build(terms, tk["t"], meth, s, anc, prec)
                c["task_id"] = tk["id"]
                row = {"method": meth, "member": m, "steps": s, "ancillas": anc, "exact_rotation_error": float(f"{err:.4g}"),
                       "precision": float(f"{prec:.3g}")}
                try:
                    _, _, g = verify.validate_circuit_structure(c, tk, suite)
                    r = verify.count_resources(N + anc, anc, g)
                    row.update(gates=len(g), dense_ops=verify.count_dense_ops(N + anc, g), dense_cap=tk["max_dense_ops"][anc],
                               t_count=r["t_count"], t_depth=r["t_depth"])
                except ValueError as e:
                    row["refused"] = str(e)
                print(json.dumps(row), flush=True)


def record(name, method, steps, ancillas, precision, receipt):
    if "error" not in receipt:
        return print(f"{name} {method}: refused: {receipt['reason']}", flush=True)
    x = receipt["resources"]
    row = {"member": name, "method": method, "ancillas": ancillas, "steps": steps, "precision": precision,
           "passed": receipt["passed"], "t_count": x["t_count"], "t_depth": x["t_depth"],
           "error": float(f"{receipt['error']['achieved_error']:.4g}"), "dense_ops": receipt["dense_ops"],
           "gates": x["total_gates"]}
    print(json.dumps(row), flush=True)
    with RESULTS.open("a") as f:
        f.write(json.dumps(row) + "\n")


def tune(name, method):
    import baselines as b
    import verify
    tk = task(name)
    terms, t = [tuple(x) for x in tk["terms"]], tk["t"]
    tk["id"] = f"{tk['id']}-{method}"

    def circuit(task_, synth, *, order, grouping, steps, ancillas=None, precision=None, submission_id="pilot"):
        c = build(terms, t, method, steps, ancillas or 0, precision, synth)
        c["task_id"] = task_["id"]
        return c

    with mock.patch.object(b, "suzuki_circuit", circuit), mock.patch.object(b, "_shared_suzuki_circuit", circuit), \
            mock.patch.object(verify, "load_suite", verify.load_suite):
        best = b.tune_suzuki(tk, b.GridSynth(), 2, method)
    if best is None:
        return print(f"{name} {method}: no passing configuration within the caps", flush=True)
    _, receipt, steps, precision = best
    record(name, method, steps, 0, precision, receipt)
    for more in (1, 2) if method in ("L", "P") else ():
        c = build(terms, t, method, steps, more, precision)
        c["task_id"] = tk["id"]
        record(name, method, steps, more, precision, verify.verify_circuit(c, task=tk))


def report():
    rows = [json.loads(x) for x in RESULTS.read_text().splitlines()]
    for r in sorted(rows, key=lambda r: (r["method"], r["ancillas"], r["member"])):
        dense_cap = CAPS["max_dense_ops"][r["ancillas"]]
        print(f"{r['method']} anc {r['ancillas']} {r['member']:5s} steps {r['steps']:2d} T {r['t_count']:7d} "
              f"T-depth {r['t_depth']:7d} error {r['error']:.3e} dense {r['dense_ops']:5d} ({r['dense_ops'] / dense_cap:.0%}) "
              f"gates {r['gates']:6d} passed {r['passed']}")
    print("worst member by T-count, for each method and ancilla count:")
    for key in sorted({(r["method"], r["ancillas"]) for r in rows}):
        here = sorted((r for r in rows if (r["method"], r["ancillas"]) == key), key=lambda r: -r["t_count"])
        print(f"  {key}: " + ", ".join(f"{r['member']} {r['t_count']}" for r in here))


if __name__ == "__main__":
    {"molecules": molecules, "census": census, "structure": structure, "tune": tune, "report": report}[sys.argv[1]](*sys.argv[2:])
