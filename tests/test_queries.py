"""covsight.analysis.queries: usable without the command line."""
import json
import os

import pytest

from covsight.analysis import queries
from covsight.core.ext import FormatRegistry

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "show")


def open_db(name):
    return FormatRegistry().get_db_format("ncdb").fmt_if.read(
        os.path.join(DATA, name + ".cdb"))


@pytest.mark.parametrize("name", [n for n in queries.__all__ if n not in ("closure", "compare", "pairs", "select")])
def test_query_returns_json_data_and_prints_nothing(name, capsys):
    db = open_db("pss1")
    try:
        query = getattr(queries, name)
        data = query(db)
        json.dumps(data)
        # The database stays open, and a second query gives the same answer.
        assert query(db) == data
    finally:
        db.close()
    out = capsys.readouterr()
    assert (out.out, out.err) == ("", "")
    if name != "source":  # its snapshot leaves out machine-dependent text
        with open(os.path.join(DATA, "expect", "pss1.%s.json" % name.replace("_", "-"))) as fp:
            expect = json.load(fp)
        del expect["database"]
        expect.pop("list_counts", None)  # added by select, not by the query
        assert data == expect


def test_compare_takes_two_open_databases():
    db1, db2 = open_db("pss1"), open_db("pss2")
    try:
        data = queries.compare(db1, db2)
    finally:
        db1.close()
        db2.close()
    with open(os.path.join(DATA, "expect", "pss1-pss2.compare.json")) as fp:
        expect = json.load(fp)
    assert data == {k: expect[k] for k in data}


def test_every_overall_percentage_names_its_method():
    db = open_db("regress")
    try:
        summary = queries.summary(db)
        gaps = queries.gaps(db)["summary"]
        overall = queries.metrics(db)["metrics"]["overall"]
    finally:
        db.close()
    assert summary["overall_method"] == overall["overall_method"] == "covergroup_mean"
    assert summary["overall_coverage"] == overall["overall_coverage"]
    assert gaps["overall_method"] == "bins"
    assert gaps["overall_coverage"] == pytest.approx(688 / 1018 * 100)
    assert summary["statistics"]["bin_coverage"] == pytest.approx(gaps["overall_coverage"])
    assert overall["coverage_percentage"] == pytest.approx(gaps["overall_coverage"])


def test_closure_returns_json_data_and_prints_nothing(capsys):
    from covsight.core.ncdb.testplan import Testplan, Testpoint

    plan = Testplan(testpoints=[Testpoint("t", "V1", tests=["no_such_test"])])
    db = open_db("pss1")
    try:
        data = queries.closure(db, plan, stage="V1")
        assert json.loads(json.dumps(data)) == data
        assert queries.closure(db, plan, stage="V1") == data
    finally:
        db.close()
    assert data["stage_gate"]["blocking"] == [
        {"name": "t", "stage": "V1", "status": "not_run", "reason": "not run: no_such_test"}]
    out = capsys.readouterr()
    assert (out.out, out.err) == ("", "")


def test_metrics_and_hotspots_tell_crosses_from_coverpoints():
    db = open_db("regress")
    try:
        functional = queries.metrics(db)["metrics"]["functional"]
        hotspots = queries.hotspots(db, limit=1000)
        crosses = {(cg["name"], cr["name"]) for cg in queries.covergroups(db)["covergroups"]
                   for cr in cg["crosses"]}
    finally:
        db.close()
    assert functional["total_crosses"] == len(crosses) > 0
    for kind in ("coverpoints", "crosses"):
        assert functional["total_" + kind] == sum(
            functional[p + kind] for p in ("fully_covered_", "partially_covered_", "empty_"))
    for key in ("incomplete_coverpoints", "high_value_targets"):
        items = hotspots["hotspots"][key]
        assert any("cross" in it for it in items)
        for it in items:
            assert it.get("cross", False) == ((it["covergroup"], it["coverpoint"]) in crosses)
    assert "'covsight show gaps" in hotspots["recommendations"][-1]
