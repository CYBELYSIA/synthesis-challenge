"""Is a liquid-state NMR Hamiltonian, ten spins of anti-3,5-difluoroheptane, ready to be a scored task?

For fieldnotes/2026-12-27-nmr-spins-pilot.md. Not trusted code: nothing in verify/ imports it.

    python spikes/nmr_spins.py checks                    the source checks of criterion (a) (seconds)
    python spikes/nmr_spins.py census                    spectrum, time, groups and exact-rotation errors (seconds)
    python spikes/nmr_spins.py search <formula> [steps]  a group order with a small error (seconds to minutes)
    python spikes/nmr_spins.py tune <formula> <layout> [ancillas]
                                                         tune one circuit through the verifier (minutes)
    python spikes/nmr_spins.py one <formula> <layout> <steps> <ancillas> <precision>
                                                         one circuit through the verifier (seconds)
    python spikes/nmr_spins.py times                     cheapest step counts at longer times, estimates only
    python spikes/nmr_spins.py report                    the saved results, with the frontier

The shifts and couplings are those of Table S1 of the Supplemental Material of Burov and Javerzac, arXiv:2612.24107
(CC BY 4.0), which follow the SPINACH example examples/extremes/difluoroheptane.m (MIT licence). The ten spins are
those of the paper's Sec. III.2. H follows the paper's Eq. (1), with every homonuclear coupling in full and the
heteronuclear ones as I^z I^z, as H/h in kHz. The verifier evolves e^{-iHt}, so a time t here is t/(2 pi) ms of
physical time (t = 7.3 at 1 T is about 1.16 ms).

Formulas and layouts are those of spikes/beh2_task.py, whose circuit builder and tuner this reuses with its module
globals pointed at this instance. Formula names: file-2, file-4, size-2, size-4 (greedy commuting groups in file order
or from the largest term down, Suzuki order 2 or 4), and pair-2 and pair-4: the strongly coupled homonuclear pairs
each one group evolved exactly, the other terms in greedy commuting groups. A name ending in + takes a searched order.
Layouts: plain (a Pauli gadget for each term), single and pair (one Clifford for each group, parallel layers of
single or paired rotations), as in beh2_task.py. A pair-exact group is built by `exact_pair_gates`.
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
import baselines as b  # noqa: E402
import beh2_task as engine  # noqa: E402
import group_circuits as gc  # noqa: E402
import molecular_candidates as mc  # noqa: E402
import n2_task  # noqa: E402
import verify  # noqa: E402

RESULTS = ROOT / "spikes" / os.environ.get("NMR_RESULTS", "nmr_spins_results.txt")
N, EPSILON = 10, 1e-3
B0 = float(os.environ.get("NMR_B0", "11.75"))  # T; pinned field of the pilot
GAMMA_H = 42.577478518e6  # gamma_p / 2 pi in Hz/T (CODATA 2018)
UNIT = 1000.0  # H/h in kHz: shifts and couplings in Hz over 1,000, with no factor of 2 pi
DECIMALS = 9

# SPINACH atom number -> (isotope, shift in ppm), Table S1. Qubits in increasing atom number.
SPINS = {8: ("1H", 1.7970), 9: ("1H", 1.7970), 10: ("19F", -184.1865), 11: ("1H", 4.6834), 12: ("1H", 1.6370),
         13: ("1H", 1.6942), 17: ("1H", 4.6834), 18: ("19F", -184.1865), 19: ("1H", 1.6370), 20: ("1H", 1.6942)}
ATOMS = sorted(SPINS)
# Every coupling of Table S1 between two of the ten spins, in Hz. The methyl couplings (12-14 ... 20-23) are not.
COUPLINGS = {(10, 18): 1.2295,
             (10, 11): 49.6307, (17, 18): 49.6307,
             (8, 10): 14.0478, (9, 18): 14.0478, (8, 18): 38.0147, (9, 10): 38.0147,
             (10, 12): 27.7945, (18, 19): 27.7945, (10, 13): 18.4317, (18, 20): 18.4317,
             (8, 11): 10.0564, (9, 17): 10.0564, (8, 17): 2.1802, (9, 11): 2.1802,
             (11, 12): 4.5308, (17, 19): 4.5308, (11, 13): 7.5739, (17, 20): 7.5739,
             (8, 9): -15.1172, (12, 13): -14.4404, (19, 20): -14.4404}
# Strongly coupled homonuclear pairs, by the paper's Sec. II.1: the central CH2 and the two outer CH2 groups. The
# central pair is isochronous, so its terms commute and a product formula already evolves it exactly; only the two
# outer pairs, with unequal offsets, become exact blocks.
STRONG = [(8, 9), (12, 13), (19, 20)]
BLOCKS = [(12, 13), (19, 20)]


def offsets():
    """Offsets in Hz: fluorine on resonance, protons about their mean shift."""
    mean_h = np.mean([d for iso, d in SPINS.values() if iso == "1H"])
    nu_h = GAMMA_H * B0 * 1e-6
    return {a: 0.0 if iso == "19F" else (d - mean_h) * nu_h for a, (iso, d) in SPINS.items()}


def _string(*letters):
    s = ["I"] * N
    for a, p in letters:
        s[ATOMS.index(a)] = p
    return "".join(s)


def load():
    """The Pauli terms, offsets first, then the couplings in the order of COUPLINGS, XX, YY, ZZ for a homonuclear pair."""
    terms = [(_string((a, "Z")), round(nu / UNIT / 2, DECIMALS)) for a, nu in offsets().items() if nu]
    for (a, c), j in COUPLINGS.items():
        homo = SPINS[a][0] == SPINS[c][0]
        for p in ("XYZ" if homo else "Z"):
            terms.append((_string((a, p), (c, p)), round(j / UNIT / 4, DECIMALS)))
    return terms


def terms_sha256(terms):
    return hashlib.sha256(json.dumps([[p, c] for p, c in terms]).encode()).hexdigest()


def spread():
    w = np.linalg.eigvalsh(mc.matrix_on(N, load(), np.arange(1 << N)))
    return float(w[-1] - w[0])


T = float(f"{math.pi / spread():.2g}")


def checks():
    """Criterion (a): the coupling ratios and offset difference the paper states."""
    nu = offsets()
    print("offsets, Hz:", {a: round(v, 3) for a, v in nu.items()})
    for (a, c), j in COUPLINGS.items():
        if SPINS[a][0] == SPINS[c][0] == "1H" and abs(nu[a] - nu[c]) > 1e-9:
            print(f"  alpha {a}-{c}: {abs(j / (nu[a] - nu[c])):.4f}")
    h = [v for a, v in nu.items() if SPINS[a][0] == "1H"]
    print(f"largest proton offset difference: {max(h) - min(h):.1f} Hz")
    terms = load()
    print(f"{len(terms)} terms, sha256 {terms_sha256(terms)}")


def task(ancillas=2, dense=(5800, 2300, 1100)):
    return {"id": "pilot-nmr-difluoroheptane-10q", "track": "lattice-evolution", "system_qubits": N, "target_qubits": N,
            "controlled": False, "t": T, "epsilon": EPSILON, "terms": [list(x) for x in load()], "max_ancillas": ancillas,
            "max_gates": 400_000, "max_dense_ops": list(dense)}


# --- exact pair blocks ---

def pair_groups():
    """The terms of each pair of BLOCKS (offsets of its two spins and its coupling) as one group each, then the
    other terms in greedy commuting groups."""
    terms = [x for x in load() if set(x[0]) != {"I"}]
    qubits = [(ATOMS.index(a), ATOMS.index(c)) for a, c in BLOCKS]
    pairs, rest = [[] for _ in qubits], []
    for p, c in terms:
        support = tuple(q for q, ch in enumerate(p) if ch != "I")
        for k, (qa, qc) in enumerate(qubits):
            if set(support) <= {qa, qc}:
                pairs[k].append((p, c))
                break
        else:
            rest.append((p, c))
    return pairs, b.commuting_groups(rest)


def exact_pair_gates(group, dt, single, precision, synth):
    """e^{-i H_pair dt} for H_pair = ca Za + cb Zb + j (XX + YY + ZZ), exactly, from seven rotations.

    Za + Zb and ZZ commute with the rest. On span{01, 10}, (Za - Zb)/2 and (XX + YY)/2 act as Z and X of one qubit, so
    d (Za - Zb) + j (XX + YY) = 2 r (cos phi Z' + sin phi X') = W (2 r Z') W^dag, with W = e^{-i phi/2 Y'} and
    Y' = (YX - XY)/2. W is two commuting rotations, e^{-i phi/4 YX} e^{+i phi/4 XY}."""
    support = sorted({q for p, _ in group for q, ch in enumerate(p) if ch != "I"})
    qa, qc = support
    coef = {p: c for p, c in group}

    def s(letters):
        x = ["I"] * N
        for q, ch in zip((qa, qc), letters):
            x[q] = ch
        return "".join(x)

    ca, cb, j = coef.get(s("ZI"), 0.0), coef.get(s("IZ"), 0.0), coef[s("XX")]
    assert coef[s("YY")] == j and coef[s("ZZ")] == j
    d, m = (ca - cb) / 2, (ca + cb) / 2
    r, phi = math.hypot(d, j), math.atan2(j, d)
    gadget = lambda p, theta: b.pauli_gadget(p, theta, synth, precision, balanced_tree=True)  # noqa: E731  e^{-i theta/2 P}
    w = gadget(s("YX"), phi / 2) + gadget(s("XY"), -phi / 2)
    w_dag = gadget(s("XY"), phi / 2) + gadget(s("YX"), -phi / 2)
    # W (r Z'2) W^dag with Z' rotation as Za, Zb rotations of r dt each, merged with the m (Za + Zb) part.
    middle = gadget(s("ZI"), 2 * (m + r) * dt) + gadget(s("IZ"), 2 * (m - r) * dt)
    return w_dag + middle + w + gadget(s("ZZ"), 2 * j * dt)


