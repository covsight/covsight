"""`covsight report -of html`: one file with what the queries say."""
import json
import re
import shutil
import subprocess
import sys
from html.parser import HTMLParser
from pathlib import Path

import pytest

from covsight.analysis import words
from covsight.cli.waivers import adjusted_score

DATA = Path(__file__).parent / "data"
PLAN = DATA / "plan"
PSS1 = DATA / "show" / "pss1.cdb"
OPTIONS = ("--testplan", str(PLAN / "bench-plan.json"),
           "--waivers", str(PLAN / "bench-waivers.json"))


def covsight(*args, **kwargs):
    return subprocess.run([sys.executable, "-m", "covsight.cli", *map(str, args)],
                          capture_output=True, **kwargs)


class Page(HTMLParser):
    """The tags of a page, its text, and its tables below the heading they are under."""

    def __init__(self, text):
        super().__init__(convert_charrefs=True)
        self.tags, self.attributes, self.tables, self.lines = [], [], [], []
        self._heading, self._open, self._stack = "", None, []
        self.feed(text)
        self.close()
        assert not self._stack  # every tag was closed

    def handle_starttag(self, tag, attrs):
        self.tags.append(tag)
        if tag == "br":
            self._open += "\n"
            return
        self.attributes += attrs
        if tag != "meta":
            self._stack.append(tag)
        if tag == "table":
            self.tables.append((self._heading, []))
        elif tag == "tr":
            self.tables[-1][1].append([])
        elif tag in ("td", "th", "p", "h1", "h2", "h3", "title"):
            self._open = ""

    def handle_data(self, data):
        if self._open is not None:
            self._open += data

    def handle_endtag(self, tag):
        assert self._stack.pop() == tag
        if tag in ("td", "th"):
            self.tables[-1][1][-1].append(self._open)
        elif tag in ("h2", "h3"):
            self._heading = self._open
        elif tag in ("p", "h1", "title"):
            self.lines.append(self._open)
        if tag in ("td", "th", "p", "h1", "h2", "h3", "title"):
            self._open = None

    def table(self, heading):
        """The rows of the one table under ``heading``, without its head."""
        found = [rows for h, rows in self.tables if h == heading]
        assert len(found) == 1, heading
        return found[0][1:]


def make(tmp_path, db, *options):
    out = tmp_path / "report.html"
    r = covsight("report", db, "-of", "html", "-o", out, *options)
    assert (r.returncode, r.stdout, r.stderr) == (0, b"", b"")
    return out.read_bytes().decode("utf-8")


@pytest.fixture(scope="module")
def bench(tmp_path_factory):
    """The page of the real plan, and the closure command's JSON."""
    text = make(tmp_path_factory.mktemp("html"), PLAN / "bench.cdb", *OPTIONS)
    closure = json.loads(covsight("testplan", "closure", PLAN / "bench.cdb", *OPTIONS,
                                  "-of", "json", check=True).stdout)
    return text, Page(text), closure


def rows_of(testpoints):
    return [[t["stage"], words.state_name(t["status"]), t["name"], t["reason"]]
            for t in testpoints]


def test_testpoints_have_their_state_and_reason(bench):
    _, page, closure = bench
    assert len(closure["testpoints"]) == 122
    assert page.table("Testpoints") == rows_of(closure["testpoints"])


def test_summary_has_both_scores_and_the_notes(bench):
    _, page, closure = bench
    assert "Score for closure: 964 of 1018 bins hit, 94.7%" in page.lines
    assert "Adjusted score: " + adjusted_score(closure["score"]) in page.lines
    assert ("122 testpoints: 9 deferred, 2 open, 82 closed, 19 tests only, 4 must-fail, "
            "6 no test") in page.lines
    assert closure["notes"]
    for note in closure["notes"]:
        assert page.lines.count("Note: " + note) == 1  # two queries give it


