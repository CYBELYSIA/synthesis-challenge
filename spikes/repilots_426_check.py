"""Re-derive the verdicts of the re-pilots of issue 426 and of the kagome pilot from what the runs printed.

    python spikes/repilots_426_check.py          # seconds, standard library only

It reads spikes/repilots_426/*.txt, prints each criterion next to the figures that decide it, and exits with 1 if a
file is unfinished or a criterion does not come out as its fieldnote says. It checks the reading of the output, not
the output itself: for that, run a part of spikes/repilots_426.sh again and compare.
"""

import json
import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent / "repilots_426"
bad = []


def check(label, holds, expected, figures):
    ok = holds == expected
    print(f"{'ok      ' if ok else 'MISMATCH'} {label}: {'holds' if holds else 'fails'}. {figures}")
    if not ok:
        bad.append(label)


def read(name):
    text = (HERE / f"{name}.txt").read_text()
    if "Traceback" in text:
        bad.append(name)
        print(f"MISMATCH {name}: the run stopped on an error")
    return text


def nmr(field, three_steps, two_levers):
    text = read(f"nmr_{field}T")
    rows = [json.loads(x) for x in re.findall(r"^\{.*\}$", text, re.M)]
    assert rows and all(r["passed"] for r in rows)
    print(f"\nIssue 454, {field} T: {len(rows)} verified circuits")
    second = [r for r in rows if not r["formula"].endswith("-4")]
    best = min(rows, key=lambda r: r["t_count"])
    check("(c) cheapest circuit takes 3 steps", best["steps"] >= 3, three_steps, f"{best['t_count']} T in {best['steps']} steps")
    start = next(r for r in rows if (r["formula"], r["layout"]) == ("file-2", "plain"))
    levers = {}
    for name, layout in (("single layers", "single"), ("paired rotations", "pair")):
        c = min((r for r in second if (r["formula"], r["layout"], r["ancillas"]) == ("size-2", layout, 0)), key=lambda r: r["t_count"])
        levers[name] = (1 - c["t_count"] / start["t_count"], c["steps"] == start["steps"])
    held = sum(g >= 0.05 for g, _ in levers.values()) >= 2 and any(g >= 0.05 and same for g, same in levers.values())
    check("(e) two methods, 5% each", held, two_levers, ", ".join(f"{k} {g:.1%}" for k, (g, _) in levers.items()) + f" off {start['t_count']} T")
    for feature, has in (("ancillas", lambda r: r["ancillas"] > 0), ("pair blocks", lambda r: r["formula"].startswith("pair"))):
        plain = [r for r in rows if not has(r)]
        t, d = min(r["t_count"] for r in plain), min(r["t_depth"] for r in plain)
        won = [r for r in rows if has(r) and (r["t_count"] < t or r["t_depth"] < d)]
        mine = [r for r in rows if has(r)]
        check(f"(f) {feature}", bool(won), False, f"with: T {min(r['t_count'] for r in mine)}, T-depth {min(r['t_depth'] for r in mine)}; "
              f"without: T {t}, T-depth {d}")


def ensemble():
    rows = [json.loads(x) for x in re.findall(r"^\{.*\}$", read("ensemble_3x"), re.M)]
    print(f"\nIssue 457, 3 times the spectral-rule time: {len(rows)} rows")
    assert len(rows) == 48
    fits = lambda m, member, a: any(r["method"] == m and r["member"] == member and r["ancillas"] == a and "refused" not in r for r in rows)
    members = sorted({r["member"] for r in rows})
    asked = [("S2", 0)] + [(m, a) for m in "LP" for a in (0, 1, 2)]
    missing = {f"{m} at {a}": [x for x in members if not fits(m, x, a)] for m, a in asked}
    check("(c) every method asked for fits every member", not any(missing.values()), False,
          "refused: " + "; ".join(f"{k} ancillas, {len(v)} of 6" for k, v in missing.items() if v))
    none = [x for x in members if not any(r["member"] == x and "refused" not in r for r in rows)]
    check("HF fits under no method", none == ["hf"], True, f"members with no fitting circuit: {none}")
    low = {x: min(r["steps"] for r in rows if r["member"] == x and r["method"] in ("S2", "L", "P")) for x in members}
    check("(d) at least 3 steps", min(low.values()) >= 3, True, str(low))


def syk():
    text = read("syk_8x5")
    print("\nIssue 456, 40 qubits")
    over = re.findall(r"order (4|bm4): \d+ factors, ([\d,]+) rotations a step \(over the term cap", text)
    check("a second formula within 20,000 rotations a step", len(over) < 4, False, f"fourth order: {', '.join(n for _, n in over)}")
    works = re.findall(r"^\(8,5\).*? (halves|greedy) order 2 .*?(?:work ([\d,]+)|over ([\d,]+) units)", text, re.M)
    assert len(works) == 2
    least = [int((a or b).replace(",", "")) for _, a, b in works]
    check("Suzuki 2 within 60,000,000 units", min(least) <= 60_000_000, False,
          "; ".join(f"{g}: {a or 'over ' + b}" for g, a, b in works))


def kagome():
    print("\nIssue 423")
    s4, bm4 = {}, {}
    for kind, into in (("kagome_", s4), ("kagome_bm4_", bm4)):
        for sites in ("folded", "rowmajor"):
            text = read(kind + sites)
            into[sites] = [int(x.replace(",", "")) for x in re.findall(r"rotations a step, work ([\d,]+)", text)]
    assert all(len(v) == 7 for v in s4.values()) and all(len(v) == 2 for v in bm4.values()), (s4, bm4)
    show = lambda d: "; ".join(f"{k} {min(v):,} to {max(v):,}" for k, v in d.items())
    check("2. Suzuki 4 within 48,000,000 in two group orders", any(sum(w <= 48_000_000 for w in v) >= 2 for v in s4.values()), False, show(s4))
    check("3. BM4 within 60,000,000", any(min(v) <= 60_000_000 for v in bm4.values()), False, show(bm4))
    check("softer outcome: Suzuki 4 within 96,000,000", any(sum(w <= 96_000_000 for w in v) >= 2 for v in s4.values()), False, "80% of 120,000,000")
    check("plain no-go: over 120,000,000 in both site orders", all(min(v) > 120_000_000 for v in s4.values()), True, show(s4))


if __name__ == "__main__":
    nmr("1.0", True, True)
    nmr("2.0", False, False)
    ensemble()
    syk()
    kagome()
    print(f"\n{'all as the fieldnotes say' if not bad else 'NOT as the fieldnotes say: ' + ', '.join(bad)}")
    sys.exit(bool(bad))