def formula(name, steps, order=None, t=None):
    t = T if t is None else t
    split, suzuki = name.split("-")
    if split == "pair":
        pairs, rest = pair_groups()
        groups = pairs + rest
    else:
        return _engine_formula(name, steps, order, t)
    if order:
        groups = [groups[k] for k in order]
    return groups, n2_task.merged(b.suzuki_schedule(len(groups), t, steps, int(suzuki)))


_engine_formula = engine.formula  # the originals, which read beh2_task's globals as patched by _on_this_instance
_engine_build = engine.build


def build(name, layout, steps, ancillas, precision, synth=None):
    """beh2_task.build, but with every pair-exact group built by exact_pair_gates."""
    if not name.startswith("pair"):
        return {**_engine_build(name, layout, steps, ancillas, precision, synth), "task_id": task()["id"]}
    synth = synth or b.GridSynth()
    base = name.removesuffix("+")
    groups, schedule = formula(base, steps, ORDERS.get(base) if name.endswith("+") else None)
    rest = [k for k in range(len(groups)) if not _is_pair(groups[k])]
    words = {}

    def single(angle, q, multiple=1):
        return [[x, q] for x in synth.synthesize_rz(multiple * angle, precision)]

    def word(axis):
        if axis not in words:
            words[axis] = b._axis_word(axis, synth, precision)
        return words[axis]

    def pair(turns):
        return [x for q, a in turns for x in single(a, q)] if isinstance(synth, b.ExactRz) else \
            gc.parity_controlled(turns, word, b._inverse_word)

    made = {k: gc.Group(groups[k], N, pairing=layout == "pair", ancillas=ancillas) for k in rest} if layout != "plain" else {}
    gates = []
    for g, dt in schedule:
        if _is_pair(groups[g]):
            gates += exact_pair_gates(groups[g], dt, single, precision, synth)
        elif layout == "plain":
            for p, c in (x for layer in b.disjoint_layers(groups[g]) for x in layer):
                gates += b.pauli_gadget(p, 2.0 * c * dt, synth, precision, balanced_tree=True)
        else:
            gates += made[g].gates(dt, single, pair)
    gates = b.peephole_circuit(N + ancillas, gates)
    return {"submission_id": "pilot", "task_id": task()["id"], "n_qubits": N + ancillas,
            "gates": [["RZ", x[1], x[0][1]] if isinstance(x[0], tuple) else x for x in gates]}


