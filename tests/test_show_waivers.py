"""Waivers and failing runs in show bins, gaps and summary."""
import json

import pytest

from covsight.cli.main import main


def waiver(id, bin, **more):
    return {"id": id, "scope_pattern": "**", "bin_pattern": bin, "rationale": f"why {id}",
            **more}


@pytest.fixture
def show(tmp_path, monkeypatch, capsys):
    """Runs a show command on a database whose coverpoint cg.cp, in top.sub, has the bins
    hit, miss, never (neither is hit) and off (excluded)."""
    from covsight.core.api import (
        FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT as Status)
    from covsight.core.api.enums.cover_flags import EXCLUDED
    from covsight.core.mem.mem_ucis import MemUCIS
    from covsight.core.ncdb.ncdb_writer import NcdbWriter
    from covsight.core.ncdb.waivers import WaiverSet

    db = str(tmp_path / "cov.cdb")

    def build(failing, embedded):
        mem = MemUCIS()
        status = Status.ERROR if failing else Status.OK
        mem.createHistoryNode(None, "t", "t", HistoryNodeKind.TEST).setTestStatus(status)
        src = SourceInfo(mem.createFileHandle("dut.sv", "."), 1, 0)
        du = mem.createScope("work.dut", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                             FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
        top = mem.createInstance("top", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                                 FlagsT.INST_ONCE)
        sub = top.createInstance("sub", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                                 FlagsT.INST_ONCE)
        cp = sub.createCovergroup("cg", src, 1, SourceT.SV).createCoverpoint(
            "cp", src, 1, SourceT.SV)
        for i, (name, hits) in enumerate((("hit", 1), ("miss", 0), ("never", 0), ("off", 0))):
            item = cp.createBin(name, src, 1, hits, str(i))
            if name == "off":
                item.setCoverFlags(int(EXCLUDED))
        if embedded:
            mem._waivers = WaiverSet.from_dict({"waivers": list(embedded)})
        NcdbWriter().write(mem, db)

    def run(cmd, *args, embedded=(), waivers=None, failing=False):
        build(failing, embedded)
        if waivers is not None:
            path = tmp_path / "waivers.json"
            path.write_text(json.dumps({"waivers": waivers}))
            args += ("--waivers", str(path))
        monkeypatch.setattr("sys.argv", ["covsight", "show", cmd, db, *args])
        main()
        out = capsys.readouterr().out
        return json.loads(out) if "json" in args else out
    return run


JSON = ("-of", "json")
TWO = [waiver("W1", "miss"), waiver("W2", "never", kind="infeasible")]


def test_bins_have_the_verdict_of_closure(show):
    data = show("bins", *JSON, waivers=[*TWO, waiver("W3", "hit")])
    assert {b["bin"]: (b["status"], b["reason"], b["waiver"]) for b in data["bins"]} == {
        "hit": ("hit", "hit, although a waiver covers it", "W3"),
        "miss": ("waived", "why W1", "W1"),
        "never": ("infeasible", "why W2", "W2"),
        "off": ("excluded", "excluded in the database", ""),
    }
    assert [w["id"] for w in data["waivers"]] == ["W1", "W2", "W3"]


def test_bins_text_says_what_the_counts_do_not(show):
    out = show("bins", waivers=[TWO[0], waiver("W3", "hit")])
    assert "cg.cp.hit  (waiver W3 is stale)\n" in out
    assert "cg.cp.miss  (waived by W1: why W1)\n" in out
    assert "cg.cp.never\n" in out


def test_gaps_leave_out_waived_bins_and_count_them(show):
    data = show("gaps", *JSON, embedded=TWO)
    assert [b["bin"] for b in data["uncovered_bins"]] == ["off"]
    s = data["summary"]
    assert (s["uncovered_bins"], s["waived"], s["infeasible"]) == (3, 1, 1)
    out = show("gaps", embedded=TWO)
    assert "1 waived and 1 infeasible of these are not listed" in out
    assert "why W1" in out and "why W2" in out


def test_gaps_waived_lists_them(show):
    data = show("gaps", "--waived", *JSON, embedded=TWO)
    assert [(b["bin"], b["status"]) for b in data["uncovered_bins"]] == [
        ("miss", "waived"), ("never", "infeasible"), ("off", "excluded")]
    assert "cg.cp.miss  (waived by W1: why W1)" in show("gaps", "--waived", embedded=TWO)


def test_file_replaces_the_stored_waivers(show):
    data = show("gaps", *JSON, embedded=TWO, waivers=[])
    assert [b["bin"] for b in data["uncovered_bins"]] == ["miss", "never", "off"]
    assert data["waivers"] == []


def test_summary_adds_the_score_and_keeps_the_overall_figure(show):
    plain, data = show("summary", *JSON), show("summary", *JSON, waivers=TWO)
    assert data["overall_coverage"] == plain["overall_coverage"] == 25
    assert data["score"]["adjusted_percent"] == 100
    out = show("summary", waivers=TWO)
    assert "100.0% (1 of 1) without 1 waived and 1 infeasible bins" in out
    assert "why W1" in out


def test_bin_hit_only_by_a_run_that_does_not_count():
    """pss1.cdb has one run, of status MISSING, and knows what it hit."""
    import os
    from covsight.analysis import queries
    from covsight.core.ncdb.ncdb_ucis import NcdbUCIS

    db = NcdbUCIS(os.path.join(os.path.dirname(__file__), "data", "show", "pss1.cdb"))
    hit = [b for b in queries.bins(db)["bins"] if b["goal_met"]]
    assert {(b["status"], b["reason"]) for b in hit} == {("unhit", "hit only by skipped runs")}
    assert queries.gaps(db)["summary"]["covered_only_with_failing_runs"] == len(hit) == 216
    assert queries.summary(db)["score"]["hit"] == 0


def test_failing_run_without_recorded_hits_is_noted(show):
    for cmd in ("bins", "gaps", "summary"):
        assert "Note: 1 failing run without per-run hits" in show(cmd, failing=True)
