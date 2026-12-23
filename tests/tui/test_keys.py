"""Each key does what the key table, and so the help and the manual, says."""
import re

import pytest

from covsight.tui.app import (
    VIEWS, GatesScreen, HelpScreen, PairNotesScreen, PairScreen, SourceScreen, TestpointScreen)
from covsight.tui.keys import KEYS, PLACES, help_sections, key_name
from covsight.tui.script import parse_keys
from tests.pair_data import DATA
from tests.tui.support import PAIRS, drive, lines

CHECKS = {}


def checks(place, action):
    """Mark an async function ``(app, pilot, key)`` as the test of a table entry."""
    def add(fn):
        CHECKS[place, action] = fn
        return fn
    return add


#: place -> the keys that lead there from the Pairs view
PAIR_PLACES = {"pairs": [], "pair": ["enter"], "pair_notes": ["v"]}


def test_every_entry_of_the_table_has_a_check():
    assert {(k.place, k.action) for k in KEYS} == set(CHECKS)
    assert {k.place for k in KEYS} == set(PLACES)


@pytest.mark.parametrize("entry,key", [
    pytest.param(e, k, id="%s-%s" % (e.place, k)) for e in KEYS for k in e.keys])
def test_key(entry, key):
    async def script(app, pilot):
        if entry.place == "filter":
            await pilot.press("slash", "c", "g")
        elif entry.place == "source":
            await pilot.press("enter")
        elif entry.place == "help":
            await pilot.press("question_mark")
        elif entry.place == "testplan":
            app.action_view("testplan")
        elif entry.place == "testpoint":
            app.action_view("testplan")
            await pilot.press("enter")
        elif entry.place == "gates":
            app.action_view("testplan")
            await pilot.press("v")
        elif entry.place in PAIR_PLACES:
            app.action_view("pairs")
            await pilot.press(*PAIR_PLACES[entry.place])
        await CHECKS[entry.place, entry.action](app, pilot, key)
    # Small, so that the list, the source and the help all scroll
    name, pairing = "regress", {}
    if entry.place in ("testplan", "testpoint", "gates"):
        name = "bench"
    elif entry.place in PAIR_PLACES:
        name, pairing = DATA / "uvm.cdb", PAIRS["uvm"]
    drive(name, script, size=(80, 15), source_root=SOURCE, **pairing)


@pytest.fixture(autouse=True, scope="module")
def source_file(tmp_path_factory):
    """A file with the name the database records; its real one is private."""
    global SOURCE
    SOURCE = str(tmp_path_factory.mktemp("src"))
    with open(SOURCE + "/wb_dma_coverage.svh", "w") as fp:
        fp.writelines("// line %d\n" % n for n in range(1, 1001))


SOURCE = None


@checks("everywhere", "quit")
@checks("everywhere", "force_quit")
async def _(app, pilot, key):
    assert app.return_value is None and not app._exit
    await pilot.press(key)
    assert app._exit


@checks("everywhere", "help")
async def _(app, pilot, key):
    await pilot.press(key)
    assert isinstance(app.screen, HelpScreen)


def shows(view):
    async def check(app, pilot, key):
        app.action_view("gaps" if view == "dashboard" else "dashboard")
        await pilot.press("question_mark", key)
        assert app.screen is app.main and app.main.view.id == view
        assert app.focused is app.main.view.table
    checks("everywhere", "view('%s')" % view)(check)


for name in VIEWS:
    shows(name)


def test_enter_in_the_bins_view_shows_where_the_bin_is_declared():
    async def script(app, pilot):
        await pilot.press("enter")
        assert isinstance(app.screen, SourceScreen)
        assert app.screen.bin.endswith("cg_arb.winner_pri.p[0]") and app.screen.places
        await pilot.press("escape")
        assert app.main.view.id == "bins"
    drive("regress", script, view="bins")


def test_the_dashboard_comes_first_and_a_view_keeps_its_place():
    async def script(app, pilot):
        assert app.main.view.id == "dashboard"
        await pilot.press("slash", "enter", "f1")  # keys of other views do nothing here
        assert app.screen is app.main and app.focused is app.main.view.table
        await pilot.press("3", "slash", *"cg_stop", "enter", "down", "1", "3")
        assert app.main.view.match == "cg_stop" and app.main.view.table.cursor == 1
    drive("regress", script, view=None)


@checks("list", "filter")
async def _(app, pilot, key):
    await pilot.press(key, *"cg_arb")
    assert app.main.view.match == "cg_arb"
    assert [b["covergroup"].split("::")[-1] for b in app.main.view.items] == ["cg_arb"]


@checks("list", "clear_filter")
async def _(app, pilot, key):
    total = len(app.main.view.items)
    await pilot.press("slash", *"cg_arb", "enter")
    assert len(app.main.view.items) < total
    await pilot.press(key)
    assert len(app.main.view.items) == total and app.main.view.match is None


