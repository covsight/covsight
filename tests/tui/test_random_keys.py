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
from tests.tui.support import DATABASES, drive, lines


def _seeds():
    first, _, last = os.environ.get("COVSIGHT_RANDOM_SEEDS", "0-17").partition("-")
    return range(int(first), int(last or first) + 1)


COUNT = int(os.environ.get("COVSIGHT_RANDOM_KEYS", "120"))
QUIT = {"q", "ctrl+c"}
PRESSES = sorted({k for e in KEYS for k in e.keys} - QUIT) + [
    *"cg_[]*?.x", "backspace", "left", "right", "tab", "shift+tab", "space", "f1", "delete"]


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
    rng = random.Random(seed)
    name = sorted(DATABASES)[seed % len(DATABASES)]
    baseline = rng.choice([None, "pss1", name])
    done = []

    async def script(app, pilot):
        for _ in range(COUNT):
            if rng.random() < 0.08:
                size = rng.choice([(80, 24), (130, 40), (rng.randint(1, 200), rng.randint(1, 60))])
                done.append("resize%dx%d" % size)
                await pilot.resize_terminal(*size)
            else:
                done.append(rng.choice(PRESSES))
                await pilot.press(done[-1])
            check(app)
        if app.screen is app.main and app.focused is not app.main.view.table:
            await pilot.press("escape")  # typing a filter, where q is a letter
        await pilot.press("q")
        assert app._exit, "q did not quit"

    try:
        drive(name, script, view=None, baseline=baseline)
    except BaseException as e:
        pytest.fail("seed %d on %s, baseline %s, failed after: %s\n%s: %s" % (
            seed, name, baseline, " ".join(done), type(e).__name__, e))
