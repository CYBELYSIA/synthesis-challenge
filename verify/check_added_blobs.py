# Provenance: copied from unitaryfoundation/qldpc-challenge
#   path: verify/check_added_blobs.py
#   commit: 738f95693dc8998f7218c45760931ae613e00c85
#   adapted: .dem rule and codes/ growth caps replaced by a binary/archive refusal and per-name caps for circuit.txt and submission.json; skill-mirror symlink exception dropped; three-dot diff against base; a file no larger than at the merge base is never refused
"""Refuse the blobs a pull request must not add: any binary or archive, and any file over a size cap.

A deleted file never leaves the Git history, so a blob a PR adds is carried by
every later clone. Every artifact this repository takes is plain text: a
circuit is a text file the verifier reads line by line, an envelope is JSON,
and a compressed or binary copy of either is never accepted.

    python3 verify/check_added_blobs.py --base origin/main
    python3 verify/check_added_blobs.py --base origin/main --max-bytes 1000000 --allow 'suite/data/*.json'

Checks every file the diff against ``--base`` adds or modifies (a modified
file that grew past the cap counts; one no larger than at the merge base, and
a deletion, never do):

  1. No path has a binary or archive extension (BINARY_EXTENSIONS: zip, gz,
     tar, npz, pickle, images, ...), wherever it is.
  2. No file contains a NUL byte or is not valid UTF-8.
  3. No file is larger than its cap, unless its path matches an ``--allow``
     glob: ``--circuit-max-bytes`` (default MAX_CIRCUIT_BYTES, the in-git cap
     for a circuit, MAX_GIT_CIRCUIT_BYTES, 4 MB) for a circuit file in ``submissions/<id>/``,
     ``--envelope-max-bytes``
     (default MAX_ENVELOPE_BYTES, the verifier's cap) for
     ``submissions/<id>/submission.json``, and ``--max-bytes`` (default
     MAX_BLOB_BYTES) for every other file. An ``--allow`` glob never exempts
     checks 1 and 2. A modified file no larger than it was at the merge base
     adds nothing to git and is never over its cap.
  4. The PR adds at most ``--max-added-bytes`` (default MAX_ADDED_BYTES) to
     git: the sum, over the files it adds or modifies, of each file's size
     at HEAD less its size at the merge base (zero for an added file),
     counting only growth. A deletion never offsets it: the deleted bytes
     stay in the history.
  5. No added or modified entry is a symlink (mode 120000) or a gitlink
     (mode 160000, a submodule): the repository takes regular files only.
     A symlink is a tiny blob whose target the checks would otherwise follow
     into a file the PR never added.

Renames are not detected (``--no-renames``): a renamed file is an added file.

The default cap is set from the tree: the largest other file (uv.lock) is
0.38 MB, so 2 MB leaves room for anything else a PR legitimately adds.

A committed circuit takes at most 4 MB (MAX_GIT_CIRCUIT_BYTES, issue #484), until
contributors can give a large file by hash (step 4 of #484); it then returns to
the 2 MB of any other file. This is how much one entry may add to git, not what
the verifier takes: the verifier keeps its own
caps per kind, 8 MiB for a gate list or formula (layout.MAX_CIRCUIT_BYTES) and
16 MiB for a block-encoding recipe (verify/be_recipe.py). A larger circuit is
given by hash instead: its envelope names the artifact's SHA-256, the file sits
in the `data` release, and the entry commits submission.json alone
(verify/blobs.py). The largest circuit on main when the cap came in was a
formula of 2.17 MB (a baseline of a -mixed task), under 4 MB but over 2 MB; a
file already on main is never refused, since it adds nothing.

The per-PR budget of 5 MB is set from the history of main (issue #484): of the
268 commits on its first-parent line up to #482, half grew git by under 30 KB,
nine in ten by under 0.36 MB, and the largest by 10.5 MB (#376, which added the
mixed-unitary tasks and their baselines), then 3.0 MB (#377) and 2.8 MB (#353).
5 MB passes every one but #376 and stops a PR from adding more than about 1.7 times the
largest ordinary one. A file too large for that, such as a molecule's
integrals or a large entry, goes to the `data` release by its SHA-256
(verify/blobs.py, suite/blobs.json) and is never committed.
Exit status is 0 when nothing is refused, 1 otherwise, and 2 when the diff
could not be computed (fail closed). The diff is three-dot, so it needs the
merge base of ``--base`` and HEAD: a shallow clone must be fetched in full
(``git fetch --unshallow``) first, and the check says so when it is not.
"""

