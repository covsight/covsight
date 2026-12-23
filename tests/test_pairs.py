"""queries.pairs: two databases side by side, covergroup by covergroup."""
import json
import re
import zipfile
from pathlib import Path

import pytest

from covsight.analysis import queries
from covsight.analysis.pair_names import load_pair_names
from covsight.analysis.pss_space import load_pss_space
from covsight.cli.format_detection import read_db
from tests.test_show_snapshots import run_cli

DATA = Path(__file__).parent / "data" / "pss_space"
SPACE = DATA / "space.json"
EXPECTED = json.loads((DATA / "expected-pairs.json").read_text())["pairs"]
RENAME = "coverpoints: [{covergroup: cg_stop, a: target, b: tgt}]"
CONTRADICTED = "pss_top::xfer_a::cg_xfer/tot_sz/zero"


@pytest.fixture
def compare(tmp_path):
    """``pairs`` of two files, databases of DATA by name or paths."""
    def run(a, b, names=None, space=None):
        if names is not None:
            (tmp_path / "names.yaml").write_text(names)
            names = load_pair_names(str(tmp_path / "names.yaml"))
        dbs = [read_db(str(DATA / f"{d}.cdb" if isinstance(d, str) else d), "ncdb")
               for d in (a, b)]
        result = queries.pairs(*dbs, names=names, pss_space=space and load_pss_space(str(space)))
        check_sums(result)
        return json.loads(json.dumps(result))
    return run


def check_sums(result):
    """Every bin and covergroup of both databases is somewhere, once."""
    for row in result["pairs"]:
        assert row["paired"] == sum(
            row[s] for s in ("both", "only_a", "only_b", "neither", "infeasible"))
    for state, rows in result["bins"].items():
        assert len(rows) == sum(r[state] for r in result["pairs"])
    for side in "ab":
        lone = [c for c in result["unpaired_covergroups"] if c["side"] == side]
        info = result[side]
        assert info["covergroups"] == len(result["pairs"]) + len(lone)
        assert info["unpaired_bins"] == (sum(c["bins"] for c in lone)
                                         + len(result["bins"]["unpaired_" + side]))
        assert info["bins"] == sum(r["paired"] for r in result["pairs"]) + info["unpaired_bins"]


def names_in_b(result, state, covergroup):
    return sorted("%s/%s/%s" % (b["covergroup"], b.get("coverpoint_b", b["coverpoint"]),
                                b.get("bin_b", b["bin"]))
                  for b in result["bins"][state] if b["covergroup"] == covergroup)


@pytest.mark.parametrize("case, a, names", [
    ("random_vs_targeted", "random", None), ("uvm_vs_targeted", "uvm", RENAME)])
def test_every_number_and_name_is_the_expected_one(case, a, names, compare):
    result = compare(a, "targeted", names, SPACE)
    rows = {r["covergroup"]: r for r in result["pairs"]}
    assert set(rows) == set(EXPECTED[case])
    for name, want in EXPECTED[case].items():
        row = rows[name]
        for key in ("paired", "hit_a", "hit_b", "both", "unpaired_a", "unpaired_b"):
            assert row[key] == want[key], (name, key)
        for key, state in (("only_a", "only_a"), ("only_b", "only_b"),
                           ("neither_feasible", "neither"), ("infeasible", "infeasible")):
            assert names_in_b(result, state, name) == want[key], (name, key)
    assert result["pss_space"]["contradictions"] == []
    assert all(b["excluded_by"][0]["line"] == 17 for b in result["bins"]["infeasible"])


def test_without_the_rename(compare):
    result = compare("uvm", "targeted", space=SPACE)
    row = {r["covergroup"]: r for r in result["pairs"]}["cg_stop"]
    assert [row[k] for k in ("paired", "hit_a", "hit_b", "unpaired_a", "unpaired_b")] == [
        39, 39, 34, 2, 2]
    assert {b["coverpoint"] for b in result["bins"]["unpaired_a"]
            if b["covergroup"] == "cg_stop"} == {"target"}
    assert result["a"]["covergroups"] == 28
    lone = result["unpaired_covergroups"]
    assert len(lone) == 26
    assert {(c["side"], c["reason"]) for c in lone} == {("a", "no partner")}


def test_without_an_export_impossible_bins_are_hit_by_neither(compare):
    result = compare("random", "targeted")
    row = {r["covergroup"]: r for r in result["pairs"]}["cg_xfer"]
    assert (row["neither"], row["infeasible"]) == (5, 0)
    assert "pss_space" not in result and "names" not in result


