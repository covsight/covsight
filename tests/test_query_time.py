"""Each `covsight show` query answers within 0.3 s, start of Python included."""
import os
import subprocess
import sys
import time
from pathlib import Path

import pytest

from covsight.cli.main import build_parser

REGRESS = str(Path(__file__).parent / "data" / "show" / "regress.cdb")
RUNS = str(Path(__file__).parent / "data" / "show" / "runs.cdb")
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
    databases = [database] * (2 if view == "compare" else 1)
    command = [sys.executable, "-m", "covsight.cli", "show", *view.split(), *databases]
    best = float("inf")
    for _ in range(TRIES):
        start = time.perf_counter()
        subprocess.run(command, check=True, stdout=subprocess.DEVNULL)
        best = min(best, time.perf_counter() - start)
        if best <= BUDGET:
            return
    pytest.fail(f"show {view} took {best:.2f} s at best; the budget is {BUDGET:.1f} s")
