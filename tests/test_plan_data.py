"""The closure of a real plan of 122 rows is the one its authors expect."""
import json
import subprocess
import sys
from pathlib import Path

PLAN = Path(__file__).parent / "data" / "plan"


def test_every_row_has_the_expected_state():
    out = subprocess.run(
        [sys.executable, "-m", "covsight.cli", "testplan", "closure", str(PLAN / "bench.cdb"),
         "--testplan", str(PLAN / "bench-plan.json"),
         "--waivers", str(PLAN / "bench-waivers.json"), "-of", "json"],
        capture_output=True, text=True, check=True).stdout
    data = json.loads(out)
    assert ({t["name"]: t["status"] for t in data["testpoints"]}
            == json.loads((PLAN / "bench-expect.json").read_text()))
    assert {s: g["passed"] for s, g in data["gates"].items()} == {
        "V1": True, "V2": False, "V3": False}
