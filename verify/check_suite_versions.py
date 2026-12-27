"""Check that a pull request changes the suite version exactly when the versioning rule needs it.

The rule (CONTRIBUTING.md, "Suite versions"):

- Adding a task, family or track bumps no version and reserves none. The new
  entry of suite/suite.json records `suite_version`, the version in force when it
  is added (suite/generate/build_suite.py fills it in), and that version must be
  an accepted one: never a number taken ahead.
- Changing the file of an existing task under suite/tasks/ (its caps, terms or
  anything else its SHA-256 covers) needs a minor bump in the same pull request,
  and the task, or the family of a changed member, records the new version as
  `revised`. A new entry may not name a version older than that
  (verify/layout.py, `entry_floor`), so no new entry names a version under which
  its task file was another one.
- A bump keeps every version accepted before it, under `compatible_versions`, so
  every merged entry stays valid, and never goes backwards. A recorded
  `suite_version` is never rewritten.

The base side is read at the merge base of --base and HEAD, the side `base...HEAD`
diffs against, so a branch behind main is judged on its own change.

    python3 verify/check_suite_versions.py --root ../submitted --base origin/main

Exit 0 when the change follows the rule, 1 when it does not, 2 when git cannot
read the base (fails closed). Standard library only: it runs before any
environment is installed.
"""

import argparse
import json
import subprocess
import sys

import layout

SUITE_FILE = "suite/suite.json"
MANIFEST_FILE = "suite/tasks/MANIFEST.json"


def accepted(suite):
    """The versions suite.json accepts, current first."""
    return [suite["version"], *[v for v in suite.get("compatible_versions", []) if v != suite["version"]]]


def owners(suite):
    """{task id: (what, entry of suite.json)} for every task file, a family member's being its family's."""
    out = {t["id"]: (f"task {t['id']}", t) for t in suite.get("tasks", [])}
    for f in suite.get("families", []):
        for m in f["members"]:
            out[m["task_id"]] = (f"family {f['id']}", f)
    return out


def problems(base_suite, base_manifest, head_suite, head_manifest):
    """What the change from base to head does against the rule: a list of reasons, empty when it follows it.

    The four arguments are the parsed suite.json and MANIFEST.json of each side; the base's are None when the
    base has no suite.
    """
    out = []
    head_v = head_suite.get("version")
    versions = accepted(head_suite)
    try:
        keys = {v: layout.version_key(v) for v in versions}
    except ValueError as e:
        return [f"{SUITE_FILE}: {e}"]
    for what, entry in {id(e): (w, e) for w, e in owners(head_suite).values()}.values():
        added, revised = entry.get("suite_version"), entry.get("revised")
        if added not in keys:
            out.append(f"{what} records suite_version {added!r}, which is not an accepted version {versions!r}: "
                       "a new task records the version in force when it is added, never one taken ahead "
                       "(leave it out and suite/generate/build_suite.py fills it in)")
        if revised is not None and (revised not in keys or (added in keys and keys[revised] < keys[added])):
            out.append(f"{what} records revised {revised!r}, which must be an accepted version no older than "
                       f"its suite_version {added!r}")
    if base_suite is None:
        return out
    base_v = base_suite.get("version")
    if head_v != base_v:
        try:
            older = layout.version_key(head_v) < layout.version_key(base_v)
        except ValueError:
            older = False  # the base's own fault; the head's version was checked above
        if older:
            out.append(f"the suite version goes back from {base_v!r} to {head_v!r}")
    dropped = [v for v in accepted(base_suite) if v not in keys]
    if dropped:
        out.append(f"{SUITE_FILE} no longer accepts {dropped!r}: merged entries name them, so a bump lists the "
                   "prior version under compatible_versions and keeps the earlier ones")
    before, after = owners(base_suite), owners(head_suite)
    for tid, (what, entry) in sorted(after.items()):
        if tid in before and before[tid][1].get("suite_version") != entry.get("suite_version") \
                and before[tid][0] == what:
            out.append(f"{what} changes its recorded suite_version from {before[tid][1].get('suite_version')!r} "
                       f"to {entry.get('suite_version')!r}: a recorded version is never rewritten")
    old_files = (base_manifest or {}).get("tasks", {})
    new_files = head_manifest.get("tasks", {})
    changed = sorted(t for t in new_files
                     if t in old_files and old_files[t].get("sha256") != new_files[t].get("sha256"))
    reported = set()
    for tid in changed:
        if head_v == base_v:
            out.append(f"suite/tasks/{tid}.json changes under the same id, which needs a minor bump of the suite "
                       f"version from {base_v!r} in the same pull request (or a new task under a new id)")
            continue
        what, entry = after.get(tid, (f"task {tid}", {}))
        if entry.get("revised") != head_v and what not in reported:
            reported.add(what)
            out.append(f"suite/tasks/{tid}.json changes under the same id, so {what} records "
                       f"\"revised\": {head_v!r} in {SUITE_FILE}: no new entry may then name an older version")
    return out


def _git_json(root, rev, path):
    """The parsed file at `rev`, or None if `rev` has no such file. Raises CalledProcessError if git fails otherwise."""
    listed = subprocess.run(["git", "ls-tree", "--name-only", rev, "--", path], cwd=root,
                            capture_output=True, text=True, check=True).stdout.strip()
    if not listed:
        return None
    return json.loads(subprocess.run(["git", "show", f"{rev}:{path}"], cwd=root,
                                     capture_output=True, text=True, check=True).stdout)


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--root", default=".")
    ap.add_argument("--base", default="origin/main")
    args = ap.parse_args(argv)
    try:
        merge_base = subprocess.run(["git", "merge-base", args.base, "HEAD"], cwd=args.root, capture_output=True,
                                    text=True, check=True).stdout.strip()
        base_suite = _git_json(args.root, merge_base, SUITE_FILE)
        base_manifest = _git_json(args.root, merge_base, MANIFEST_FILE)
        head_suite = _git_json(args.root, "HEAD", SUITE_FILE)
        head_manifest = _git_json(args.root, "HEAD", MANIFEST_FILE)
    except (subprocess.CalledProcessError, ValueError) as e:
        detail = getattr(e, "stderr", "") or e
        print(f"could not read the suite at {args.base} and HEAD: {detail}"
              " (a shallow clone needs `git fetch --unshallow`)", file=sys.stderr)
        return 2
    if head_suite is None:
        print(f"{SUITE_FILE} is missing", file=sys.stderr)
        return 1
    found = problems(base_suite, base_manifest, head_suite, head_manifest or {})
    for p in found:
        print(f"FAIL  {p}")
    if not found:
        print(f"suite versions: ok (suite {head_suite['version']}"
              + ("" if base_suite is None or base_suite.get("version") == head_suite["version"]
                 else f", bumped from {base_suite.get('version')}") + ")")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
