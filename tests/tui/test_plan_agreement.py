"""The closure command, the viewer and the HTML report say the same about a real plan.

Each is asked for its own answer, in the words it shows, and only then compared, also
with the states that the plan's authors expect.
"""
import json
import re

from covsight.analysis import words
from tests.test_report_html import OPTIONS, Page, covsight, make
from tests.tui.support import PLAN, drive, lines

DB = PLAN / "bench.cdb"
SCORE = re.compile(r"\d+ of \d+ bins hit, [\d.]+%")


def from_command():
    data = json.loads(covsight("testplan", "closure", DB, *OPTIONS, "-of", "json",
                               check=True).stdout)
    score = data["score"]
    return {
        "rows": [(t["stage"], words.state_name(t["status"]), t["name"], t["reason"])
                 for t in data["testpoints"]],
        "score": "%d of %d bins hit, %.1f%%" % (
            score["hit"], score["total"], 100 * score["hit"] / score["total"]),
        "gates": {stage: "PASSED" if gate["passed"] else "BLOCKED"
                  for stage, gate in data["gates"].items()},
    }


def from_viewer():
    found = {}

    async def script(app, pilot):
        found["rows"] = [tuple(map(str, r)) for r in app.main.view.table.rows]
        found["score"] = SCORE.search(" ".join(lines(app)[1:5])).group()
        await pilot.press("v")
        found["gates"] = {str(r[0]): str(r[1])
                          for r in app.screen.query_one("RowTable").rows if not r[2]}
    drive("bench", script, size=(130, 40), view="testplan")
    return found


def from_html(tmp_path):
    page = Page(make(tmp_path, DB, *OPTIONS))
    return {
        "rows": [tuple(r) for r in page.table("Testpoints")],
        "score": SCORE.search("\n".join(page.lines)).group(),
        "gates": {r[0]: r[1] for r in page.table("Stage gates")},
    }


def test_command_viewer_and_html_agree_on_every_row(tmp_path):
    command, viewer, html = from_command(), from_viewer(), from_html(tmp_path)
    assert viewer == command
    assert html == command
    expect = json.loads((PLAN / "bench-expect.json").read_text())
    assert len(command["rows"]) == len(expect) == 122
    assert {name: state for _, state, name, _ in command["rows"]} == {
        name: words.state_name(state) for name, state in expect.items()}
    assert command["score"] == "964 of 1018 bins hit, 94.7%"
    assert command["gates"] == {"V1": "PASSED", "V2": "BLOCKED", "V3": "BLOCKED"}
