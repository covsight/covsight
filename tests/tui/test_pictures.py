"""Stored pictures of the screen. A change fails until a person accepts it.

    COVSIGHT_UPDATE_PICTURES=1 python -m pytest tests/tui/test_pictures.py

rewrites them; open the changed .svg files in a browser, then commit. The .txt
beside each .svg is the same screen without colours, to read in a diff. On a
failure the new picture is left in ``tests/tui/pictures/new/``, which git ignores.
"""
import difflib
import os
from importlib.metadata import version
from pathlib import Path

import pytest

from covsight.tui.app import VIEWS, screen_text
from tests.pair_data import DATA
from tests.tui.support import PAIRS, SIZES, drive

PICTURES = Path(__file__).parent / "pictures"
UPDATE = "COVSIGHT_UPDATE_PICTURES"

#: picture -> (database, keys); "pair_uvm" is that one of PAIRS. They start in the view the name starts with, else gaps
SCENES = {
    "dashboard": ("regress", []),
    "dashboard-uvm-and-pss": ("uvm_and_pss", ["down"]),
    "dashboard-code-only": ("code_only", []),
    "dashboard-empty": ("empty", []),
    "hierarchy": ("regress", ["down", "right"]),
    "hierarchy-filter": ("regress", ["slash", *"cg_stop", "enter", "down"]),
    "hierarchy-instances": ("pss1", ["down", "right", "right"]),
    "hierarchy-long-names": ("long_names", ["right", "right", "right"]),
    "hierarchy-empty": ("empty", []),
    "gaps": ("regress", []),
    "gaps-filter": ("regress", ["slash", *"cg_stop"]),
    "gaps-no-match": ("regress", ["slash", *"nothing", "enter"]),
    "gaps-uvm": ("uvm", ["down"]),
    "gaps-uvm-and-pss": ("uvm_and_pss", ["end"]),
    "gaps-many-bins": ("many_bins", ["end"]),
    "gaps-long-names": ("long_names", []),
    "gaps-empty": ("empty", []),
    "gaps-covered": ("fully_covered", []),
    "gaps-code-only": ("code_only", []),
    "tests": ("regress", []),
    "tests-failed": ("uvm", ["end"]),
    "tests-filter": ("regress", ["slash", *"s1", "enter"]),
    "tests-empty": ("empty", []),
    "bins": ("runs", ["down"]),
    "bins-one-run": ("runs", ["slash", *"cg_stop", "enter"]),
    "bins-not-recorded": ("regress", []),
    "bins-some-recorded": ("uvm_and_pss", []),
    "bins-empty": ("empty", []),
    "growth": ("runs", ["down"]),
    "growth-filter": ("runs", ["slash", *"s1", "enter", "end"]),
    "growth-not-recorded": ("regress", []),
    "growth-some-recorded": ("uvm_and_pss", []),
    "growth-empty": ("empty", []),
    "diff": ("pss2", ["end"]),
    "diff-filter": ("pss2", ["slash", *"sz_c", "enter"]),
    "diff-other-design": ("uvm", []),
    "diff-no-baseline": ("pss2", []),
    "testplan": ("bench", ["end"]),
    "testplan-filter": ("bench", ["s", "s", "t", "t"]),
    "testplan-open": ("bench", ["slash", *"STOP-2", "enter", "enter", "down"]),
    "testplan-gates": ("bench", ["v", "down", "down"]),
    "testplan-no-plan": ("regress", []),
    "pairs": ("pair_uvm", ["down"]),
    "pairs-open": ("pair_random", ["down", "enter", "end"]),
    "pairs-left-out": ("pair_uvm", ["v", "down"]),
    "pairs-no-pair": ("regress", []),
    "source": ("regress", ["enter"]),
    "help": ("regress", ["question_mark"]),
}


@pytest.mark.parametrize("size", SIZES, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("scene", SCENES)
def test_picture(scene, size, tmp_path):
    name, keys = SCENES[scene]
    if scene == "source":
        (tmp_path / "wb_dma_coverage.svh").write_text(
            "".join("  // line %d of a stand-in file\n" % n for n in range(1, 501)))

    async def script(app, pilot):
        await pilot.press(*keys)
        check("%s-%dx%d" % (scene, *size),
              app.export_screenshot(title="covsight view"), screen_text(app))
    view = scene.split("-")[0]
    a = name[len("pair_"):] if name.startswith("pair_") else None
    drive(DATA / (a + ".cdb") if a else name, script, size=size, source_root=str(tmp_path),
          view=view if view in VIEWS else "gaps",
          baseline="pss1" if view == "diff" and scene != "diff-no-baseline" else None,
          **PAIRS.get(a, {}))


def check(name, svg, text):
    # Rich leaves spaces at line ends, which git complains about
    new = {".svg": "\n".join(l.rstrip() for l in svg.split("\n")).rstrip() + "\n",
           ".txt": text}
    if os.environ.get(UPDATE):
        for ext, content in new.items():
            (PICTURES / (name + ext)).write_text(content, encoding="utf-8")
        return
    old = {ext: _read(PICTURES / (name + ext)) for ext in new}
    if old == new:
        return
    out = PICTURES / "new"
    out.mkdir(exist_ok=True)
    (out / (name + ".svg")).write_text(new[".svg"], encoding="utf-8")
    diff = "\n".join(difflib.unified_diff(
        old[".txt"].splitlines(), text.splitlines(), "accepted", "new", lineterm=""))
    pytest.fail("The screen changed: compare %s with %s\n%s\nIf it is right, accept it "
                "with %s=1 (textual %s, rich %s)" % (
                    out / (name + ".svg"), PICTURES / (name + ".svg"),
                    diff or "(only colours or styles)", UPDATE,
                    version("textual"), version("rich")), pytrace=False)


def _read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def test_no_picture_is_left_over():
    want = {"%s-%dx%d" % (s, *size) for s in SCENES for size in SIZES}
    assert {p.stem for p in PICTURES.glob("*.*")} == want


def test_a_changed_letter_and_a_changed_colour_fail(monkeypatch):
    monkeypatch.delenv(UPDATE, raising=False)
    svg, text = (_read(PICTURES / ("gaps-80x24" + e)) for e in (".svg", ".txt"))
    check("gaps-80x24", svg, text)
    for bad in [(svg.replace("Gaps", "Gasp"), text.replace("Gaps", "Gasp")),
                (svg.replace("fill: #", "fill: #0", 1), text)]:
        with pytest.raises(pytest.fail.Exception, match="The screen changed"):
            check("gaps-80x24", *bad)
    (PICTURES / "new" / "gaps-80x24.svg").unlink()
