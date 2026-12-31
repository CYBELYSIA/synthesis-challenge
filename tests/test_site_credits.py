"""Credit on the board: the contributors page, builds-on links and the first-with-tag mark. None of them is ranked."""

import csv
import io
import json

import pytest

import build
import site_data
import site_exports
import site_pages
import verify
from test_site import add, no_baselines, smoke_circuit  # noqa: F401  smoke_circuit is a fixture


ABSENT = object()


def entry(sid, *, baseline=False, merge_index=None, task="t1", family=None, passed=True, tags=(), builds_on=ABSENT,
          authors=("@someone",), note=None):
    env = {"authors": list(authors), "method": {"name": "m", "tags": list(tags)}}
    if builds_on is not ABSENT:
        env["builds_on"] = builds_on
    e = {"id": sid, "baseline": baseline, "task_id": task, "family_id": family, "receipt": {"passed": passed},
         "envelope": env, "note_md": note}
    if merge_index is not None:
        e["merge_index"] = merge_index
    return e


def board_of(*entries):
    return {e["id"]: e for e in entries}


def test_builds_on_keeps_only_entries_that_came_first():
    entries = board_of(
        entry("base", baseline=True),
        entry("first", merge_index=0, builds_on=["base", "first", "later", "nowhere", "base"]),
        entry("second", merge_index=1, builds_on=["first", "base"]),
        entry("later", merge_index=2),
    )
    site_data.link_builds_on(entries)
    # Itself, an entry merged later, an unknown id and a repeat are all dropped.
    assert entries["first"]["builds_on"] == ["base"]
    assert entries["second"]["builds_on"] == ["first", "base"]
    assert entries["later"]["builds_on"] == []
    # Read the other way, in merge order.
    assert entries["base"]["built_on_by"] == ["first", "second"]
    assert entries["first"]["built_on_by"] == ["second"]
    assert entries["second"]["built_on_by"] == [] and entries["later"]["built_on_by"] == []


@pytest.mark.parametrize("value", [
    "first",                    # not a list
    [],                         # empty
    ["first", 7],               # a non-string
    ["first", "Not An Id"],     # not written like an entry id
    ["first", "first\nsecond"],  # nor this
    {"first": True},
    None,                       # null
])
def test_a_malformed_builds_on_is_ignored_with_a_warning(value):
    entries = board_of(entry("first", merge_index=0), entry("second", merge_index=1, builds_on=value))
    with pytest.warns(UserWarning, match=r"second: builds_on is ignored: it must be a non-empty list of entry ids"):
        site_data.link_builds_on(entries)
    # Ignored as a whole, not filtered: a field the submitter got wrong earns no link at all.
    assert entries["second"]["builds_on"] == [] and entries["first"]["built_on_by"] == []


def test_a_well_formed_builds_on_raises_no_warning(recwarn):
    entries = board_of(entry("first", merge_index=0), entry("second", merge_index=1, builds_on=["first", "nowhere"]))
    site_data.link_builds_on(entries)
    assert not [w for w in recwarn if "builds_on" in str(w.message)]
    assert entries["second"]["builds_on"] == ["first"]


def test_a_baseline_builds_on_baselines_only():
    entries = board_of(entry("base-a", baseline=True), entry("sub", merge_index=0),
                       entry("base-b", baseline=True, builds_on=["base-a", "sub"]))
    site_data.link_builds_on(entries)
    assert entries["base-b"]["builds_on"] == ["base-a"]


def test_first_with_tag_goes_to_the_first_confirmed_valid_entry_per_task():
    entries = board_of(
        entry("base", baseline=True, tags=["search"]),
        entry("a", merge_index=0, tags=["search", "multirate"]),           # search not confirmed
        entry("b", merge_index=1, tags=["search"], passed=False),          # confirmed but not valid
        entry("c", merge_index=2, tags=["search", "multirate"]),
        entry("d", merge_index=3, tags=["search"]),
        entry("e", merge_index=4, tags=["search"], task="t2"),             # another task
        entry("f", merge_index=5, tags=["search"], task=None, family="fam"),
    )
    merged = ["a", "b", "c", "d", "e", "f"]
    confirmed = {"a": ["multirate"], "b": ["search"], "c": ["search", "multirate"], "d": ["search"], "e": ["search"],
                 "f": ["search"]}
    site_data.mark_first_with_tag(entries, merged, confirmed)
    assert {s: e["first_with_tags"] for s, e in entries.items()} == {
        "base": [], "a": ["multirate"], "b": [], "c": ["search"], "d": [], "e": ["search"], "f": ["search"]}
    # Nothing confirmed, nothing marked.
    site_data.mark_first_with_tag(entries, merged, {})
    assert all(e["first_with_tags"] == [] for e in entries.values())


