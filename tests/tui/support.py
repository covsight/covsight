"""Real databases for the viewer's tests, and small helpers to look at a screen."""
import contextlib
import functools
import os
import tempfile
import warnings
from pathlib import Path

from covsight.cli.format_detection import detect_format, read_db
from covsight.core import testdata
from covsight.core.ncdb.ncdb_merger import NcdbMerger
from covsight.core.ncdb.ncdb_writer import NcdbWriter
from covsight.tui.app import ViewApp, screen_text
from covsight.tui.database import Database

DATA = Path(__file__).resolve().parents[1] / "data" / "show"
SIZES = [(80, 24), (130, 40)]



def _merge(out):
    """A UVM and a PSS run in one database, as a mixed regression gives."""
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")  # that the two designs differ is the point
        NcdbMerger().merge([str(testdata.path("uvm")), str(testdata.path("pss"))], out)


#: name -> path, or what makes the file. The hard cases come from covsight-core.
DATABASES = {
    "regress": DATA / "regress.cdb",
    "pss1": DATA / "pss1.cdb",
    "pss2": DATA / "pss2.cdb",  # another regression of the design in pss1
    "runs": DATA / "runs.cdb",  # 60 runs, with the hits of each
    **{n: testdata.path(n) for n in (
        "empty", "fully_covered", "long_names", "code_only", "uvm", "pss",
        "cross_exclusions")},
    "uvm_and_pss": _merge,
    "many_bins": lambda out: NcdbWriter().write(testdata.many_bins(), out),  # 100,000
}
_made = tempfile.TemporaryDirectory(prefix="covsight-tui-")


@functools.lru_cache(maxsize=None)
def path_of(name) -> str:
    source = DATABASES[name]
    if not callable(source):
        return str(source)
    out = os.path.join(_made.name, name + ".cdb")
    source(out)
    return out


@contextlib.contextmanager
def database(name, source_root=None, baseline=None):
    """The database ``name``; ``baseline`` names the older one, if any."""
    paths = [path_of(n) for n in (name, baseline) if n]
    dbs = [read_db(path, detect_format(path)) for path in paths]
    try:
        yield Database(dbs[0], os.path.basename(paths[0]), source_root=source_root,
                       **({"baseline": dbs[1], "baseline_path": os.path.basename(paths[1])}
                          if baseline else {}))
    finally:
        for db in dbs:
            db.close()


def drive(name, script, size=(80, 24), source_root=None, view="gaps",
          baseline=None):
    """Run ``await script(app, pilot)`` against the viewer on a real database,
    starting in ``view`` (None: the one the viewer starts in).

    ``pilot.pause()`` and ``pilot.press()`` return when all messages are handled.
    """
    import asyncio

    async def go():
        with database(name, source_root, baseline) as data:
            app = ViewApp(data)
            async with app.run_test(size=size) as pilot:
                await pilot.pause()
                if view:
                    app.action_view(view)
                    await pilot.pause()
                await script(app, pilot)
    asyncio.run(go())


def lines(app):
    return screen_text(app).splitlines()