async def _in_tree(app, pilot):
    """The hierarchy with its root open and the cursor on it."""
    app.action_view("hierarchy")
    await pilot.pause()
    view = app.main.view
    assert view.table.cursor == 0 and view.table.rows[0][-1].startswith("▾ ")
    return view, len(view.items)


@checks("tree", "expand")
async def _(app, pilot, key):
    view, before = await _in_tree(app, pilot)
    await pilot.press(key)  # it is open: to its first child
    assert view.table.cursor == 1 and len(view.items) == before
    group = view.selected
    await pilot.press(key)
    assert view.selected.path == group.path and view.table.cursor == 1
    assert len(view.items) == before + len(group.node["children"])
    assert [i.node for i in view.items[2:2 + len(group.node["children"])]] == group.node["children"]
    await pilot.press(key)
    assert view.selected.node is group.node["children"][0]
    # Nothing is in a coverpoint; pyucis failed here
    rows = list(view.table.rows)
    await pilot.press(key, key)
    assert view.table.cursor == 2 and view.table.rows == rows and not app._exit


@checks("tree", "collapse")
async def _(app, pilot, key):
    view, before = await _in_tree(app, pilot)
    await pilot.press("down", "down", "right", "right", "down")
    assert view.selected.path == (0, 1, 1)
    await pilot.press(key)
    assert view.selected.path == (0, 1) and len(view.items) > before
    await pilot.press(key)
    assert view.selected.path == (0, 1) and len(view.items) == before
    await pilot.press(key)
    assert view.selected.path == (0,) and len(view.items) == before
    await pilot.press(key)
    assert len(view.items) == 1 and view.table.rows[0][-1].startswith("▸ ")
    await pilot.press(key)
    assert len(view.items) == 1


@checks("tree", "toggle")
async def _(app, pilot, key):
    view, before = await _in_tree(app, pilot)
    await pilot.press(key)
    assert len(view.items) == 1
    await pilot.press(key)
    assert len(view.items) == before


def test_the_tree_keeps_what_was_open_over_a_filter():
    async def script(app, pilot):
        view = app.main.view
        await pilot.press("down", "right")
        before = list(view.table.rows)
        await pilot.press("slash", *"winner_pri", "enter")
        assert [i.node["name"] for i in view.items][-1] == "winner_pri"
        await pilot.press("left")  # closes the root
        assert len(view.items) == 1
        await pilot.press("escape")
        assert view.table.rows == before
    drive("regress", script, view="hierarchy")


def test_a_second_click_opens_a_scope():
    async def script(app, pilot):
        before = len(app.main.view.items)
        await pilot.click("#hierarchy RowTable", offset=(10, 3))
        assert app.main.view.table.cursor == 2 and len(app.main.view.items) == before
        await pilot.click("#hierarchy RowTable", offset=(10, 3))
        assert app.main.view.table.cursor == 2 and len(app.main.view.items) > before
    drive("regress", script, view="hierarchy")


@checks("bins", "open")
async def _(app, pilot, key):
    b = app.main.view.selected
    place, = app.main.view.data.places(b["covergroup"], b["coverpoint"])
    await pilot.press(key)
    assert isinstance(app.screen, SourceScreen)
    text = "\n".join(lines(app))
    assert "%s:%d" % place in text.replace("\n", "")
    # The scrollbar may follow the text
    assert any(
        line.split()[:4] == [str(place.line), "//", "line", str(place.line)] for line in lines(app))


@checks("testplan", "next_state")
async def _(app, pilot, key):
    await pilot.press(key)
    assert {t["status"] for t in app.main.view.items} == {"deferred"}


@checks("testplan", "next_stage")
async def _(app, pilot, key):
    await pilot.press(key)
    assert {t["stage"] for t in app.main.view.items} == {"V1"}


@checks("testplan", "open")
async def _(app, pilot, key):
    await pilot.press("down", key)
    assert isinstance(app.screen, TestpointScreen)
    assert app.screen.testpoint is app.main.view.items[1]


@checks("testplan", "gates")
async def _(app, pilot, key):
    await pilot.press(key)
    assert isinstance(app.screen, GatesScreen)
    assert "1 of 3 gates passed" in "\n".join(lines(app))


@checks("gates", "close")
async def _(app, pilot, key):
    assert isinstance(app.screen, GatesScreen)
    await pilot.press(key)
    assert app.screen is app.main and app.main.view.id == "testplan"


@checks("gates", "open")
async def _(app, pilot, key):
    gates = app.screen
    await pilot.press(key)  # a gate itself has nothing to open
    assert app.screen is gates
    await pilot.press("down", "down", key)
    assert isinstance(app.screen, TestpointScreen)
    assert app.screen.testpoint["name"] == "PAUSE-1"


