"""Skipped tests did not run: they are counted apart from passed and failed ones.

A file says so in one of two ways: the status MISSING, or, as ``pssc test`` up
to 0.8.0 writes it, the status OK and the attribute ``pssunit.status`` = skip.
"""
import json
import re

import pytest

from covsight.analysis import queries, report_html, words
from covsight.analysis.metrics import CoverageMetrics
from covsight.cli.main import main
from covsight.core.api import FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT
from covsight.core.mem import MemFactory
from covsight.core.ncdb.ncdb_writer import NcdbWriter

OK, ERROR, MISSING = TestStatusT.OK, TestStatusT.ERROR, TestStatusT.MISSING


def build(form, runs, design="dut"):
    """``runs`` is (name, how it ended, {bin: hits} or None if not recorded)."""
    db = MemFactory.create()
    src = SourceInfo(db.createFileHandle("dut.sv", "."), 1, 0)
    du = db.createScope("work." + design, src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                        FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
    top = db.createInstance("top" if design == "dut" else design, src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                            FlagsT.INST_ONCE)
    cp = top.createCovergroup("cg", src, 1, SourceT.SV).createCoverpoint(
        "cp", src, 1, SourceT.SV)
    cp.setAtLeast(1)
    for b in range(2):
        cp.createBin("b%d" % b, src, 1, sum((h or {}).get(b, 0) for _, _, h in runs), str(b))
    for i, (name, end, hits) in enumerate(runs):
        node = db.createHistoryNode(None, name, name, HistoryNodeKind.TEST)
        node.setTestStatus({"pass": OK, "fail": ERROR,
                            "skip": MISSING if form == "status" else OK}[end])
        if end == "skip" and form == "attribute":
            node.setAttribute("pssunit.status", "skip")
        for b, n in (hits or {}).items():
            db.record_test_association(i, b, n)
    return db


RUNS = [("a", "pass", {0: 1}), ("b", "skip", None), ("c", "fail", {1: 1}), ("d", "skip", None)]


@pytest.fixture(params=["status", "attribute"])
def form(request):
    return request.param


@pytest.fixture
def show(form, tmp_path, capsys):
    def run(command, *options, runs=RUNS):
        path = tmp_path / "x.cdb"
        NcdbWriter().write(build(form, runs), str(path))
        with pytest.MonkeyPatch.context() as mp:
            mp.setattr("sys.argv", ["covsight", "show", command, str(path), *options])
            main()
        return capsys.readouterr().out
    return run


def test_show_tests_text(show):
    lines = show("tests", "-of", "text").splitlines()
    assert "4 tests: 1 passed, 2 skipped, 1 failed" in lines
    assert [(x.split()[0], x.split()[-1]) for x in lines[-4:]] == [
        ("OK", "a"), ("SKIPPED", "b"), ("ERROR", "c"), ("SKIPPED", "d")]


def test_show_tests_text_without_skips_is_as_before(show):
    assert "2 tests: 1 passed, 1 failed\n" in show("tests", "-of", "text", runs=RUNS[::2])


@pytest.mark.parametrize("command", ["tests", "summary"])
def test_json(show, form, command):
    data = json.loads(show(command, "-of", "json"))
    data = data if command == "tests" else data["tests"]
    counts = data["summary"] if command == "tests" else data
    assert {k: counts[k] for k in ("total_tests", "passed", "failed", "skipped")} == {
        "total_tests": 4, "passed": 1, "failed": 1, "skipped": 2}
    raw = MISSING if form == "status" else OK
    assert [(t["name"], t["passed"], t["skipped"], t["status"]) for t in data["tests"]] == [
        ("a", True, False, OK), ("b", False, True, raw),
        ("c", False, False, ERROR), ("d", False, True, raw)]


def test_show_summary_text(show):
    text = show("summary", "-of", "text")
    assert "4 tests (1 passed, 2 skipped, 1 failed)\n" in text
    assert sum(x.startswith("SKIPPED ") for x in text.splitlines()) == 2


def test_metrics(form):
    assert [t.status for t in CoverageMetrics(build(form, RUNS)).tests()] == [
        "PASSED", "SKIPPED", "FAILED", "SKIPPED"]


def test_runs_ask_for_no_new_import_of_a_skipped_test(show):
    data = json.loads(show("runs", "-of", "json"))
    assert [(r["name"], r["passed"], r["skipped"]) for r in data["runs"]] == [
        ("a", True, False), ("c", False, False)]
    assert [(r["name"], r["passed"], r["skipped"]) for r in data["runs_without_hits"]] == [
        ("b", False, True), ("d", False, True)]
    assert "note" not in data
    assert "note" not in json.loads(show("bins", "--tests", "-of", "json"))
    assert "  b (skipped)\n" in show("runs", "-of", "text")


def test_runs_note_counts_only_tests_that_ran(show):
    data = json.loads(show("runs", "-of", "json", runs=RUNS + [("e", "pass", None)]))
    assert data["note"].startswith("1 of 3 runs have no recorded hits")


def test_a_bin_hit_only_by_a_failing_run_says_so(form):
    b1 = queries.bins(build(form, RUNS[::2]))["bins"][1]
    assert (b1["status"], b1["reason"]) == ("unhit", "hit only by failing runs")


@pytest.mark.parametrize("others, who", [
    ([], "skipped runs"), ([("f", "fail", {0: 1})], "failing or skipped runs")])
def test_a_bin_hit_only_for_a_skipped_test_says_so(form, others, who):
    db = build(form, [("a", "pass", {0: 1}), ("b", "skip", {1: 1})] + others)
    b1 = queries.bins(db)["bins"][1]
    assert (b1["status"], b1["reason"]) == ("unhit", "hit only by " + who)


def test_pairs_tell_skipped_from_not_passed(form):
    result = queries.pairs(build(form, RUNS), build(form, [("a", "skip", None)]))
    a, b = result["a"], result["b"]
    assert (a["runs"], a["runs_not_passed"], a["runs_skipped"]) == (4, 3, 2)
    assert words.pair_side(a).startswith("4 runs (1 did not pass, 2 skipped), ")
    assert words.pair_side(b).startswith("1 run (1 skipped), ")
    assert result["notes"][1:] == [
        "1 of the 4 runs of A did not pass; their hits count here",
        "2 of the 4 runs of A were skipped; any hits recorded for them count here",
        "1 of the 1 runs of B was skipped; any hits recorded for them count here"]


def test_the_report_lists_them_after_the_failed_ones(form):
    text = report_html.render(build(form, RUNS), "x.cdb")
    assert "4 tests (1 passed, 2 skipped, 1 failed)" in text
    assert "4 runs: 1 passed, 2 skipped, 1 failed; failed ones first, then skipped ones" in text
    runs = text[text.index('id="runs"'):]
    assert re.findall(r'<td class="w (\w+)">(\w+)</td><td>(\w)</td>', runs) == [
        ("bad", "ERROR", "c"), ("except", "SKIPPED", "b"), ("except", "SKIPPED", "d"),
        ("good", "OK", "a")]
