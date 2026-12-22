"""``covsight merge`` of databases with different coverage models."""
import json
import subprocess
from pathlib import Path

import pytest

DATA = Path(__file__).parent / "data" / "show"


def covsight(*args):
    r = subprocess.run(["covsight", *map(str, args)], capture_output=True, text=True)
    assert r.returncode == 0, r.stderr
    return r.stdout


def bins(db):
    # Names every bin: the same covergroup, coverpoint and bin in both is a clash
    return {(b["covergroup"], b["coverpoint"], b["bin"]): b["count"]
            for b in json.loads(covsight("show", "bins", "-of", "json", db))["bins"]}


@pytest.mark.parametrize("order", [("regress", "pss1"), ("pss1", "regress")])
def test_merge_of_different_models(tmp_path, order):
    """60 random runs and one PSS run: 61 tests, each once, and no bin changed."""
    sources = [DATA / f"{name}.cdb" for name in order]
    merged = tmp_path / "merged.cdb"
    covsight("merge", "-o", merged, *sources)

    def tests(db):
        return {t["name"]: (t["status"], t.get("seed"))
                for t in json.loads(covsight("show", "tests", "-of", "json", db))["tests"]}

    data = json.loads(covsight("show", "tests", "-of", "json", merged))
    assert data["summary"]["total_tests"] == len(data["tests"]) == 61
    assert tests(merged) == {**tests(sources[0]), **tests(sources[1])}
    assert bins(merged) == {**bins(sources[0]), **bins(sources[1])}
