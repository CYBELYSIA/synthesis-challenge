"""Who leads each task: the handle of the best submitted entry on its first ranked axis, on the home page's cards, at
the top of the task page, per scored size on a family page and in leaderboard.json."""

import json
import re

import site_exports
import site_pages
from site_data import frontier
from test_site import SMOKE, built, smoke_circuit  # noqa: F401  fixtures
from test_site_progress import _entry, _task

H4 = "block-encoding.h4-chain-sto3g-8q-delta1e-2"


def _by(entry, *authors):
    return {**entry, "envelope": {"authors": list(authors)}}


def _card(home, tid):
    return re.search(r"<div class=taskcard>(?:(?!<div class=taskcard>).)*?<code>" + re.escape(tid) + r"</code>.*?</dl>",
                     home, re.S).group(0)


def test_the_leader_is_the_lowest_t_count_and_the_first_merged_on_a_tie(built):  # noqa: F811
    base = _entry("base", (100, 10, 0), baseline=True)  # a baseline below every entry leads nothing
    subs = [_by(_entry("first", (500, 90, 0), merge_index=0), "@early"),
            _by(_entry("deeper", (400, 80, 2), merge_index=1), "@tied-first"),
            _by(_entry("tie", (400, 20, 0), merge_index=2), "@tied-later"),  # same T-count, better depth: still later
            _by(_entry("bad", (1, 1, 0), merge_index=3), "@invalid")]
    subs[3]["receipt"] = {**subs[3]["receipt"], "passed": False}
    board = _task(built, [base], subs)
    tb = board["tasks"][SMOKE]
    assert site_pages.lead_axis(tb) == "t_count" and site_pages.leader(tb)["id"] == "deeper"
    # Merge order decides even where the list is not in it.
    shuffled = {**tb, "submissions": [subs[2], subs[1], subs[0]]}
    assert site_pages.leader(shuffled)["id"] == "deeper"
    home = site_pages.home_page(board)
    card = _card(home, SMOKE)
    assert "Leader: <a href=\"https://github.com/tied-first\">@tied-first</a></p>" in card and "openchip" not in card
    strip = site_pages.task_page(board, SMOKE).split("<section class=figstrip")[1].split("</section>")[0]
    assert ("<b>Leader:</b> <a href=\"https://github.com/tied-first\">@tied-first</a></span>, with "
            "<a href='../entries/deeper.html'>deeper</a> at T-count 400") in strip
    # The export says the same.
    lead = [x for x in json.loads(site_exports.leaderboard_json(board))["leaders"] if x["task_id"] == SMOKE]
    assert lead == [{"task_id": SMOKE, "family_id": None, "size": None, "axis": "t_count", "submission_id": "deeper",
                     "authors": ["@tied-first"], "value": 400}]


def test_a_task_with_only_baselines_shows_the_chip_and_no_leader(built):  # noqa: F811
    board = _task(built, [_entry("base", (100, 10, 0), baseline=True)], [])
    board["tasks"][SMOKE]["frontier"] = ["base"]  # the baseline holds the frontier
    tb = board["tasks"][SMOKE]
    assert site_pages.leader(tb) is None
    card = _card(site_pages.home_page(board), SMOKE)
    assert site_pages.OPEN_CHIP in card and "Leader" not in card
    page = site_pages.task_page(board, SMOKE)
    strip = page.split("<section class=figstrip")[1].split("</section>")[0]
    assert site_pages.OPEN_CHIP in strip and "Leader" not in strip
    assert json.loads(site_exports.leaderboard_json(board))["leaders"] == [
        {"task_id": SMOKE, "family_id": None, "size": None, "axis": "t_count", "submission_id": None, "authors": [],
         "value": None}]
    # The smoke test is not ranked: no leader and no line, whoever submits.
    smoke = _task(built, [], [_by(_entry("one", (5, 5, 0)), "@x")], role="smoke")
    assert "Leader" not in _card(site_pages.home_page(smoke), SMOKE)
    assert site_exports.leaders(smoke) == []