import argparse
import fnmatch
import os
import re
import subprocess
import sys

import layout

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MAX_BLOB_BYTES = 2_000_000
MAX_ADDED_BYTES = 5_000_000
# The in-git cap of a circuit file, apart from the verifier's caps per kind (8 MiB for a gate list, layout.py; 16 MiB
# for a block-encoding recipe, be_recipe.py): a larger circuit is given by hash (verify/blobs.py, issue #484).
# 4 MB until contributors can give a large file by hash (step 4 of #484), then back to the 2 MB of MAX_BLOB_BYTES.
# Mirrored in verify/check_pre_commit.py.
MAX_GIT_CIRCUIT_BYTES = 4_000_000
MAX_CIRCUIT_BYTES = MAX_GIT_CIRCUIT_BYTES
# Keep in sync with verify/verify.py::MAX_ENVELOPE_BYTES.
# This script runs before any environment is installed, so it does not import verify.py.
MAX_ENVELOPE_BYTES = 256 * 1024
MAX_NOTE_BYTES = 32 * 1024
ENVELOPE_PATH = re.compile(r"submissions/[^/]+/submission\.json")
NOTE_PATH = re.compile(r"(notes|fieldnotes)/[^/]+\.md")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_submission_scope import REGULAR_MODE as SUBMISSION_FILE_MODE  # noqa: E402  one rule for both checks

REGULAR_MODES = (SUBMISSION_FILE_MODE, "100755")
# Compressed, archive, serialized and image formats. Matched case-insensitively on the path suffix.
BINARY_EXTENSIONS = (
    ".zip", ".gz", ".tgz", ".tar", ".bz2", ".tbz2", ".xz", ".txz", ".zst", ".lz4", ".lzma", ".7z", ".rar",
    ".npz", ".npy", ".pkl", ".pickle", ".joblib", ".h5", ".hdf5", ".parquet", ".feather", ".arrow",
    ".png", ".jpg", ".jpeg", ".gif", ".bmp", ".tif", ".tiff", ".webp", ".ico", ".pdf",
    ".whl", ".egg", ".so", ".dylib", ".dll", ".exe", ".pyc", ".o", ".a", ".bin",
)  # fmt: skip


def changed_paths(base, root):
    """Paths the tree adds, modifies, or changes the type of relative to ``base...HEAD``.

    Three-dot, matching the other repository checks so a branch behind ``base``
    does not inspect unrelated files modified on ``base`` since it forked. A
    type change (T) is a regular file replaced by a symlink or a gitlink, or
    the reverse, so it is listed with the additions and modifications.
    """
    try:
        out = subprocess.check_output(
            ["git", "diff", "-z", "--name-only", "--no-renames", "--diff-filter=AMT", f"{base}...HEAD"],
            cwd=root,
            text=True,
            stderr=subprocess.PIPE,
        )
    except Exception as e:  # noqa: BLE001 - an uncomputable diff is a refusal, not a pass
        print(f"could not diff against {base}: {e}")
        if _missing_merge_base(base, root):
            print(
                f"No merge base between {base} and HEAD: the base history is missing from this clone "
                "(a shallow clone, or a branch with unrelated history). This check diffs from the point "
                f"where the branch left {base}, so it needs that history. Run `git fetch --unshallow` "
                f"(or fetch {base} with full history) and run the check again."
            )
        return None
    return [p for p in out.split("\0") if p]


def _missing_merge_base(base, root):
    """True iff ``base`` and HEAD both resolve but share no merge base in this clone."""
    def ok(*args):
        return subprocess.run(["git", *args], cwd=root, capture_output=True).returncode == 0

    try:
        if not (ok("rev-parse", "--verify", "--quiet", f"{base}^{{commit}}")
                and ok("rev-parse", "--verify", "--quiet", "HEAD^{commit}")):
            return False
        return not ok("merge-base", base, "HEAD")
    except OSError:
        return False