def _is_pair(group):
    """Whether a group is one of pair_groups' exact blocks."""
    return tuple(p for p, _ in group) in {tuple(p for p, _ in g) for g in pair_groups()[0]}


# Orders of the groups found by `search`. They use this task's exact error, so they are instance_specific.
ORDERS = {}


def census():
    terms = load()
    s = spread()
    print(f"{len(terms)} terms; spread {s:.6f} (kHz); pi / spread {math.pi / s:.5f}; t = {T}, {T / (2 * math.pi):.3f} ms of physical time")
    print(f"lambda_1 = {sum(abs(c) for _, c in terms):.6f}; lambda_1 t = {sum(abs(c) for _, c in terms) * T:.4f}")
    for name in ("file-2", "file-4", "size-2", "size-4", "pair-2", "pair-4"):
        groups, _ = formula(name, 1)
        exact = n2_task.Exact(N, T, terms, groups)
        print(name, "groups", [len(g) for g in groups], flush=True)
        best = None
        for steps in range(1, 41):
            _, schedule = formula(name, steps)
            e = exact.error(schedule)
            rotations = sum(rotations_of(groups[g]) for g, _ in schedule)
            est = n2_task.estimate(rotations, e)
            print(f"  steps {steps}: error {e:.3e}, {rotations} rotations, estimated T {est}", flush=True)
            if est and best and est > 1.15 * best:
                break
            best = min(x for x in (best, est) if x) if (best or est) else None


