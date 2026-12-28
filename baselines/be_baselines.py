"""Baselines of the block-encoding track (issue 381): three constructions, all without measurement.

- `pauli-lcu`: a linear combination of the target's Pauli strings, PREPARE by alias sampling and SELECT by a
  unary-iteration lookup of the strings, as a gate list (`encode` in `spikes/double_factorization.py`).
- `df-plain`: double factorization with each square expanded into its pairs of number operators and each
  factor's whole basis rotated by adders into the phase gradient register, as a gate list (`encode` with
  `factorize`). This is plain double factorization without the reflection.
- `df-reflected`: double factorization with the reflection, one orbital rotated at a time, in the lean
  layout with select-swap lookups (von Burg et al., arXiv:2007.14460), as a recipe for the verifier's builder
  `reflected-df-one-orbital-1` (`spikes/be_recipe_writer.py`).

Each is built from the task's committed integrals, tuned over its bit widths to the smallest alpha x T per
use that the verifier passes at the task's delta, and written as submissions/<id>/. The constructions are the
spikes' and untrusted: the verifier checks what they build.

    python baselines/be_baselines.py --task <task id> [--kind pauli-lcu|df-plain|df-reflected] [--write]
    python baselines/be_baselines.py --rebuild [ID ...]
"""

import argparse
import json
import math
import pathlib
import sys

import numpy as np

ROOT = pathlib.Path(__file__).resolve().parent.parent
for d in ("verify", "spikes"):
    sys.path.insert(0, str(ROOT / d))
import be_recipe as br  # noqa: E402
import be_recipe_writer as bw  # noqa: E402
import block_encoding as be  # noqa: E402
import double_factorization as df  # noqa: E402
import verify  # noqa: E402

KINDS = ("pauli-lcu", "df-plain", "df-reflected")
METHOD = {
    "pauli-lcu": ("Pauli-string LCU: alias-sampled PREPARE and a unary-iteration SELECT, without measurement",
                  ["pauli-lcu", "qrom-lookup"]),
    "df-plain": ("double factorization, squares expanded, whole basis rotated by phase-gradient adders, without "
                 "measurement", ["double-factorization", "qrom-lookup"]),
    "df-reflected": ("double factorization with the reflection, one orbital at a time, select-swap lookups, without "
                     "measurement (recipe reflected-df-one-orbital-1)",
                     ["double-factorization", "qrom-lookup", "electron-number-shift"]),
}
# The works each kind builds on (provenance.references, keys of refs.bib); a FeMoco baseline adds Reiher et al.
REFERENCES = {
    "pauli-lcu": ["babbush2018encoding", "low2019hamiltonian"],
    "df-plain": ["vonburg2021quantum", "lee2021even", "babbush2018encoding", "low2019hamiltonian"],
    "df-reflected": ["vonburg2021quantum", "lee2021even", "babbush2018encoding", "low2024trading",
                     "low2019hamiltonian"],
}
TASK_REFERENCES = {"femoco_reiher": ["reiher2017elucidating"]}
# The bit widths each kind is tuned over: coin bits, angle bits (basis bits for the recipe are fixed below).
GRID = {"pauli-lcu": [(mu, None) for mu in range(6, 17)],
        "df-plain": [(mu, b) for mu in range(8, 15) for b in range(12, 21)],
        "df-reflected": [(mu, b) for mu in range(8, 17) for b in range(12, 22)]}
BASIS_BITS = 24
PG_DELTA = 1e-6


def integrals(task):
    t = task["target"]
    n = t["orbitals"]
    if t["form"] == "integrals-data":
        target = verify.block_encoding_target(task)
        return target.h, target.g
    return np.array(t["one_body"]), np.array(t["two_body"]).reshape((n,) * 4)


# Larger tasks (FeMoco) take the construction of PR 383 and step 3: the factors whose dropped part is bounded by
# `truncation` in the Pauli norm are left out (`be_estimates.truncate`), and the outer and inner coins differ.
HEAVY_QUBITS = 32  # a task past this many system qubits is not rebuilt by default: its recipe takes minutes to write


def femoco_factorization(h, g, truncation):
    import be_estimates as est
    w, f, U, L, h1 = est.factors(h, g)
    keep, _ = est.truncate(w, f, L, truncation)
    keep = keep[np.argsort(-w[keep])]
    one = h1 + np.einsum("t,t,tpq->pq", w[keep], f[keep].sum(1), L[keep])
    e, U0 = np.linalg.eigh(one)
    return e, U0, [(float(w[t]), f[t], U[t]) for t in keep]


def declaration(kind, alpha, f0=None, **parameters):
    dec = {"alpha": alpha, "family": kind, "parameters": parameters}
    if f0 is not None:
        dec["shift"] = {"f": [f0, 0.0, 0.0], "f_at_electrons": f0}
    return dec


