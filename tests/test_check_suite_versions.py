"""Tests for verify/check_suite_versions.py and the build's stamp: when the suite version changes and when not."""

import copy
import json
import pathlib
import subprocess

import pytest

import build_suite
import check_suite_versions as csv_
import verify

ROOT = pathlib.Path(__file__).resolve().parent.parent
SUITE = json.loads((ROOT / "suite" / "suite.json").read_text())
MANIFEST = json.loads((ROOT / "suite" / "tasks" / "MANIFEST.json").read_text())
SMOKE = SUITE["smoke_task"]


def _next(v):
    major, minor = v.split(".")[:2]
    return f"{major}.{int(minor) + 1}.0"


def _with_task(suite, manifest, tid, version=None):
    """suite and manifest with one more task, a copy of the smoke task under a new id."""
    suite, manifest = copy.deepcopy(suite), copy.deepcopy(manifest)
    task = {**next(t for t in suite["tasks"] if t["id"] == SMOKE), "id": tid}
    task.pop("suite_version")
    if version is not None:
        task["suite_version"] = version
    suite["tasks"].append(task)
    manifest["tasks"][tid] = {**manifest["tasks"][SMOKE], "sha256": "0" * 64}
    return suite, manifest


def _changed_file(suite, manifest, tid=SMOKE):
    suite, manifest = copy.deepcopy(suite), copy.deepcopy(manifest)
    manifest["tasks"][tid]["sha256"] = "f" * 64
    return suite, manifest


def _bumped(suite):
    suite = copy.deepcopy(suite)
    suite["compatible_versions"] = [*suite["compatible_versions"], suite["version"]]
    suite["version"] = _next(suite["version"])
    return suite


def test_the_committed_suite_follows_the_rule_against_itself():
    assert csv_.problems(SUITE, MANIFEST, SUITE, MANIFEST) == []
    assert csv_.problems(None, None, SUITE, MANIFEST) == []


def test_adding_a_task_needs_no_version_change():
    """The build stamps the current version; the check accepts it with the version unchanged."""
    suite, manifest = _with_task(SUITE, MANIFEST, "molecular-evolution.new-4q-uncontrolled-t1-eps1e-3")
    build_suite.stamp_added(suite)
    assert suite["tasks"][-1]["suite_version"] == SUITE["version"] == suite["version"]
    assert csv_.problems(SUITE, MANIFEST, suite, manifest) == []
    # Two pull requests adding tasks side by side write the same version: neither reserves one.
    other, other_manifest = _with_task(suite, manifest, "molecular-evolution.other-4q-uncontrolled-t1-eps1e-3")
    build_suite.stamp_added(other)
    assert other["tasks"][-1]["suite_version"] == SUITE["version"]
    assert csv_.problems(SUITE, MANIFEST, other, other_manifest) == []


def test_stamp_added_never_rewrites_a_recorded_version():
    suite = copy.deepcopy(SUITE)
    before = [(t["id"], t["suite_version"]) for t in suite["tasks"]]
    suite["version"] = _next(suite["version"])
    build_suite.stamp_added(suite)
    assert [(t["id"], t["suite_version"]) for t in suite["tasks"]] == before


def test_a_new_task_may_not_reserve_a_version_ahead():
    suite, manifest = _with_task(SUITE, MANIFEST, "molecular-evolution.new-4q-uncontrolled-t1-eps1e-3",
                                 version=_next(SUITE["version"]))
    [problem] = csv_.problems(SUITE, MANIFEST, suite, manifest)
    assert "not an accepted version" in problem and "never one taken ahead" in problem


def test_a_task_file_changed_under_the_same_id_needs_a_bump():
    suite, manifest = _changed_file(SUITE, MANIFEST)
    [problem] = csv_.problems(SUITE, MANIFEST, suite, manifest)
    assert f"suite/tasks/{SMOKE}.json changes under the same id" in problem and "minor bump" in problem


def test_a_bump_that_changes_a_task_file_records_it_as_revised():
    suite, manifest = _changed_file(_bumped(SUITE), MANIFEST)
    [problem] = csv_.problems(SUITE, MANIFEST, suite, manifest)
    assert f'"revised": {suite["version"]!r}' in problem
    for t in suite["tasks"]:
        if t["id"] == SMOKE:
            t["revised"] = suite["version"]
    assert csv_.problems(SUITE, MANIFEST, suite, manifest) == []