@pytest.mark.parametrize("data, problem", [
    ({"confirmed": {"nowhere": ["search"]}}, "not a merged entry"),
    ({"confirmed": {"base": ["search"]}}, "not a merged entry"),
    ({"confirmed": {"a": ["multirate"]}}, "tags its submission.json declares"),
    ({"confirmed": {"a": []}}, "tags its submission.json declares"),
    ({"confirmed": {"a": "search"}}, "tags its submission.json declares"),
    ({"confirmed": []}, "expected an object"),
    ([], "expected an object"),
])
def test_a_confirmation_the_entry_does_not_support_fails_the_build(tmp_path, data, problem):
    entries = board_of(entry("base", baseline=True, tags=["search"]), entry("a", merge_index=0, tags=["search"]))
    path = tmp_path / "confirmed_tags.json"
    path.write_text(json.dumps(data))
    with pytest.raises(ValueError, match=problem):
        site_data.load_confirmed_tags(entries, path)


def test_committed_confirmations_name_known_tags(tmp_path):
    data = json.loads(site_data.CONFIRMED_TAGS.read_text())
    vocab = set(verify.load_suite()["method_tags"])
    assert isinstance(data["confirmed"], dict)
    assert all(isinstance(tags, list) and set(tags) <= vocab for tags in data["confirmed"].values())
    # A missing file confirms nothing.
    assert site_data.load_confirmed_tags({}, tmp_path / "absent.json") == {}


def test_contributors_are_credited_by_entries_notes_and_fieldnotes():
    entries = board_of(
        entry("base", baseline=True, authors=["@Maint"]),
        entry("a", merge_index=0, authors=["@Alice", "@bob"], note="# x"),
        entry("b", merge_index=1, authors=["@alice", "not a handle", "@-bad", 7]),
    )
    fieldnotes = [{"slug": "2026-01-02-y", "meta": {"author": "@carol", "date": "2026-01-02"}},
                  {"slug": "2026-01-01-x", "meta": {"author": "@alice", "date": "2026-01-01"}},
                  {"slug": "2026-01-03-z", "meta": {}}]
    people = site_data.contributors(entries, ["a", "b"], fieldnotes)
    # Alphabetical by lowercased handle, shown as the first entry writes it, one person whatever the case.
    assert people == [
        {"handle": "@Alice", "entries": ["a", "b"], "notes": ["a"], "fieldnotes": ["2026-01-01-x"]},
        {"handle": "@bob", "entries": ["a"], "notes": ["a"], "fieldnotes": []},
        {"handle": "@carol", "entries": [], "notes": [], "fieldnotes": ["2026-01-02-y"]},
        {"handle": "@Maint", "entries": ["base"], "notes": [], "fieldnotes": []},
    ]


