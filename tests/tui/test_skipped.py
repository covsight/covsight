"""The viewer never shows a skipped test as passed, nor as failed."""
import pytest

from covsight.core.ncdb.ncdb_writer import NcdbWriter
from tests.test_skipped import RUNS, build
from tests.tui.support import drive, lines


@pytest.fixture(params=["status", "attribute"])
def path(request, tmp_path):
    def make(runs=RUNS):
        NcdbWriter().write(build(request.param, runs), str(tmp_path / "x.cdb"))
        return tmp_path / "x.cdb"
    return make


def look(path, view, check):
    async def script(app, pilot):
        check(app.main.view, "\n".join(lines(app)))
    drive(path, script, view=view, size=(130, 40))


def test_tests(path):
    def check(view, text):
        assert "4 tests: 1 passed, 2 skipped, 1 failed" in text
        assert [(view.cells(t)[0], t["name"]) for t in view.items] == [
            ("OK", "a"), ("SKIPPED", "b"), ("ERROR", "c"), ("SKIPPED", "d")]
        assert view.detail(view.items[1]).startswith("SKIPPED (did not run)")
    look(path(), "tests", check)


def test_dashboard(path):
    look(path(), "dashboard",
         lambda view, text: _in("4 tests (1 passed, 2 skipped, 1 failed)", text))


@pytest.mark.parametrize("runs, about", [
    (RUNS, "4 runs (2 skipped)"),
    (RUNS + [("e", "pass", None)], "5 runs (1 without recorded hits, 2 skipped)")])
def test_bins(path, runs, about):
    look(path(runs), "bins", lambda view, text: _in(about, text))


def test_growth_with_only_skipped_tests(path):
    look(path([("b", "skip", None)]), "growth",
         lambda view, text: _in("Every test in this database was skipped", text))


def _in(part, text):
    assert part in text
