"""--limit and --match, the same on every covsight show list."""
import json
import os

import pytest

from covsight.analysis import queries
from covsight.analysis.queries.select import LISTS, name_matcher, select
from covsight.cli.cmd_show import _SHOW_IMPLS
from tests.test_show_snapshots import (  # noqa: F401 (fixture)
    DATA, TWO_DATABASES, databases, run_cli)

REGRESS = os.path.join(DATA, "regress.cdb")


def show(capsys, command, *args):
    run_cli("show", command, *args)
    return capsys.readouterr().out


@pytest.mark.parametrize("pattern,name,expect", [
    ("arb", "pkg::cg_arb.cp.b", True),
    ("CG_ARB.cp", "pkg::cg_arb.cp.b", True),
    ("cg_*", "pkg::cg_arb.cp.b", True),
    ("cg_*", "my_cg_arb.cp.b", False),
    ("cg_ar?.*.b", "pkg::cg_arb.cp.b", True),
    ("*_arb", "pkg::cg_arb.cp.b", True),
    ("*_ar", "pkg::cg_arb.cp.b", False),
    ("dma*.sv", "rtl/dma_ch.sv", True),
    ("ch[3]", "cg.cp.ch[3]", True),
    ("c?[3]", "cg.cp.ch[3]", True),
    ("ch[3]", "cg.cp.ch3", False),
    (None, "anything", True),
])
def test_name_matcher(pattern, name, expect):
    assert name_matcher(pattern)(name) is expect


def test_every_command_with_a_list_is_covered():
    assert set(LISTS) == set(_SHOW_IMPLS) - {"metrics"} | {"closure"}  # testplan closure


@pytest.mark.parametrize("command", sorted(set(LISTS) - {"closure"}))
@pytest.mark.parametrize("db", ["regress", "cov_top"])
def test_limit_counts_what_it_leaves_out(command, db, databases, capsys):  # noqa: F811
    paths = [databases[db]] * (2 if command in TWO_DATABASES else 1)
    if command in TWO_DATABASES and db == "regress":
        paths[0] = databases["pss1"]
    big = json.loads(show(capsys, command, "-of", "json", "-l", "1000000", *paths))
    cut = json.loads(show(capsys, command, "-of", "json", "-l", "1", *paths))
    none = json.loads(show(capsys, command, "-of", "json", "-m", "no such name", *paths))
    assert set(cut["list_counts"]) == set(LISTS[command])
    for path, n in cut["list_counts"].items():
        total = n["total"]
        assert n == {"shown": min(1, total), "matched": total, "total": total}
        assert big["list_counts"][path] == {"shown": total, "matched": total, "total": total}
        assert none["list_counts"][path] == {"shown": 0, "matched": 0, "total": total}
        a, b, c = big, cut, none
        for key in path.split("."):
            a, b, c = a[key], b[key], c[key]
        assert c == []
        if command != "hierarchy":
            assert len(a) == total and b == a[:1]
    if command != "hotspots":  # has a limit without being asked
        del big["list_counts"]
        assert big == json.loads(show(capsys, command, "-of", "json", *paths))
    # Text output works on short and empty lists, and gives the counts too.
    for opt in (["-l", "1"], ["-m", "no such name"]):
        if command == "pairs":  # counts only the lists that it prints
            opt = [*opt, "--list", "all"]
        text = show(capsys, command, "-of", "text", *opt, *paths)
        for path, n in cut["list_counts"].items():
            assert "\n%s: " % path in text
            assert "%d" % n["total"] in text.split("\n%s: " % path)[1].split("\n")[0]


def test_match_is_applied_before_limit(capsys):
    data = json.loads(show(capsys, "gaps", "-of", "json", "--match", "cg_bus_err.*",
                           "--limit", "2", REGRESS))
    counts = data["list_counts"]["uncovered_bins"]
    assert counts["shown"] == len(data["uncovered_bins"]) == 2
    assert 2 < counts["matched"] < counts["total"] == data["summary"]["uncovered_bins"]
    assert all(r["covergroup"].endswith("::cg_bus_err") for r in data["uncovered_bins"])


def test_hierarchy_keeps_the_parents_of_a_match():
    leaf = {"name": "b", "type": "instance", "depth": 2}
    tree = {"hierarchy": [
        {"name": "top", "type": "instance", "depth": 0, "child_count": 2, "children": [
            {"name": "x", "type": "instance", "depth": 1},
            {"name": "u_a", "type": "instance", "depth": 1, "child_count": 1,
             "children": [leaf]}]}]}
    before = json.dumps(tree)
    got = select("hierarchy", tree, match="b*")
    assert got["hierarchy"] == [
        {"name": "top", "type": "instance", "depth": 0, "child_count": 2, "children": [
            {"name": "u_a", "type": "instance", "depth": 1, "child_count": 1,
             "children": [leaf]}]}]
    assert got["list_counts"]["hierarchy"] == {"shown": 1, "matched": 1, "total": 4}
    # The first nodes in the order they are printed, without the cut children.
    got = select("hierarchy", tree, limit=1)
    assert got["hierarchy"] == [
        {"name": "top", "type": "instance", "depth": 0, "child_count": 2}]
    assert json.dumps(tree) == before


@pytest.mark.parametrize("value", ["-1", "many"])
def test_bad_limit_is_a_usage_error(value, capsys):
    with pytest.raises(SystemExit) as e:
        run_cli("show", "gaps", "--limit", value, REGRESS)
    assert e.value.code == 2
    assert "--limit" in capsys.readouterr().err


@pytest.mark.parametrize("fmt", ["lcov", "cobertura"])
def test_exports_refuse_to_be_cut(fmt, databases, capsys):  # noqa: F811
    with pytest.raises(SystemExit):
        run_cli("show", "code-coverage", "-of", fmt, "--limit", "1", databases["cov_top"])
    assert "do not apply to %s" % fmt in capsys.readouterr().err


def test_queries_give_every_hotspot_without_a_limit():
    from covsight.core.ext import FormatRegistry
    db = FormatRegistry().get_db_format("ncdb").fmt_if.read(REGRESS)
    try:
        data = queries.hotspots(db, limit=None)
        assert len(data["hotspots"]["incomplete_coverpoints"]) > 10
        assert queries.select("hotspots", data, limit=10)["hotspots"] == \
            queries.hotspots(db)["hotspots"]
    finally:
        db.close()