def test_credit_on_the_built_board(tmp_path, smoke_circuit, monkeypatch):  # noqa: F811
    suite = no_baselines()[1]
    monkeypatch.setattr(verify, "load_suite", lambda: suite)
    root = tmp_path / "repo"
    add(root, "alpha-entry", smoke_circuit, authors=("@Alice",))
    add(root, "beta-entry", smoke_circuit, authors=("@bob", "@alice"))
    add(root, "gamma-entry", smoke_circuit, authors=("@carol",))
    for sid, builds_on in (("beta-entry", ["alpha-entry", "gamma-entry"]), ("gamma-entry", [3])):
        env_path = root / "submissions" / sid / "submission.json"
        env = json.loads(env_path.read_text())
        env["builds_on"] = builds_on
        env_path.write_text(json.dumps(env, indent=1) + "\n")
    (root / "notes").mkdir()
    (root / "notes" / "beta-entry.md").write_text("# How\n\nBy hand.\n")
    (root / "fieldnotes").mkdir()
    (root / "fieldnotes" / "2026-04-01-try.md").write_text(
        '---\ntitle: "A <b>try</b>"\nauthor: "@dave"\ndate: 2026-04-01\n---\n\nx\n')
    out = tmp_path / "site"
    with pytest.warns(UserWarning, match="gamma-entry: builds_on is ignored"):
        board = build.build(out, root=root)

    e = board["entries"]
    # builds_on is a board-only field: the verifier never reads it, so a malformed one leaves the entry valid,
    # and the board ignores it with a warning. An id merged later is dropped.
    assert e["gamma-entry"]["receipt"]["passed"] and e["gamma-entry"]["builds_on"] == []
    assert e["beta-entry"]["receipt"]["passed"]
    assert e["beta-entry"]["builds_on"] == ["alpha-entry"] and e["alpha-entry"]["built_on_by"] == ["beta-entry"]

    beta = (out / "entries" / "beta-entry.html").read_text()
    assert "<dt>Builds on</dt><dd><a href='../entries/alpha-entry.html'>alpha-entry</a>" in beta
    assert "gamma-entry.html" not in beta and "<h2 id=write-up>" in beta
    alpha = (out / "entries" / "alpha-entry.html").read_text()
    assert "<dt>Built on by</dt><dd><a href='../entries/beta-entry.html'>beta-entry</a>" in alpha
    assert "id=credit" not in (out / "entries" / "gamma-entry.html").read_text()

    page = (out / "contributors.html").read_text()
    assert "4 contributors" in page
    order = [page.index(f"id='c-{h}'") for h in ("alice", "bob", "carol", "dave")]
    assert order == sorted(order)
    assert ("<a href='entries/alpha-entry.html'>alpha-entry</a>, <a href='entries/beta-entry.html'>beta-entry</a>"
            in page)
    assert "<a href='entries/beta-entry.html#write-up'>beta-entry</a>" in page
    slug = "2026-04-01-try"
    assert f"<a href='fieldnotes/{slug}.html'>A &lt;b&gt;try&lt;/b&gt;</a>" in page
    assert 'href="contributors.html"' in (out / "index.html").read_text()
    assert "contributors.html" in (out / "sitemap.xml").read_text()

    data = json.loads((out / "leaderboard.json").read_text())
    rows = {r["submission_id"]: r for r in data["entries"]}
    assert rows["beta-entry"]["builds_on"] == ["alpha-entry"] and rows["alpha-entry"]["built_on_by"] == ["beta-entry"]
    assert all(r["first_with_tags"] == [] for r in rows.values())
    assert [p["handle"] for p in data["contributors"]] == ["@Alice", "@bob", "@carol", "@dave"]
    csv_rows = {r["submission_id"]: r for r in csv.DictReader(io.StringIO((out / "leaderboard.csv").read_text()))}
    assert csv_rows["alpha-entry"]["built_on_by"] == "beta-entry"

    stats = json.loads((out / "stats.json").read_text())
    assert stats["contributors"] == {"entries": 3, "all": 4}
    assert stats["contributor_concentration"] == {
        "counts": {"@Alice": 2, "@bob": 1, "@carol": 1},
        "total": 4,
        "top1_share": 0.5,
        "hhi": 0.375,
    }
    assert "method_tag_concentration" in stats
    assert "regime_split" in stats
    assert "tasks_without_non_baseline" in stats
    assert "id=board-health" in page and "<h2>Board health</h2>" in page