def test_gates_list_every_exception_with_its_reason(bench):
    _, page, closure = bench
    assert page.table("Stage gates") == [
        ["V1", "PASSED", "0 of 47 rows blocking, 75 not covered"],
        ["V2", "BLOCKED", "1 of 97 rows blocking, 25 not covered, 8 deferred, 2 must-fail"],
        ["V3", "BLOCKED", "8 of 122 rows blocking, 9 deferred, 4 must-fail"]]
    named = {t["name"]: t for t in closure["testpoints"]}
    starts = {"blocking": "Blocking", "deferred": "Deferred", "must_fail": "Must-fail"}
    for stage, gate in closure["gates"].items():
        for group, start in starts.items():
            found = [rows[1:] for h, rows in page.tables
                     if h.startswith("Stage %s: %s" % (stage, start))]
            assert found == ([rows_of(named[n] for n in gate[group])] if gate[group] else [])


def test_the_file_stands_alone(bench):
    text, page, _ = bench
    assert not {"script", "link", "img", "iframe", "object", "base"} & set(page.tags)
    assert all(v.startswith("#") for k, v in page.attributes if k in ("href", "src"))
    ids = [v for k, v in page.attributes if k == "id"]
    assert {v[1:] for k, v in page.attributes if k == "href"} == set(ids)
    assert len(ids) == len(set(ids))
    assert not re.search(r"https?:|url\(|@import", text)
    # It is made to be sent on: no folders of the machine that made it
    assert str(PLAN) not in text and "bench-plan.json" in text


def show(query, db, *options):
    return json.loads(covsight("show", query, db, *options, "-of", "json", check=True).stdout)


def test_gaps_are_the_bins_missing_from_the_score(bench):
    _, page, closure = bench
    bins = show("bins", PLAN / "bench.cdb", *OPTIONS[2:])["bins"]
    rows = page.table("Gaps")
    assert rows == [["%d of %d" % (b["count"], b["at_least"]),
                     "%s.%s.%s" % (b["covergroup"], b["coverpoint"], b["bin"]), b["reason"]]
                    for b in bins if b["status"] == "unhit"]
    score = closure["score"]
    assert len(rows) == score["total"] - score["hit"] - score["waived"] - score["infeasible"]
    assert "34 covergroup bins not hit often enough" in page.lines


def test_waived_bins_are_listed_with_the_reason(bench):
    _, page, closure = bench
    rows = page.table("Waived bins")
    assert rows == [[w["id"], "waived, applied", w["rationale"], "\n".join(w["bins"])]
                    for w in closure["waivers"]]
    assert sum(len(r[3].split("\n")) for r in rows) == closure["score"]["waived"] == 20


def test_runs_have_verdict_seed_and_date_with_failed_ones_first(bench):
    _, page, _ = bench
    tests = show("tests", PLAN / "bench.cdb")["tests"]
    rows = page.table("Runs")
    assert "171 runs: 161 passed, 10 failed, listed first" in page.lines
    assert [r[0] for r in rows] == ["ERROR"] * 10 + ["OK"] * 161
    assert [r[1:] for r in rows] == [
        [t["name"], t.get("seed", "-"), words.date_text(t["date"])]
        for passed in (False, True) for t in tests if t["passed"] is passed]
    assert {"-", "1"} <= {r[2] for r in rows}


def test_paper_gets_light_colours_and_whole_rows(bench):
    text, _, _ = bench
    rules = text[text.index("@media print"):text.index("</style>")]
    assert text.index("prefers-color-scheme: dark") < text.index("@media print")
    for rule in ("color-scheme: light;", "nav { display: none; }",
                 "thead { display: table-header-group; }", "tr { break-inside: avoid; }"):
        assert rule in rules


