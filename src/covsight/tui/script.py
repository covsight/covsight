"""``--keys`` and ``--screen``: drive the viewer without a person."""
from typing import List, Tuple

from textual.keys import Keys

from covsight.tui.app import ViewApp, screen_text
from covsight.tui.database import Database
from covsight.tui.keys import KEYS

_KEY_NAMES = {k.value for k in Keys} | {n for k in KEYS for n in k.keys} | {"space"}


def parse_keys(script: str) -> List[str]:
    """Key presses from words: a key's name or one character is that key, any
    other word is typed. ``text:down`` types a word that is also a key's name."""
    ret: List[str] = []
    for word in script.split():
        if word.startswith("text:"):
            ret += word[len("text:"):]
        elif word in _KEY_NAMES:
            ret.append(word)
        elif "+" in word and word.split("+")[0] in ("ctrl", "shift", "alt"):
            raise ValueError("--keys: unknown key '%s'" % word)
        else:
            ret += word
    return ret


async def _press(pilot, keys: List[str]):
    for key in keys:
        await pilot.press(key)
    await pilot.pause()


def run(data: Database, keys: str = ""):
    """Run in the terminal, after pressing ``keys``. Returns the exit code."""
    presses = parse_keys(keys)

    async def start(pilot):
        await _press(pilot, presses)

    app = ViewApp(data)
    app.run(auto_pilot=start if presses else None)
    return app.return_code or 0


async def screen_after(data: Database, keys: str, size: Tuple[int, int]) -> str:
    """The screen as text after pressing ``keys``; empty if they quit the viewer."""
    presses = parse_keys(keys)
    app = ViewApp(data)
    async with app.run_test(size=size) as pilot:
        await pilot.pause()
        await _press(pilot, presses)
        return screen_text(app) if app.is_running and not app._exit else ""