def test_board_health_arithmetic():
    def sub(sid, *, task="t1", family=None, authors=("@Alice",), tags=(), regime=None, baseline=False):
        env = {"authors": list(authors), "method": {"name": "m", "tags": list(tags)}}
        if regime is not None:
            env["training_regime"] = regime
        return {
            "id": sid,
            "baseline": baseline,
            "task_id": task,
            "family_id": family,
            "level": "valid",
            "receipt": {"passed": True},
            "envelope": env,
        }

    entries = board_of(
        sub("base-t2", task="t2", authors=("@Maint",), tags=("trotter",), baseline=True),
        sub("base-f1", task=None, family="f1", authors=("@Maint",), tags=("trotter",), baseline=True),
        sub("e1", task="t1", authors=("@Alice", "@alice", "bad handle"), tags=("search", "search", "peephole"),
            regime="instance_specific"),
        sub("e2", task="t1", authors=("@alice", "@bob"), tags=("search",), regime="instance_specific"),
        sub("e3", task="t1", authors=("@alice",), tags=("commuting",), regime="general"),
        sub("e4", task="t1", authors=("@carol",), tags=()),
    )
    board = {
        "suite": {"version": "0.1", "status": "draft"},
        "tasks": {"t1": {}, "t2": {}},
        "families": {"f1": {}, "f2": {}},
        "entries": entries,
        "contributors": [
            {"handle": "@Alice", "entries": ["e1", "e2", "e3"], "notes": [], "fieldnotes": []},
            {"handle": "@bob", "entries": ["e2"], "notes": [], "fieldnotes": []},
            {"handle": "@carol", "entries": ["e4"], "notes": [], "fieldnotes": []},
            {"handle": "@dave", "entries": [], "notes": [], "fieldnotes": ["note-1"]},
            {"handle": "@Maint", "entries": ["base-t2", "base-f1"], "notes": [], "fieldnotes": []},
        ],
        "data_release": {"assets": 0, "bytes": 0},
    }
    health = site_pages.board_health(board)
    assert health["contributors"] == {"entries": 4, "all": 5}
    # Author counts over non-baseline entries only: @Alice 3, @bob 1, @carol 1 (total 5).
    # HHI = (3/5)^2 + (1/5)^2 + (1/5)^2 = 0.36 + 0.04 + 0.04 = 0.44.
    assert health["contributor_concentration"] == {
        "counts": {"@Alice": 3, "@bob": 1, "@carol": 1},
        "total": 5,
        "top1_share": 0.6,
        "hhi": 0.44,
    }
    # Tag counts over non-baseline entries (deduplicated per entry): search 2, commuting 1, peephole 1 (total 4).
    # HHI = (2/4)^2 + (1/4)^2 + (1/4)^2 = 0.25 + 0.0625 + 0.0625 = 0.375.
    assert health["method_tag_concentration"] == {
        "counts": {"search": 2, "commuting": 1, "peephole": 1},
        "total": 4,
        "top1_share": 0.5,
        "hhi": 0.375,
    }
    assert health["regime_split"] == {"general": 1, "instance_specific": 2, "unspecified": 1}
    assert health["tasks_without_non_baseline"] == ["t2"]
    assert health["families_without_non_baseline"] == ["f1", "f2"]

    exported = json.loads(site_exports.stats_json(board))
    for key in ("contributors", "contributor_concentration", "method_tag_concentration",
                "regime_split", "frontier_recipe_coverage",
                "tasks_without_non_baseline", "families_without_non_baseline"):
        assert exported[key] == health[key]


def test_board_health_empty():
    board = {
        "suite": {"version": "0.1", "status": "draft"},
        "tasks": {"t1": {}},
        "families": {},
        "entries": {},
        "contributors": [],
        "data_release": {"assets": 0, "bytes": 0},
    }
    health = site_pages.board_health(board)
    assert health == {
        "contributors": {"entries": 0, "all": 0},
        "contributor_concentration": {"counts": {}, "total": 0, "top1_share": None, "hhi": None},
        "method_tag_concentration": {"counts": {}, "total": 0, "top1_share": None, "hhi": None},
        "regime_split": {"general": 0, "instance_specific": 0, "unspecified": 0},
        "frontier_recipe_coverage": {"recipe": 0, "declared-source": 0, "unpublished": 0, "total": 0, "missing": []},
        "tasks_without_non_baseline": ["t1"],
        "families_without_non_baseline": [],
    }
    html_out = site_pages._board_health_html(board)
    assert "id=board-health" in html_out and "none yet" in html_out

