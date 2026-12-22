"""Covergroups below the top-level instances count in every view."""
import json

import pytest

from covsight.analysis import CoverageReportBuilder, queries
from covsight.analysis.metrics import CoverageMetrics
from covsight.analysis.totals import covergroup_totals
from covsight.cli.main import main
from covsight.core.api import FlagsT, ScopeTypeT, SourceInfo, SourceT
from covsight.core.mem import MemFactory
from covsight.core.ncdb.ncdb_writer import NcdbWriter

SUB, DEEP = "top.u_sub", "top.u_sub.u_deep"


def build(sub_hits=0, tops=("top",)):
    """cg at 100% in each top; below the first, cg at 0% and cg_deep at 50%."""
    db = MemFactory.create()
    src = SourceInfo(db.createFileHandle("dut.sv", "."), 1, 0)
    du = db.createScope("work.dut", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                        FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)

    def instance(parent, name):
        return parent.createInstance(name, src, 1, SourceT.SV,
                                     ScopeTypeT.INSTANCE, du, FlagsT.INST_ONCE)

    def covergroup(inst, name, *counts):
        cp = inst.createCovergroup(name, src, 1, SourceT.SV).createCoverpoint(
            "cp", src, 1, SourceT.SV)
        for i, n in enumerate(counts):
            cp.createBin("b%d" % i, src, 1, n, str(i))

    insts = [instance(db, name) for name in tops]
    for inst in insts:
        covergroup(inst, "cg", 1, 1)
    sub = instance(insts[0], "u_sub")
    covergroup(sub, "cg", sub_hits, sub_hits)
    covergroup(instance(sub, "u_deep"), "cg_deep", 1, 0)
    return db


def test_total_counts_a_nested_covergroup_at_0():
    db = build()
    report = CoverageReportBuilder.build(db)
    assert [(c.instname, c.instance, c.coverage) for c in report.covergroups] == [
        ("cg", None, 100.0), (SUB + ".cg", SUB, 0.0), (DEEP + ".cg_deep", DEEP, 50.0)]
    assert report.coverage == 50.0
    assert list(report.covergroup_m) == [c.instname for c in report.covergroups]
    s = queries.summary(db)
    assert s["overall_coverage"] == 50.0
    assert (s["statistics"]["covered_bins"], s["statistics"]["total_bins"]) == (3, 6)
    assert (covergroup_totals(db).covered, covergroup_totals(db).total) == (3, 6)


def test_rows_name_the_instance_only_when_nested():
    db = build()
    assert [(b["covergroup"], b.get("instance")) for b in queries.bins(db)["bins"]] == [
        ("cg", None)] * 2 + [("cg", SUB)] * 2 + [("cg_deep", DEEP)] * 2
    assert "instance" not in queries.bins(db)["bins"][0]
    assert [b.get("instance") for b in queries.gaps(db)["uncovered_bins"]] == [SUB, SUB, DEEP]
    assert [c.get("instance") for c in queries.covergroups(db)["covergroups"]] == [None, SUB, DEEP]
    assert [c["instance"] for c in queries.hotspots(db)["hotspots"]["low_coverage_covergroups"]] == [
        SUB, DEEP]
    assert [c.path for c in CoverageMetrics(db).coverpoint_stats()] == [
        "cg/cp", SUB + ".cg/cp", DEEP + ".cg_deep/cp"]


def test_covergroup_filter_takes_the_name_with_or_without_instance():
    assert queries.bins(build(), covergroup="cg")["total_bins"] == 4
    assert queries.bins(build(), covergroup=SUB + ".cg")["total_bins"] == 2


def test_same_name_in_two_top_level_instances():
    report = CoverageReportBuilder.build(build(tops=("top", "tb")))
    assert [c.instname for c in report.covergroups] == [
        "top.cg", SUB + ".cg", DEEP + ".cg_deep", "tb.cg"]


def test_compare_keeps_same_named_covergroups_apart():
    d = queries.compare(build(), build(sub_hits=1))
    assert [(c["covergroup"], c.get("instance"), c["status"])
            for c in d["covergroup_changes"]] == [
        ("cg", None, "unchanged"), ("cg", SUB, "modified"), ("cg_deep", DEEP, "unchanged")]
    assert d["bin_changes"]["newly_covered_bins"] == [SUB + ".cg.cp.b0", SUB + ".cg.cp.b1"]


@pytest.fixture(scope="module")
def cdb(tmp_path_factory):
    path = str(tmp_path_factory.mktemp("nested") / "nested.cdb")
    NcdbWriter().write(build(), path)
    return path


@pytest.fixture
def run(monkeypatch, capsys):
    def run(*args):
        monkeypatch.setattr("sys.argv", ["covsight", *args])
        main()
        return capsys.readouterr().out
    return run


@pytest.mark.parametrize("command", ["covergroups", "gaps", "hotspots", "bins"])
def test_text_and_match_use_the_instance(command, cdb, run):
    out = run("show", command, cdb, "-of", "text", "--match", SUB + ".cg")
    assert SUB + ".cg" in out and DEEP not in out


def test_reports_name_the_instance(cdb, run):
    data = json.loads(run("report", cdb, "-of", "json"))
    assert [(c["name"], c["instname"]) for c in data["covergroups"]] == [
        ("cg", "cg"), ("cg", SUB + ".cg"), ("cg_deep", DEEP + ".cg_deep")]
    assert SUB + ".cg" in run("report", cdb, "-of", "text")