def _database(path, bins, runs):
    """A database with coverpoint cg.cp. ``bins``: name to hits; ``runs``: name to
    whether it passed."""
    from covsight.core.api import (
        FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT)
    from covsight.core.mem.mem_ucis import MemUCIS
    from covsight.core.ncdb.ncdb_writer import NcdbWriter

    mem = MemUCIS()
    for name, passed in runs.items():
        mem.createHistoryNode(None, name, name, HistoryNodeKind.TEST).setTestStatus(
            TestStatusT.OK if passed else TestStatusT.ERROR)
    src = SourceInfo(mem.createFileHandle("dut.sv", "."), 1, 0)
    du = mem.createScope("work.dut", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                         FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
    top = mem.createInstance("top", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                             FlagsT.INST_ONCE)
    cp = top.createCovergroup("cg", src, 1, SourceT.SV).createCoverpoint(
        "cp", src, 1, SourceT.SV)
    for name, hits in bins.items():
        cp.createBin(name, src, 1, hits, "0")
    NcdbWriter().write(mem, str(path))
    return path


def _waivers(tmp_path, *waivers):
    path = tmp_path / "w.json"
    path.write_text(json.dumps({"waivers": [
        {"scope_pattern": "**cp", **w} for w in waivers]}), encoding="utf-8")
    return path


def test_waivers_that_did_nothing_are_listed_too(tmp_path):
    db = _database(tmp_path / "a.cdb", {"hit": 1, "miss": 0}, {"t": True})
    waivers = _waivers(
        tmp_path, {"id": "same", "bin_pattern": "hit", "rationale": "one"},
        {"id": "same", "bin_pattern": "miss", "rationale": "two"},
        {"id": "all", "bin_pattern": "*", "rationale": ""},
        {"id": "none", "bin_pattern": "nosuch", "rationale": "four"},
        {"id": "gone", "bin_pattern": "miss", "rationale": "five", "status": "revoked"})
    page = Page(make(tmp_path, db, "--waivers", waivers))
    assert page.table("Waived bins") == [
        ["same", "waived, stale: its bins are hit, so it can go", "one",
         "cg.cp.hit (hit without the waiver)"],
        ["same", "waived, applied", "two", "cg.cp.miss"],
        ["all", "waived, applied", "no reason given",
         "cg.cp.miss\ncg.cp.hit (hit without the waiver)"],
        ["none", "waived, unmatched: there is no such bin", "four", "none"],
        ["gone", "waived, revoked: not applied", "five", "none"]]
    assert "No covergroup bin is left to hit" in page.lines


def _render(bins, waivers=()):
    from covsight.analysis import report_html
    summary = {"coverage_by_type": {"functional": {}, "code": {}}}
    data = {"bins": [{"covergroup": "cg", "coverpoint": "cp", "at_least": 1, "waiver": "", **b}
                     for b in bins], "waivers": list(waivers)}
    return Page("\n".join(report_html._gaps(data, summary) + report_html._waived(data)))


def test_bins_hit_only_by_failing_runs_and_excluded_ones_are_not_hidden():
    page = _render([
        {"bin": "f", "count": 3, "goal_met": True, "status": "unhit",
         "reason": "hit only by failing runs"},
        {"bin": "x", "count": 0, "goal_met": False, "status": "excluded",
         "reason": "excluded in the database"},
        {"bin": "h", "count": 1, "goal_met": True, "status": "hit", "reason": ""}])
    assert page.table("Gaps") == [["3 of 1", "cg.cp.f", "hit only by failing runs"]]
    assert page.table("Waived bins") == [["cg.cp.x"]]
    assert "1 bin excluded in the database, and not in the score" in page.lines
    assert "Gaps in code coverage are not listed here" in page.lines


def test_a_database_without_bins_or_runs_says_so(tmp_path):
    lines = Page(make(tmp_path, _database(tmp_path / "a.cdb", {}, {}))).lines
    assert "This database has no covergroup bins" in lines
    assert "No run is recorded in this database" in lines
    assert "No covergroup bin is left to hit" not in lines


def test_markup_in_runs_bins_and_waivers_is_shown_as_text(tmp_path):
    bad = "<script>x</script>&amp;\"'"
    db = _database(tmp_path / "a.cdb", {"<b>" + bad: 0, "<i>w": 0}, {"<u>" + bad: True})
    waivers = _waivers(tmp_path, {"id": "<s>" + bad, "bin_pattern": "<i>w",
                                  "rationale": "<em>" + bad})
    page = Page(make(tmp_path, db, "--waivers", waivers))
    assert not {"script", "b", "i", "u", "s", "em"} & set(page.tags)
    assert page.table("Gaps") == [["0 of 1", "cg.cp.<b>" + bad, "not hit"]]
    assert page.table("Waived bins") == [
        ["<s>" + bad, "waived, applied", "<em>" + bad, "cg.cp.<i>w"]]
    assert page.table("Runs")[0][1] == "<u>" + bad


def _plan(tmp_path, *testpoints):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"format_version": 1, "testpoints": list(testpoints)}),
                    encoding="utf-8")
    return path


