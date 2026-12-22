"""Real databases for the viewer's tests, and small helpers to look at a screen."""
import contextlib
import functools
import os
from pathlib import Path

from covsight.cli.format_detection import detect_format, read_db
from covsight.core import testdata
from covsight.tui.app import ViewApp, screen_text
from covsight.tui.database import Database

DATA = Path(__file__).resolve().parents[1] / "data" / "show"
SIZES = [(80, 24), (130, 40)]

#: name -> path. The hard cases come from covsight-core.
DATABASES = {
    "regress": str(DATA / "regress.cdb"),
    "pss1": str(DATA / "pss1.cdb"),
    **{n: str(testdata.path(n)) for n in (
        "empty", "fully_covered", "long_names", "code_only", "uvm", "pss",
        "cross_exclusions")},
}


@contextlib.contextmanager
def database(name, source_root=None):
    path = DATABASES[name]
    db = read_db(path, detect_format(path))
    try:
        yield Database(db, os.path.basename(path), source_root=source_root)
    finally:
        db.close()


def drive(name, script, size=(80, 24), source_root=None):
    """Run ``await script(app, pilot)`` against the viewer on a real database.

    ``pilot.pause()`` and ``pilot.press()`` return when all messages are handled.
    """
    import asyncio

    async def go():
        with database(name, source_root) as data:
            app = ViewApp(data)
            async with app.run_test(size=size) as pilot:
                await pilot.pause()
                await script(app, pilot)
    asyncio.run(go())


def lines(app):
    return screen_text(app).splitlines()