def test_runs(compare):
    result = compare("uvm", "targeted")
    for side, name in (("a", "uvm"), ("b", "targeted")):
        with zipfile.ZipFile(DATA / f"{name}.cdb") as z:
            history = json.loads(z.read("history.json"))
        assert result[side]["runs"] == sum(h["kind"] == "TEST" for h in history) > 0
    assert any("does not make it the better" in n for n in result["notes"])


def test_the_uvm_database_has_no_private_paths():
    with zipfile.ZipFile(DATA / "uvm.cdb") as z:
        text = b"".join(z.read(n) for n in z.namelist())
    assert not re.search(rb"/(packets|home|tmp)/|mballance", text)


def contradicted(tmp_path):
    """The export, with a bin that uvm and targeted hit marked as impossible."""
    space = json.loads(SPACE.read_text())
    for g in space["goals"]:
        if g["id"] == CONTRADICTED:
            g.update(infeasible=True, status="infeasible",
                     excluded_by=[{"file": "m.pss", "line": 5}])
    path = tmp_path / "space.json"
    path.write_text(json.dumps(space))
    return path


@pytest.mark.parametrize("a, b", [
    ("uvm", "random"), ("targeted", "random")])
def test_contradiction(a, b, compare, tmp_path):
    """Whichever side hit the bin is named, also one that has no PSS names."""
    path = contradicted(tmp_path)
    for pair in ((a, b), (b, a)):
        plain = compare(*pair, space=SPACE)
        result = compare(*pair, space=path)
        (found,) = result["pss_space"]["contradictions"]
        assert (found["coverpoint"], found["bin"]) == ("tot_sz", "zero")
        assert found["sides"] == [s for s in "ab" if found["hits_" + s]] != []
        assert found["excluded_by"] == [{"file": "m.pss", "line": 5}]
        assert "m.pss:5" in found["reason"]
        assert result["pairs"] == plain["pairs"]  # a hit stays a hit


# --- small databases -------------------------------------------------------------