def test_markup_is_shown_as_text(tmp_path):
    name = "<script>alert(1)</script> & \"q\" 'a' é"
    plan = _plan(tmp_path, {"name": name, "stage": "<b>V1", "tests": ["<i>t</i>"]},
                 {"name": "turned\u202eback", "stage": "V2", "tests": []})
    db = tmp_path / "a<u>&b.cdb"
    shutil.copyfile(PSS1, db)
    text = make(tmp_path, db, "--testplan", plan)
    page = Page(text)
    assert not {"script", "b", "i", "u"} & set(page.tags)
    rows = page.table("Testpoints")
    assert rows[0][0] == "<b>V1" and rows[0][2] == name and "<i>t</i>" in rows[0][3]
    assert rows[1][2] == "turned\N{REPLACEMENT CHARACTER}back"
    assert "Coverage report: a<u>&b.cdb" in page.lines


def test_without_a_plan_nothing_is_said_to_be_checked(tmp_path):
    page = Page(make(tmp_path, PSS1))
    assert "No testplan was given, so no testpoint and no gate was checked" in page.lines
    assert [h for h, _ in page.tables] == ["Summary", "Gaps", "Runs"]
    assert "There are no waivers" in page.lines


def test_a_plan_without_testpoints_passes_no_gate(tmp_path):
    page = Page(make(tmp_path, PSS1, "--testplan", _plan(tmp_path)))
    assert "This testplan has no testpoints: nothing was checked" in page.lines
    assert "No gate was checked" in page.lines
    assert not any("PASSED" in row for _, rows in page.tables for row in rows)


def test_testpoints_in_no_gate_are_counted(tmp_path):
    plan = _plan(tmp_path, {"name": "a", "stage": "V1", "na": True, "tests": []},
                 {"name": "b", "stage": "", "tests": []})
    lines = Page(make(tmp_path, PSS1, "--testplan", plan)).lines
    assert "1 testpoint without a stage: in no gate" in lines
    assert "1 testpoint marked as not applicable: not checked" in lines


def test_the_stored_plan_is_used(tmp_path):
    db = tmp_path / "with-plan.cdb"
    shutil.copyfile(PSS1, db)
    plan = _plan(tmp_path, {"name": "stored", "stage": "V1", "tests": []})
    r = covsight("testplan", "import", db, plan)
    assert r.returncode == 0, r.stderr
    page = Page(make(tmp_path, db))
    assert "Testplan: stored in the database" in page.lines
    assert [r[2] for r in page.table("Testpoints")] == ["stored"]


def test_standard_output_in_another_encoding(tmp_path):
    import os
    plan = _plan(tmp_path, {"name": "é€", "stage": "V1", "tests": []})
    r = covsight("report", PSS1, "-of", "html", "--testplan", plan,
                 env=dict(os.environ, PYTHONIOENCODING="latin-1", PYTHONUTF8="0"))
    assert r.returncode == 0, r.stderr
    assert Page(r.stdout.decode("ascii")).table("Testpoints")[0][2] == "é€"


@pytest.mark.parametrize("options, message", [
    (("-of", "html", "--testplan", "none.json"), "Error: testplan file not found: none.json\n"),
    (("-of", "html", "--waivers", "none.json"), "Error: none.json: No such file or directory\n"),
    (("-of", "json", "--testplan", "none.json"),
     "Error: --testplan and --waivers need the html output format (-of html)\n"),
    (("--waivers", "none.json"),
     "Error: --testplan and --waivers need the html output format (-of html)\n")])
def test_errors_are_one_line_and_keep_the_old_report(options, message, tmp_path):
    (tmp_path / "old").write_text("old")
    r = covsight("report", PSS1, "-o", "old", *options, cwd=tmp_path)
    assert (r.returncode, r.stdout, r.stderr.decode()) == (1, b"", message)
    assert (tmp_path / "old").read_text() == "old"