def non_regular_problems(paths, root):
    """Return (path, reason) pairs for added or modified entries that are not regular files.

    ``git ls-tree`` reports the mode and object of each path at HEAD: 100644
    and 100755 are regular files, 120000 is a symlink and 160000 a gitlink
    (submodule). Only regular files are accepted. Return None when git cannot
    report the entries, so the caller fails closed.
    """
    if not paths:
        return []
    try:
        out = subprocess.check_output(["git", "ls-tree", "-z", "HEAD", "--", *sorted(paths)], cwd=root, text=True)
    except Exception as e:  # noqa: BLE001 - an unreadable tree is a refusal, not a pass
        print(f"could not read entry modes from HEAD: {e}")
        return None
    entries = {}
    for record in out.split("\0"):
        if not record:
            continue
        meta, sep, rel = record.partition("\t")
        parts = meta.split()
        if sep and len(parts) >= 3:
            entries[rel] = (parts[0], parts[2])
    problems = []
    for rel in sorted(paths):
        mode, oid = entries.get(rel, ("", ""))
        if rel.startswith("submissions/") and mode in REGULAR_MODES and mode != SUBMISSION_FILE_MODE:
            # The scope check's rule: a submission file is a plain, non-executable file.
            problems.append((rel, f"an executable file in submissions/; submission files are mode {SUBMISSION_FILE_MODE}"))
            continue
        if mode in REGULAR_MODES:
            continue
        if mode == "120000":
            try:
                target = subprocess.check_output(["git", "cat-file", "blob", oid], cwd=root, text=True).strip()
            except Exception as e:  # noqa: BLE001 - an unreadable link is a refusal, not a pass
                print(f"could not read symlink {rel} from HEAD: {e}")
                return None
            problems.append((rel, f"a symlink to {target!r}; the repository takes regular files only"))
        elif mode == "160000":
            problems.append((rel, "a gitlink (submodule); the repository takes regular files only"))
        else:
            problems.append((rel, f"an entry of mode {mode or 'unknown'}; the repository takes regular files only"))
    return problems


def added_bytes(base, root):
    """The bytes the change adds to git, ``base...HEAD``: each added or modified file's growth, summed.

    Sizes are those of the blobs at the merge base and at HEAD (``git diff --raw``, ``git cat-file``), so the work
    tree does not count. None when git cannot tell, so the caller fails closed.
    """
    sizes = blob_sizes(base, root)
    return None if sizes is None else sum(max(0, new - old) for old, new in sizes.values())


def blob_sizes(base, root):
    """{path: (size at the merge base, size at HEAD)} for each file ``base...HEAD`` adds or modifies; 0 for none.

    None when git cannot tell, so the caller fails closed.
    """
    try:
        raw = subprocess.check_output(
            ["git", "diff", "-z", "--raw", "--no-abbrev", "--no-renames", "--diff-filter=AMT", f"{base}...HEAD"],
            cwd=root, stderr=subprocess.PIPE,
        ).decode("utf-8", "surrogateescape")
        fields = raw.split("\0")
        pairs = {}
        for meta, rel in zip(fields[0:-1:2], fields[1::2]):
            parts = meta.split()
            if len(parts) >= 5:
                # A gitlink (mode 160000) names a commit, not a blob, and adds nothing here; check 5 refuses it.
                old, new = (oid if mode.lstrip(":") != "160000" else "" for mode, oid in ((parts[0], parts[2]),
                                                                                         (parts[1], parts[3])))
                pairs[rel] = (old, new)
        null = "0" * 40
        oids = sorted({o for pair in pairs.values() for o in pair if o and o != null})
        sizes = {}
        if oids:
            out = subprocess.check_output(["git", "cat-file", "--batch-check=%(objectname) %(objecttype) %(objectsize)"],
                                          cwd=root, input="\n".join(oids).encode() + b"\n", stderr=subprocess.PIPE)
            for line in out.decode().splitlines():
                oid, kind, size = line.split()
                sizes[oid] = int(size) if kind == "blob" else 0
    except Exception as e:  # noqa: BLE001 - an uncomputable size is a refusal, not a pass
        print(f"could not size the change against {base}: {e}")
        return None
    return {rel: (sizes.get(old, 0), sizes.get(new, 0)) for rel, (old, new) in pairs.items()}


def size_cap(rel, max_bytes, circuit_max_bytes, envelope_max_bytes):
    """Return the size cap for ``rel`` and a short name for it."""
    parts = rel.split("/")
    if len(parts) == 3 and parts[0] == "submissions" and layout.is_circuit(parts[2]):
        return circuit_max_bytes, parts[2]
    if ENVELOPE_PATH.fullmatch(rel):
        return envelope_max_bytes, "submission.json"
    if NOTE_PATH.fullmatch(rel):
        return MAX_NOTE_BYTES, "note"
    return max_bytes, "file a PR adds"


def content_problem(full):
    """None when the file is UTF-8 text without NUL bytes, else a short reason."""
    with open(full, "rb") as f:
        data = f.read()
    if b"\0" in data:
        return "contains NUL bytes; the repository takes plain-text files only"
    try:
        data.decode("utf-8")
    except UnicodeDecodeError as e:
        return f"not valid UTF-8 (byte {e.start}); the repository takes plain-text files only"
    return None