def test_a_block_encoding_task_is_led_on_alpha_x_t(built):  # noqa: F811
    _, board = built
    tb = board["tasks"][H4]

    def be(sid, alpha_x_t, t_count, i):
        return {"id": sid, "baseline": False, "level": "valid", "merge_index": i, "task_id": H4, "family_id": None,
                "envelope": {"authors": [f"@{sid}"]}, "board_advancing": False,
                "receipt": {"passed": True, "resources": {"alpha_x_t": alpha_x_t, "t_count": t_count, "t_depth": 50,
                                                          "logical_qubits": 12}}}
    subs = [be("fewer-t", 900.5, 10, 0), be("lower-alpha", 450.25, 400, 1)]
    tb = {**tb, "submissions": subs, "frontier": [e["id"] for e in subs]}
    board = {**board, "tasks": {**board["tasks"], H4: tb}, "entries": {**board["entries"], **{e["id"]: e for e in subs}}}
    assert site_pages.lead_axis(tb) == frontier.BLOCK_AXES[0] == "alpha_x_t"
    assert site_pages.leader(tb)["id"] == "lower-alpha"
    page = site_pages.task_page(board, H4)
    strip = page.split("<section class=figstrip aria-label='Leader'>")[1].split("</section>")[0]
    assert "@lower-alpha</a></span>, with <a href='../entries/lower-alpha.html'>lower-alpha</a> at alpha x T per use" in strip
    assert "450.25" in strip and page.index("figstrip") < page.index("id=problem")
    assert "@lower-alpha" in _card(site_pages.home_page(board), H4)


def test_every_author_of_the_leader_is_named(built):  # noqa: F811
    board = _task(built, [_entry("base", (1000, 10, 0), baseline=True)],
                  [_by(_entry("pair", (800, 90, 0)), "@MathysRennela", "@someone-else")])
    card = _card(site_pages.home_page(board), SMOKE)
    # A maintainer leads like anyone else.
    assert ("Leader: <a href=\"https://github.com/MathysRennela\">@MathysRennela</a> and "
            "<a href=\"https://github.com/someone-else\">@someone-else</a></p>") in card
    assert site_exports.leaders(board)[0]["authors"] == ["@MathysRennela", "@someone-else"]


def test_a_family_names_its_leader_at_each_scored_size(built):  # noqa: F811
    _, board = built
    fid, fb = next(iter(board["families"].items()))
    counts = {m["size"]: m["scored"] for m in fb["family"]["members"]}
    scored = sorted(n for n in counts if counts[n])
    small, top = scored[0], scored[-1]
    assert small != top

    def at(big, little):
        return {n: (big if n == top else little, 5, 0) for n in counts}
    subs = [_by(_entry("leads-big", at(100, 900), scored=counts), "@big"),
            _by(_entry("leads-small", at(200, 300), scored=counts, merge_index=1), "@small")]
    fb = {**fb, "family": {**fb["family"], "status": "open"}, "submissions": subs, "frontier": ["leads-big", "leads-small"],
          "baselines": [_entry("fam-base", at(1000, 1000), baseline=True, scored=counts)]}
    board = {**board, "tasks": {}, "families": {fid: fb}, "entries": {e["id"]: e for e in fb["baselines"] + subs},
             "merged_order": []}  # the synthetic receipts have no members for "Recently added"
    assert site_pages.leader(fb, top)["id"] == "leads-big" and site_pages.leader(fb, small)["id"] == "leads-small"
    page = site_pages.family_page(board, fid)
    members = page.split("<h3>Members</h3>")[1].split("</table>")[0]
    for m in fb["family"]["members"]:
        row = re.search(r"<tr><td data-label=Member>" + re.escape(m["label"]) + r"</td>.*?</tr>", members).group(0)
        want = "-" if not m["scored"] else "@big" if m["size"] == top else "@small" if m["size"] == small else "@"
        assert want in row.split("data-label=Leader>")[1].split("</td>")[0], (m["label"], row)
    card = _card(site_pages.home_page(board), fid)
    assert f"Leader at {top} qubits: <a href=\"https://github.com/big\">@big</a>" in card
    assert [(x["size"], x["submission_id"]) for x in site_exports.leaders(board)] == [
        (n, site_pages.leader(fb, n)["id"]) for n in scored]
    # With only its baselines, the chip shows once and there is no leader column.
    empty = {**fb, "submissions": [], "frontier": []}
    members = site_pages.family_page({**board, "families": {fid: empty}}, fid).split("<h3>Members</h3>")[1].split("</table>")[0]
    assert members.count(site_pages.OPEN_CHIP) == 1 and "Leader" not in members
    assert site_pages.OPEN_CHIP in _card(site_pages.home_page({**board, "families": {fid: empty}}), fid)
