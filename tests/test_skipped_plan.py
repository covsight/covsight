"""Every output gives the same verdict on a testpoint whose test was skipped: not run.

This includes a test that must fail, also beside ordinary tests that passed.

From real files, for both ways a file marks a skip, and again after ``covsight merge``.
"""
import json
import re
import warnings
from xml.etree import ElementTree

import pytest

from covsight.cli.main import main
from covsight.core.ncdb.ncdb_writer import NcdbWriter
from covsight.tui.app import GatesScreen, TestpointScreen
from tests.test_skipped import build
from tests.tui import support

RUNS = [("a", "pass", {0: 1}), ("b", "skip", None), ("c", "fail", None),
        ("d", "skip", {1: 1}), ("s_1", "pass", None), ("s_2", "skip", None)]
#: testpoint, stage, its tests, its coverage -> the verdict and the reason
ROWS = [
    ("ran", "V1", ["a"], None, "tests_only", "1 test passed; no coverage named"),
    ("one", "V2", ["b"], None, "not_run", "not run: b (skipped)"),
    ("some", "V2", ["a", "b"], None, "not_run", "not run: b (skipped)"),
    ("seeds", "V2", ["s_*"], None, "not_run", "not run: s_* (skipped: s_2)"),
    ("absent", "V2", ["nope"], None, "not_run", "not run: nope"),
    ("hits", "V2", ["a"], "top.cg.cp.b1", "open", "1 of 1 bin not hit: cg.cp.b1"),
    ("bug_skipped", "V2", ["a"], None, "not_run", "must-fail test not run: b (skipped)"),
    ("bug_absent", "V2", ["a"], None, "not_run", "must-fail test not run: nope"),
    ("bug_only", "V2", [], None, "not_run", "must-fail test not run: b (skipped)"),
    ("bug_some", "V2", ["a"], None, "not_run", "must-fail test not run: b (skipped)"),
    ("bug_hits", "V2", ["a"], "top.cg.cp.b0", "not_run", "must-fail test not run: b (skipped)"),
    ("failed", "V3", ["b", "c"], None, "failing", "failed: c"),
    ("bug_failed", "V3", ["c"], None, "failing", "failed: c"),
]
#: testpoint -> its tests that must fail
MUST_FAIL = {"bug_skipped": ["b"], "bug_absent": ["nope"], "bug_only": ["b"],
             "bug_some": ["c", "b"], "bug_hits": ["b"], "bug_failed": ["b"]}
BLOCKING = [name for name, stage, *_ in ROWS if stage == "V2"]


def covsight(*args):
    """The exit code of a command."""
    with pytest.MonkeyPatch.context() as mp, warnings.catch_warnings():
        warnings.simplefilter("ignore")  # that two designs differ is the point
        mp.setattr("sys.argv", ["covsight", *map(str, args)])
        try:
            return main() or 0
        except SystemExit as e:
            return e.code or 0


@pytest.fixture(params=["status", "attribute"])
def form(request):
    return request.param


def merged(form, tmp_path, runs, design="dut"):
    """The file x.cdb of RUNS, merged after one with ``runs``, so that its tests move."""
    NcdbWriter().write(build(form, RUNS), str(tmp_path / "x.cdb"))
    NcdbWriter().write(build(form, runs, design), str(tmp_path / "first.cdb"))
    out = tmp_path / "merged.cdb"
    assert covsight("merge", tmp_path / "first.cdb", tmp_path / "x.cdb", "-o", out) == 0
    return out


@pytest.fixture(params=["file", "merged", "merged with another design"])
def origin(request):
    return request.param


@pytest.fixture
def two_designs(origin):
    return origin == "merged with another design"


@pytest.fixture
def db(origin, two_designs, form, tmp_path):
    if origin == "file":
        NcdbWriter().write(build(form, RUNS), str(tmp_path / "x.cdb"))
        return tmp_path / "x.cdb"
    return merged(form, tmp_path, [("y", "pass", {0: 1}), ("z", "pass", None)],
                  "other" if two_designs else "dut")


@pytest.fixture
def plan(tmp_path):
    path = tmp_path / "plan.json"
    path.write_text(json.dumps({"format_version": 1, "testpoints": [
        dict(name=name, stage=stage, **({"tests": tests} if tests else {}),
             **({"must_fail_tests": MUST_FAIL[name]} if name in MUST_FAIL else {}),
             **({"coverage": [{"type": "functional", "path": bins}]} if bins else {}))
        for name, stage, tests, bins, _, _ in ROWS]}))
    return path


@pytest.fixture
def verdicts(two_designs):
    """testpoint -> its state and reason; a bin is named with its design if there are two."""
    prefix = "top.cg." if two_designs else "cg."
    return {name: (state, reason.replace("cg.", prefix))
            for name, _, _, _, state, reason in ROWS}


