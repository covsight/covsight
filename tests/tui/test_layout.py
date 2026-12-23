"""What must be readable on every screen, whatever the pictures show."""
import pytest

from covsight.analysis import words
from covsight.core.ncdb.testplan_yaml import load_testplan
from covsight.tui.app import VIEWS, GatesScreen, TestpointScreen, _by_covergroup
from covsight.tui.database import Database, Place
from covsight.tui.keys import view_keys
from covsight.tui.text import bar, fit_branch, fold
from tests.pair_data import DATA
from tests.tui.support import DATABASES, PAIRS, PLAN, drive, lines

WIDTHS = [(80, 24), (130, 40), (60, 15), (40, 12)]


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("name", ["regress", "long_names", "uvm"])
def test_numbers_are_never_squeezed(name, size):
    """pyucis showed `…` for the coverage column at 80x24."""
    async def script(app, pilot):
        view, screen = app.main.view, lines(app)
        head = next(i for i, l in enumerate(screen) if "Hits  Goal" in l)
        shown = screen[head + 1:head + 1 + min(view.table.page, len(view.items))]
        assert shown
        for item, line in zip(view.items, shown):
            assert line.split()[:2] == [str(item["count"]), str(item["at_least"])]
            assert item["bin"][-8:] in line  # and the bin can be told apart
    drive(name, script, size=size)


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("keys", [[], ["slash"], ["enter"], ["question_mark"]],
                         ids=["list", "filter", "source", "help"])
@pytest.mark.parametrize("name", ["regress", "long_names"])
def test_quit_hint_is_on_the_bottom_line(name, keys, size):
    """pyucis cut off its quit hint at 80x24."""
    async def script(app, pilot):
        await pilot.press(*keys)
        bottom = lines(app)[size[1] - 1]
        assert ("Ctrl+C Quit" if keys == ["slash"] else "q Quit") in bottom
    drive(name, script, size=size)


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
def test_dashboard_numbers_are_never_squeezed(size):
    async def script(app, pilot):
        for i, row in enumerate(app.main.view.table.rows):
            line = next(l for l in lines(app) if row[3][:10] in l and row[0] in l)
            numbers = [c for c in row[:3] if c]  # a mean has no counts
            assert line.split()[:len(numbers)] == numbers
            assert size[0] < 60 or "░" in line
            await pilot.press("down")
    drive("pss1", script, size=size, view="dashboard")


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("name", ["regress", "long_names", "uvm", "pss1"])
def test_a_tests_status_and_seed_are_never_squeezed(name, size):
    async def script(app, pilot):
        view, screen = app.main.view, lines(app)
        head = next(i for i, l in enumerate(screen) if l.split()[:2] == ["Status", "Seed"])
        shown = screen[head + 1:head + 1 + min(view.table.page, len(view.items))]
        assert shown
        for row, line in zip(view.table.rows, shown):
            assert line.split()[:3] == list(row[:3])
            assert row[3][-8:] in line
    drive(name, script, size=size, view="tests")


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("name", ["regress", "long_names", "pss1", "deep"])
def test_the_trees_numbers_are_never_squeezed(name, size, monkeypatch):
    if name == "deep":  # deeper than any test database, and a scope without bins
        node = {"name": "empty_leaf_scope", "type": "instance", "depth": 30}
        for n in reversed(range(30)):
            node = {"name": "u_level_%d" % n, "type": "instance", "depth": n, "covered": 1,
                    "total": 123456, "coverage": 0.0, "children": [node], "child_count": 1}
        query = Database.query
        monkeypatch.setattr(Database, "query", lambda self, q, match=None, flags=(): {
            "hierarchy": [node], "summary": {"total_scopes": 31}}
            if q == "hierarchy" else query(self, q, match, flags))

    async def script(app, pilot):
        view = app.main.view
        await pilot.press(*["right"] * (61 if name == "deep" else 5))
        assert view.selected.path == (0,) * {"deep": 31, "pss1": 2}.get(name, 3)
        screen, top = lines(app), view.table.scroll_offset.y
        head = next(i for i, l in enumerate(screen) if l.split()[:1] == ["Coverage"])
        shown = view.table.rows[top:top + view.table.page]
        assert shown
        for row, line in zip(shown, screen[head + 1:]):
            assert line.split()[:4] == [*row[:3], row[3].split()[0]]  # with the mark
            assert row[3][-5:] in line
    drive("regress" if name == "deep" else name, script, size=size, view="hierarchy")


