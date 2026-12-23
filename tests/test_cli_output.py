"""Errors, closed pipes and the text output of the covsight command."""
import json
import os
import shutil
import subprocess
import sys

import pytest

from covsight.cli.main import build_parser, error_line
from tests.test_show_snapshots import DATA, TWO_DATABASES, run_cli

REGRESS = os.path.join(DATA, "regress.cdb")
PSS1 = os.path.join(DATA, "pss1.cdb")
PSS2 = os.path.join(DATA, "pss2.cdb")


def fails(capsys, *args):
    """stderr of a command that must exit with status 1."""
    with pytest.raises(SystemExit) as e:
        run_cli(*args)
    assert e.value.code == 1
    return capsys.readouterr().err


@pytest.mark.parametrize("args", [
    ("show", "gaps", "MISSING"),
    ("show", "gaps", "-if", "ncdb", "MISSING"),
    ("show", "compare", REGRESS, "MISSING"),
    ("show", "pairs", REGRESS, "MISSING"),
    ("report", "MISSING"),
    ("merge", "-o", "OUT", "MISSING"),
    ("convert", "-o", "OUT", "MISSING"),
])
@pytest.mark.parametrize("name", ["none.cdb", "none"])
def test_missing_file(args, name, tmp_path, capsys):
    path = str(tmp_path / name)
    args = [{"MISSING": path, "OUT": str(tmp_path / "out")}.get(a, a) for a in args]
    assert fails(capsys, *args) == "Error: %s: No such file or directory\n" % path


@pytest.mark.parametrize("args", [
    ("show", "gaps"), ("show", "compare", REGRESS), ("show", "pairs", REGRESS),
    ("report",)])
def test_unreadable_file_is_named(args, tmp_path, capsys):
    path = tmp_path / "junk.cdb"
    path.write_text("not a database\n")
    err = fails(capsys, *args, str(path))
    assert err.startswith("Error: Cannot read '%s' as ncdb: " % path)
    assert err.count("\n") == 1


@pytest.mark.parametrize("args", [
    ("--debug", "show", "gaps"), ("show", "--debug", "gaps"), ("show", "gaps", "--debug")])
def test_debug_prints_the_traceback(args, tmp_path, capsys):
    err = fails(capsys, *args, str(tmp_path / "none.cdb"))
    assert err.startswith("Traceback") and "\nError: " in err


def test_error_line():
    assert error_line(ValueError("two\n  lines")) == "Error: two lines"
    assert error_line(KeyError("Format 'x' not found")) == "Error: Format 'x' not found"
    # Not meant for users: say what it is, and how to see more
    assert error_line(KeyError("x")) == "Error: KeyError: 'x' (use --debug for the traceback)"
    assert error_line(AssertionError()).startswith("Error: AssertionError")


def test_show_without_a_view_is_a_usage_error(capsys):
    with pytest.raises(SystemExit) as e:
        run_cli("show")
    assert e.value.code == 2
    assert "usage: covsight show" in capsys.readouterr().err