@pytest.fixture
def make(tmp_path):
    """A database with {covergroup: {coverpoint: {bin: hits}}}, each bin's goal 2."""
    from covsight.core.api import (
        FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT)
    from covsight.core.mem.mem_ucis import MemUCIS
    from covsight.core.ncdb.ncdb_writer import NcdbWriter

    def run(name, covergroups, status=TestStatusT.OK):
        db = MemUCIS()
        db.createHistoryNode(None, "t", "t.cdb", HistoryNodeKind.TEST).setTestStatus(status)
        src = SourceInfo(db.createFileHandle("t.sv", "/rtl"), 1, 0)
        du = db.createScope("work.top", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                            FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
        top = db.createInstance("top", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                                FlagsT.INST_ONCE)
        for cg, points in covergroups.items():
            scope = top.createCovergroup(cg, src, 1, SourceT.SV)
            for cp, bins in points.items():
                point = scope.createCoverpoint(cp, src, 1, SourceT.SV)
                for b, hits in bins.items():
                    point.createBin(b, src, 2, hits, b)
        path = tmp_path / f"{name}.cdb"
        NcdbWriter().write(db, str(path))
        return path
    return run


BINS = {"cp": {"x": 2, "y": 0}}


def test_ambiguous_last_part(make, compare):
    a = make("a", {"p::cg": BINS, "q::cg": BINS, "p::other": BINS})
    b = make("b", {"r::cg": BINS, "r::other": BINS})
    result = compare(a, b)
    assert [r["covergroup"] for r in result["pairs"]] == ["other"]
    assert result["ambiguous"] == [{
        "covergroup": "cg", "a": [{"covergroup": "p::cg"}, {"covergroup": "q::cg"}],
        "b": [{"covergroup": "r::cg"}]}]
    assert {c["reason"] for c in result["unpaired_covergroups"]} == {"ambiguous"}

    result = compare(a, b, "covergroups: [{a: 'q::cg', b: cg}]")
    assert [(r["covergroup"], r["a"]) for r in result["pairs"]] == [
        ("cg", {"covergroup": "q::cg"}), ("other", {"covergroup": "p::other"})]
    assert result["ambiguous"] == [] and result["names"]["problems"] == []


def test_two_pairs_with_the_same_last_part_are_told_apart(make, compare):
    a = make("a", {"p::cg": BINS, "q::cg": BINS})
    b = make("b", {"r::cg": BINS, "s::cg": BINS})
    names = "covergroups: [{a: 'p::cg', b: 's::cg'}, {a: 'q::cg', b: 'r::cg'}]\n"
    result = compare(a, b, names + "bins: [{covergroup: cg, coverpoint: cp, a: x, b: y}]")
    assert [r["covergroup"] for r in result["pairs"]] == ["p::cg", "q::cg"]
    assert [p["problem"] for p in result["names"]["problems"]] == [
        'covergroup "cg" names 2 pairs']


def test_nothing_in_common(make, compare):
    result = compare(make("a", {"p::one": BINS}), make("b", {"p::two": BINS}), space=SPACE)
    assert result["pairs"] == []
    assert not any(result["bins"].values())
    assert result["a"]["unpaired_bins"] == result["b"]["unpaired_bins"] == 2
    assert "in either database" in result["pss_space"]["notes"][0]


def test_goal_and_failing_runs(make, compare):
    from covsight.core.api import TestStatusT
    result = compare(make("a", {"cg": {"cp": {"x": 1}}}),
                     make("b", {"cg": {"cp": {"x": 2}}}, TestStatusT.ERROR))
    (row,) = result["bins"]["only_b"]
    assert (row["hits_a"], row["goal_a"], row["hits_b"]) == (1, 2, 2)
    assert result["notes"] == ["1 of the 1 runs of B did not pass; their hits count here"]


def test_names_that_are_not_used_are_reported(make, compare):
    a = make("a", {"cg": {"cp": {"x": 2, "on": 0}, "same": {"z": 2}}, "lone": BINS})
    b = make("b", {"cg": {"cp2": {"x2": 2, "off": 0}, "same": {"z": 2}}})
    result = compare(a, b, """
covergroups:
  - {a: gone, b: cg}
coverpoints:
  - {covergroup: cg, a: cp, b: cp2}
  - {covergroup: cg, a: cp, b: same}
  - {covergroup: lone, a: cp, b: cp2}
  - {covergroup: none, a: cp, b: cp2}
bins:
  - {covergroup: cg, coverpoint: cp, a: on, b: off}
  - {covergroup: cg, coverpoint: cp2, a: x, b: x2}
  - {covergroup: cg, coverpoint: nope, a: x, b: x2}
""")
    names = result["names"]
    assert (names["entries"], names["used"]) == (8, 3)
    assert [(p["list"], p["entry"], p["problem"]) for p in names["problems"]] == [
        ("covergroups", 1, 'A has no "gone"'),
        ("coverpoints", 2, 'entry 1 names "cp" of A already'),
        ("coverpoints", 3, 'covergroup "lone" has no partner'),
        ("coverpoints", 4, 'covergroup "none" is in neither database'),
        ("bins", 3, 'covergroup "cg" has no paired coverpoint or cross "nope"')]
    (row,) = result["pairs"]
    assert (row["paired"], row["both"], row["neither"], row["unpaired_a"]) == (3, 2, 1, 0)
    assert result["bins"]["neither"][0]["bin_b"] == "off"


@pytest.mark.parametrize("text, why", [
    ("[1", "names file"), ("- a", "none of the lists"), ("", "none of the lists"),
    ("groups: []", '"groups" is not one'), ("bins: x", "not a list"),
    ("covergroups: [{a: x}]", "entry 1 of covergroups"),
    ("covergroups: [{a: x, b: }]", "entry 1 of covergroups"),
    ("covergroups: [{a: x, b: y, c: z}]", "nothing else"),
])
def test_wrong_names_file(text, why, tmp_path):
    path = tmp_path / "names.yaml"
    path.write_text(text)
    with pytest.raises(ValueError, match="names.yaml: not a names file") as e:
        load_pair_names(str(path))
    assert why in str(e.value)


# --- the command -----------------------------------------------------------------

UVM, TARGETED = str(DATA / "uvm.cdb"), str(DATA / "targeted.cdb")
FULL = ["--names", str(DATA / "names.yaml"), "--pss-space", str(SPACE)]


@pytest.fixture
def show(capsys):
    def run(*args):
        run_cli("show", "pairs", *map(str, args))
        return capsys.readouterr().out
    return run


def table(text):
    """The rows of the table: covergroup -> the ten numbers."""
    return {r[10]: r[:10] for r in map(str.split, text.splitlines())
            if len(r) > 10 and r[0].isdigit() and r[2].isdigit() and r[10].startswith("cg_")}


@pytest.mark.parametrize("case, a, options", [
    ("random_vs_targeted", DATA / "random.cdb", FULL[2:]), ("uvm_vs_targeted", UVM, FULL)])
def test_text_has_the_expected_numbers(case, a, options, show):
    got = table(show(a, TARGETED, *options))
    assert set(got) == set(EXPECTED[case])
    for name, want in EXPECTED[case].items():
        assert got[name] == [str(n) for n in (
            want["paired"], want["hit_a"], want["hit_b"], want["both"], len(want["only_a"]),
            len(want["only_b"]), len(want["neither_feasible"]), len(want["infeasible"]),
            want["unpaired_a"], want["unpaired_b"])]


def test_text_says_what_is_not_compared(show):
    text = show(UVM, TARGETED, *FULL)
    lines = text.splitlines()
    assert lines[0] == f"A: {UVM}  161 runs, 28 covergroups, 1018 bins"
    assert lines[1] == f"B: {TARGETED}  6 runs, 2 covergroups, 85 bins"
    assert "  170 bins of A have no partner in the pairs above" in lines
    assert "  26 covergroups of A have no partner, with 763 bins" in lines
    assert "%" not in text.replace(str(DATA), "")
    # Cutting the lists does not change what is said of the whole
    cut = show(UVM, TARGETED, *FULL, "-l", "0")
    assert "  170 bins of A have no partner in the pairs above" in cut
    assert "2 pairs of covergroups, none shown" in cut


def test_infeasible_bins_are_listed_unasked_and_unknown_without_an_export(show):
    text = show(UVM, TARGETED, *FULL)
    assert text.count("(ruled out by wb_dma_cov.pss:17)") == 3
    plain = show(UVM, TARGETED)
    assert {r[7] for r in table(plain).values()} == {"-"}
    assert "\nInfeasible\n" not in plain
    assert "not known without --pss-space" in show(UVM, TARGETED, "--list", "infeasible")


def test_list_prints_the_bins_asked_for(show, compare):
    result = compare("uvm", "targeted", RENAME, SPACE)
    text = show(UVM, TARGETED, *FULL, "--list", "only_b", "--list", "unpaired_a", "-of", "text")
    (row,) = result["bins"]["only_b"]
    assert (f"cg_stop.target.{row['bin']}  (B: tgt.{row['bin']})") in text
    for b in result["bins"]["unpaired_a"]:
        assert f"  {b['covergroup']}.{b['coverpoint']}.{b['bin']}\n" in text
    assert "Hit only in A" not in text and "Use --list" not in text
    everything = show(UVM, TARGETED, *FULL, "--list", "all", "-of", "text")
    for c in result["unpaired_covergroups"]:
        assert f"  {c['covergroup']}\n" in everything
    # Counts are for the lists that are there
    short = show(UVM, TARGETED, *FULL, "--list", "unpaired_a")
    assert "\nbins.unpaired_a: 20 of 170 shown\n" in short and "bins.both" not in short


def test_match_finds_the_names_of_both_sides(show):
    def found(pattern):
        data = json.loads(show(UVM, TARGETED, *FULL, "-of", "json", "-m", pattern))
        return data["bins"]["only_b"], [r["covergroup"] for r in data["pairs"]]
    assert found("cg_stop.target")[0] == found("cg_stop.tgt")[0] != []
    assert found("wb_dma_env_pkg")[1] == found("cg_*")[1] == ["cg_stop", "cg_xfer"]
    assert found("xfer_a::*")[1] == ["cg_xfer"]


def test_contradictions_come_first(show, tmp_path):
    text = show(DATA / "random.cdb", TARGETED, "--pss-space", contradicted(tmp_path))
    first, second = text.splitlines()[:2]
    assert first.startswith("CONTRADICTIONS (1)")
    assert "cg_xfer.tot_sz.zero" in second and "in B, although" in second and "m.pss:5" in second


def test_text_of_ambiguous_names_unused_entries_and_no_pair(make, show, tmp_path):
    a = make("a", {"p::cg": BINS, "q::cg": BINS})
    b = make("b", {"r::cg": BINS})
    names = tmp_path / "n.yaml"
    names.write_text("covergroups: [{a: gone, b: cg}]")
    text = show(a, b, "--names", names)
    assert "No covergroup of A has a partner in B: nothing is compared." in text
    assert "  cg\n    A: p::cg, q::cg\n    B: r::cg\n" in text
    assert 'Warning: entry 1 of covergroups is not used: A has no "gone"' in text
    assert "0 of its 1 entries used" in text
    assert "  1 covergroup of B has no partner, with 2 bins" in text


def test_each_database_has_its_own_format(show):
    verilator = DATA.parent / "vltcov" / "labs_opts.dat"
    for pair in ((TARGETED, verilator), (verilator, TARGETED)):
        data = json.loads(show(*pair, "-of", "json"))
        assert [data[s]["database"] for s in "ab"] == [str(p) for p in pair]
        assert data["a" if pair[0] == TARGETED else "b"]["bins"] == 85