@pytest.mark.parametrize("text,width,expect", [
    ("  ▸ abc", 9, "  ▸ abc  "), ("  ▸ abcdef", 8, "  ▸ …def"), ("        · abc", 7, "  · abc"), ("        · abcd", 7, "  · …cd"),
    ("▾ abc", 2, "▾ "), ("▾ abc", 3, "▾ …"), ("▾ abc", 1, "…"), ("    · abc", 0, ""), ("· a", -3, "")])
def test_fit_branch(text, width, expect):
    assert fit_branch(text, width) == expect


@pytest.mark.parametrize("test,expect", [
    ({"status": 2, "passed": False, "date": 0, "simtime": 1234567.5, "timeunit": "ns"},
     "WARNING (counted as failed), 1970-01-01 00:00:00 UTC, simulated 1234567.5 ns\na.cdb"),
    ({"status": 1, "passed": True, "simtime": -1.0, "tool": "sim"}, "OK, sim\na.cdb"),
    ({"status": 9, "passed": False, "simtime": 5}, "9 (counted as failed), simulated 5\na.cdb"),
    ({"status": 1, "passed": False, "skipped": True, "tool": "pssc"},
     "SKIPPED (did not run), pssc\na.cdb"),
])
def test_the_pane_of_a_test(test, expect):
    assert VIEWS["tests"].detail(None, {"name": "t", "physical_name": "a.cdb",
                                         "skipped": False, **test}) == expect


@pytest.mark.parametrize("date,expect", [
    (1797954093, "2026-12-22 15:41:33 UTC"), ("20261208153305", "2026-12-08 15:33:05"),
    ("20261399000000", "20261399000000"), ("8 Dec 2026", "8 Dec 2026"),
    (10 ** 18, "1" + "0" * 18), (None, "-")])
def test_date_text(date, expect):
    assert words.date_text(date) == expect


@pytest.mark.parametrize("view", VIEWS)
@pytest.mark.parametrize("name", DATABASES)
def test_command_is_shown_whole_at_80x24(name, view):
    async def script(app, pilot):
        old = "pss1.cdb " if view == "diff" else ""
        other = " targeted.cdb" if view == "pairs" else ""
        assert "$ covsight %s %s %s%s.cdb%s" % (
            "testplan" if view == "testplan" else "show", VIEWS[view].query_name, old, name,
            other) in "\n".join(lines(app))
    drive(name, script, view=view, baseline="pss1", pair=DATA / "targeted.cdb")


def test_the_title_line_names_the_database_and_every_view_at_80x24():
    async def script(app, pilot):
        paired = app.main.data.pair is not None
        for name, view in VIEWS.items():
            app.action_view(name)
            await pilot.pause()
            assert lines(app)[0].startswith(" %s: regress.cdb " % view.title)
            # Without --pair, Pairs has nothing to show; with it, not every name fits
            assert lines(app)[0].endswith(" ".join(
                k.keys[0] if paired and k.action != "view('%s')" % name else "%s %s" % (k.keys[0], k.hint)
                for k in view_keys() if paired or k.hint != "Pairs"))
    assert len(view_keys()) == len(VIEWS)
    drive("regress", script)
    drive("regress", script, pair=DATA / "targeted.cdb")


