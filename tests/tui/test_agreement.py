"""Every view shows exactly the rows of the CLI command it names."""
import asyncio
import json
import shlex
import subprocess
import sys
import time

import pytest

from tests.tui.support import DATABASES, database, drive, lines, path_of
from covsight.tui.app import VIEWS, ListView

LISTS = [n for n, cls in VIEWS.items() if issubclass(cls, ListView)]

FILTERS = {"many_bins": "b77", "regress": "cg_arb", "pss1": "ch[3]", "uvm": "*x*"}
#: Filters for the names of tests
TEST_FILTERS = {"regress": "s1", "uvm": "random*", "many_bins": "nothing"}


def cli_json(command, name):
    """Run the command as the view shows it, on the database's real path."""
    words = shlex.split(command)
    assert words[0] == "covsight"
    words = [path_of(name) if w == name + ".cdb" else w for w in words[1:]]
    out = subprocess.run([sys.executable, "-m", "covsight.cli", *words, "--output-format", "json"],
                         capture_output=True, text=True, check=True).stdout
    return json.loads(out)


def cells_of(view, item):
    """The cells a row must have, worked out here from the CLI's JSON."""
    if view == "gaps":
        return [str(item["count"]), str(item["at_least"]),
                "cross" if item.get("cross") else "point",
                "%s.%s.%s" % (item["covergroup"], item["coverpoint"], item["bin"])]
    if view == "tests":
        status = {1: "OK", 3: "ERROR", 5: "MISSING"}[item["status"]]
        date = item["date"]
        day = (time.strftime("%Y-%m-%d", time.gmtime(date)) if isinstance(date, int)
               else "-".join((date[:4], date[4:6], date[6:8])))
        return [status, item["seed"], day, item["name"]]
    raise NotImplementedError("say how a row of %s looks" % view)


@pytest.mark.parametrize("name", DATABASES)
@pytest.mark.parametrize("view_name", LISTS)
def test_rows_equal_the_json_of_the_command_shown(view_name, name):
    async def script(app, pilot):
        app.action_view(view_name)
        filters = TEST_FILTERS if view_name == "tests" else FILTERS
        for match in (None, filters.get(name, "a")):
            view = app.main.view
            if match:
                await pilot.press("slash", *match, "enter")
            expect = cli_json(view.data.command(view.query_name, view.match), name)
            assert view.items == expect[view.list_name]
            assert view.table.rows == [cells_of(view_name, i) for i in view.items]
    drive(name, script)


@pytest.mark.parametrize("name", DATABASES)
def test_tests_totals_equal_the_json(name):
    async def script(app, pilot):
        s = cli_json(app.main.view.data.command("tests"), name)["summary"]
        n = s["total_tests"]
        assert lines(app)[1] == "%d test%s: %d passed, %d failed" % (
            n, "" if n == 1 else "s", s["passed"], s["failed"])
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
