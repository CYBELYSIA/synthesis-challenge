# Provenance: copied from unitaryfoundation/qldpc-challenge
#   path: verify/test_check_added_blobs.py
#   commit: 738f95693dc8998f7218c45760931ae613e00c85
#   adapted: .dem refusal replaced by a binary/archive refusal; per-name caps for circuit.txt and submission.json; executable submission files, --allow and deletion cases added
"""Tests for verify/check_added_blobs.py, ported from qldpc-challenge verify/test_check_added_blobs.py."""

import pathlib
import subprocess

import pytest

import check_added_blobs as C
import verify


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def _repo(tmp_path):
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "--allow-empty", "-m", "base")
    _git(repo, "branch", "base")
    return repo


def _commit(repo, files):
    """Commit ``files``: rel -> size (filled with text) or bytes."""
    for rel, body in files.items():
        p = repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(body if isinstance(body, bytes) else b"x" * body)
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "pr")


def _main(repo, *extra):
    return C.main(["--base", "base", "--root", str(repo), *extra])


@pytest.mark.parametrize(
    "rel",
    [
        "submissions/x/circuit.txt.gz",
        "submissions/x/circuit.zip",
        "submissions/x/circuit.tar",
        "notes/arrays.npz",
        "notes/state.pkl",
        "notes/state.pickle",
        "docs/plot.PNG",
        "docs/photo.jpg",
    ],
)
def test_a_binary_or_archive_extension_is_refused_even_when_it_holds_text(tmp_path, capsys, rel):
    repo = _repo(tmp_path)
    _commit(repo, {rel: 10})
    assert _main(repo) == 1
    assert f"{rel}: a binary or archive format" in capsys.readouterr().out


def test_nul_bytes_and_non_utf8_content_are_refused(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(
        repo,
        {
            "notes/nul.txt": b"abc\0def\n",
            "notes/latin1.txt": b"caf\xe9\n",
            "submissions/x/circuit.txt": b"\x1f\x8b\x08\x08gzip header",
            "notes/ok.md": "Pareto frontier — ok\n".encode(),
        },
    )
    assert _main(repo) == 1
    out = capsys.readouterr().out
    assert "notes/nul.txt: contains NUL bytes" in out
    assert "notes/latin1.txt: not valid UTF-8" in out
    assert "submissions/x/circuit.txt: not valid UTF-8" in out
    assert "notes/ok.md" not in out


def test_an_oversized_file_is_refused_and_small_text_passes(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"notes/big.txt": 3000, "suite/ok.json": 100})
    assert _main(repo, "--max-bytes", "2000") == 1
    out = capsys.readouterr().out
    assert "notes/big.txt: 3,000 bytes, over the 2,000-byte cap for a file a PR adds" in out
    assert "suite/ok.json" not in out