def rotations_of(group):
    return 7 if _is_pair(group) else len(group)


def search(name, steps="1"):
    terms = load()
    if name.startswith("size"):
        terms = sorted(terms, key=lambda x: (-round(abs(x[1]), 9), x[0]))
    order, error = mc.search_order(N, terms, T, int(steps), order=int(name.split("-")[1]))
    print(f"{name}, t = {T}, {steps} steps: error {error:.4e} with order {order}")


def times(*values):
    """Not a criterion: the cheapest step count of each formula at longer times, T estimated from exact-rotation errors."""
    terms = load()
    for t in map(float, values or (T, 2 * T, 5 * T, 10 * T)):
        for name in ("file-2", "size-2", "pair-2", "size-4", "pair-4"):
            groups, _ = formula(name, 1, t=t)
            exact, best = n2_task.Exact(N, t, terms, groups), None
            for steps in range(1, 200):
                _, schedule = formula(name, steps, t=t)
                e = exact.error(schedule)
                cost = n2_task.estimate(sum(rotations_of(groups[g]) for g, _ in schedule), e)
                if cost and best and cost >= best[0]:
                    break
                best = (cost, steps, float(f"{e:.3g}")) if cost else best
            print(f"t = {t:g} ms, {name}: estimated T, steps, error {best}", flush=True)


def _on_this_instance(f):
    """f of beh2_task, run with that module's globals pointed at this instance for the length of the call only, so
    that importing this module leaves beh2_task as it is."""
    def run(*args):
        with mock.patch.multiple(engine, load=load, N=N, T=T, task=task, RESULTS=RESULTS, formula=formula, build=build,
                                 ORDERS=ORDERS):
            return f(*args)
    return run


tune, one, report = (_on_this_instance(f) for f in (engine.tune, engine.one, engine.report))
census = _on_this_instance(census)  # its file and size groupings are beh2_task's formulas too


if __name__ == "__main__":
    {"checks": checks, "census": census, "search": search, "tune": tune, "one": one, "times": times,
     "report": report}[sys.argv[1]](*sys.argv[2:])