@pytest.mark.parametrize("size", [(60, 15), (40, 12)])
def test_a_narrow_title_line_keeps_the_name(size):
    async def script(app, pilot):
        assert lines(app)[0].rstrip() == " Gaps: regress.cdb"
    drive("regress", script, size=size)


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("name", ["runs", "regress", "long_names", "uvm_and_pss"])
def test_the_runs_of_a_bin_are_never_squeezed(name, size):
    async def script(app, pilot):
        view, screen = app.main.view, lines(app)
        head = next(i for i, l in enumerate(screen) if l.split() == ["Hits", "Goal", "Runs", "Bin"])
        shown = screen[head + 1:head + 1 + min(view.table.page, len(view.items))]
        assert shown
        for item, row, line in zip(view.items, view.table.rows, shown):
            assert line.split()[:3] == list(row[:3])
            assert item["bin"][-8:] in line
        # and the pane has room for the run with most hits
        best = view.items[0]["tests"][:1]
        assert all(any(l.split()[:2] == [str(t["hits"]), t["name"]] for l in screen) for t in best)
    drive(name, script, size=size, view="bins")


def _run(name, hits, **more):
    return {"name": name, "hits": hits, **more}


@pytest.mark.parametrize("item,runs,expect", [
    ({"count": 0, "tests": []}, "0", "No run hit this bin"),
    ({"count": 4, "tests": [], "hits_without_run": 4}, "?", "import them again"),
    ({"count": 12, "tests": [_run("a", 10, seed="7"), _run("b", 2)]}, "2",
     "10  a (seed 7)\n 2  b"),
    ({"count": 14, "tests": [_run("a", 2)], "hits_without_run": 12}, "1+",
     " 2  a\n12  not known from which run"),
    ({"count": 5, "tests": [_run("r", 1)] * 5}, "5", "\n".join(["1  r"] * 5)),
    ({"count": 6, "tests": [_run("r", 1)] * 6}, "6",
     "\n".join(["1  r"] * 5 + ["and 1 more run"])),
])
def test_the_runs_of_a_bin(item, runs, expect):
    view = VIEWS["bins"](None)
    view.note = "import them again"
    assert view.detail({"waiver": "", **item}) == expect
    assert view.cells({"covergroup": "g", "coverpoint": "p", "bin": "b", "at_least": 1,
                       **item})[2] == runs


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("name", ["runs", "pss1", "uvm_and_pss"])
def test_the_growth_is_never_squeezed(name, size):
    async def script(app, pilot):
        view, screen = app.main.view, lines(app)
        head = next(i for i, l in enumerate(screen)
                    if l.split() == ["Added", "Covered", "Growth", "Run"])
        shown = screen[head + 1:head + 1 + min(view.table.page, len(view.items))]
        assert shown
        full = 0
        for item, line in zip(view.items, shown):
            added, covered, bar, run = line.split()[:4]
            assert (added, covered) == (str(item["bins_added"]), str(item["covered_bins"]))
            assert set(bar) == set("█░") and len(bar) >= 6
            assert bar.count("█") >= full  # coverage never shrinks
            full = bar.count("█")
            assert run[-4:] == item["name"][-4:]
        assert "%d of %d" % (view.items[0]["covered_bins"], view.total) in "".join(screen)
    drive(name, script, size=size, view="growth")


@pytest.mark.parametrize("total,note,run,expect", [
    (8, "", {"bins_hit": 1, "bins_added": 0, "covered_bins": 4, "passed": True},
     "Hit 1 bin, added 0: 4 of 8 covered so far (50.00%)"),
    (8, "import again", {"bins_hit": 3, "bins_added": 2, "covered_bins": 8, "passed": False,
                         "seed": "7"},
     "Hit 3 bins (seed 7), added 2: 8 of 8 covered so far (100.00%); the run failed\nimport again"),
    (8, "", {"bins_hit": 1, "bins_added": 0, "covered_bins": 4, "passed": False,
             "skipped": True},
     "Hit 1 bin, added 0: 4 of 8 covered so far (50.00%); the test was skipped"),
    (0, "", {"bins_hit": 0, "bins_added": 0, "covered_bins": 0, "passed": True},
     "Hit 0 bins, added 0: 0 of 0 covered so far (0.00%)"),
])
def test_what_a_run_added(total, note, run, expect):
    view = VIEWS["growth"](None)
    view.total, view.note = total, note
    assert view.detail({"skipped": False, **run}) == expect


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("old,new", [("pss1", "pss2"), ("long_names", "uvm")])
def test_the_changes_are_never_squeezed(old, new, size):
    async def script(app, pilot):
        table, screen = app.main.view.table, lines(app)
        head = next(i for i, l in enumerate(screen)
                    if l.split() == ["Before", "After", "Change", "Covergroup"])
        shown = screen[head + 1:head + 1 + min(table.page, len(table.rows))]
        assert shown
        for row, line in zip(table.rows, shown):
            assert line.split()[:3] == list(row[:3])
            assert row[3][-4:] in line
    drive(new, script, size=size, view="diff", baseline=old)


