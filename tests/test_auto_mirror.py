"""Tests for automatic blob mirroring, rerun gating, mirror-only PR diagnosis, and release asset warnings (issue #643)."""

import hashlib
import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "verify"))
sys.path.insert(0, str(ROOT / "site"))

import blobs  # noqa: E402
import mirror_blob  # noqa: E402
import pr_diagnosis_comment  # noqa: E402
import site_data  # noqa: E402
import verify_changed  # noqa: E402


def test_should_rerun_pr_checks_logic():
    assert mirror_blob.should_rerun_pr_checks("abc", "abc", 1) is True
    assert mirror_blob.should_rerun_pr_checks("abc", "abc", 0) is False
    assert mirror_blob.should_rerun_pr_checks("abc", "def", 1) is False
    assert mirror_blob.should_rerun_pr_checks("", "", 1) is False


def test_mirror_only_diagnosis_omits_make_preflight():
    lines = [
        "ok    entry-1 (alpha_x_t=100)",
        "FAIL  entry-1: artifact deadbeef.txt.gz passed verification from its source URL and is queued for repository mirroring to https://example/deadbeef.txt.gz; PR checks will re-run automatically once mirrored (no author action needed)",
    ]
    assert pr_diagnosis_comment.is_mirror_only(lines) is True
    rendered = pr_diagnosis_comment.render(lines, "0123456789abcdef", "https://github.com/org/repo/actions/runs/1")
    assert "waiting on repository blob mirror" in rendered
    assert "make preflight" not in rendered

    mixed = lines + ["FAIL  entry-2: circuit exceeds max_qubits"]
    assert pr_diagnosis_comment.is_mirror_only(mixed) is False
    rendered_mixed = pr_diagnosis_comment.render(mixed, "0123456789abcdef", "https://github.com/org/repo/actions/runs/1")
    assert "make preflight" in rendered_mixed


def test_unmirrored_reason_mentions_auto_mirror(monkeypatch, tmp_path):
    d = tmp_path / "entry"
    d.mkdir()
    (d / "submission.json").write_text('{"artifact": {"blob": true}}\n')
    entry = {"name": "abc.txt.gz", "url": "https://example.com/abc.txt.gz"}
    monkeypatch.setattr(verify_changed.verify.layout, "blob_artifact", lambda raw: {"sha256": "abc"})
    monkeypatch.setattr(verify_changed.verify, "blob_pins", lambda: {})
    monkeypatch.setattr(verify_changed.verify.blobs, "default_release", lambda path: {"repo": "o/r", "tag": "data"})
    monkeypatch.setattr(verify_changed.verify.blobs, "artifact_pin", lambda art, rel, max_uncompressed=None: (entry, "https://u"))
    monkeypatch.setattr(verify_changed.verify.blobs, "check_mirror_exists", lambda e: False)
    reason = verify_changed._unmirrored_reason(d)
    assert "queued for repository mirroring" in reason
    assert "no author action needed" in reason


def test_mirror_entry_uploads_verified_bytes(monkeypatch):
    payload = b"hello world" * 10
    sha = hashlib.sha256(payload).hexdigest()
    entry = {
        "name": f"{sha}.txt",
        "tag": "data",
        "size": len(payload),
        "sha256": sha,
        "uncompressed_size": len(payload),
        "uncompressed_sha256": sha,
        "encoding": "identity",
        "url": f"https://github.com/o/r/releases/download/data/{sha}.txt",
    }
    monkeypatch.setattr(mirror_blob, "asset_exists", lambda repo, tag, name: False)

    def fake_download(e, dest):
        pathlib.Path(dest).write_bytes(payload)

    commands = []
    monkeypatch.setattr(blobs, "_download", fake_download)
    monkeypatch.setattr(mirror_blob, "_run", lambda cmd, cwd=None: commands.append(cmd) or "")
    assert mirror_blob.mirror_entry(entry, "https://upstream/file.txt", "o/r") is True
    assert commands and commands[0][:4] == ["gh", "release", "upload", "data"]


def test_data_release_warns_above_500_assets(monkeypatch):
    monkeypatch.setattr(site_data.blobs, "release_usage", lambda p: {"assets": 500, "bytes": 10})
    assert "warning" not in site_data.data_release()
    monkeypatch.setattr(site_data.blobs, "release_usage", lambda p: {"assets": 501, "bytes": 10})
    info = site_data.data_release()
    assert "warning" in info and "1,000" in info["warning"]
