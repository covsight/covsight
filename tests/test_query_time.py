"""Each `covsight show` query, and the testplan closure, answers within 0.3 s, start of Python included."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from covsight.cli.main import build_parser

REGRESS = str(Path(__file__).parent / "data" / "show" / "regress.cdb")
RUNS = str(Path(__file__).parent / "data" / "show" / "runs.cdb")
PLAN = Path(__file__).parent / "data" / "plan"
PSS = Path(__file__).parent / "data" / "pss_space"
# A query takes less than 0.1 s on a desktop. CI runners are slower and shared.
BUDGET = 0.3 * (2 if os.environ.get("CI") else 1)
TRIES = 5  # the best one counts: the others tell how busy the machine is


def _views():
    show = next(a for a in build_parser()._actions if a.choices).choices["show"]
    return sorted(next(a for a in show._actions if a.choices).choices)


@pytest.mark.parametrize("view", [*_views(), "bins --tests"])
def test_query_time(view):
    # These have the most to do when the database says which run hit each bin
    database = RUNS if view in ("runs", "bins --tests") else REGRESS
    databases = [database] * (2 if view in ("compare", "pairs") else 1)
    command = [sys.executable, "-m", "covsight.cli", "show", *view.split(), *databases]
    _check(f"show {view}", command)


@pytest.mark.parametrize("view", ["summary", "gaps", "bins"])
def test_pss_space_time(view):
    _check(f"show {view} --pss-space", [
        sys.executable, "-m", "covsight.cli", "show", view, str(PSS / "targeted.cdb"),
        "--pss-space", str(PSS / "space.json")])


def test_pairs_time():
    """The databases it is for, with everything it can read."""
    _check("show pairs", [
        sys.executable, "-m", "covsight.cli", "show", "pairs", str(PSS / "uvm.cdb"),
        str(PSS / "targeted.cdb"), "--names", str(PSS / "names.yaml"),
        "--pss-space", str(PSS / "space.json")])


def test_closure_time():
    """A plan of 122 rows, with its waivers."""
    _check("testplan closure", [
        sys.executable, "-m", "covsight.cli", "testplan", "closure", str(PLAN / "bench.cdb"),
        "--testplan", str(PLAN / "bench-plan.json"),
        "--waivers", str(PLAN / "bench-waivers.json")])


def _check(name, command):
    best = float("inf")
    for _ in range(TRIES):
        start = time.perf_counter()
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        best = min(best, time.perf_counter() - start)
        if best <= BUDGET:
            return
    pytest.fail(f"{name} took {best:.2f} s at best; the budget is {BUDGET:.1f} s")
