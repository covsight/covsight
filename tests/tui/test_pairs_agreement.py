"""`show pairs`, the viewer and the HTML report say the same about the same two regressions.

Each is asked for its own answer, in what it shows, and only then compared.
"""
import json

import pytest

from covsight.analysis import words
from tests.pair_data import DATA, contradicted
from tests.test_report_html import Page, covsight, make
from tests.tui.support import PAIRS, drive

COUNTS = ("paired", "hit_a", "hit_b", "both", "only_a", "only_b", "neither", "infeasible",
          "unpaired_a", "unpaired_b")


def options(pair, names, pss_space):
    return [str(w) for flag, value in (("--names", names), ("--pss-space", pss_space)) if value
            for w in (flag, value)]


def from_command(a, given):
    data = json.loads(covsight("show", "pairs", a, given["pair"], *options(**given),
                               "-of", "json", check=True).stdout)
    return {
        "pairs": {p["covergroup"]: [str(p[c]) for c in COUNTS] for p in data["pairs"]},
        "bins": sorted((state, "%s.%s.%s" % (b["covergroup"], b["coverpoint"], b["bin"]),
                        str(b.get("hits_a", "-")), str(b.get("hits_b", "-")))
                       for state, bins in data["bins"].items() for b in bins),
        "contradictions": len(data["pss_space"]["contradictions"]),
    }


def from_viewer(a, given):
    found = {"bins": []}

    async def script(app, pilot):
        table = app.main.view.table
        found["pairs"] = {r[-1]: list(r[:-1]) for r in table.rows}
        for i, name in enumerate(list(found["pairs"])):
            table.move_to(i)
            await pilot.press("enter")
            found["bins"] += [
                (state.replace(" A", "_a").replace(" B", "_b"), "%s.%s" % (name, item), x, y)
                for state, x, y, item in app.screen.query_one("RowTable").rows]
            await pilot.press("escape")
        await pilot.press("v")
        found["contradictions"] = sum(
            r[0] == "contradiction" for r in app.screen.query_one("RowTable").rows)
    drive(a, script, size=(200, 50), view="pairs", **given)
    return {**found, "bins": sorted(found["bins"])}


def from_html(a, given, tmp_path):
    page = Page(make(tmp_path, a, "--pair", given["pair"], *options(**given)))
    tables = [rows[1:] for title, rows in page.tables if title == "Comparison of two regressions"]
    titles = {title: state for state, title in words.PAIR_LISTS.items()}
    bins = []
    for title, rows in page.tables:
        state = titles.get(title)
        for r in rows[1:] if state else ():
            hits = [cell.split(" of ")[0] for cell in r if " of " in cell][:2]
            name = r[len(hits)].split("  (")[0]
            x, y = hits if len(hits) == 2 else hits + ["-"] if state[-1] == "a" else ["-"] + hits
            bins.append((state, name, x, y))
    return {
        "pairs": {r[0].split("  (")[0]: r[1:] for r in tables[-1]},
        "bins": sorted(bins),
        "contradictions": len(tables[0]) if len(tables) > 1 else 0,
    }


@pytest.mark.parametrize("a", list(PAIRS))
@pytest.mark.parametrize("impossible_hit", [False, True])
def test_command_viewer_and_html_agree_on_every_number_and_bin(a, impossible_hit, tmp_path):
    given = dict(PAIRS[a])
    if impossible_hit:
        given["pss_space"] = contradicted(tmp_path)
    a = DATA / (a + ".cdb")
    command = from_command(a, given)
    assert len(command["pairs"]) == 2 and len(command["bins"]) > 80
    assert command["contradictions"] == impossible_hit
    assert from_viewer(a, given) == command
    assert from_html(a, given, tmp_path) == command
