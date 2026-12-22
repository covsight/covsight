"""Covergroup views of ``covsight show``: crosses, at_least, and test seeds.

The labs_* fixtures are Verilator Labs coverage.dat files.  labs_probe_1/2 are
two seeds of one test, all of it covered; labs_opts has gaps, at_least and
weights, and the simulator reports 77.08% for its covergroup ``cg``.
"""
import json
import os
import subprocess
import sys

import pytest

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "vltcov")
PROBE_CG = "probe_pkg::xfer_cov::cg"


def covsight(*args):
    r = subprocess.run([sys.executable, "-m", "covsight.cli"] + list(args),
                       capture_output=True, text=True)
    assert r.returncode == 0, r.stdout + r.stderr
    return r.stdout


def show(view, db, *args):
    return json.loads(covsight("show", view, "-of", "json", *args, db))


@pytest.fixture(scope="module")
def cdb(tmp_path_factory):
    d = tmp_path_factory.mktemp("labs")
    ret = {n: str(d / (n + ".cdb")) for n in (
        "labs_probe_1", "labs_probe_2", "labs_opts", "merged", "noseed")}
    for seed in ("1", "2"):
        n = "labs_probe_" + seed
        covsight("convert", "--test-name", "probe_" + seed, "--seed", seed,
                 "-o", ret[n], os.path.join(DATA, n + ".dat"))
    covsight("convert", "-o", ret["labs_opts"], os.path.join(DATA, "labs_opts.dat"))
    covsight("convert", "--test-name", "t", "-o", ret["noseed"],
             os.path.join(DATA, "labs_probe_1.dat"))
    covsight("merge", "-o", ret["merged"], ret["labs_probe_1"], ret["labs_probe_2"])
    return ret


@pytest.mark.parametrize("db", ["labs_probe_1", "labs_probe_2", "merged"])
def test_covergroups_list_crosses(cdb, db):
    (cg,) = show("covergroups", cdb[db])["covergroups"]
    assert (cg["name"], cg["coverage"]) == (PROBE_CG, 100.0)
    # Illegal and ignored bins are no coverage goals.
    assert [(c["name"], c["bin_count"]) for c in cg["coverpoints"]] == [
        ("cp_mode", 3), ("cp_ch", 4)]
    (x,) = cg["crosses"]
    assert x == {"name": "x_mode_ch", "coverage": 100.0, "bin_count": 12,
                 "covered_bin_count": 12, "crossed": ["cp_mode", "cp_ch"]}
    assert cg["statistics"] == {"total_coverpoints": 2, "total_crosses": 1,
                                "total_bins": 19, "covered_bins": 19}


def test_covergroup_coverage_matches_simulator(cdb):
    cgs = {c["name"]: c for c in show("covergroups", cdb["labs_opts"])["covergroups"]}
    cg = cgs["labs_opts.cg"]
    assert cg["coverage"] == pytest.approx(77.08, abs=0.005)
    assert cg["weight"] == 3
    # v[3] was hit twice, but needs three hits.
    cp_a = next(c for c in cg["coverpoints"] if c["name"] == "cp_a")
    assert (cp_a["covered_bin_count"], cp_a["bin_count"]) == (3, 4)
    assert cgs["labs_opts.cg2"]["coverage"] == 100.0


def test_bins_list_crosses(cdb):
    bins = show("bins", cdb["merged"])["bins"]
    assert len(bins) == 19
    cross = [b for b in bins if b.get("cross")]
    assert len(cross) == 12 and {b["coverpoint"] for b in cross} == {"x_mode_ch"}
    assert next(b["count"] for b in cross if b["bin"] == "<ll,c[0]>") == 19 + 30
    assert show("bins", cdb["merged"], "--coverpoint", "x_mode_ch")["bins"] == cross


def test_gaps_list_crosses_and_missed_at_least(cdb):
    data = show("gaps", cdb["labs_opts"])
    got = {(b["coverpoint"], b["bin"], b["count"], b.get("cross", False))
           for b in data["uncovered_bins"]}
    assert ("cp_a", "v[3]", 2, False) in got
    assert ("x_ab", "<v[2],lo>", 0, True) in got
    assert ("x_ab", "both", 1, True) in got
    assert "ig" not in {b[1] for b in got}
    s = data["summary"]
    assert s["uncovered_bins"] == len(got)
    assert (s["total_coverpoints"], s["total_crosses"], s["partial_crosses"]) == (3, 1, 1)


@pytest.mark.parametrize("db", ["labs_probe_1", "merged"])
def test_no_gaps_when_covered(cdb, db):
    data = show("gaps", cdb[db])
    assert data["uncovered_bins"] == [] and data["summary"]["overall_coverage"] == 100.0


def test_views_agree_on_bin_counts(cdb):
    gaps = show("gaps", cdb["labs_opts"])["summary"]
    want = (gaps["total_bins"], gaps["covered_bins"])
    stats = show("summary", cdb["labs_opts"])["statistics"]
    overall = show("metrics", cdb["labs_opts"])["metrics"]["overall"]
    assert (stats["total_bins"], stats["covered_bins"]) == want
    assert (overall["total_bins"], overall["covered_bins"]) == want
    assert stats["total_crosses"] == 1


def test_hotspots_and_compare_include_crosses(cdb):
    hot = show("hotspots", cdb["labs_opts"])["hotspots"]
    assert "x_ab" in {c["coverpoint"] for c in hot["incomplete_coverpoints"]}
    new = show("compare", cdb["merged"], cdb["labs_opts"])["bin_changes"]["new_bins"]
    assert PROBE_CG + ".x_mode_ch.<ll,c[0]>" in new


def test_tests_show_seed(cdb):
    (t,) = show("tests", cdb["labs_probe_1"])["tests"]
    assert (t["name"], t["seed"]) == ("probe_1", "1")
    merged = {t["name"]: t["seed"] for t in show("tests", cdb["merged"])["tests"]}
    assert merged == {"probe_1": "1", "probe_2": "2"}
    text = covsight("show", "tests", "-of", "text", cdb["labs_probe_2"]).splitlines()
    assert text[-2].split() == ["Status", "Seed", "Date", "Test"]
    assert text[-1].split()[1] == "2"


def test_tests_without_seed(cdb):
    (t,) = show("tests", cdb["noseed"])["tests"]
    assert "seed" not in t
