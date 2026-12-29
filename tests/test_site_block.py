"""The block-encoding track on the board (issue 381): its pages, frontier, qubit cells, notes and exports."""

import csv
import html
import io
import json
import re
import shutil

import pytest

import build
import frontier
import site_block
import site_charts
import site_data
import site_exports
import site_ledger
import site_pages
import verify

SUITE = verify.load_suite()
BLOCK = {t["id"]: verify.load_task(t["id"])[0] for t in SUITE["tasks"] if t["track"] == "block-encoding"}
H4 = "block-encoding.h4-chain-sto3g-8q-delta1e-2"
# Two of the H4 baselines: one with few qubits, one with a lower alpha x T per use, so the qubit cells differ.
BASELINES = ("baseline-be-h4-chain-8q-pauli-lcu", "baseline-be-h4-chain-8q-df-reflected")


def _text(markup):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", "", markup.replace("<br>", " "))))


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    """A synthetic repository holding two of the track's baselines, verified for real, and the board built from it."""
    root = tmp_path_factory.mktemp("repo")
    for sid in BASELINES:
        shutil.copytree(verify.ROOT / "submissions" / sid, root / "submissions" / sid)
    with pytest.MonkeyPatch.context() as mp:
        mp.setattr(verify, "load_suite", lambda: dict(SUITE, baselines=list(BASELINES)))
        out = tmp_path_factory.mktemp("site")
        board = build.build(out, root=root)
    return out, board


def test_the_baselines_are_ranked_on_alpha_x_t_depth_and_qubits(built):
    _, board = built
    tb = board["tasks"][H4]
    receipts = {e["id"]: e["receipt"] for e in tb["baselines"]}
    assert all(r["passed"] and frontier.objectives(r["resources"]) == frontier.BLOCK_AXES for r in receipts.values())
    # Neither beats the other on every axis, so both are records.
    assert set(tb["frontier"]) == set(BASELINES) and all(e["level"] == "record" for e in tb["baselines"])
    # One cell per count of logical qubits an entry uses, nested.
    qubits = {sid: r["resources"]["logical_qubits"] for sid, r in receipts.items()}
    assert sorted(tb["cells"]) == sorted(set(qubits.values()))
    for k, ids in tb["cells"].items():
        assert set(ids) == {sid for sid, q in qubits.items() if q <= k}, k
    assert board["tasks"]["block-encoding.h8-chain-sto3g-16q-delta1e-2"]["cells"] == {}


def test_the_task_page_shows_the_frontier_with_the_unranked_figures_beside_it(built):
    out, board = built
    page = (out / "tasks" / f"{H4}.html").read_text()
    frontier_table = page.split("<h2 id=frontier>")[1].split("</table>")[0]
    heads = re.findall(r"<th[^>]*>(.*?)</th>", frontier_table)
    names = [_text(h).strip() for h in heads]
    assert names[2:5] == ["\u03b1 \u00d7 T per use", "T-depth", "Logical qubits"]
    assert names[5:9] == ["\u03b1 not ranked", "T per use not ranked", "QPE uses not ranked", "T (meas. eq.) not ranked"]
    assert frontier_table.count("<th class='num unranked'") == 4
    assert "uses of U for QPE to the task's target accuracy" in html.unescape(frontier_table)
    # Each row's figures are the receipt's, in that order.
    for e in board["tasks"][H4]["baselines"]:
        res = e["receipt"]["resources"]
        row = re.search(rf"<tr><td data-label=Entry><a href='[^']*{e['id']}\.html'>.*?</tr>", frontier_table, re.S)[0]
        cells = [_text(c).strip() for c in re.findall(r"<td class='?num[^>]*>(.*?)</td>", row)]
        assert cells[:6] == [f"{res['alpha_x_t']:,.2f}", f"{res['t_depth']:,}", f"{res['logical_qubits']:,}",
                             f"{res['alpha']:.4f}", f"{res['t_per_use']:,}", f"{res['qpe_uses']:,}"], e["id"]
        assert cells[6] == f"{res['t_per_use'] - 4 * res['and_unc_gadgets']:,}", e["id"]
        assert cells[7] == f"{e['receipt']['error']['achieved_error'] / BLOCK[H4]['delta']:.3f}", e["id"]
    text = _text(page)
    assert "certified upper bound" in text and "never ranked" in text and "e\u2212iHt" not in text
    # The budget with fewer qubits has a frontier of its own, so the page shows it.
    fewest = min(e["receipt"]["resources"]["logical_qubits"] for e in board["tasks"][H4]["baselines"])
    assert f"<h3>At most {fewest} logical qubits</h3>" in page and "By qubit budget" in page
    assert "which also counts logical qubits" in page


def test_every_page_of_the_track_carries_the_note_on_measurement(built):
    out, _ = built
    note = _text(site_pages.block_note())
    assert note.startswith("No measurement. Figures here use no measurement: every uncomputation is unitary, so a "
                           "logical AND costs 4 T")
    assert "they are not comparable one for one" in note
    for key in ("gidney2018halving", "vonburg2021quantum", "lee2021even"):
        assert f"references.html#{key}" in site_pages.block_note()
    pages = [out / "tasks" / f"{t}.html" for t in BLOCK] + [out / "entries" / f"{s}.html" for s in BASELINES]
    pages += [out / "index.html", out / "rules.html"]
    for path in pages:
        assert "id=no-measurement" in path.read_text() and note in _text(path.read_text()), path
    rules = (out / "rules.html").read_text()
    assert "<h3 id=block-encoding>" in rules and all(f"tasks/{t}.html" in rules for t in BLOCK)


