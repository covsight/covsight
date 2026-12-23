"""The JSON of every show command, compared with a checked-in copy.

Scripts read these fields, so a change here is a change for users: if it is
intended, regenerate the copies and list the changed numbers in the release
notes:

    COVSIGHT_UPDATE_SNAPSHOTS=1 python -m pytest tests/test_show_snapshots.py
"""
import json
import os
import sys

import pytest

from covsight.cli.main import main

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "data", "show")
PSS = os.path.join(HERE, "data", "pss_space")
VLTCOV = os.path.join(HERE, "data", "vltcov")
UPDATE = bool(os.environ.get("COVSIGHT_UPDATE_SNAPSHOTS"))

COMMANDS = ["summary", "gaps", "covergroups", "bins", "tests", "hierarchy",
            "metrics", "hotspots", "code-coverage", "assertions", "toggle",
            "source", "runs"]

TWO_DATABASES = ("compare", "pairs")

# name -> (command, options, databases)
CASES = {f"{db}.{cmd}": (cmd, [], [db])
         for db in ("regress", "pss1", "cov_top") for cmd in COMMANDS}
CASES.update({
    "pss1-pss2.compare": ("compare", [], ["pss1", "pss2"]),
    "pss1-regress.compare": ("compare", [], ["pss1", "regress"]),
    "regress.gaps-threshold": ("gaps", ["--threshold", "50"], ["regress"]),
    "regress.covergroups-bins": ("covergroups", ["--include-bins"], ["regress"]),
    "regress.bins-hit-by-count": ("bins", ["--min-hits", "1", "--max-hits", "20",
                                           "--sort", "count"], ["regress"]),
    "regress.hotspots-options": ("hotspots", ["--threshold", "50", "--limit", "3"],
                                 ["regress"]),
    "cov_top.hierarchy-depth": ("hierarchy", ["--max-depth", "1"], ["cov_top"]),
    "cov_top.toggle-uncovered": ("toggle", ["--uncovered"], ["cov_top"]),
    "cov_top.source-uncovered": ("source", ["--uncovered"], ["cov_top"]),
    "regress.gaps-limit": ("gaps", ["--limit", "3"], ["regress"]),
    "regress.bins-match": ("bins", ["--match", "cg_arb.*", "--limit", "4"], ["regress"]),
    "regress.hotspots-match": ("hotspots", ["--match", "CG_ARB"], ["regress"]),
    "regress.summary-limit": ("summary", ["--limit", "2"], ["regress"]),
    "pss1-regress.compare-limit": ("compare", ["--limit", "2"], ["pss1", "regress"]),
    "runs.runs-seed": ("runs", ["--order", "seed"], ["runs"]),
    "runs.runs-best": ("runs", ["--order", "best", "--limit", "20"], ["runs"]),
    "runs.runs-keep": ("runs", ["--keep"], ["runs"]),
    "runs.bins-tests": ("bins", ["--tests", "--match", "cg_arb.*", "--max-hits", "600",
                                 "--limit", "2"], ["runs"]),
    "regress.bins-tests": ("bins", ["--tests", "--limit", "1"], ["regress"]),
    **{f"{db}.{cmd}-pss-space": (cmd, ["--pss-space", os.path.join(PSS, "space.json")], [db])
       for db in ("targeted", "random") for cmd in ("summary", "gaps", "bins")},
    "random-targeted.pairs": ("pairs", ["--pss-space", os.path.join(PSS, "space.json")],
                              ["random", "targeted"]),
    "uvm-targeted.pairs-limit": (
        "pairs", ["--pss-space", os.path.join(PSS, "space.json"),
                  "--names", os.path.join(PSS, "names.yaml"), "--limit", "2"],
        ["uvm", "targeted"]),
    "uvm-targeted.pairs-match": ("pairs", ["--names", os.path.join(PSS, "names.yaml"),
                                           "--match", "tgt"], ["uvm", "targeted"]),
    "cov_top.hierarchy-match": ("hierarchy", ["--match", "cp_*", "--limit", "1"], ["cov_top"]),
})


def run_cli(*args):
    argv = sys.argv
    sys.argv = ["covsight", *args]
    try:
        main()
    finally:
        sys.argv = argv


@pytest.fixture(scope="module")
def databases(tmp_path_factory):
    cov_top = str(tmp_path_factory.mktemp("show") / "cov_top.cdb")
    run_cli("convert", "--out", cov_top, os.path.join(VLTCOV, "cov_top.dat"))
    dbs = {n: os.path.join(DATA, n + ".cdb") for n in ("regress", "pss1", "pss2", "runs")}
    dbs.update((n, os.path.join(PSS, n + ".cdb")) for n in ("targeted", "random", "uvm"))
    dbs["cov_top"] = cov_top
    return dbs


def normalize(command, data, paths, converted):
    """Drop what depends on the machine: database paths; for `source`, whether
    the recorded source file exists here; and for a database converted by this
    run, when and from which path."""
    volatile = ("date", "physical_name") if converted else ()

    def walk(v):
        if isinstance(v, dict):
            return {k: None if k in volatile else walk(x) for k, x in v.items()}
        if isinstance(v, list):
            return [walk(x) for x in v]
        return os.path.basename(v) if v in paths else v

    data = walk(data)
    if command == "source":
        for f in data["files"]:
            del f["found"]
            f["lines"] = [ln for ln in f["lines"] if ln["status"] is not None]
            for ln in f["lines"]:
                del ln["text"]
    return data


@pytest.mark.parametrize("case", sorted(CASES))
def test_show_json(case, databases, tmp_path):
    command, options, names = CASES[case]
    paths = [databases[n] for n in names]
    out = tmp_path / "out.json"
    run_cli("show", command, "-of", "json", "-o", str(out), *options, *paths)
    got = normalize(command, json.loads(out.read_text()), paths + options,
                    "cov_top" in names)

    expect_file = os.path.join(DATA, "expect", case + ".json")
    if UPDATE:
        with open(expect_file, "w") as fp:
            json.dump(got, fp, indent=1)
            fp.write("\n")
    with open(expect_file) as fp:
        expect = json.load(fp)
    assert got == expect
    # Key order is visible to people reading the output; keep that too.
    assert json.dumps(got) == json.dumps(expect)