def test_circuit_and_envelope_have_their_own_caps(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(
        repo,
        {
            "submissions/a/circuit.txt": 3000,
            "submissions/a/submission.json": 600,
            "submissions/b/circuit.txt": 6000,
            "submissions/b/submission.json": 1200,
            "notes/circuit.txt": 3000,
        },
    )
    rc = _main(repo, "--max-bytes", "2000", "--circuit-max-bytes", "5000", "--envelope-max-bytes", "1000")
    out = capsys.readouterr().out
    assert rc == 1
    assert "submissions/a/" not in out
    assert "submissions/b/circuit.txt: 6,000 bytes, over the 5,000-byte cap for a circuit.txt" in out
    assert "submissions/b/submission.json: 1,200 bytes, over the 1,000-byte cap for a submission.json" in out
    # only submissions/<id>/circuit.txt takes the circuit cap
    assert "notes/circuit.txt: 3,000 bytes, over the 2,000-byte cap for a file a PR adds" in out


def test_the_in_git_cap_of_a_circuit_is_apart_from_the_verifiers_caps():
    """A committed circuit takes 4 MB until step 4 of #484, other files 2 MB; the verifier keeps its caps per kind."""
    assert C.MAX_CIRCUIT_BYTES == C.MAX_GIT_CIRCUIT_BYTES == 4_000_000 and C.MAX_BLOB_BYTES == 2_000_000
    assert verify.MAX_CIRCUIT_BYTES == 8 * 1024 * 1024 and verify.MAX_RECIPE_BYTES == 16 * 1024 * 1024
    assert C.MAX_ENVELOPE_BYTES == verify.MAX_ENVELOPE_BYTES == 256 * 1024
    import check_pre_commit
    assert check_pre_commit.MAX_GIT_CIRCUIT_BYTES == C.MAX_CIRCUIT_BYTES
    assert check_pre_commit.MAX_CIRCUIT_BYTES == verify.MAX_CIRCUIT_BYTES
    assert check_pre_commit.MAX_RECIPE_BYTES == verify.MAX_RECIPE_BYTES


def test_the_cap_clears_every_file_a_pr_legitimately_adds():
    """uv.lock (0.38 MB) sits well under the cap; a circuit at the 400k gate cap (about 4.5 MB) goes by hash."""
    assert C.MAX_BLOB_BYTES >= 1_500_000


def test_every_committed_circuit_on_main_is_under_the_in_git_cap():
    """The largest, a 2.17 MB formula of a -mixed task, is under 4 MB; when the cap returns to 2 MB it stays, since a
    file already committed is never refused."""
    root = pathlib.Path(__file__).resolve().parent.parent
    sizes = {p.relative_to(root).as_posix(): p.stat().st_size for p in (root / "submissions").glob("*/circuit*.txt")}
    assert max(sizes.values()) <= C.MAX_CIRCUIT_BYTES
    assert [p for p, n in sizes.items() if n > C.MAX_BLOB_BYTES] == [
        "submissions/baseline-hubbard-10x5-100q-suzuki4-certified-mixed/circuit.txt"]


def test_a_new_circuit_over_4_mb_is_refused_with_the_way_by_hash(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"submissions/a/circuit.txt": C.MAX_CIRCUIT_BYTES + 1, "submissions/b/circuit.txt": 1000})
    assert _main(repo, "--max-added-bytes", str(10 ** 8)) == 1
    out = capsys.readouterr().out
    assert (f"submissions/a/circuit.txt: {C.MAX_CIRCUIT_BYTES + 1:,} bytes, over the 4,000,000-byte cap for a "
            "circuit.txt; a larger circuit is given by hash") in out, out
    assert "submissions/b/" not in out


@pytest.mark.parametrize("grow, refused", [(-10, False), (0, False), (1, True)])
def test_a_file_over_its_cap_is_refused_only_when_it_grew(tmp_path, capsys, grow, refused):
    repo = _repo(tmp_path)
    _commit(repo, {"submissions/a/circuit.txt": 3000, "suite/a.json": 3000})
    _git(repo, "branch", "-f", "base")
    _commit(repo, {"submissions/a/circuit.txt": b"y" * (3000 + grow), "suite/a.json": b"y" * (3000 + grow)})
    assert _main(repo, "--max-bytes", "2000", "--circuit-max-bytes", "2000") == int(refused)
    out = capsys.readouterr().out
    assert ("submissions/a/circuit.txt" in out) == refused and ("suite/a.json" in out) == refused, out


def test_an_allow_glob_exempts_the_size_cap_but_never_a_binary(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"suite/data/table.json": 3000, "suite/data/x.npz": 5, "suite/data/y.json": b"\0"})
    rc = _main(repo, "--max-bytes", "2000", "--allow", "suite/data/*")
    out = capsys.readouterr().out
    assert rc == 1 and "table.json" not in out
    assert "suite/data/x.npz: a binary or archive format" in out
    assert "suite/data/y.json: contains NUL bytes" in out


def test_a_clean_diff_passes_and_a_modified_file_that_grew_is_caught(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"suite/a.json": 100})
    _git(repo, "branch", "-f", "base")
    _commit(repo, {"suite/a.json": 5000, "notes/n.md": 50})
    assert _main(repo, "--max-bytes", "2000") == 1
    assert "suite/a.json: 5,000 bytes" in capsys.readouterr().out
    _git(repo, "branch", "-f", "base")
    _commit(repo, {"notes/n.md": 60})
    assert _main(repo, "--max-bytes", "2000") == 0
    assert "added blobs ok (1 added or modified file(s)" in capsys.readouterr().out


def test_a_deleted_binary_is_never_refused(tmp_path):
    repo = _repo(tmp_path)
    _commit(repo, {"old/blob.zip": 10})
    _git(repo, "branch", "-f", "base")
    _git(repo, "rm", "-q", "old/blob.zip")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "rm")
    assert _main(repo) == 0


def test_an_uncomputable_diff_fails_closed(tmp_path):
    repo = _repo(tmp_path)
    assert C.main(["--base", "no-such-ref", "--root", str(repo)]) == 2