@pytest.mark.skipif(not shutil.which("head"), reason="needs head")
@pytest.mark.parametrize("fmt", ["json", "text"])
@pytest.mark.parametrize("lines", ["0", "1"])
def test_pipe_to_head(fmt, lines):
    # regress has more bins than a pipe holds, so covsight does meet the closed end
    p = subprocess.Popen([sys.executable, "-m", "covsight.cli", "show", "bins", "-of", fmt, REGRESS],
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    head = subprocess.run(["head", "-n", lines], stdin=p.stdout, stdout=subprocess.PIPE)
    p.stdout.close()
    err = p.stderr.read()
    p.stderr.close()
    assert p.wait() == 141
    assert err == b""
    assert head.stdout.count(b"\n") == int(lines)


def both(capsys, *args):
    """The JSON and the text of the same show command."""
    out = []
    for fmt in ("json", "text"):
        run_cli("show", *args, "-of", fmt)
        out.append(capsys.readouterr().out)
    assert len(out[1]) < len(out[0])
    return json.loads(out[0]), out[1].splitlines()


@pytest.mark.parametrize("command,key,hits_goal", [
    ("gaps", "uncovered_bins", True), ("bins", "bins", True), ("tests", "tests", False)])
def test_one_row_per_entry(command, key, hits_goal, capsys):
    data, text = both(capsys, command, REGRESS)
    rows = text[4:]
    assert len(rows) == len(data[key]) > 50
    for row, entry in zip(rows, data[key]):
        if hits_goal:
            assert row.split()[:2] == [str(entry["count"]), str(entry["at_least"])]
            assert row.endswith("  %s.%s.%s" % (entry["covergroup"], entry["coverpoint"], entry["bin"]))
        else:
            assert row.split()[0] == "OK" and row.endswith("  " + entry["name"])


@pytest.mark.parametrize("bins", [False, True])
def test_covergroups_rows(bins, capsys):
    data, text = both(capsys, "covergroups", *(["-b"] if bins else []), REGRESS)
    rows = iter(text[4:])
    for cg in data["covergroups"]:
        st = cg["statistics"]
        assert next(rows).split() == [
            "%.2f%%" % cg["coverage"], str(st["covered_bins"]), str(st["total_bins"]),
            str(cg["weight"]), "covergroup", cg["name"]]
        for kind, items in (("coverpoint", cg["coverpoints"]), ("cross", cg["crosses"])):
            for it in items:
                row = next(rows).split()
                assert row[0] == "%.2f%%" % it["coverage"]
                assert row[3:] == [kind, "%s.%s" % (cg["name"], it["name"])]
                if not bins:
                    assert row[1:3] == [str(it["covered_bin_count"]), str(it["bin_count"])]
                for b in it.get("bins", []):
                    assert next(rows).split(None, 3) == [
                        str(b["count"]), str(b["at_least"]), "bin",
                        "%s.%s.%s" % (cg["name"], it["name"], b["name"])]
    assert list(rows) == []


def test_summary_metrics_and_hotspots_text(capsys):
    _, text = both(capsys, "summary", PSS1)
    assert text[1] == "Overall: 36.87% (mean over covergroups)"
    assert any(r.split() == ["covergroup", "bins", "216", "575", "37.57%"] for r in text)
    assert any(r.split() == ["line", "38", "92", "41.30%"] for r in text)
    assert any(r.split() == ["MISSING", "20261208153305", "pss_top::cov.1"] for r in text)
    _, text = both(capsys, "metrics", PSS1)
    assert "Bins: 216 of 575 covered (37.57%), 359 uncovered" in text
    assert "Coverpoints: 45; 10 full (22.22%), 26 partial, 9 empty" in text
    data, text = both(capsys, "hotspots", REGRESS)
    for entries in data["hotspots"].values():
        for e in entries:
            name = ".".join([e["covergroup"]] + ([e["coverpoint"]] if "coverpoint" in e else []))
            assert any(r.endswith("  " + name) for r in text)


def test_compare_text(capsys):
    data, text = both(capsys, "compare", PSS1, PSS2)
    assert text[1] == "Overall: 36.87% -> 36.61% (-0.26, mean over covergroups)"
    assert text[2] == "Bins: 3 newly covered, 4 no longer covered, 0 new"
    lost = data["bin_changes"]["lost_coverage_bins"]
    start = text.index("Bins no longer covered") + 1
    assert text[start:start + len(lost)] == ["  " + n for n in lost]


def test_show_prints_a_short_table_by_default(tmp_path, capsys):
    def text(*args):
        run_cli("show", *args)
        return capsys.readouterr().out

    everything = text("bins", REGRESS, "-of", "text")
    short = text("bins", REGRESS).splitlines()
    # 4 lines of heading and 20 bins; the columns are only as wide as they need to be
    assert [r.split() for r in short[4:-3]] == [r.split() for r in everything.splitlines()[4:24]]
    assert short[-3:] == ["", "bins: 20 of 1018 shown",
                          "Use --limit N to show more, or -of text to show all."]
    assert text("bins", REGRESS, "--limit", "30") == \
        text("bins", REGRESS, "--limit", "30", "-of", "text")
    # Nothing to say about a list that is whole, and a file is never cut
    assert "shown" not in text("covergroups", PSS1)
    run_cli("show", "bins", REGRESS, "-o", str(tmp_path / "bins.txt"))
    assert (tmp_path / "bins.txt").read_text() == everything
    # --match always tells how many matched; the hint is only for a list that was cut
    few = text("bins", REGRESS, "--match", "cg_pause.wait_hs")
    assert "matching shown (1018 in all)" in few and "Use --limit" not in few


def test_every_show_view_prints_text_by_default(capsys):
    show = next(a for a in build_parser()._actions if a.choices).choices["show"]
    views = next(a for a in show._actions if a.choices).choices
    for view in views:
        run_cli("show", view, *[REGRESS] * (2 if view in TWO_DATABASES else 1))
        out = capsys.readouterr().out
        assert out and not out.startswith("{"), view
