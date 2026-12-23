"""--pss-space: the bins that a PSS model rules out, in show summary, gaps and bins."""
import json
import re
import zipfile
from pathlib import Path

import pytest

from covsight.cli.main import main

DATA = Path(__file__).parent / "data" / "pss_space"
TARGETED, RANDOM = str(DATA / "targeted.cdb"), str(DATA / "random.cdb")
SPACE = json.loads((DATA / "space.json").read_text())
XFER = "pss_top::xfer_a::cg_xfer/"
IMPOSSIBLE = {"<fix,w65_255>", "<fix,w256_4094>", "<fix,max>"}
COMMANDS = ("summary", "gaps", "bins")
LINE = [{"file": "m.pss", "line": 5}]


@pytest.fixture
def show(tmp_path, monkeypatch, capsys):
    """Runs a show command with an export; JSON unless ``text``."""
    def run(cmd, db, space, *args, waivers=None, text=False):
        path = tmp_path / "space.json"
        path.write_text(space if isinstance(space, str) else json.dumps(space))
        if waivers is not None:
            (tmp_path / "w.json").write_text(json.dumps({"waivers": waivers}))
            args += ("--waivers", str(tmp_path / "w.json"))
        monkeypatch.setattr("sys.argv", ["covsight", "show", cmd, db, "--pss-space", str(path),
                                         *(() if text else ("-of", "json")), *args])
        main()
        out = capsys.readouterr().out
        return out if text else json.loads(out)
    return run


def goal(id, infeasible=True, status=None, excluded_by=LINE, **more):
    return {"id": id, "infeasible": infeasible, "excluded_by": excluded_by,
            "status": status or ("infeasible" if infeasible else "feasible"), **more}


def space(*goals, **more):
    return {"plan_hash": SPACE["plan_hash"], "goals": list(goals), **more}


def changed(id, **fields):
    """The export with other fields in one goal."""
    goals = [{**g, **fields} if g["id"] == id else g for g in SPACE["goals"]]
    assert goals != SPACE["goals"]
    return {**SPACE, "goals": goals}