def test_the_problem_follows_the_task_file():
    for tid, task in BLOCK.items():
        block = site_block.block(task)
        text = _text(block)
        assert f"\u03b4 = {task['delta']} Ha" in text and f"N0 = {task['electrons']} electrons" in text, tid
        assert f"{task['max_qubits']:,} qubits" in text and f"{task['max_operations']:,} operations" in text, tid
        assert f"{task['max_label_bits']} label bits" in text and f"over {task['system_qubits'] // 2} spatial orbitals" in text
        assert ("O\u00b7(N \u2212 N0)" in text) == bool(task["shift"]["one_body"]), tid
        assert ("f(N) = f0 + f1N + f2N2" in text) == bool(task["shift"]["polynomial"]), tid
        assert "SUBMIT.md#entries-for-a-block-encoding-task" in block and "README.md#the-block-encoding-track" in block
    none = site_block.shift_text(dict(BLOCK[H4], shift={"polynomial": False, "one_body": False}))
    assert "allows no shift" in none


def test_titles_are_readable_unique_and_ready_for_femoco():
    titles = [site_pages.task_title(t) for t in BLOCK.values()]
    assert "H\u2084 chain, block encoding, 8 qubits, \u03b4 = 10 mHa" in titles and len(set(titles)) == len(titles)
    femoco = [dict(BLOCK[H4], id=f"block-encoding.femoco-reiher-108q-delta{d}", model="femoco_reiher", system_qubits=108,
                   delta=delta, hamiltonian_source=None) for d, delta in (("1e-2", 0.01), ("8e-4", 0.0008))]
    names = [site_pages.task_title(t) for t in femoco]
    assert names == ["FeMoco, block encoding, 108 qubits, \u03b4 = 10 mHa",
                     "FeMoco, block encoding, 108 qubits, \u03b4 = 0.8 mHa"]
    assert "54 orbitals" in site_block.lead(femoco[0])
    unknown = dict(BLOCK[H4], id="block-encoding.new-model-8q", model="new_model")
    assert site_pages.task_title(unknown) == "new-model-8q" and site_block.lead(unknown) is None


def test_every_figure_of_a_receipt_has_a_label(built):
    _, board = built
    for sid in BASELINES:
        r = board["entries"][sid]["receipt"]
        assert set(r["resources"]) | set(r["error"]) <= set(site_pages.BLOCK_FIELD), sid
    page = site_pages.entry_page(board, BASELINES[0])
    text = _text(page)
    assert "Certified bound" in text and "a proven upper bound" in text and "not ranked" in text
    assert "be_baselines.py --rebuild" in text and "Rechecked in mpmath" in text and "passed, bound" in text


def test_the_exports_carry_the_track_s_figures(built):
    _, board = built
    rows = [r for r in site_exports.leaderboard_rows(board) if r["task_id"] == H4]
    assert {r["submission_id"] for r in rows} == set(BASELINES)
    for r in rows:
        res = board["entries"][r["submission_id"]]["receipt"]["resources"]
        assert all(r[k] == res[k] for k in site_exports.BLOCK_FIELDS) and r["ancillas"] is None
        assert r["delta_target"] == BLOCK[H4]["delta"]
    parsed = list(csv.DictReader(io.StringIO(site_exports.leaderboard_csv(board))))
    assert {"alpha_x_t", "logical_qubits", "qpe_uses", "delta_target"} <= set(parsed[0])
    assert "alpha_x_t" in site_exports.llms_txt(board)
    json.loads(site_exports.leaderboard_json(board))


def test_a_float_figure_reads_well_in_the_ledger_and_the_charts():
    cell = {"value": 36649.63516238042, "best_before": 79267.93195840018, "change": 36649.63516238042 - 79267.93195840018,
            "against": "x"}
    assert site_ledger.axis_text("alpha_x_t", cell) == ("\u03b1 \u00d7 T per use 36,649.6 (\u221242,618.3, \u221253.8%, "
                                                        "against 79,267.9 in x)")
    point = {"id": "x", "x": 36649.63516238042, "y": 2311, "ancillas": 159, "budget": "logical qubits",
             "frontier": True}
    assert site_charts._point_text(point, "a", "b") == ("x: a 36,649.6, b 2,311, 159 logical qubits, on the Pareto "
                                                        "frontier")
    assert site_charts._point_text(dict(point, x=5, ancillas=1, budget="ancillas", frontier=False), "a", "b").endswith(
        "1 ancilla")


def test_qubit_cells_nest_at_the_counts_entries_use():
    def entry(sid, at, depth, qubits):
        return {"submission_id": sid, "passed": True,
                "resources": {"alpha_x_t": at, "t_depth": depth, "logical_qubits": qubits}}
    a, b, c = entry("a", 100.5, 10, 50), entry("b", 50.25, 20, 90), entry("c", 200.0, 30, 90)
    cells = site_data.qubit_cells([a, b, c, {**c, "submission_id": "d", "passed": False}])
    assert {k: [e["submission_id"] for e in v] for k, v in cells.items()} == {50: ["a"], 90: ["b", "a"]}