@pytest.mark.parametrize("status,bins,expect", [
    ("unchanged", {}, "No bin was gained or lost"),
    ("removed", {}, "Only in the baseline"),
    ("added", {"New bins": ["p.a", "p.b"]}, "Not in the baseline\nNew bins (2): p.a, p.b"),
    ("modified", {"No longer covered": ["p.%d" % i for i in range(22)], "Newly covered": ["q.a"]},
     "No longer covered (22): " + ", ".join("p.%d" % i for i in range(20)) + ", and 2 more\n"
     "Newly covered (1): q.a"),
])
def test_the_bins_that_changed(status, bins, expect):
    view = VIEWS["diff"](None)
    view.bins = {title: {"i.cg": names, "cg": ["other"]} for title, names in bins.items()}
    assert view.detail({"instance": "i", "covergroup": "cg", "status": status}) == expect


def test_a_changed_bin_goes_to_the_longest_covergroup_name():
    assert _by_covergroup(["a.p.x", "a.b.p.x", "a.b.p.1.5"], {"a", "a.b"}) == {
        "a": ["p.x"], "a.b": ["p.x", "p.1.5"]}


def test_the_diff_without_a_baseline_says_how_to_give_one():
    async def script(app, pilot):
        for keys in ([], ["slash", "x", "enter"], ["down", "escape"]):
            await pilot.press(*keys)
            assert "start the viewer with --baseline" in "\n".join(lines(app))
    drive("pss2", script, view="diff")