@checks("testpoint", "close")
async def _(app, pilot, key):
    assert isinstance(app.screen, TestpointScreen)
    await pilot.press(key)
    assert app.screen is app.main and app.main.view.id == "testplan"


@checks("testpoint", "go")
async def _(app, pilot, key):
    test = app.screen.selected
    assert test["kind"] == "test"
    await pilot.press(key)
    assert app.screen is app.main and app.main.view.id == "tests"
    assert app.main.view.selected["name"] == test["runs"][0]


async def open_testpoint(app, pilot, name):
    app.action_view("testplan")
    view = app.main.view
    view.table.move_to([t["name"] for t in view.items].index(name))
    await pilot.press("enter")
    return app.screen


def test_a_testpoint_goes_to_its_bins_and_tests_and_back():
    async def script(app, pilot):
        for kind, view in (("bin", "bins"), ("must-fail", "tests")):
            screen = await open_testpoint(app, pilot, "STOP-2")
            row = [i["kind"] for i in screen.items].index(kind)
            item = screen.items[row]
            screen.query_one("RowTable").move_to(row)
            await pilot.press("enter")
            assert app.screen is app.main and app.main.view.id == view
            shown = app.main.view.selected
            if kind == "bin":
                assert "%s.%s.%s" % (shown["covergroup"].split("::")[-1], shown["coverpoint"],
                                     shown["bin"]) == item["name"]
            else:
                assert [shown["name"]] == item["runs"]
            # The screen says why the list is short
            assert "filter shows 1" in "\n".join(lines(app))
            await pilot.press("8")
            assert app.main.view.selected["name"] == "STOP-2"
    drive("bench", script)


def test_a_second_click_opens_a_testpoint_and_goes_to_its_test():
    async def script(app, pilot):
        await pilot.click("#testplan RowTable", offset=(10, 2))
        assert app.screen is app.main and app.main.view.table.cursor == 1
        await pilot.click("#testplan RowTable", offset=(10, 2))
        assert isinstance(app.screen, TestpointScreen)
        await pilot.click("TestpointScreen RowTable", offset=(10, 1))
        assert app.screen is app.main and app.main.view.id == "tests"
    drive("bench", script, view="testplan")


@pytest.mark.parametrize("keys,left", [([], ""), (["s"], ""), (["t"], ""),
                                       (["slash", *"RF-", "enter"], ""),
                                       (["slash", *"pause", "enter"], "pause")])
def test_a_testpoint_opened_from_a_gate_is_selected_in_the_testplan(keys, left):
    async def script(app, pilot):
        view = app.main.view
        await pilot.press(*keys, "v", "down", "down", "enter", "escape")
        assert isinstance(app.screen, GatesScreen)  # for the next one
        assert app.screen.selected["testpoint"]["name"] == "PAUSE-1"
        await pilot.press("escape")
        assert app.screen is app.main and view.selected["name"] == "PAUSE-1"
        # Only a filter that hides the testpoint is removed
        assert view.query_one("FilterInput").value == left and (view.match or "") == left
        assert view.state is None and view.stage is None
        assert len(view.items) == (3 if left else 122)
    drive("bench", script, view="testplan")


@checks("pairs", "open")
async def _(app, pilot, key):
    await pilot.press("down", key)
    assert isinstance(app.screen, PairScreen)
    assert app.screen.pair is app.main.view.items[1]


@checks("pairs", "notes")
async def _(app, pilot, key):
    await pilot.press(key)
    assert isinstance(app.screen, PairNotesScreen)
    assert "26 covergroups of A have no partner" in "\n".join(lines(app))


@checks("pair", "next_state")
async def _(app, pilot, key):
    everything = app.screen.items
    seen = []
    for state in ("only_a", "only_b", "both"):  # the others have no bins here
        await pilot.press(key)
        assert {s for s, _ in app.screen.items} == {state}
        seen += app.screen.items
    assert seen == everything
    await pilot.press(key)
    assert app.screen.items == everything


@checks("pair", "close")
@checks("pair_notes", "close")
async def _(app, pilot, key):
    assert isinstance(app.screen, (PairScreen, PairNotesScreen))
    await pilot.press(key)
    assert app.screen is app.main and app.main.view.id == "pairs"


def test_a_second_click_opens_a_pair():
    async def script(app, pilot):
        await pilot.click(app.main.view.table, offset=(2, 2))
        assert app.screen is app.main and app.main.view.table.cursor == 1
        await pilot.click(app.main.view.table, offset=(2, 2))
        assert isinstance(app.screen, PairScreen)
    drive(DATA / "random.cdb", script, view="pairs", **PAIRS["random"])


def test_without_a_pair_its_keys_open_nothing():
    async def script(app, pilot):
        await pilot.press("9", "enter", "v")
        assert app.screen is app.main and app.main.view.id == "pairs"
    drive("regress", script)


