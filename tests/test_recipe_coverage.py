"""Tests for frontier recipe coverage metric and preflight warning (#522)."""

import pathlib
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "site"))

import site_pages  # noqa: E402


def _entry(sid, *, baseline=False, has_recipe=False, repo="unpublished"):
    return {
        "id": sid,
        "task_id": "t1",
        "family_id": None,
        "baseline": baseline,
        "has_recipe": has_recipe,
        "envelope": {
            "authors": ["@tester"],
            "method": {"tags": []},
            "training_regime": "general",
            "provenance": {"source_repository": repo, "source_revision": "0" * 40},
        },
        "receipt": {"passed": True, "resources": {}, "error": {}},
    }


def test_board_health_frontier_recipe_coverage():
    e_rec = _entry("with-recipe", has_recipe=True)
    e_src = _entry("with-source", repo="https://example.org/repo")
    e_unp = _entry("unpub", repo="unpublished")
    e_base = _entry("base", baseline=True)
    board = {
        "tasks": {"t1": {"frontier": ["with-recipe", "with-source", "unpub", "base"]}},
        "families": {},
        "entries": {e["id"]: e for e in (e_rec, e_src, e_unp, e_base)},
        "contributors": [],
    }
    h = site_pages.board_health(board)
    cov = h["frontier_recipe_coverage"]
    assert cov == {
        "recipe": 1,
        "declared-source": 1,
        "unpublished": 1,
        "total": 3,
        "missing": ["unpub"],
    }
    html = site_pages._board_health_html(board)
    assert "Frontier recipe coverage" in html
    assert "1 recipe" in html
    assert "1 declared source" in html
    assert "1 unpublished" in html


def test_missing_recipes_matches_board_source_status(tmp_path, monkeypatch):
    import json
    sys.path.insert(0, str(ROOT / "cli"))
    sys.path.insert(0, str(ROOT / "verify"))
    import check_authorship
    import synth

    cases = {
        "unpub": {"provenance": {"source_repository": "unpublished", "source_revision": "unpublished"}},
        "bare-repo": {"provenance": {"source_repository": "my-repo", "source_revision": "0" * 40}},
        "short-rev": {"provenance": {"source_repository": "https://example.org/u/r", "source_revision": "abc1234"}},
        "pinned": {"provenance": {"source_repository": "https://example.org/u/r", "source_revision": "a" * 40}},
        "with-recipe": {"provenance": {"source_repository": "unpublished", "source_revision": "unpublished"}},
        "base": {"baseline": True, "provenance": {"source_repository": "unpublished", "source_revision": "unpublished"}},
    }
    rels = []
    for sid, env in cases.items():
        d = tmp_path / "submissions" / sid
        d.mkdir(parents=True)
        (d / "submission.json").write_text(json.dumps(env))
        rels.append(f"submissions/{sid}")

    monkeypatch.setattr(check_authorship, "added_submissions", lambda base, root: (rels, []))
    monkeypatch.setattr(
        synth,
        "_git_out",
        lambda root, *args: "" if args == ("cat-file", "-e", "HEAD:recipes/with-recipe.py") else None,
    )

    warnings = synth.missing_recipes(tmp_path, "origin/main")
    warned_ids = [w.split()[0] for w in warnings]
    assert warned_ids == ["unpub", "bare-repo", "short-rev"]
    for w in warnings:
        assert "Reproduction" in w and "follow-up pull request" in w