def test_the_pairs_view_without_a_pair_says_how_to_give_one():
    async def script(app, pilot):
        for keys in ([], ["v"], ["slash", "x", "enter"], ["down", "escape"]):
            await pilot.press(*keys)
            text = "".join(lines(app))
            assert "No second database to compare with" in text and "with --pair" in text
    drive("regress", script, view="pairs")


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("a", PAIRS)
def test_the_pairs_are_never_squeezed(a, size):
    """Counts without room are left out, never cut; the pane has them on a full screen."""
    async def script(app, pilot):
        view = app.main.view
        for keys in ([], ["slash", "c", "g", "enter"]):
            await pilot.press(*keys)
            for i, r in enumerate(view.items):
                view.table.move_to(i)
                await pilot.pause()
                want = [str(r[field]) for _, field in view.shown] + [r["covergroup"]]
                assert any(line.split()[:len(want)] == want for line in lines(app))
                assert {"only_a", "only_b", "neither"} <= {field for _, field in view.shown}
                text = " ".join(lines(app))
                assert ("Not compared (v): 170 bins of A have no" in text) == (a == "uvm")
                if size[1] >= 24:
                    text = "".join(line.ljust(size[0]) for line in lines(app))
                    for part in ("%(paired)d paired: %(hit_a)d hit in A, %(hit_b)d in B" % r,
                                 "%(infeasible)d infeasible" % r,
                                 "Unpaired: %(unpaired_a)d of A, %(unpaired_b)d of B" % r):
                        assert part in text
        assert "Quit" in lines(app)[-1]
    drive(DATA / (a + ".cdb"), script, size=size, view="pairs", **PAIRS[a])


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("key", ["enter", "v"])
def test_an_open_pair_and_what_is_left_out_have_room_for_their_rows(key, size):
    async def script(app, pilot):
        view = app.main.view
        for i in range(len(view.items)):
            view.table.move_to(i)
            await pilot.press(key)
            table = app.screen.query_one("RowTable")
            assert table.rows
            for row in {0, len(table.rows) // 2, len(table.rows) - 1}:
                table.move_to(row)
                await pilot.pause()
                want = [w for cell in table.rows[row][:3 if key == "enter" else 1]
                        for w in cell.split()]
                assert any(line.split()[:len(want)] == want for line in lines(app))
            assert "Quit" in lines(app)[-1]
            await pilot.press("escape")
    drive(DATA / "uvm.cdb", script, size=size, view="pairs", **PAIRS["uvm"])


def test_without_an_export_infeasible_is_unknown_not_0():
    """R-001: nobody has looked for bins that cannot be hit."""
    async def script(app, pilot):
        at = [field for _, field in app.main.view.shown].index("infeasible")
        assert {row[at] for row in app.main.view.table.rows} == {"-"}
        assert "infeasible not known without --pss-space" in "".join(lines(app))
        await pilot.press("enter")
        assert "infeasible not known" in "".join(lines(app))
    drive(DATA / "random.cdb", script, size=(130, 40), view="pairs", pair=DATA / "targeted.cdb")


def test_the_testplan_view_without_a_plan_says_how_to_give_one():
    async def script(app, pilot):
        for keys in ([], ["s", "t"], ["v"], ["slash", "x", "enter"], ["down", "escape"]):
            await pilot.press(*keys)
            text = "".join(lines(app))
            assert "No testplan to check" in text and "closed:" not in text
            assert "--testplan PLAN" in text and "covsight testplan import" in text
    drive("regress", script, view="testplan")


def test_a_plan_without_testpoints_does_not_look_closed():
    """R-001: any JSON object loads as a plan, and then nothing was checked."""
    async def script(app, pilot):
        app.main.view.data.plan = load_testplan(str(PLAN / "bench-expect.json"))
        for keys in ("8", "s", "t", "escape", "v"):
            await pilot.press(keys)
            text = "\n".join(lines(app))
            assert "This testplan has no testpoints" in text
            assert ("No gate was checked" if keys == "v" else "Nothing is checked") in text
            assert "PASSED" not in text and "100" not in text and " closed" not in text
    drive("bench", script)


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
def test_the_state_of_a_testpoint_is_never_squeezed(size):
    async def script(app, pilot):
        for i in (0, 3, 6):
            app.main.view.table.move_to(i)
            await pilot.pause()
            t = app.main.view.selected
            state = t["status"].replace("_", " ")
            assert any(line.split()[:1] == [t["stage"]] and " %s " % state in line
                       and t["name"] in line for line in lines(app))
    drive("bench", script, size=size, view="testplan")


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
def test_an_open_testpoint_leaves_room_for_its_rows(size):
    async def script(app, pilot):
        view = app.main.view
        for i, t in enumerate(view.items):
            if len(t["reason"]) + len(t["bins"]) < 60 and t["name"] != "STOP-2":
                continue
            view.table.move_to(i)
            await pilot.press("enter")
            table = app.screen.query_one("RowTable")
            for row in {0, len(table.rows) - 1}:
                table.move_to(row)
                await pilot.pause()
                kind, state = table.rows[row][:2]
                assert any(line.split()[:1] == [kind] and " %s " % state in line
                           for line in lines(app))
            assert "Quit" in lines(app)[-1]
            await pilot.press("escape")
    drive("bench", script, size=size, view="testplan")


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
def test_the_gates_leave_room_for_their_rows(size):
    async def script(app, pilot):
        await pilot.press("v")
        table = app.screen.query_one("RowTable")
        for i, row in enumerate(table.rows):
            table.move_to(i)
            await pilot.pause()
            want = [w for cell in row[:3] for w in cell.split()]
            assert any(line.split()[:len(want)] == want for line in lines(app))
        assert "1 of 3 gates passed" in "\n".join(lines(app)) and "Quit" in lines(app)[-1]
    drive("bench", script, size=size, view="testplan")


def _gates(*rows):
    """The closure result of a plan with these (name, stage, status), as core gives it."""
    points = [{"name": n, "stage": stage, "status": status, "reason": "why " + n + stage,
               "tests": [], "bins": [], "errors": [], "deferred_coverage": {}, "priority": ""}
              for n, stage, status in rows]
    gates = {}
    for stage in sorted({t["stage"] for t in points} - {""}):
        mine = [t for t in points if t["stage"] and t["stage"] <= stage]
        lists = {"blocking": [], "deferred": [], "must_fail": []}
        for t in mine:
            if t["status"] in lists:
                lists[t["status"]].append(t["name"])
            elif t["status"] not in ("closed", "tests_only", "na"):
                lists["blocking"].append(t["name"])
        gates[stage] = {"stage": stage, "passed": not lists["blocking"], "covered": len(mine),
                        "not_covered": len(points) - len(mine), "message": "gate " + stage,
                        **lists}
    return {"testpoints": points, "gates": gates, "notes": []}


@pytest.mark.parametrize("rows, expect", [
    ([], ["No gate was checked", "This testplan has no testpoints"]),
    ([("A", "", "closed")], ["No gate was checked", "No testpoint of this plan has a stage"]),
    ([("A", "V1", "closed"), ("B", "", "open")],
     ["1 of 1 gate passed", "1 testpoint without a stage: in no gate",
      "0 of 1 row blocking, 1 not covered"]),
    ([("A", "V1", "na")],
     ["1 of 1 gate passed", "1 testpoint marked as not applicable: not checked"]),
    ([("A", "V1", "deferred")], ["PASSED", "0 of 1 row blocking, 1 deferred", "why AV1"]),
    ([("A", "V1", "must_fail")], ["PASSED", "0 of 1 row blocking, 1 must-fail", "why AV1"]),
] + [([("A", "V1", state)], ["0 of 1 gate passed", "BLOCKED", "1 of 1 row blocking", "why AV1"])
     for state in ("error", "failing", "not_run", "open", "no_test")])
def test_the_gates_hide_nothing_that_was_not_checked(rows, expect):
    """R-001, R-002."""
    async def script(app, pilot):
        app.push_screen(GatesScreen(app.main.view, _gates(*rows)))
        await pilot.pause()
        text = "\n".join(lines(app))
        for part in expect:
            assert part in text
        assert ("PASSED" in text) == ("1 of 1 gate passed" in text)
        if not rows or not rows[0][1]:
            await pilot.press("enter", "down")  # nothing to open
            assert isinstance(app.screen, GatesScreen)
    drive("bench", script, view="testplan")


def test_two_testpoints_of_one_name_each_show_their_own_reason():
    result = _gates(("A", "V2", "open"), ("A", "V1", "failing"), ("A", "V1", "deferred"))
    assert [(i["gate"]["stage"], i["testpoint"]["reason"], i["group"])
            for i in words.gate_rows(result) if i["testpoint"]] == [
        ("V1", "why AV1", "blocking"), ("V1", "why AV1", "deferred"),
        ("V2", "why AV2", "blocking"), ("V2", "why AV1", "blocking"),
        ("V2", "why AV1", "deferred")]


def _bin(status, **more):
    return {"name": "cg.cp.b", "path": "no.such.cg.cp.b", "status": status, "count": 0,
            "at_least": 1, "waiver": "", "stale": False, **more}


def _test(status, runs=("t",), must_fail=False, **more):
    failed = len(runs) if status == "failed" else 0
    return {"name": "t", "status": status, "must_fail": must_fail, "runs": list(runs),
            "passed": len(runs) - failed, "failed": failed, "skipped": 0, "never_ran": [], **more}


WAIVERS = [{"id": "W1", "rationale": "", "bins": ["cg.cp.b"]},
           {"id": "W2", "rationale": "another bin", "bins": ["cg.cp.c"]},
           {"id": "W2", "rationale": "not\n  reachable", "bins": ["cg.cp.b"]}]


@pytest.mark.parametrize("more, expect", [
    ({"errors": ["no covergroup cg_x"]}, ["1 error", "error  error", "no covergroup cg_x"]),
    ({"tests": [_test("not_run", ())]},
     ["1 test: 1 not run", "No run of this test is in the database"]),
    ({"tests": [_test("not_run", passed=0, skipped=1, never_ran=["t"])]},
     ["1 test: 1 not run", "This test was skipped, so it did not run"]),
    ({"tests": [_test("not_run", ["t_a", "t_b"], passed=0, skipped=2, never_ran=["t_a", "t_b"])]},
     ["All 2 tests of this name were skipped, so none ran", "Skipped: t_a, t_b"]),
    ({"tests": [_test("not_run", ["t_a", "t_b"], passed=1, skipped=1, never_ran=["t_b"])]},
     ["1 run passed, 0 failed, 1 skipped; a test that was skipped did not run",
      "Runs: t_a", "Skipped: t_b"]),
    ({"tests": [_test("passed", must_fail=True)]},
     ["1 must-fail test: 1 passed", "it must fail, but passed"]),
    ({"tests": [_test("failed", ["t_s%d" % n for n in range(7)])]},
     ["1 test: 1 failed", "0 runs passed, 7 failed", "t_s4 and 2 more"]),
    ({"bins": [_bin("unhit")]}, ["1 bin: 1 unhit", "no waiver covers it"]),
    ({"bins": [_bin("infeasible", waiver="W1")]},
     ["1 bin: 1 infeasible", "Infeasible by W1: no reason given"]),
    ({"bins": [_bin("waived", waiver="W2")]}, ["Waived by W2: not reachable"]),
    ({"bins": [_bin("hit", count=3, waiver="W2", stale=True)]},
     ["1 with a stale waiver", "Waiver W2 is stale"]),
    ({"bins": [_bin("hit", count=3)]}, ["It is not in the Bins view"]),
    ({"deferred_coverage": {"cg_y": ""}},
     ["1 deferred coverage item", "Deferred, so it was not checked: no reason given"]),
    ({"status": "na"}, ["No test and no bin was checked", "does not apply"]),
    ({}, ["No test and no bin was checked", "names no test and no coverage"]),
])
def test_an_open_testpoint_says_what_is_wrong(more, expect):
    """R-001: nothing that was not checked looks closed; R-002: exceptions have a reason."""
    async def script(app, pilot):
        t = {"name": "TP", "stage": "", "priority": "", "status": "open", "reason": "why",
             "tests": [], "bins": [], "errors": [], "deferred_coverage": {}, **more}
        app.push_screen(TestpointScreen(app.main.view.data, t, "open", WAIVERS))
        await pilot.pause()
        text = "\n".join(lines(app))
        for part in ["TP", "open: why"] + expect:
            assert part in text
        assert "closed" not in text
        assert ("Hit often enough" in text) == (t["bins"] == [_bin("hit", count=3)])
        view = app.main.view
        await pilot.press("enter")  # nothing to go to
        if not any(i["runs"] for i in t["tests"]):
            assert isinstance(app.screen, TestpointScreen) and app.main.view is view
    drive("bench", script, view="testplan")


def test_a_failing_run_comes_before_what_is_as_it_should_be():
    items = TestpointScreen.items_of({
        "tests": [_test("passed"), _test("failed", must_fail=True),
                  _test("passed", must_fail=True), _test("failed")],
        "bins": [_bin("hit"), _bin("waived"), _bin("unhit")],
        "errors": ["e"], "deferred_coverage": {"d": "later"}})
    assert [(i["kind"], i["status"]) for i in items] == [
        ("error", "error"), ("must-fail", "passed"), ("test", "failed"), ("bin", "unhit"),
        ("must-fail", "failed"), ("bin", "waived"), ("deferred", "deferred"),
        ("test", "passed"), ("bin", "hit")]


def test_a_long_testpoint_name_leaves_room_for_the_reason():
    async def script(app, pilot):
        view, name = app.main.view, "uart_" + "very_" * 10 + "long"
        view.items[0] = {**view.items[0], "name": name}
        view.table.set_rows([view.cells(t) for t in view.items])
        view._show_detail()
        await pilot.pause()
        assert "…  3 tests passed, 127 bins hit" in "\n".join(lines(app))
        assert name in lines(app)
    drive("bench", script, view="testplan")


@pytest.mark.parametrize("name,text", [
    ("regress", "60 of 60 runs have no recorded hits"), ("empty", "No run is recorded")])
def test_growth_without_rows_says_why(name, text):
    async def script(app, pilot):
        assert app.main.view.selected is None
        assert text in "\n".join(lines(app))
    drive(name, script, view="growth")


@pytest.mark.parametrize("name,text", [
    ("empty", "no covergroup bins"), ("code_only", "no covergroup bins"),
    ("fully_covered", "No gaps")])
def test_a_list_without_rows_says_why(name, text):
    async def script(app, pilot):
        assert text in "\n".join(lines(app))
        await pilot.press("enter", "down", "end", "pageup")
        assert app.main.view.selected is None
    drive(name, script)


def test_filter_text_is_readable_while_typing():
    """A border once covered it; only the picture showed that."""
    async def script(app, pilot):
        await pilot.press("slash", *"cg_stop")
        assert any(line.strip() == "cg_stop" for line in lines(app))
    drive("regress", script)


@pytest.mark.parametrize("size", [(80, 24), (130, 40)], ids="{0[0]}x{0[1]}".format)
def test_long_name_keeps_its_end(size):
    """The end of the name, here `_2`, is what tells two bins apart."""
    async def script(app, pilot):
        name = app.main.view.name_of(app.main.view.selected)
        assert len(name) > 1000
        assert "".join(lines(app)).count("bbb_2") == 2  # the row, and the pane below
        await pilot.press("enter")
        shown = "".join(lines(app)[:size[1] // 2])
        assert name in shown if size == (130, 40) else name[-900:] in shown
        assert "does not record" in "\n".join(lines(app))
    drive("long_names", script, size=size)


def test_long_path_does_not_hide_the_name(monkeypatch):
    place = Place("/a/long/path" * 30 + "/env.svh", 334)
    monkeypatch.setattr(Database, "places", lambda *_: [place])

    async def script(app, pilot):
        screen = "\n".join(lines(app))
        assert "/env.svh:334" in screen
        assert "\n" + app.main.view.name_of(app.main.view.selected) in screen
    drive("regress", script)


@pytest.mark.parametrize("line", [334, 1, 3, 500])
def test_source_shows_lines_around_the_declaration(line, monkeypatch, tmp_path):
    (tmp_path / "a.svh").write_text("".join("text %d\n" % n for n in range(1, 501)))
    monkeypatch.setattr(Database, "places", lambda *_: [Place(str(tmp_path / "a.svh"), line)])

    async def script(app, pilot):
        await pilot.press("enter")
        for size in [(80, 24), (130, 40)]:
            await pilot.resize_terminal(*size)
            shown = [int(l.split()[0]) for l in lines(app) if " text " in l]
            assert line in shown
            assert shown[0] == 1 or line - shown[0] >= 5
            assert shown[-1] == 500 or shown[-1] - line >= 10
    drive("regress", script)


@pytest.mark.parametrize("percent,width,expect", [
    (0, 4, "░░░░"), (0.01, 4, "█░░░"), (50, 4, "██░░"), (99.99, 4, "███░"), (100, 4, "████"),
    (50, 0, ""), (50, -3, ""), (50, 1, "░"), (100, 1, "█")])
def test_bar_is_full_only_at_100_and_empty_only_at_0(percent, width, expect):
    assert bar(percent, width) == expect


@pytest.mark.parametrize("text,width,height,keep,expect", [
    ("abcdef", 3, 2, "start", ["abc", "def"]),
    ("abcdefg", 3, 2, "start", ["abc", "de…"]),
    ("abcdefg", 3, 2, "end", ["…ef", "g"]),
    ("ab\n\nc", 3, 3, "start", ["ab", "", "c"]),
    ("日本語", 4, 2, "start", ["日本", "語"]),
    ("", 3, 1, "start", [""]),
    ("abc", 0, 1, "start", []),
])
def test_fold(text, width, height, keep, expect):
    assert fold(text, width, height, keep) == expect