def build(task, kind, mu, b, mu_in=None, basis_bits=BASIS_BITS, truncation=None, pg_delta=PG_DELTA):
    """(circuit.txt text, declaration) of one construction at one setting."""
    h, g = integrals(task)
    n = len(h)
    if kind == "df-reflected":
        fact = None if truncation is None else femoco_factorization(h, g, truncation)
        layout, data, alpha, f0, _ = bw.recipe(h, g, mu, mu if mu_in is None else mu_in, b, basis_bits,
                                               pg_delta=pg_delta, factorization=fact)
        extra = {} if truncation is None else {"inner_coin_bits": mu_in, "truncation": truncation}
        dec = declaration(kind, alpha, f0, coin_bits=mu, angle_bits=b, basis_bits=basis_bits, **extra)
        return br.dumps(task["id"], dec, layout, data), dec
    if kind == "pauli-lcu":
        c, alpha, _ = df.encode(df.pauli_groups(df.pauli_strings(h, g)), 2 * n, mu, measure=False)
        dec = declaration(kind, alpha, coin_bits=mu)
    else:
        c, alpha, _ = df.encode(df.factorize(h, g), 2 * n, mu, b, measure=False, pg_delta=PG_DELTA)
        dec = declaration(kind, alpha, coin_bits=mu, angle_bits=b)
    c = {**c, "ops": [tuple(tuple(x) if isinstance(x, list) else x for x in op) for op in c["ops"]]}
    return be.dumps(task["id"], c, dec), dec


def judge(task, text):
    return be.check_entry(text, task, verify.block_encoding_target(task))


def tune(task, kind, log=print):
    """The passing setting with the smallest alpha x T per use. For each coin width, the angle widths are tried
    from the smallest, and the first that passes is the candidate: more bits only add T."""
    best, done = None, set()
    for mu, b in GRID[kind]:
        if mu in done:
            continue
        text, dec = build(task, kind, mu, b)
        if len(text.encode()) > verify.circuit_cap(text.encode()):
            log(f"{kind} mu={mu} b={b}: over the file cap")
            continue
        r = judge(task, text)
        figure = r.get("resources", {}).get("alpha_x_t")
        log(f"{kind} mu={mu} b={b}: {'pass' if r['passed'] else 'fail'} bound "
            f"{r.get('error', {}).get('bound', float('nan')):.3e} alpha x T {figure}")
        if r["passed"]:
            done.add(mu)
            if best is None or figure < best[0]:
                best = (figure, mu, b, text, dec, r)
    return best


def submission_id(task, kind):
    """baseline-be-<instance>-<kind>; a task at a delta other than 1e-2 (FeMoco at 8e-4) keeps its delta in the id."""
    name, _, delta = task["id"].split(".", 1)[1].partition("-delta")
    return ("baseline-be-" + name.replace("-sto3g", "") + ("" if delta == "1e-2" else f"-delta{delta}") + "-" + kind)


def write(task, kind, mu, b, text, dec, source_revision, mu_in=None, truncation=None, basis_bits=BASIS_BITS,
          pg_delta=PG_DELTA, blob_dir=None):
    """Write submissions/<id>/. With `blob_dir`, the recipe goes there as <sha256>.txt instead, for a maintainer to
    upload to the data release and pin in suite/blobs.json (CONTRIBUTING.md, "Adding a large dataset"), and the
    envelope gives it by hash: a FeMoco recipe of 8 to 14 MB never enters git (issue 484)."""
    sid = submission_id(task, kind)
    d = ROOT / "submissions" / sid
    d.mkdir(parents=True, exist_ok=True)
    raw = text.encode()
    if blob_dir is None:
        (d / verify.CIRCUIT_FILE).write_text(text)
    else:
        (pathlib.Path(blob_dir) / f"{verify.sha256_bytes(raw)}.txt").write_bytes(raw)
    suite = verify.load_suite()
    name, tags = METHOD[kind]
    env = {
        "schema_version": "0.1.0", "challenge_id": verify.CHALLENGE_ID, "challenge_version": suite["version"],
        "track_id": task["track"], "task_ids": [f"{task['id']}@{suite['version']}"], "submission_id": sid,
        "authors": ["@mathysrennela"], "baseline": True, "method": {"name": name, "tags": tags},
        "recipe": {"script": "baselines/be_baselines.py", "check": "block-encoding", "kind": kind, "coin_bits": mu,
                   **({"angle_bits": b} if b is not None else {}),
                   **({"basis_bits": basis_bits} if kind == "df-reflected" else {}),
                   **({"inner_coin_bits": mu_in, "truncation": truncation} if truncation is not None else {}),
                   **({"pg_delta": pg_delta} if kind != "pauli-lcu" else {}), "alpha": dec["alpha"]},
        "artifact": {"kind": verify.CIRCUIT_KIND, "path": verify.CIRCUIT_FILE, "sha256": verify.sha256_bytes(raw),
                     **({} if blob_dir is None else {"size": len(raw), "blob": True})},
        "provenance": {"source_repository": "https://github.com/unitaryfoundation/synthesis-challenge",
                       "source_revision": source_revision,
                       "references": TASK_REFERENCES.get(task["model"], []) + REFERENCES[kind]},
        "training_regime": "general",
    }
    (d / verify.ENVELOPE_FILE).write_text(json.dumps(env, indent=1, ensure_ascii=False) + "\n")
    return sid