def test_a_changed_family_member_revises_its_family():
    family = SUITE["families"][0]
    member = family["members"][-1]["task_id"]
    suite, manifest = _changed_file(_bumped(SUITE), MANIFEST, member)
    [problem] = csv_.problems(SUITE, MANIFEST, suite, manifest)
    assert f"family {family['id']} records" in problem
    suite["families"][0]["revised"] = suite["version"]
    assert csv_.problems(SUITE, MANIFEST, suite, manifest) == []


def test_a_bump_keeps_every_earlier_version_and_never_goes_back():
    suite = _bumped(SUITE)
    suite["compatible_versions"] = suite["compatible_versions"][1:]
    [problem] = csv_.problems(SUITE, MANIFEST, suite, MANIFEST)
    assert "no longer accepts" in problem and repr(SUITE["compatible_versions"][0]) in problem
    back = {**copy.deepcopy(SUITE), "version": SUITE["compatible_versions"][-1],
            "compatible_versions": [v for v in SUITE["compatible_versions"][:-1]] + [SUITE["version"]]}
    assert any("goes back" in p for p in csv_.problems(SUITE, MANIFEST, back, MANIFEST))


def test_a_recorded_suite_version_is_never_rewritten():
    suite = copy.deepcopy(SUITE)
    suite["tasks"][0]["suite_version"] = suite["version"]
    assert any("never rewritten" in p for p in csv_.problems(SUITE, MANIFEST, suite, MANIFEST))


def test_a_release_label_bump_alone_is_allowed():
    """The maintainer may cut a release label: a bump that changes no task file passes."""
    assert csv_.problems(SUITE, MANIFEST, _bumped(SUITE), MANIFEST) == []


def _git(repo, *args):
    return subprocess.run(["git", *args], cwd=repo, check=True, capture_output=True, text=True).stdout


def _write(repo, suite, manifest):
    (repo / "suite" / "tasks").mkdir(parents=True, exist_ok=True)
    (repo / "suite" / "suite.json").write_text(json.dumps(suite, indent=1) + "\n")
    (repo / "suite" / "tasks" / "MANIFEST.json").write_text(json.dumps(manifest, indent=1) + "\n")
    _git(repo, "add", "-A")
    _git(repo, "-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-qm", "suite")


def test_the_cli_reads_the_merge_base_and_fails_a_change_without_a_bump(tmp_path, capsys):
    repo = tmp_path / "r"
    repo.mkdir()
    _git(repo, "init", "-q", "-b", "main")
    _write(repo, SUITE, MANIFEST)
    _git(repo, "checkout", "-qb", "pr")
    _write(repo, *_with_task(SUITE, MANIFEST, "molecular-evolution.new-4q-uncontrolled-t1-eps1e-3",
                             SUITE["version"]))
    assert csv_.main(["--root", str(repo), "--base", "main"]) == 0
    # main moving on (here: a bump) does not change what the branch is judged on.
    _git(repo, "checkout", "-q", "main")
    _write(repo, _bumped(SUITE), MANIFEST)
    _git(repo, "checkout", "-q", "pr")
    assert csv_.main(["--root", str(repo), "--base", "main"]) == 0
    _write(repo, *_changed_file(SUITE, MANIFEST))
    assert csv_.main(["--root", str(repo), "--base", "main"]) == 1
    assert "changes under the same id" in capsys.readouterr().out
    assert csv_.main(["--root", str(repo), "--base", "no-such-branch"]) == 2


def test_the_pin_chain_refuses_a_task_file_changed_without_its_pins(tmp_path, monkeypatch):
    """A task file changed under the same id, without the manifest and suite.json that pin it, is never loaded."""
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    for f in (ROOT / "suite" / "tasks").glob("*.json"):
        (tasks / f.name).write_bytes(f.read_bytes())
    path = tasks / f"{SMOKE}.json"
    path.write_text(path.read_text().replace('"max_ancillas": 2', '"max_ancillas": 3', 1))
    monkeypatch.setattr(verify, "TASKS_DIR", tasks)
    with pytest.raises(RuntimeError, match="digest does not match MANIFEST.json"):
        verify.load_task(SMOKE)