@checks("filter", "accept")
async def _(app, pilot, key):
    await pilot.press(key, "down")
    assert app.main.view.match == "cg" and app.main.view.table.cursor == 1


@checks("filter", "cancel")
async def _(app, pilot, key):
    await pilot.press(key, "down")
    assert app.main.view.match is None and app.main.view.table.cursor == 1


@checks("source", "close")
@checks("help", "close")
async def _(app, pilot, key):
    assert app.screen is not app.main
    await pilot.press(key)
    assert app.screen is app.main


@checks("source", "next_place")
async def _(app, pilot, key):
    # No test database declares a bin in two places, so give the window two.
    app.screen.places = app.screen.places + [app.screen.places[0]._replace(line=7)]
    await pilot.press(key)
    assert app.screen.query_one("RowTable").cursor == 6
    await pilot.press(key)
    assert app.screen.query_one("RowTable").cursor != 6


def moves(action, start, expect):
    async def check(app, pilot, key):
        table = app.main.view.table if app.screen is app.main else app.screen.query_one("RowTable")
        assert len(table.rows) > 50 and table.page > 2
        table.move_to(start(table))
        await pilot.press(key)
        assert table.cursor == expect(table)
        text = "\n".join(lines(app))
        assert table.rows[table.cursor][-1][-12:] in text  # the cursor is on screen
    for place in ("list", "source"):
        checks(place, action)(check)


moves("cursor_down", lambda t: 20, lambda t: 21)
moves("cursor_up", lambda t: 20, lambda t: 19)
moves("page_down", lambda t: 20, lambda t: 20 + t.page)
moves("page_up", lambda t: 20, lambda t: 20 - t.page)
moves("first", lambda t: 20, lambda t: 0)
moves("last", lambda t: 20, lambda t: len(t.rows) - 1)


def without_scrollbar(app):
    return [line[:78].rstrip() for line in lines(app)]


@checks("help", "scroll_down")
async def _(app, pilot, key):
    before = without_scrollbar(app)
    await pilot.press(key)
    assert without_scrollbar(app)[1:-2] == before[2:-1]


@checks("help", "scroll_up")
async def _(app, pilot, key):
    before = without_scrollbar(app)
    await pilot.press("down")
    assert without_scrollbar(app) != before
    await pilot.press(key)
    assert without_scrollbar(app) == before


def test_help_shows_the_whole_table():
    async def script(app, pilot):
        await pilot.press("question_mark")
        text = "\n".join(lines(app))
        for title, keys in help_sections():
            assert title in text
            for names, what in keys:
                assert re.search(re.escape(names) + " +" + re.escape(what), text)
    drive("empty", script, size=(80, 80))


def test_letters_typed_in_the_filter_do_not_act_as_keys():
    async def script(app, pilot):
        await pilot.press("slash", *"q?3")
        assert app.main.view.match == "q?3" and app.screen is app.main
        await pilot.press("escape", "q")
        assert app._exit
    drive("regress", script)


def test_enter_and_click_open_nothing_in_the_tests_view():
    async def script(app, pilot):
        assert "Source" not in lines(app)[-1] and "Filter" in lines(app)[-1]
        await pilot.press("enter", "down", "enter")
        await pilot.click("#tests RowTable", offset=(10, 2))
        assert app.screen is app.main and app.main.view.table.cursor == 1
        await pilot.press("3")
        assert "Source" in lines(app)[-1]
    drive("regress", script, view="tests")


def test_bin_without_a_position_says_so():
    async def script(app, pilot):
        await pilot.press("enter")
        assert "does not record where" in "\n".join(lines(app))
    drive("uvm", script)


def test_missing_source_file_names_the_option():
    async def script(app, pilot):
        await pilot.press("enter")
        assert "--source-root" in "\n".join(lines(app))
    drive("regress", script)


def test_click_selects_and_a_second_click_opens():
    async def script(app, pilot):
        await pilot.click("#gaps RowTable", offset=(10, 4))
        assert app.main.view.table.cursor == 3
        await pilot.click("#gaps RowTable", offset=(10, 4))
        assert isinstance(app.screen, SourceScreen)
    drive("regress", script)


@pytest.mark.parametrize("script,keys", [
    ("3 / cg_stop enter", ["3", "/", *"cg_stop", "enter"]),
    ("/ text:down escape", ["/", *"down", "escape"]),
    ("ctrl+c G", ["ctrl+c", "G"]),
    ("", []),
])
def test_parse_keys(script, keys):
    assert parse_keys(script) == keys


def test_parse_keys_refuses_an_unknown_combination():
    with pytest.raises(ValueError, match="ctrl.nope"):
        parse_keys("ctrl+nope")


def test_key_names_are_readable():
    assert not [k for e in KEYS for k in e.keys if "_" in key_name(k)]