def test_closure_and_its_gate(db, plan, verdicts, capsys):
    assert covsight("testplan", "closure", db, "--testplan", plan, "--stage", "V2") == 1
    out, err = capsys.readouterr()
    assert "Stage V2 gate BLOCKED by 10 of 11 rows: " + ", ".join(BLOCKING[:5]) in err
    for name, (state, reason) in verdicts.items():
        assert re.search(r"^V\d +%s +%s +%s$" % (name, state, re.escape(reason)), out, re.M)
    assert covsight("testplan", "closure", db, "--testplan", plan, "--stage", "V1") == 0


def test_closure_json(db, plan, verdicts, capsys):
    assert covsight("testplan", "closure", db, "--testplan", plan, "--stage", "V2",
                    "-of", "json") == 1
    rows = {t["name"]: t for t in json.loads(capsys.readouterr().out)["testpoints"]}
    assert {n: (t["status"], t["reason"]) for n, t in rows.items()} == verdicts
    tests = {n: [(i["name"], i["status"], i["passed"], i["skipped"], i["never_ran"])
                 for i in rows[n]["tests"]] for n in ("some", "seeds", "absent")}
    assert tests == {
        "some": [("a", "passed", 1, 0, []), ("b", "not_run", 0, 1, ["b"])],
        "seeds": [("s_*", "not_run", 1, 1, ["s_2"])],
        "absent": [("nope", "not_run", 0, 0, [])]}


def test_junit(db, plan, verdicts, tmp_path):
    out = tmp_path / "r.xml"
    assert covsight("testplan", "export-junit", db, "--testplan", plan, "-o", out) == 0
    suite = ElementTree.parse(out).getroot()
    assert (suite.get("failures"), suite.get("skipped")) == (str(len(ROWS) - 1), "0")
    failures = {c.get("name"): c.find("failure") for c in suite.iter("testcase")}
    assert failures.pop("ran") is None
    assert {n: (f.get("type"), f.text.splitlines()[0]) for n, f in failures.items()} == {
        n: v for n, v in verdicts.items() if n != "ran"}


def test_report(db, plan, verdicts, tmp_path):
    out = tmp_path / "r.html"
    assert covsight("report", db, "-of", "html", "--testplan", plan, "-o", out) == 0
    text = out.read_text()
    gates = re.findall(r'<td class="stage">(V\d)</td><td class="w \w+">(PASSED|BLOCKED)</td>', text)
    assert gates == [("V1", "PASSED"), ("V2", "BLOCKED"), ("V3", "BLOCKED")]
    rows = re.findall(r'<td class="w (\w+)">([\w ]+)</td><td class="name">(\w+)</td>'
                      r'<td>([^<]*)</td>', text)
    for name in [n for n, (state, _) in verdicts.items() if state == "not_run"]:
        shown = {row for row in rows if row[2] == name}
        assert shown == {("bad", "not run", name, verdicts[name][1])}


#: testpoint -> what the pane says of its first test, where those that did not run are
PANES = {
    "one": "This test was skipped, so it did not run",
    "some": "This test was skipped, so it did not run",
    "seeds": "1 run passed, 0 failed, 1 skipped; a test that was skipped did not run",
    "absent": "No run of this test is in the database",
    "bug_skipped": "This test was skipped, so it did not run",
    "bug_absent": "No run of this test is in the database",
    "bug_some": "This test was skipped, so it did not run",
}


def test_viewer(db, plan, verdicts, tmp_path, monkeypatch):
    waivers = tmp_path / "waivers.json"
    waivers.write_text('{"format_version": 1, "waivers": []}')
    monkeypatch.setitem(support.PLANS, db, (plan, waivers))

    async def script(app, pilot):
        view = app.main.view
        assert {t["name"]: (t["status"], t["reason"]) for t in view.items} == verdicts
        names = [t["name"] for t in view.items]
        for name, expect in PANES.items():
            await pilot.press("home", *["down"] * names.index(name), "enter")
            assert isinstance(app.screen, TestpointScreen)
            assert app.screen.testpoint["name"] == name
            assert expect in " ".join(support.lines(app)), name
            await pilot.press("escape")
        await pilot.press("v")
        assert isinstance(app.screen, GatesScreen)
        text = "\n".join(support.lines(app))
        assert re.search(r"V1 +PASSED", text) and re.search(r"V2 +BLOCKED", text)
    support.drive(db, script, view="testplan", size=(130, 40))


def test_a_test_that_ran_in_the_other_file_has_run(form, plan, tmp_path, capsys):
    db = merged(form, tmp_path, [("b", "pass", None), ("s_2", "pass", None)])
    covsight("testplan", "closure", db, "--testplan", plan, "-of", "json")
    rows = {t["name"]: t["status"] for t in json.loads(capsys.readouterr().out)["testpoints"]}
    assert {n: rows[n] for n in ("one", "some", "seeds")} == dict.fromkeys(
        ("one", "some", "seeds"), "tests_only")
