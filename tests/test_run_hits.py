"""Per-run hits: `covsight show runs` and `covsight show bins --tests`."""
import json
from pathlib import Path

import pytest

from covsight.analysis import queries
from covsight.cli.main import main
from covsight.core.api import FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT
from covsight.core.mem import MemFactory

SHOW = Path(__file__).parent / "data" / "show"


def build(runs, bins=3, at_least=1):
    """One coverpoint; ``runs`` is (name, seed, {bin: hits} or None if not recorded)."""
    db = MemFactory.create()
    src = SourceInfo(db.createFileHandle("dut.sv", "."), 1, 0)
    du = db.createScope("work.dut", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                        FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
    top = db.createInstance("top", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                            FlagsT.INST_ONCE)
    cp = top.createCovergroup("cg", src, 1, SourceT.SV).createCoverpoint(
        "cp", src, 1, SourceT.SV)
    cp.setAtLeast(at_least)
    for b in range(bins):
        cp.createBin("b%d" % b, src, at_least,
                     sum((hits or {}).get(b, 0) for _, _, hits in runs), str(b))
    # A merge in front: runs are numbered among all history nodes
    db.createHistoryNode(None, "merge", "merge", HistoryNodeKind.MERGE)
    for i, (name, seed, hits) in enumerate(runs, 1):
        node = db.createHistoryNode(None, name, name, HistoryNodeKind.TEST)
        node.setTestStatus(TestStatusT.OK)
        if seed is not None:
            node.setSeed(seed)
        for b, n in (hits or {}).items():
            db.record_test_association(i, b, n)
    return db


def rows(data):
    return [(r["name"], r["bins_hit"], r["bins_added"], r["covered_bins"])
            for r in data["runs"]]


def show(capsys, monkeypatch, *args, view="runs"):
    monkeypatch.setattr("sys.argv", ["covsight", "show", view, *map(str, args)])
    assert not main()
    return capsys.readouterr().out


def test_bin_that_two_runs_cover_only_together():
    data = queries.runs(build([("a", "1", {0: 2, 1: 3}), ("b", "2", {0: 1})], at_least=3))
    assert rows(data) == [("a", 2, 1, 1), ("b", 1, 1, 2)]
    assert data["summary"] == {
        "total_runs": 2, "runs_with_hits": 2, "total_bins": 3,
        "covered_bins": 2, "covered_by_runs": 2}
    assert "note" not in data


@pytest.mark.parametrize("order, names", [
    (None, ["ten", "none", "word", "two", "hex"]),
    ("seed", ["two", "ten", "hex", "word", "none"])])
def test_seed_order_is_by_number(order, names):
    db = build([("ten", "10", {0: 1}), ("none", None, {0: 1}), ("word", "abc", {0: 1}),
                ("two", "2", {0: 1}), ("hex", "0x10", {0: 1})])
    assert [r["name"] for r in queries.runs(db, order=order)["runs"]] == names


def test_best_order_counts_hits_up_to_the_goal():
    db = build([("many", None, {0: 100}), ("wide", None, {0: 2, 1: 2, 2: 1}),
                ("rest", None, {2: 1}), ("nothing new", None, {0: 5})], at_least=2)
    assert rows(queries.runs(db, order="best")) == [
        ("wide", 3, 2, 2), ("rest", 1, 1, 3), ("many", 1, 0, 3), ("nothing new", 1, 0, 3)]


def test_unknown_order_is_an_error():
    with pytest.raises(ValueError):
        queries.runs(build([]), order="worst")


def kept(db):
    data = queries.runs(db, keep=True)
    assert data["summary"]["kept_runs"] == len(data["runs"])
    # covers what all runs cover
    assert data["summary"]["covered_by_runs"] == queries.runs(db)["summary"]["covered_by_runs"]
    return [r["name"] for r in data["runs"]]


def test_keep_both_runs_that_cover_a_bin_only_together():
    db = build([("half", None, {0: 1}), ("same", None, {1: 2}), ("wide", None, {0: 1, 1: 2})],
               at_least=2)
    assert kept(db) == ["wide", "half"]


def test_keep_no_run_for_a_bin_that_stays_below_its_goal():
    assert kept(build([("a", None, {0: 3}), ("b", None, {1: 2})], at_least=3)) == ["a"]


def test_keep_leaves_out_a_run_that_later_ones_make_up_for():
    # "first" helps most, but the other two cover its bins as well
    db = build([("first", None, {1: 1, 2: 1, 3: 1, 4: 1}), ("low", None, {0: 1, 1: 1, 2: 1}),
                ("high", None, {3: 1, 4: 1, 5: 1})], bins=6)
    assert queries.runs(db, order="best")["runs"][0]["name"] == "first"
    assert kept(db) == ["low", "high"]


def test_keep_nothing_when_nothing_is_covered():
    assert kept(build([("a", None, {0: 1})], at_least=2)) == []


def test_keep_does_not_judge_runs_without_hits():
    data = queries.runs(build([("old", "1", None), ("new", "2", {0: 1})]), keep=True)
    assert [r["name"] for r in data["runs"]] == ["new"]
    assert [r["name"] for r in data["runs_without_hits"]] == ["old"]
    assert "do not drop them" in data["note"]


def test_keep_is_best_first_only():
    with pytest.raises(ValueError, match="best first"):
        queries.runs(build([]), order="seed", keep=True)


def test_keep_text(capsys, monkeypatch):
    text = show(capsys, monkeypatch, "--keep", "-of", "text", SHOW / "runs.cdb")
    assert " of the 60 runs to cover the same 688 bins. A smaller set may exist.\n" in text


def test_runs_without_hits_are_never_said_to_add_nothing():
    data = queries.runs(build([("old", "1", None), ("new", "2", {0: 1})]))
    assert rows(data) == [("new", 1, 1, 1)]
    assert data["runs_without_hits"] == [{"name": "old", "seed": "1", "passed": True,
                                          "skipped": False}]
    assert data["note"].startswith("1 of 2 runs have no recorded hits")


def test_some_hits_missing_text(capsys, monkeypatch, tmp_path):
    from covsight.core.ncdb.ncdb_writer import NcdbWriter
    path = tmp_path / "some.cdb"
    NcdbWriter().write(build([("old", "1", None), ("new", "2", {0: 1})]), str(path))
    text = show(capsys, monkeypatch, "-of", "text", path)
    assert "1 of 2 runs have no recorded hits" in text and "merge.\n" in text
    assert "Runs without recorded hits:\n  old\n" in text
    assert "  1      1      1     2  new\n" in text


def test_no_hits_text_is_one_line_with_the_fix(capsys, monkeypatch):
    text = show(capsys, monkeypatch, "-of", "text", SHOW / "regress.cdb")
    (line,) = [ln for ln in text.splitlines() if "no recorded hits" in ln]
    assert line.startswith("60 of 60 runs") and "import their coverage files again" in line
    assert "stress_s1" not in text and "Added" not in text


def test_database_without_runs():
    data = queries.runs(build([]))
    assert data["runs"] == data["runs_without_hits"] == [] and "note" not in data


@pytest.mark.parametrize("order", ["seed", "best"])
def test_regression_of_60_seeds(order, capsys, monkeypatch):
    data = json.loads(show(capsys, monkeypatch, "--order", order, "-of", "json", SHOW / "runs.cdb"))
    total = [r["covered_bins"] for r in data["runs"]]
    assert len(total) == 60 and total[-1] == data["summary"]["covered_bins"] == 688
    assert (total[0], total[9]) == {"seed": (529, 644), "best": (543, 677)}[order]
    if order == "best":
        assert total.index(688) == 16


def test_bins_tests_lists_the_runs_with_most_hits_first():
    db = build([("a", "1", {0: 2}), ("b", None, {0: 5, 1: 1}), ("c", "3", {0: 2})])
    data = queries.bins(db, tests=True)
    assert [b["tests"] for b in data["bins"]] == [
        [{"name": "b", "hits": 5}, {"name": "a", "seed": "1", "hits": 2},
         {"name": "c", "seed": "3", "hits": 2}],
        [{"name": "b", "hits": 1}], []]
    assert data["total_runs"] == 3 and data["runs_without_hits"] == []
    assert "note" not in data and not any("hits_without_run" in b for b in data["bins"])


def test_bins_tests_with_filters_and_sort():
    db = build([("a", None, {0: 1, 2: 4}), ("b", None, {2: 1})])
    data = queries.bins(db, tests=True, min_hits=1, sort="count")
    assert [(b["bin"], [t["name"] for t in b["tests"]]) for b in data["bins"]] == [
        ("b2", ["a", "b"]), ("b0", ["a"])]


def test_bins_tests_says_which_hits_no_run_is_known_for(capsys, monkeypatch, tmp_path):
    from covsight.core.ncdb.ncdb_writer import NcdbWriter
    db = build([("old", "1", None), ("new", "2", {0: 4, 1: 1})])
    cp = queries.bins(db)["bins"]
    assert "tests" not in cp[0] and "hits_without_run" not in cp[0]
    # 3 more hits on b0 and 2 on b2, from the run without recorded hits
    from covsight.core.api import CoverTypeT
    from covsight.core.ncdb.dfs_util import dfs_scope_list
    items = [ci for s in dfs_scope_list(db) for ci in s.coverItems(CoverTypeT.CVGBIN)]
    items[0].getCoverData().data = 7
    items[2].getCoverData().data = 2
    data = queries.bins(db, tests=True)
    assert [b.get("hits_without_run") for b in data["bins"]] == [3, None, 2]
    assert [r["name"] for r in data["runs_without_hits"]] == ["old"]
    assert data["note"].startswith("1 of 2 runs have no recorded hits")
    path = tmp_path / "some.cdb"
    NcdbWriter().write(db, str(path))
    text = show(capsys, monkeypatch, "--tests", "-of", "text", path, view="bins")
    assert text.endswith("merge.\n\n"
                         "cg.cp.b0: 7 hits, goal 1, 1 of 2 runs\n"
                         "  4  new (seed 2)\n"
                         "  3  not known from which run\n"
                         "cg.cp.b1: 1 hits, goal 1, 1 of 2 runs\n"
                         "  1  new (seed 2)\n"
                         "cg.cp.b2: 2 hits, goal 1\n"
                         "  2  not known from which run\n")


def test_bins_tests_text_lists_all_runs_only_for_a_single_bin(capsys, monkeypatch):
    def text(match):
        return show(capsys, monkeypatch, "--tests", "-of", "text", "--match", match,
                    SHOW / "runs.cdb", view="bins")
    several, one = text("cg_arb.winner_pri.*"), text("cg_arb.winner_pri.p[0]")
    assert "  and 52 more runs\n" in several
    assert one.count("(seed ") == 57 and "more runs" not in one


def test_bins_tests_add_up_to_the_count_on_60_seeds(capsys, monkeypatch):
    data = json.loads(show(capsys, monkeypatch, "--tests", "-of", "json", SHOW / "runs.cdb", view="bins"))
    assert all(sum(t["hits"] for t in b["tests"]) == b["count"] for b in data["bins"])


def test_compare_counts_a_bin_as_covered_at_its_goal():
    def changes(old, new, old_bins=3, new_bins=3):
        d = queries.compare(build([("r", 1, old)], old_bins, at_least=3),
                            build([("r", 1, new)], new_bins, at_least=3))["bin_changes"]
        lists = [d["newly_covered_bins"], d["lost_coverage_bins"], d["new_bins"]]
        assert [len(x) for x in lists] == [
            d["newly_covered_count"], d["lost_coverage_count"], d["new_bins_count"]]
        return [[b.rsplit(".", 1)[1] for b in x] for x in lists]

    # b0 reaches its goal, b1 falls below it, b2 is hit but stays below
    assert changes({0: 1, 1: 3}, {0: 3, 1: 1, 2: 1}) == [["b0"], ["b1"], []]
    # Bins of one side only: b2 is covered, b3 has hits but too few
    more = {0: 3, 2: 3, 3: 1}
    assert changes({}, more, old_bins=2, new_bins=4) == [["b0", "b2"], [], ["b2", "b3"]]
    assert changes(more, {}, old_bins=4, new_bins=2) == [[], ["b0", "b2"], []]