def test_a_rename_is_checked_as_an_add(tmp_path, capsys):
    """Rename detection would report R and skip the caps; --no-renames makes it an add."""
    repo = _repo(tmp_path)
    _commit(repo, {"notes/old.txt": 1000})
    _git(repo, "branch", "-f", "base")
    _git(repo, "mv", "notes/old.txt", "notes/new.txt")
    _commit(repo, {"notes/new.txt": 3000})
    assert _main(repo, "--max-bytes", "2000") == 1
    assert "notes/new.txt: 3,000 bytes, over the 2,000-byte cap" in capsys.readouterr().out


def test_an_added_symlink_is_refused(tmp_path, capsys):
    repo = _repo(tmp_path)
    (repo / "notes").mkdir()
    (repo / "notes" / "real.md").write_text("ok\n")
    (repo / "notes" / "link.md").symlink_to("real.md")
    (repo / "notes" / "outside.md").symlink_to("/etc/passwd")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "links")
    assert _main(repo) == 1
    out = capsys.readouterr().out
    assert "notes/link.md: a symlink to 'real.md'; the repository takes regular files only" in out
    assert "notes/outside.md: a symlink to '/etc/passwd'; the repository takes regular files only" in out
    assert "notes/real.md" not in out


def test_an_added_gitlink_is_refused(tmp_path, capsys):
    repo = _repo(tmp_path)
    _git(repo, "update-index", "--add", "--cacheinfo", f"160000,{'a' * 40},vendor/sub")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "gitlink")
    assert _main(repo) == 1
    assert "vendor/sub: a gitlink (submodule); the repository takes regular files only" in capsys.readouterr().out


def test_a_modified_executable_regular_file_is_still_checked(tmp_path, capsys):
    repo = _repo(tmp_path)
    (repo / "run.sh").write_text("#!/bin/sh\n")
    (repo / "run.sh").chmod(0o755)
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "exec")
    _git(repo, "branch", "-f", "base")
    (repo / "run.sh").write_text("#!/bin/sh\necho hi\n")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "exec2")
    assert _main(repo) == 0
    assert "added blobs ok (1 added or modified file(s)" in capsys.readouterr().out


def test_replacing_a_file_with_a_symlink_is_refused(tmp_path, capsys):
    """A regular file turned into a symlink is a type change (T), not a modification."""
    repo = _repo(tmp_path)
    _commit(repo, {"notes/a.md": b"ok\n"})
    _git(repo, "branch", "-f", "base")
    (repo / "notes" / "a.md").unlink()
    (repo / "notes" / "a.md").symlink_to("/etc/passwd")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "link")
    assert _main(repo) == 1
    assert "notes/a.md: a symlink to '/etc/passwd'" in capsys.readouterr().out


def test_an_executable_submission_file_is_refused_but_an_executable_script_is_not(tmp_path, capsys):
    repo = _repo(tmp_path)
    (repo / "submissions" / "x").mkdir(parents=True)
    (repo / "submissions" / "x" / "circuit.txt").write_text("synthesis-circuit 1\n")
    (repo / "submissions" / "x" / "circuit.txt").chmod(0o755)
    (repo / "scripts").mkdir()
    (repo / "scripts" / "run.sh").write_text("#!/bin/sh\necho ok\n")
    (repo / "scripts" / "run.sh").chmod(0o755)
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "pr")
    assert _main(repo) == 1
    out = capsys.readouterr().out
    assert "submissions/x/circuit.txt" in out and "100644" in out and "scripts/run.sh" not in out
    import check_submission_scope
    assert C.SUBMISSION_FILE_MODE == check_submission_scope.REGULAR_MODE


def test_notes_and_fieldnotes_have_a_32kib_cap(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"notes/ok.md": 1000, "notes/too-big.md": C.MAX_NOTE_BYTES + 1,
                   "fieldnotes/2026-04-01-huge.md": C.MAX_NOTE_BYTES + 1})
    assert _main(repo) == 1
    out = capsys.readouterr().out
    assert "notes/ok.md" not in out
    assert "notes/too-big.md" in out and "for a note" in out
    assert "fieldnotes/2026-04-01-huge.md" in out and "for a note" in out


