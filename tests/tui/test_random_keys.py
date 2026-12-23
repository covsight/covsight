"""Random keys and resizes: no exception, a valid selection, and `q` quits.

A failure prints its seed. To repeat one, or to run more:

    COVSIGHT_RANDOM_SEEDS=1234 python -m pytest tests/tui/test_random_keys.py
    COVSIGHT_RANDOM_SEEDS=0-499 COVSIGHT_RANDOM_KEYS=400 python -m pytest ...
"""
import os
import random

import pytest

from covsight.tui.app import SourceScreen
from covsight.tui.keys import KEYS
from tests.pair_data import DATA
from tests.tui.support import DATABASES, PAIRS, drive, lines


def _seeds(default="0-17"):
    first, _, last = os.environ.get("COVSIGHT_RANDOM_SEEDS", default).partition("-")
    return range(int(first), int(last or first) + 1)


COUNT = int(os.environ.get("COVSIGHT_RANDOM_KEYS", "120"))
QUIT = {"q", "ctrl+c"}
PRESSES = sorted({k for e in KEYS for k in e.keys} - QUIT) + [
    *"cg_[]*?.x", "backspace", "left", "right", "tab", "shift+tab", "space", "f1", "delete"]


#: Half of the keys of a run that starts in the testplan: any key soon leaves it
IN_TESTPLAN = sorted({k for e in KEYS if e.place in ("testplan", "testpoint", "gates")
                      for k in e.keys} | {"8", "up", "down", "end"})
#: The same for the pairs
IN_PAIRS = sorted({k for e in KEYS if e.place in ("pairs", "pair", "pair_notes")
                   for k in e.keys} | {"9", "up", "down", "end"})


def check(app):
    view = app.main.view
    table = view.table
    assert len(table.rows) == len(view.items)
    assert view.selected is None if not view.items else view.selected is view.items[table.cursor]
    for t in [table] if app.screen is app.main else app.screen.query("RowTable"):
        assert 0 <= t.cursor < max(1, len(t.rows))
        if t.size.height >= 2 and t.rows:
            top = t.scroll_offset.y
            assert top <= t.cursor < top + t.page, "the cursor is off the screen"
    assert len(lines(app)) == app.size.height


@pytest.mark.parametrize("seed", _seeds())
def test_random_keys(seed):
    name = sorted(DATABASES)[seed % len(DATABASES)]
    run(seed, name)


@pytest.mark.parametrize("seed", _seeds("0-5"))
def test_random_keys_in_the_testplan(seed):
    """The runs above need the one database with a plan, and key 8, to get there.
    These start in the list, in a testpoint and in the gates, in turn."""
    first = [[], ["enter"], ["v"]][seed % 3]
    run(seed, "bench", view="testplan", first=first, often=IN_TESTPLAN)


@pytest.mark.parametrize("seed", _seeds("0-5"))
def test_random_keys_in_the_pairs(seed):
    a = ["uvm", "random"][seed % 2]
    first = [[], ["enter"], ["v"]][seed % 3]
    run(seed, DATA / (a + ".cdb"), view="pairs", first=first, often=IN_PAIRS, **PAIRS[a])


def run(seed, name, view=None, first=(), often=None, **pairing):
    """Press ``first``, then random keys: half of them from ``often``, if given."""
    rng = random.Random(seed)
    baseline = rng.choice([None, "pss1", name])
    done = list(first)

    async def script(app, pilot):
        await pilot.press(*first)
        for _ in range(COUNT):
            if rng.random() < 0.08:
                size = rng.choice([(80, 24), (130, 40), (rng.randint(1, 200), rng.randint(1, 60))])
                done.append("resize%dx%d" % size)
                await pilot.resize_terminal(*size)
            else:
                done.append(rng.choice(often if often and rng.random() < 0.5 else PRESSES))
                await pilot.press(done[-1])
            check(app)
        if app.screen is app.main and app.focused is not app.main.view.table:
            await pilot.press("escape")  # typing a filter, where q is a letter
        await pilot.press("q")
        assert app._exit, "q did not quit"

    try:
        drive(name, script, view=view, baseline=baseline, **pairing)
    except BaseException as e:
        pytest.fail("seed %d on %s, baseline %s, failed after: %s\n%s: %s" % (
            seed, name, baseline, " ".join(done), type(e).__name__, e))