def figures(task, text):
    """(alpha, T per use, T-depth, logical qubits) of a circuit.txt, counted without the check (a recipe streamed)."""
    if text.startswith(br.MAGIC + "\n"):
        import be_staged
        recipe = br.parse(text)
        layout, data = br.read_data(recipe, task["system_qubits"])
        items = []
        roles = br.build(layout, data, items.append, items=True)
        feed = be_staged.Feed(roles["pg"], roles["n"], [])
        for op in items:
            for o in (op[1].ops() if op[0] == "LOOKUP" else [op]):
                feed.op(o)
        r = feed.result(roles["n"])
        return recipe["declaration"]["alpha"], r["t_per_use"], r["t_depth"], r["logical_qubits"]
    else:
        c = be.parse(text)
        alpha = c["declaration"]["alpha"]
    r = be.resources(c)
    return alpha, r["t_per_use"], r["t_depth"], r["logical_qubits"]


def recipe_extra(rec):
    """The settings of a larger task's recipe, as `build` takes them."""
    keys = {"inner_coin_bits": "mu_in", "basis_bits": "basis_bits", "truncation": "truncation", "pg_delta": "pg_delta"}
    return {v: rec[k] for k, v in keys.items() if k in rec}


def reproduces(task, rec, committed):
    """'reproduced' if the recipe rebuilds the file byte for byte; 'reproduced up to rounding' if the bytes differ
    but every ranked figure is the same and alpha agrees to 1e-9. The constructions start from LAPACK
    eigendecompositions and BLAS sums, whose last bits, and eigenvector signs, depend on the machine; the
    figures depend only on the structure. Anything else is None."""
    text, _ = build(task, rec["kind"], rec["coin_bits"], rec.get("angle_bits"), **recipe_extra(rec))
    if text == committed:
        return "reproduced"
    (a0, *f0), (a1, *f1) = figures(task, committed), figures(task, text)
    return "reproduced up to rounding" if f0 == f1 and math.isclose(a0, a1, rel_tol=1e-9) else None


def rebuild(ids=None, heavy=False):
    """Each block-encoding baseline rebuilt from its recipe and compared (`reproduces`). A task past HEAVY_QUBITS
    system qubits only with heavy=True or by id: its recipe takes minutes to write and to count."""
    bad = []
    for d in sorted((ROOT / "submissions").glob("baseline-*")):
        env = json.loads((d / verify.ENVELOPE_FILE).read_text())
        rec = env.get("recipe", {})
        if rec.get("check") != "block-encoding" or (ids and d.name not in ids):
            continue
        task, _ = verify.load_task(env["task_ids"][0].partition("@")[0])
        if task["system_qubits"] > HEAVY_QUBITS and not heavy and not ids:
            print(f"{d.name}: skipped, {task['system_qubits']} system qubits (--rebuild {d.name} to rebuild it)")
            continue
        raw_env = (d / verify.ENVELOPE_FILE).read_bytes()
        raw = verify.read_entry_circuit(d, raw_env)  # circuit.txt, or the artifact by hash from the data release
        if isinstance(raw, str):
            raise SystemExit(f"{d.name}: {raw}")
        got = reproduces(task, rec, raw.decode("ascii"))
        print(f"{d.name}: {got or 'DIFFERS'}", flush=True)
        bad += [] if got else [d.name]
    if bad:
        raise SystemExit(f"{len(bad)} block-encoding baseline(s) no longer reproduce: {', '.join(bad)}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--task", action="append")
    ap.add_argument("--kind", action="append", choices=KINDS)
    ap.add_argument("--write", action="store_true")
    ap.add_argument("--source-revision")
    ap.add_argument("--rebuild", nargs="*")
    a = ap.parse_args()
    if a.rebuild is not None:
        return rebuild(a.rebuild)
    for tid in a.task or []:
        task, _ = verify.load_task(tid)
        for kind in a.kind or KINDS:
            best = tune(task, kind)
            if best is None:
                print(f"{tid} {kind}: nothing passes")
                continue
            figure, mu, b, text, dec, r = best
            print(json.dumps({"task": tid, "kind": kind, "coin_bits": mu, "angle_bits": b, "alpha": dec["alpha"],
                              "alpha_x_t": figure, "bound": r["error"]["bound"], **r["resources"]}))
            if a.write:
                print("wrote", write(task, kind, mu, b, text, dec, a.source_revision))


if __name__ == "__main__":
    main()