@pytest.mark.parametrize("on_base", ["deleted", "changed"])
def test_a_file_the_base_changed_after_the_fork_is_not_charged_to_the_branch(tmp_path, capsys, on_base):
    # A 5,000-byte file sits at the fork point (so it is already in history),
    # then the base deletes or shrinks it. A two-dot diff (base..HEAD) lists it
    # as added or modified by the branch and refuses it; the branch never
    # touched it, and the three-dot diff (base...HEAD) leaves it alone.
    repo = _repo(tmp_path)
    _git(repo, "checkout", "-q", "base")
    _commit(repo, {"notes/fork-point.txt": 5000})
    _git(repo, "checkout", "-q", "-b", "pr")
    _commit(repo, {"notes/clean.md": 100})
    _git(repo, "checkout", "-q", "base")
    if on_base == "deleted":
        _git(repo, "rm", "-q", "notes/fork-point.txt")
        _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "drop")
    else:
        _commit(repo, {"notes/fork-point.txt": 10})
    _git(repo, "checkout", "-q", "pr")
    assert _main(repo, "--max-bytes", "2000") == 0
    out = capsys.readouterr().out
    assert "notes/fork-point.txt" not in out
    assert "added blobs ok (1 added or modified file(s)" in out


def test_a_missing_merge_base_is_refused_with_a_fetch_hint(tmp_path, capsys):
    repo = _repo(tmp_path)
    _git(repo, "checkout", "-q", "--orphan", "unrelated")
    _commit(repo, {"notes/clean.md": 100})
    assert _main(repo) == 2
    out = capsys.readouterr().out
    assert "could not diff against base" in out
    assert "base history is missing" in out and "git fetch --unshallow" in out


def test_a_shallow_clone_is_refused_with_a_fetch_hint(tmp_path, capsys):
    origin = _repo(tmp_path)
    _commit(origin, {"notes/a.md": 10})
    _git(origin, "branch", "-f", "base")
    _commit(origin, {"notes/b.md": 10})
    _commit(origin, {"notes/c.md": 10})
    clone = tmp_path / "shallow"
    _git(tmp_path, "clone", "-q", "--depth", "1", f"file://{origin}", str(clone))
    _git(clone, "fetch", "-q", "--depth", "1", "origin", "base:base")
    assert _main(clone) == 2
    out = capsys.readouterr().out
    assert "base history is missing" in out and "git fetch --unshallow" in out


def test_an_unknown_base_ref_is_not_blamed_on_missing_history(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"notes/clean.md": 100})
    assert C.main(["--base", "no-such-ref", "--root", str(repo)]) == 2
    out = capsys.readouterr().out
    assert "could not diff against no-such-ref" in out
    assert "base history is missing" not in out


def test_a_pr_over_the_budget_of_bytes_added_to_git_is_refused(tmp_path, capsys):
    """Each file under the per-file cap, but together over the per-PR budget."""
    repo = _repo(tmp_path)
    _commit(repo, {f"data/part{i}.txt": 1_500_000 for i in range(4)})
    assert _main(repo) == 1
    out = capsys.readouterr().out
    assert "adds 6,000,000 bytes to git, over the budget of 5,000,000" in out and "data release" in out
    assert _main(repo, "--max-added-bytes", "6000000") == 0


def test_the_budget_counts_growth_and_never_credits_a_deletion(tmp_path, capsys):
    repo = _repo(tmp_path)
    _commit(repo, {"a.txt": 1_000_000, "b.txt": 1_000_000})
    _git(repo, "branch", "-f", "base")
    (repo / "b.txt").unlink()
    _commit(repo, {"a.txt": 1_200_000, "c.txt": 300_000})
    assert _main(repo, "--max-added-bytes", "500000") == 0
    assert "500,000 bytes added to git" in capsys.readouterr().out
    assert _main(repo, "--max-added-bytes", "499999") == 1
    assert C.MAX_ADDED_BYTES == 5_000_000


def test_the_pre_commit_hook_refuses_a_circuit_over_the_in_git_cap(tmp_path, monkeypatch, capsys):
    import json

    import check_pre_commit

    _git(tmp_path, "init", "-q", "-b", "main")
    sub = tmp_path / "submissions" / "entry-big"
    sub.mkdir(parents=True)
    circuit = verify.dumps_circuit("synthetic.smoke-2q", 2, [["H", 0], ["CNOT", 0, 1], ["T", 1]])
    (sub / "circuit.txt").write_text(circuit)
    (sub / "submission.json").write_text(json.dumps({"submission_id": "entry-big"}, indent=1) + "\n")
    _git(tmp_path, "add", "-A")
    assert check_pre_commit.main(["--root", str(tmp_path)]) == 0
    monkeypatch.setattr(check_pre_commit, "MAX_GIT_CIRCUIT_BYTES", len(circuit) - 1)
    assert check_pre_commit.main(["--root", str(tmp_path)]) == 1
    out = capsys.readouterr().out
    assert "cap for a committed circuit; a larger circuit is given by hash" in out, out
