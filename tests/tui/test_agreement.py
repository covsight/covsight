"""Every view shows exactly the rows of the CLI command it names."""
import asyncio
import json
import shlex
import subprocess
import sys
import time

import pytest

from tests.pair_data import DATA, contradicted, maker
from tests.tui.support import DATABASES, PAIRS, PLAN, PLANS, database, drive, lines, path_of
from covsight.tui.app import VIEWS, ListView, TestpointScreen
from covsight.tui.database import Database

#: The hierarchy is a tree, the diff and the pairs need two databases and the testplan
#: a plan; they have tests of their own
LISTS = [n for n, cls in VIEWS.items() if issubclass(cls, ListView)
         and n not in ("hierarchy", "diff", "testplan", "pairs")]

FILTERS = {"many_bins": "b77", "regress": "cg_arb", "pss1": "ch[3]", "uvm": "*x*",
           "runs": "cg_arb", "bench": "cg_stop"}
#: Filters for the names of tests
TEST_FILTERS = {"regress": "s1", "uvm": "random*", "many_bins": "nothing",
                "runs": "s1"}


def cli_json(command, *names, files=()):
    """Run the command as the view shows it, on the databases' real paths. ``files``: more
    that it names."""
    words = shlex.split(command, comments=True)
    assert words[0] == "covsight"
    paths = {name + ".cdb": path_of(name) for name in names}
    paths.update((p.name, str(p)) for name in names for p in PLANS.get(name, ()))
    paths.update((f.name, str(f)) for f in files)
    words = [paths.get(w, w) for w in words[1:]]
    out = subprocess.run([sys.executable, "-m", "covsight.cli", *words, "--output-format", "json"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def cells_of(view, item, total_bins=None):
    """The cells a row must have, worked out here from the CLI's JSON."""
    if view == "gaps":
        return [str(item["count"]), str(item["at_least"]),
                "cross" if item.get("cross") else "point",
                "%s.%s.%s" % (item["covergroup"], item["coverpoint"], item["bin"])]
    if view == "bins":
        runs, unknown = len(item["tests"]), item.get("hits_without_run")
        return [str(item["count"]), str(item["at_least"]),
                str(runs) if not unknown else "%d+" % runs if runs else "?",
                "%s.%s.%s" % (item["covergroup"], item["coverpoint"], item["bin"])]
    if view == "tests":
        status = "SKIPPED" if item["skipped"] else {1: "OK", 3: "ERROR"}[item["status"]]
        date = item["date"]
        day = (time.strftime("%Y-%m-%d", time.gmtime(date)) if isinstance(date, int)
               else "-".join((date[:4], date[4:6], date[6:8])))
        return [status, item.get("seed", "-"), day, item["name"]]
    if view == "growth":
        return [str(item["bins_added"]), str(item["covered_bins"]),
                str(100.0 * item["covered_bins"] / total_bins), item["name"]]
    raise NotImplementedError("say how a row of %s looks" % view)


@pytest.mark.parametrize("name", DATABASES)
@pytest.mark.parametrize("view_name", LISTS)
def test_rows_equal_the_json_of_the_command_shown(view_name, name):
    async def script(app, pilot):
        app.action_view(view_name)
        filters = TEST_FILTERS if view_name in ("tests", "growth") else FILTERS
        for match in (None, filters.get(name, "a")):
            view = app.main.view
            if match:
                await pilot.press("slash", *match, "enter")
            expect = cli_json(view.data.command(view.query_name, view.match, view.flags), name)
            assert view.items == expect[view.list_name]
            assert view.table.rows == [
                cells_of(view_name, i, expect.get("summary", {}).get("total_bins"))
                for i in view.items]
    drive(name, script)


@pytest.mark.parametrize("old,new,match", [
    ("pss1", "pss2", "intsrc"), ("pss2", "pss1", "*sz_c"), ("runs", "runs", "cg_arb"),
    ("uvm", "uvm_and_pss", "a"), ("pss", "uvm", "a"), ("empty", "code_only", "a")])
def test_the_diff_equals_the_json_of_the_command_shown(old, new, match):
    def row(c):
        before, after = c["baseline_coverage"], c["comparison_coverage"]
        change = ("added" if before is None else "removed" if after is None
                  else "same" if after == before else "%+.2f" % (after - before))
        name = c["instance"] + "." + c["covergroup"] if "instance" in c else c["covergroup"]
        return ["-" if before is None else "%.2f%%" % before,
                "-" if after is None else "%.2f%%" % after, change, name]

    async def script(app, pilot):
        view = app.main.view
        for text in (None, match):
            if text:
                await pilot.press("slash", *text, "enter")
            expect = cli_json(view.data.command("compare", view.match), old, new)
            assert view.items == expect["covergroup_changes"]
            assert [list(r) for r in view.table.rows] == [row(c) for c in view.items]
            if text:
                continue
            # Every bin is under one of the covergroups, and none is lost on the way
            changes = expect["bin_changes"]
            for title, key in view.BINS.items():
                assert set(view.bins[title]) <= {r[3] for r in view.table.rows}
                assert sorted("%s.%s" % (cg, b) for cg, bins in view.bins[title].items()
                              for b in bins) == sorted(changes[key])
            assert "%d gained, %d lost, %d new" % tuple(changes[k + "_count"] for k in (
                "newly_covered", "lost_coverage", "new_bins")) in lines(app)[1]
    drive(new, script, view="diff", baseline=old)


PAIR_COUNTS = ("paired", "hit_a", "hit_b", "both", "only_a", "only_b", "neither", "infeasible",
               "unpaired_a", "unpaired_b")


def pairs_json(view, a, options):
    return cli_json(view.data.command("pairs", view.match),
                    files=[a, *(f for f in options.values() if f)])


@pytest.mark.parametrize("a, match", [("uvm", "stop"), ("random", "xfer_a")])
def test_the_pairs_equal_the_json_of_the_command_shown(a, match):
    """The table, all bins of each pair, and what is left out. 200 columns have room for all."""
    async def script(app, pilot):
        view = app.main.view
        everything = pairs_json(view, DATA / (a + ".cdb"), PAIRS[a])
        for text in (None, match):
            if text:
                await pilot.press("slash", *text, "enter")
            expect = pairs_json(view, DATA / (a + ".cdb"), PAIRS[a])
            assert view.items == expect["pairs"] and len(view.items) == (1 if text else 2)
            assert [list(r) for r in view.table.rows] == [
                [str(p[c]) for c in PAIR_COUNTS] + [p["covergroup"]] for p in expect["pairs"]]
            assert view.table.columns[0].title == "Paired" and len(view.table.columns) == 11
            for i, pair in enumerate(expect["pairs"]):
                view.table.move_to(i)
                await pilot.press("enter")
                shown = [list(r) for r in app.screen.query_one("RowTable").rows]
                assert sorted(shown) == sorted(
                    [state.replace("_a", " A").replace("_b", " B"), str(b.get("hits_a", "-")),
                     str(b.get("hits_b", "-")), "%s.%s" % (b["coverpoint"], b["bin"])]
                    for state, bins in everything["bins"].items() for b in bins
                    if b["covergroup"] == pair["covergroup"])
                for state in PAIR_COUNTS[3:]:
                    name = state.replace("_a", " A").replace("_b", " B")
                    assert sum(r[0] == name for r in shown) == pair[state]
                await pilot.press("escape")
        await pilot.press("escape", "v")
        rows = [list(r) for r in app.screen.query_one("RowTable").rows]
        assert sum(kind == "infeasible" for kind, _ in rows) == len(everything["bins"]["infeasible"])
        text = "\n".join(lines(app))
        for side in "ab":
            groups = [c for c in everything["unpaired_covergroups"] if c["side"] == side]
            assert ("%d covergroups of %s have no partner, with %d bins" % (
                len(groups), side.upper(), sum(c["bins"] for c in groups)) in text) == bool(groups)
            for c in groups:
                assert any(c["covergroup"] in name for _, name in rows)
    drive(DATA / (a + ".cdb"), script, view="pairs", size=(200, 50), **PAIRS[a])


def test_a_contradiction_is_the_first_thing_the_pairs_say(tmp_path):
    options = dict(pair=DATA / "targeted.cdb", pss_space=contradicted(tmp_path))

    async def script(app, pilot):
        assert pairs_json(app.main.view, DATA / "random.cdb", options)["pss_space"]["contradictions"]
        for size in ((130, 40), (80, 24), (60, 15), (40, 12)):
            await pilot.resize_terminal(*size)
            await pilot.pause()
            text = " ".join(l.strip() for l in lines(app)[1:3])
            assert text.startswith("CONTRADICTIONS (1): hit, but impossible according to space.json")
            assert " cg_stop" in "\n".join(lines(app))
        await pilot.press("v")
        assert app.screen.query_one("RowTable").rows[0][0] == "contradiction"
        assert "m.pss:5" in "".join(lines(app))
    drive(DATA / "random.cdb", script, view="pairs", **options)


def test_only_the_contradictions_line_is_red(tmp_path):
    space = contradicted(tmp_path).rename(tmp_path / "[bold]space[.json")

    def colours(app, y):
        """The colours of the text in line ``y`` of the screen."""
        return {tuple(s.style.color.triplet) for s in app.screen._compositor.render_strips()[y]
                if s.text.strip() and s.style and s.style.color}

    async def script(app, pilot):
        shown = lines(app)
        assert "[bold]space[.json" in shown[1]
        (red, green, blue), = colours(app, 1)
        assert red > 2 * max(green, blue)
        assert "A: random.cdb" in "".join(shown[2:5])
        for y in range(2, 5):
            assert (red, green, blue) not in colours(app, y)
    drive(DATA / "random.cdb", script, view="pairs", size=(130, 40),
          pair=DATA / "targeted.cdb", pss_space=space)


def test_an_ambiguous_name_is_not_compared_and_said(tmp_path):
    bins = {"cp": {"x": 2, "y": 0}}
    make = maker(tmp_path)
    a = make("a", {"p::cg": bins, "q::cg": bins, "p::other": bins})
    b = make("b", {"r::cg": bins, "r::other": bins})

    async def script(app, pilot):
        view = app.main.view
        assert pairs_json(view, a, {"b": b})["ambiguous"]
        assert [i["covergroup"] for i in view.items] == ["other"]
        assert "Not compared (v): 2 covergroups of A have no partner, with 4 bins; 1 cover" in "\n".join(
            lines(app))
        await pilot.press("v")
        assert app.screen.query_one("RowTable").rows[0][0] == "ambiguous"
        text = "\n".join(lines(app))
        assert "p::cg" in text and "q::cg" in text and "r::cg" in text
    drive(a, script, view="pairs", pair=b)


STATE_NAMES = {"tests_only": "tests only", "must_fail": "must-fail", "not_run": "not run",
               "no_test": "no test", "na": "N/A"}


def check_testplan(app, stage=None):
    """The rows on screen are those of the command shown, of ``stage`` if given."""
    view = app.main.view
    expect = cli_json(view.command(), "bench")
    rows = [t for t in expect["testpoints"] if stage in (None, t["stage"])]
    assert view.items == rows
    assert [list(r) for r in view.table.rows] == [
        [t["stage"], STATE_NAMES.get(t["status"], t["status"]), t["name"], t["reason"]]
        for t in rows]
    return expect


def test_the_testplan_equals_the_json_of_the_command_shown():
    async def script(app, pilot):
        expect = check_testplan(app)
        verdicts = json.loads((PLAN / "bench-expect.json").read_text())
        assert {t["name"]: t["status"] for t in app.main.view.items} == verdicts
        assert len(verdicts) == 122
        head = " ".join(lines(app)[1:5])
        for state, n in expect["by_state"].items():
            assert "%d %s" % (n, STATE_NAMES.get(state, state)) in head
        assert "964 of 1018 bins hit, 94.7%" in head
        assert "96.6% (964 of 998) without 20 waived and 0 infeasible bins" in head
        await pilot.press("slash", *"RF-", "enter")
        assert {t["name"][:3] for t in check_testplan(app)["testpoints"]} == {"RF-"}
        assert "Filter shows 11: name RF-" in lines(app)[1]
    drive("bench", script, view="testplan")


def test_the_state_and_stage_filters_of_the_testplan():
    async def script(app, pilot):
        view = app.main.view
        everything = check_testplan(app)
        for state in everything["by_state"]:
            await pilot.press("s")
            assert view.state == state and "--filter-status " + state in view.command()
            check_testplan(app)
            assert len(view.items) == everything["by_state"][state]
        await pilot.press("s")
        assert view.state is None and len(view.items) == 122
        for stage in ("V1", "V2", "V3"):
            await pilot.press("t")
            check_testplan(app, stage)
            assert len(view.items) == everything["by_stage"][stage]["total"]
            # The command has no such filter, and the screen says so
            assert "stage " + stage in lines(app)[1] and "# all stages" in "\n".join(lines(app))
        await pilot.press("t")
        assert view.stage is None and len(view.items) == 122
        await pilot.press("s", "s", "t", "t", "slash", *"pause", "enter")
        check_testplan(app, "V2")
        assert [t["name"] for t in view.items] == ["PAUSE-1"]
        assert lines(app)[1] == "Filter shows 1: open, stage V2, name pause"
        await pilot.press("t")
        assert not view.items and "No testpoint matches" in "\n".join(lines(app))
        await pilot.press("escape")
        assert len(view.items) == 122 and "Filter" not in "\n".join(lines(app)[1:5])
    drive("bench", script, view="testplan")


def test_each_testpoint_shows_its_whole_reason_and_its_gate():
    """R-002: an exception is not shown without its reason."""
    async def script(app, pilot):
        view = app.main.view
        gates = cli_json(view.command(), "bench")["gates"]
        for i, t in enumerate(view.items):
            view.table.move_to(i)
            await pilot.pause()
            text = "".join(lines(app)).replace(" ", "")  # a line may end at a space
            for part in ("%s: %s" % (STATE_NAMES.get(t["status"], t["status"]), t["reason"]),
                         gates[t["stage"]]["message"]):
                assert part.replace(" ", "") in text
    drive("bench", script, view="testplan")


def test_an_open_testpoint_shows_everything_the_json_has():
    """R-002: each exception is there, with its reason."""
    async def script(app, pilot):
        view = app.main.view
        expect = cli_json(view.command(), "bench")
        why = {(w["id"], b): " ".join(w["rationale"].split())
               for w in expect["waivers"] for b in w["bins"]}
        seen = set()
        for row, t in enumerate(expect["testpoints"]):
            view.table.move_to(row)
            await pilot.press("enter")
            screen = app.screen
            want = [("error", "error", "", "", e) for e in t["errors"]]
            want += [("must-fail" if i["must_fail"] else "test", i["status"].replace("_", " "),
                      "", "", i["name"]) for i in t["tests"]]
            want += [("bin", b["status"], str(b["count"]), str(b["at_least"]), b["name"])
                     for b in t["bins"]]
            want += [("deferred", "deferred", "", "", n) for n in t["deferred_coverage"]]
            table = screen.query_one("RowTable")
            assert sorted(map(tuple, table.rows)) == sorted(want)
            assert ("%s: %s" % (STATE_NAMES.get(t["status"], t["status"]), t["reason"])
                    ).replace(" ", "") in "".join(lines(app)).replace(" ", "")
            for n, i in enumerate(screen.items):
                seen.add((i["kind"], i["status"]))
                if i["kind"] == "bin" and i["status"] in ("waived", "infeasible"):
                    reason = why[i["waiver"], i["name"]]
                elif i["kind"] == "deferred":
                    reason = t["deferred_coverage"][i["name"]]
                else:
                    continue
                table.move_to(n)
                await pilot.pause()
                assert reason and reason.replace(" ", "") in "".join(lines(app)).replace(" ", "")
            await pilot.press("escape")
        assert {("bin", "waived"), ("bin", "hit"), ("must-fail", "failed"), ("test", "passed"),
                ("deferred", "deferred")} <= seen
    drive("bench", script, view="testplan")


def test_the_gates_equal_the_json_and_show_every_reason():
    """R-002: a passed gate lists its exceptions too, each with its reason."""
    async def script(app, pilot):
        expect = cli_json(app.main.view.command(), "bench")
        rows = {t["name"]: t for t in expect["testpoints"]}
        await pilot.press("v")
        table, want, details = app.screen.query_one("RowTable"), [], []
        for stage, gate in expect["gates"].items():
            verdict = "PASSED" if gate["passed"] else "BLOCKED"
            want.append([stage, verdict, ""])
            details.append(gate["message"])
            for group in ("blocking", "deferred", "must_fail"):
                for name in gate[group]:
                    t = rows[name]
                    state = STATE_NAMES.get(t["status"], t["status"])
                    want.append([stage, state, name])
                    details.append("%s, %s: %s" % (name, state, t["reason"]))
        assert [list(r)[:3] for r in table.rows] == want and len(want) == 35
        assert [r[1] for r in table.rows if not r[2]] == ["PASSED", "BLOCKED", "BLOCKED"]
        for i, detail in enumerate(details):
            table.move_to(i)
            await pilot.pause()
            text = "".join(lines(app)).replace(" ", "")
            for part in [detail, *expect["notes"]]:
                assert part.replace(" ", "") in text
    drive("bench", script, view="testplan")


def test_every_bin_and_test_of_the_plan_is_found_in_its_view():
    async def script(app, pilot):
        plan = app.main.view
        done = set()
        for t in plan.items:
            screen = TestpointScreen(plan.data, t, "", [])
            for i in screen.items:
                key = i.get("path", i["name"])
                if key in done or i["kind"] in ("error", "deferred") or not i.get("runs", True):
                    continue
                done.add(key)
                if i["kind"] == "bin":
                    b = screen._row_in_bins(i)
                    name = "%s.%s.%s" % (b["covergroup"], b["coverpoint"], b["bin"])
                    assert i["path"].endswith(name) and name.endswith(i["name"])
                else:
                    names = {r["name"] for r in plan.data.query("tests")["tests"]}
                    assert set(i["runs"]) <= names
        assert len(done) > 300
    drive("bench", script, view="testplan")


def tree_rows(nodes, depth=0):
    """The rows of the tree with every scope open, worked out here from the CLI's JSON."""
    for n in nodes:
        numbers = (["%.2f%%" % n["coverage"], str(n["covered"]), str(n["total"])]
                   if "coverage" in n else ["-"] * 3)
        yield numbers + ["  " * depth + ("▾ " if n.get("children") else "· ") + n["name"]]
        yield from tree_rows(n.get("children", []), depth + 1)


@pytest.mark.parametrize("name", DATABASES)
def test_the_open_tree_equals_the_json_of_the_command_shown(name):
    async def script(app, pilot):
        view = app.main.view
        everything = cli_json(view.data.command("hierarchy"), name)
        for _ in range(400):  # open all, from the top
            closed = [i for i, r in enumerate(view.table.rows) if r[-1].lstrip()[0] == "▸"]
            if not closed:
                break
            view.table.move_to(closed[0])
            view.action_expand()
        assert view.table.rows == list(tree_rows(everything["hierarchy"]))
        assert len(view.table.rows) == everything["summary"]["total_scopes"]

        await pilot.press("slash", *FILTERS.get(name, "a"), "enter")
        found = cli_json(view.data.command("hierarchy", view.match), name)
        assert view.table.rows == list(tree_rows(found["hierarchy"]))
        assert lines(app)[1].endswith(
            "filter shows %d" % found["list_counts"]["hierarchy"]["matched"])
    drive(name, script, view="hierarchy")


@pytest.mark.parametrize("name", DATABASES)
def test_tests_totals_equal_the_json(name):
    async def script(app, pilot):
        s = cli_json(app.main.view.data.command("tests"), name)["summary"]
        n = s["total_tests"]
        skipped = "%d skipped, " % s["skipped"] if s["skipped"] else ""
        assert lines(app)[1] == "%d test%s: %d passed, %s%d failed" % (
            n, "" if n == 1 else "s", s["passed"], skipped, s["failed"])
    drive(name, script, view="tests")


def dashboard_of(s):
    """The dashboard's rows, as {kind: cells}, worked out here from the CLI's JSON."""
    by_type, stats, ret = s["coverage_by_type"], s["statistics"], {}
    if by_type["functional"]["covergroups"]:
        ret["Covergroups"] = ["%.2f%%" % by_type["functional"]["coverage"], "", ""]
        ret["Covergroup bins"] = ["%.2f%%" % stats["bin_coverage"],
                                  str(stats["covered_bins"]), str(stats["total_bins"])]
    counted = {"Code": by_type.get("code"), "Cover directives": by_type.get("cover_directives"),
               **{"  " + k: v for k, v in by_type.get("code", {}).get("by_kind", {}).items()}}
    ret.update({k: ["%.2f%%" % v["coverage"], str(v["covered"]), str(v["total"])]
                for k, v in counted.items() if v})
    return ret


@pytest.mark.parametrize("name", DATABASES)
def test_dashboard_equals_the_json_of_the_command_shown(name):
    async def script(app, pilot):
        view = app.main.view
        s = cli_json(view.data.command(view.query_name), name)
        assert {r[3]: r[:3] for r in view.table.rows} == dashboard_of(s)
        assert len(view.table.rows) == len(dashboard_of(s))
        head = lines(app)[1]
        assert "; %d test" % s["tests"]["total_tests"] in head
        if view.items:
            assert "Overall %.2f%%, " % s["overall_coverage"] in head
            assert ("code" in head) == (s["overall_basis"] == "code")
        else:
            assert "%" not in head  # nothing measured is not 0%
    drive(name, script, view="dashboard")


@pytest.mark.parametrize("match", ["it's", "a b", "-x", "ch[3]", "*"])
def test_command_quotes_the_filter_for_the_shell(match):
    with database("pss1") as data:
        shown = cli_json(data.command("gaps", match), "pss1")["uncovered_bins"]
        assert shown == data.query("gaps", match)["uncovered_bins"]


@pytest.mark.parametrize("name, flags", [
    ("closure", ()), ("summary", ()), ("gaps", ()), ("gaps", ("waived",)), ("bins", ("tests",))])
def test_the_waiver_file_reaches_the_query_and_the_command(name, flags):
    with database("bench") as data:
        for match in (None, "stop"):
            command = data.command(name, match, flags)
            assert "--waivers bench-waivers.json" in command
            assert ("--testplan bench-plan.json" in command) == (name == "closure")
            shown = data.query(name, match, flags)
            printed = cli_json(command, "bench")
            printed.pop("database", None)  # the path, which only the CLI knows
            assert shown == printed
            assert {w["id"] for w in shown["waivers"]} >= {"DI-1", "DI-3"}


def test_options_that_look_like_flags_stay_values():
    data = Database(None, "a.cdb", plan_path="-p.json", waivers_path="-w x.json")
    assert data.command("closure") == (
        "covsight testplan closure a.cdb --testplan=-p.json '--waivers=-w x.json'")


@pytest.mark.parametrize("view", ["gaps", "bins"])
def test_a_waived_bin_shows_its_waiver_and_reason(view):
    """R-002: an accepted exception is not shown without its reason."""
    async def script(app, pilot):
        view = app.main.view
        seen = set()
        for i, b in enumerate(view.items):
            shown = view.detail(b)
            assert (b["waiver"] in shown and " ".join(b["reason"].split()) in shown
                    if b["waiver"] else "aived" not in shown and "Waiver" not in shown)
            if b["status"] == "waived" and b["waiver"] not in seen:
                seen.add(b["waiver"])
                view.table.move_to(i)
                await pilot.pause()
                assert "Waived by %s: " % b["waiver"] in "\n".join(lines(app))
        assert seen
    drive("bench", script, view=view)