def audit(
    paths,
    root,
    *,
    max_bytes=MAX_BLOB_BYTES,
    allow=(),
    circuit_max_bytes=MAX_CIRCUIT_BYTES,
    envelope_max_bytes=MAX_ENVELOPE_BYTES,
    old_sizes=None,
):
    """Return (path, reason) pairs for the paths this check refuses.

    `old_sizes` maps a path to its size at the merge base: a file no larger than that adds nothing to git, so it is
    never over its cap.
    """
    old_sizes = old_sizes or {}
    problems = []
    for rel in sorted(paths):
        if rel.lower().endswith(BINARY_EXTENSIONS):
            problems.append((rel, "a binary or archive format; the repository takes plain-text files only"))
            continue
        full = os.path.join(root, rel)
        if os.path.islink(full) or not os.path.isfile(full):
            continue
        size = os.path.getsize(full)
        allowed = any(fnmatch.fnmatch(rel, g) for g in allow)
        cap, what = size_cap(rel, max_bytes, circuit_max_bytes, envelope_max_bytes)
        if size > cap and not allowed and size > old_sizes.get(rel, 0):
            hint = ("; a larger circuit is given by hash, its file kept in the data release (SUBMIT.md, "
                    "\"A circuit over 4 MB is given by hash\")" if layout.is_circuit(what) else "")
            problems.append((rel, f"{size:,} bytes, over the {cap:,}-byte cap for a {what}{hint}"))
            continue
        why = content_problem(full)
        if why:
            problems.append((rel, why))
    return problems


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--base", default="origin/main", help="the ref the PR is diffed against")
    ap.add_argument("--root", default=ROOT)
    ap.add_argument("--max-bytes", type=int, default=MAX_BLOB_BYTES)
    ap.add_argument("--circuit-max-bytes", type=int, default=MAX_CIRCUIT_BYTES)
    ap.add_argument("--envelope-max-bytes", type=int, default=MAX_ENVELOPE_BYTES)
    ap.add_argument("--max-added-bytes", type=int, default=MAX_ADDED_BYTES,
                    help="the most bytes the PR may add to git, over all its files")
    ap.add_argument("--allow", action="append", default=[], help="a path glob exempt from the size caps (repeatable)")
    a = ap.parse_args(argv)
    paths = changed_paths(a.base, a.root)
    if paths is None:
        return 2
    sizes = blob_sizes(a.base, a.root)
    if sizes is None:
        return 2
    grown = sum(max(0, new - old) for old, new in sizes.values())
    mode_problems = non_regular_problems(paths, a.root)
    if mode_problems is None:
        return 2
    try:
        problems = audit(
            paths,
            a.root,
            max_bytes=a.max_bytes,
            allow=a.allow,
            circuit_max_bytes=a.circuit_max_bytes,
            envelope_max_bytes=a.envelope_max_bytes,
            old_sizes={rel: old for rel, (old, _) in sizes.items()},
        )
    except Exception as e:  # noqa: BLE001 - an unreadable file is a refusal, not a pass
        print(f"could not read an added file: {e}")
        return 2
    problems = sorted(mode_problems + problems)
    over = grown > a.max_added_bytes
    if not problems and not over:
        print(f"added blobs ok ({len(paths)} added or modified file(s) checked against {a.base}, "
              f"{grown:,} bytes added to git)")
        return 0
    if over:
        print(f"This PR adds {grown:,} bytes to git, over the budget of {a.max_added_bytes:,} bytes per PR.\n"
              "Every byte committed stays in every clone, even once deleted. Split the PR, or keep a large file "
              "outside git: a maintainer uploads it to the data release by its SHA-256 and pins it in "
              "suite/blobs.json (CONTRIBUTING.md, \"Adding a large dataset\"; issue #484).")
        if not problems:
            return 1
    print("This PR adds files the repository does not take:")
    for rel, why in problems:
        print(f"  {rel}: {why}")
    print(
        "\nEvery committed artifact is plain text: commit the circuit as circuit.txt and the "
        "envelope as submission.json, never a compressed, archived or binary copy. A large file "
        "that belongs needs an --allow glob in .github/workflows/pr-checks.yml, with the reason "
        "in the PR. A symlink or a gitlink is not a file the repository takes: add the real file."
    )
    return 1


if __name__ == "__main__":
    sys.exit(main())
