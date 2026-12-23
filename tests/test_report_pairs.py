"""`covsight report -of html --pair`: the comparison of two regressions in the page."""
import json

import pytest

from covsight.analysis import words
from tests.pair_data import DATA, SPACE, contradicted, maker
from tests.test_report_html import Page, covsight, make

UVM = ("uvm", "--names", DATA / "names.yaml", "--pss-space", SPACE)
RANDOM = ("random", "--pss-space", SPACE)
FIELDS = ("paired", "hit_a", "hit_b", "both", "only_a", "only_b", "neither", "infeasible",
          "unpaired_a", "unpaired_b")
COMPARISON = "Comparison of two regressions"
NOTES = "Notes on the comparison"


def page_and_json(tmp_path, a, b, *options):
    text = make(tmp_path, a, "--pair", b, *options)
    data = json.loads(covsight("show", "pairs", a, b, *options, "-of", "json",
                               check=True).stdout)
    return text, Page(text), data


@pytest.mark.parametrize("a, options", [(p[0], p[1:]) for p in (UVM, RANDOM)])
def test_numbers_and_bins_are_those_of_show_pairs(a, options, tmp_path):
    text, page, data = page_and_json(tmp_path, DATA / f"{a}.cdb", DATA / "targeted.cdb", *options)
    assert page.table(COMPARISON) == [
        [words.pair_name(r)] + [str(r[f]) for f in FIELDS] for r in data["pairs"]]
    listed = 0
    for state, bins in data["bins"].items():
        sides = "ab" if not state.startswith("unpaired") else state[-1]
        expected = [["%d of %d" % (b["hits_" + s], b["goal_" + s]) for s in sides]
                    + [words.pair_bin(b)] + ([b["reason"]] if state == "infeasible" else [])
                    for b in bins]
        if expected:
            assert page.table(words.PAIR_LISTS[state]) == expected
        listed += len(bins)
    assert listed == sum(r["paired"] + r["unpaired_a"] + r["unpaired_b"] for r in data["pairs"])
    assert sum(r["infeasible"] for r in data["pairs"]) == 3
    notes = page.table(NOTES)
    assert [n[2] for n in notes if n[0] == "infeasible"] == ["ruled out by wb_dma_cov.pss:17"] * 3
    assert len([n for n in notes if n[0] == "only in A"]) == data["a"]["unpaired_covergroups"]
    for side in "ab":
        assert any(line.startswith("%s: " % side.upper())
                   and line.endswith(words.pair_side(data[side])) for line in page.lines)
    # The page is sent on: no folder of this machine
    assert str(DATA) not in text


def test_what_is_not_compared_is_said_before_the_table(tmp_path):
    text, page, data = page_and_json(tmp_path, DATA / "uvm.cdb", DATA / "targeted.cdb", *UVM[1:])
    line = "Not compared: " + "; ".join(words.pairs_left_out(data, "below"))
    assert line in page.lines and data["a"]["unpaired_covergroups"] == 26
    assert text.index(line) < text.index('<table class="pairs">') < text.index('id="summary"')


def test_without_an_export_infeasible_is_unknown(tmp_path):
    page = Page(make(tmp_path, DATA / "random.cdb", "--pair", DATA / "targeted.cdb"))
    assert {r[1 + FIELDS.index("infeasible")] for r in page.table(COMPARISON)} == {"-"}
    assert "Not known without --pss-space" in page.lines
    assert any(line.startswith("Infeasible bins are not known") for line in page.lines)


def test_contradictions_come_first(tmp_path):
    text, page, data = page_and_json(tmp_path, DATA / "uvm.cdb", DATA / "targeted.cdb",
                                     *UVM[1:3], "--pss-space", contradicted(tmp_path))
    (found,) = data["pss_space"]["contradictions"]
    first, pairs = [rows[1:] for h, rows in page.tables if h == COMPARISON]
    assert first == [[words.pair_bin(found), found["reason"]]]
    title = "CONTRADICTIONS (1): hit, but impossible according to space.json"
    assert title in page.lines
    assert text.index(title) < text.index("Not compared: ")
    # It keeps its place among the bins that both hit, and says what is wrong with it
    row, = [r for r in page.table(words.PAIR_LISTS["both"]) if r[2] == words.pair_bin(found)]
    assert row[3].startswith("Contradiction: hit, although ruled out by m.pss:5")
    assert len(pairs) == len(data["pairs"])


def test_ambiguous_names_and_covergroups_without_a_partner(tmp_path):
    new = maker(tmp_path)
    a = new("a", {"p::cg": {"cp": {"x": 2}}, "q::cg": {"cp": {"x": 0}}})
    b = new("b", {"r::cg": {"cp": {"x": 2}}, "other": {"cp": {"x": 2}}})
    page = Page(make(tmp_path, a, "--pair", b))
    assert "No covergroup of A has a partner in B: nothing is compared" in page.lines
    notes = page.table(NOTES)
    assert ["ambiguous", "cg"] in [n[:2] for n in notes]
    assert any(n[0] == "only in B" and n[1].endswith("other") for n in notes)


def test_markup_in_names_is_shown_as_text(tmp_path):
    new, bad = maker(tmp_path), "<script>alert(1)</script>&amp;\"'"
    groups = {"cg" + bad: {"cp" + bad: {bad: 2, "never" + bad: 0}}}
    a = new("a", {**groups, "lone" + bad: {"cp": {"x": 2}}})
    b = new("b", groups)
    text, page, data = page_and_json(tmp_path, a, b)
    assert "<script" not in text and "script" not in page.tags
    assert page.table(words.PAIR_LISTS["both"])[0][2].endswith("cp%s.%s" % (bad, bad))
    assert page.table(words.PAIR_LISTS["neither"])[0][2].endswith("never" + bad)
    assert any("lone" + bad in n[1] for n in page.table(NOTES))


def test_without_the_option_there_is_no_trace_of_it(tmp_path):
    text = make(tmp_path, DATA / "uvm.cdb")
    assert "pairs" not in text and "Compar" not in text


@pytest.mark.parametrize("options, message", [
    (("-of", "html", "--names", "n.yaml"),
     "Error: --names is for the comparison: give the other database with --pair\n"),
    (("--pss-space", "s.json"),
     "Error: --pss-space is for the comparison: give the other database with --pair\n"),
    (("--pair", "b.cdb"), "Error: --pair needs the html output format (-of html)\n"),
    (("-of", "html", "--pair", DATA / "random.cdb", "--names", "none.yaml"), "none.yaml"),
    (("-of", "html", "--pair", "none.cdb"), "none.cdb")])
def test_errors_are_one_line_and_keep_the_old_report(options, message, tmp_path):
    (tmp_path / "old").write_text("old")
    r = covsight("report", DATA / "uvm.cdb", "-o", "old", *options, cwd=tmp_path)
    error = r.stderr.decode()
    assert (r.returncode, r.stdout, error.count("\n")) == (1, b"", 1)
    assert error.startswith("Error: ") and message in error
    assert (tmp_path / "old").read_text() == "old"