@pytest.fixture
def small(tmp_path):
    """A database with the coverpoint top.cg.cp."""
    from covsight.core.api import (
        FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT)
    from covsight.core.mem.mem_ucis import MemUCIS
    from covsight.core.ncdb.ncdb_writer import NcdbWriter

    def build(*bins):
        """``bins``: name, hits, goal"""
        mem = MemUCIS()
        mem.createHistoryNode(None, "t", "t", HistoryNodeKind.TEST).setTestStatus(
            TestStatusT.OK)
        src = SourceInfo(mem.createFileHandle("dut.sv", "."), 1, 0)
        du = mem.createScope("work.dut", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                             FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
        top = mem.createInstance("top", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                                 FlagsT.INST_ONCE)
        cp = top.createCovergroup("cg", src, 1, SourceT.SV).createCoverpoint(
            "cp", src, 1, SourceT.SV)
        for i, (name, hits, at_least) in enumerate(bins):
            cp.setAtLeast(at_least)
            cp.createBin(name, src, at_least, hits, str(i))
        path = str(tmp_path / "small.cdb")
        NcdbWriter().write(mem, path)
        return path
    return build


@pytest.mark.parametrize("db, hit", [(TARGETED, 75), (RANDOM, 51)])
def test_infeasible_bins_with_their_line(show, db, hit):
    line = [{"file": "wb_dma_cov.pss", "line": 17}]
    for cmd in COMMANDS:
        data = show(cmd, db, SPACE)
        found = data["pss_space"]["infeasible_bins"]
        assert {b["bin"] for b in found} == IMPOSSIBLE and len(found) == 3
        assert all(b["excluded_by"] == line and b["coverpoint"] == "inc_src_x_tot"
                   and b["reason"] == "ruled out by wb_dma_cov.pss:17" for b in found)
        assert data["pss_space"]["contradictions"] == data["pss_space"]["notes"] == []
        assert show(cmd, db, SPACE, text=True).count(
            ">  ruled out by wb_dma_cov.pss:17") == 3
    bins = show("bins", db, SPACE)["bins"]
    assert {b["bin"] for b in bins if b["status"] == "infeasible"} == IMPOSSIBLE
    score = show("summary", db, SPACE)["score"]
    assert (score["hit"], score["adjusted_total"], score["infeasible"]) == (hit, 82, 3)
    assert f"({hit} of 82) without 0 waived and 3 infeasible" in show(
        "summary", db, SPACE, text=True)
    assert not IMPOSSIBLE & {b["bin"] for b in show("gaps", db, SPACE)["uncovered_bins"]}


def test_a_hit_bin_is_a_contradiction(show):
    export = changed(XFER + "tot_sz/zero", infeasible=True, status="infeasible",
                     excluded_by=LINE)
    for cmd in COMMANDS:
        data = show(cmd, TARGETED, export, "--match", "nothing", "--limit", "0")
        assert list(data)[:2] == ["database", "pss_space"]
        found, = data["pss_space"]["contradictions"]
        assert (found["bin"], found["count"], found["status"], found["excluded_by"]) == (
            "zero", 3, "contradiction", LINE)
        text = show(cmd, TARGETED, export, text=True)
        assert text.startswith("CONTRADICTIONS (1): ")
        assert "tot_sz.zero  hit 3 times, although ruled out by m.pss:5\n" in text
    bins = show("bins", TARGETED, export)["bins"]
    assert [b["status"] for b in bins if (b["coverpoint"], b["bin"]) == ("tot_sz", "zero")] == [
        "contradiction"]
    # Its hits still count
    score = show("summary", TARGETED, export)["score"]
    assert (score["hit"], score["adjusted_total"], score["infeasible"]) == (75, 82, 3)


def test_hits_below_the_goal_contradict_and_are_not_accepted(show, small):
    db, export = small(("few", 1, 5), ("none", 0, 5)), space(goal("top::cg/cp/few"))
    waiver = {"id": "W1", "scope_pattern": "**", "bin_pattern": "few", "rationale": "rare"}
    data = show("gaps", db, export, waivers=[waiver])
    assert [(b["bin"], b["status"]) for b in data["uncovered_bins"]] == [
        ("few", "contradiction"), ("none", "unhit")]
    assert (data["summary"]["waived"], data["summary"]["infeasible"]) == (0, 0)
    assert "waiver W1 covers it too: rare" in data["pss_space"]["contradictions"][0]["reason"]
    score = show("summary", db, export, waivers=[waiver])["score"]
    assert (score["hit"], score["waived"], score["adjusted_total"]) == (0, 0, 2)


def test_hits_of_failing_runs_contradict(show, tmp_path):
    """The database knows which run hit what, and all its runs failed."""
    from covsight.core.api import TestStatusT
    db = str(tmp_path / "failed.cdb")
    with zipfile.ZipFile(TARGETED) as old, zipfile.ZipFile(db, "w") as new:
        for name in old.namelist():
            text = old.read(name)
            if name == "history.json":
                text = re.sub(rb'("(?:test_)?status": ?)\d+', rb"\g<1>%d" % TestStatusT.ERROR, text)
            new.writestr(name, text)
    before = show("gaps", db, space(goal("no/such/bin")))["summary"]
    export = space(goal(XFER + "tot_sz/zero"))
    data = show("gaps", db, export)
    found, = data["pss_space"]["contradictions"]
    assert found["count"] == 3 and found["status"] == "contradiction"
    assert "does not count hits of failing runs" in found["reason"]
    assert show("summary", db, export)["score"]["hit"] == 0
    assert data["summary"]["covered_only_with_failing_runs"] == 75
    assert before["covered_only_with_failing_runs"] == 75


@pytest.mark.parametrize("kinds", [("waived", "infeasible"), ("infeasible", "waived")])
def test_a_waiver_on_the_same_bin(show, kinds):
    waivers = [{"id": f"W-{k}", "scope_pattern": "**", "bin_pattern": "<fix,max>", "kind": k,
                "rationale": f"why {k}"} for k in kinds]
    data = show("summary", TARGETED, SPACE, waivers=waivers)
    score = data["score"]
    assert (score["waived"], score["infeasible"], score["adjusted_total"]) == (0, 3, 82)
    assert len(data["waivers"]) == 2
    b, = (b for b in data["pss_space"]["infeasible_bins"] if b["bin"] == "<fix,max>")
    assert b["reason"] == (f"ruled out by wb_dma_cov.pss:17; waiver W-{kinds[0]} covers it too: "
                           f"why {kinds[0]}")


def test_what_a_goal_says(show, small):
    db = small(*((n, 0, 1) for n in ("unknown", "bare", "two", "a*", "ab", "x/y")))
    export = space(goal("top::cg/cp/unknown", status="unknown"),
                   goal("top::cg/cp/bare", excluded_by=[]),
                   goal("top::cg/cp/two", excluded_by=[*LINE, {"file": "n.pss", "line": 7}]),
                   goal("top::cg/cp/a*", new={"field": 1}), goal("top::cg/cp/x/y"),
                   another=[1])
    bins = {b["bin"]: (b["status"], b["reason"]) for b in show("bins", db, export)["bins"]}
    assert bins == {
        "unknown": ("unhit", "not hit"),
        "bare": ("infeasible", "ruled out by the PSS model (the export names no constraint)"),
        "two": ("infeasible", "ruled out by m.pss:5 and n.pss:7"),
        "a*": ("infeasible", "ruled out by m.pss:5"),
        "ab": ("unhit", "not hit"),
        "x/y": ("infeasible", "ruled out by m.pss:5"),
    }


def test_bins_that_the_database_lacks(show, small):
    db = small(("b", 0, 1))
    export = space(goal("top::cg/cp/b"), goal("top::cg/cp/gone"), goal("top::cg/cp/ok", False))
    data = show("gaps", db, export)["pss_space"]
    assert data["not_in_database"] == ["top::cg/cp/gone"] and data["notes"] == []
    out = show("gaps", db, export, "--limit", "0", text=True)
    assert "1 of its 2 infeasible bins are not in the database" in out


def test_an_export_of_another_model(show, small):
    for cmd in COMMANDS:
        assert "does not belong to it" in show(cmd, small(("b", 0, 1)), SPACE, text=True)


def test_another_plan(show):
    for cmd in COMMANDS:
        note, = show(cmd, TARGETED, {**SPACE, "plan_hash": "other"})["pss_space"]["notes"]
        assert "another version of the model" in note


@pytest.mark.parametrize("text, says", [
    ("PSS", "it is not JSON"),
    ("[]", 'no "goals" list'),
    ('{"goals": []}', 'no "plan_hash"'),
    (json.dumps(space({"id": 3})), 'goal 1 has no "id"'),
    (json.dumps(space(goal("cg/cp"))), "is not covergroup/coverpoint/bin"),
    (json.dumps(space({"id": "a/b/c"})), 'no "infeasible"'),
    (json.dumps(space(goal("a/b/c", excluded_by=[{"line": 1}]))), '"excluded_by"'),
    (json.dumps(space(goal("a/b/c"), goal("a/b/c", False))), "is there twice"),
])
def test_not_an_export(show, capsys, text, says):
    with pytest.raises(SystemExit):
        show("gaps", TARGETED, text)
    err = capsys.readouterr().err
    assert says in err and "space.json: not an export" in err and err.count("\n") == 1
