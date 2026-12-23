"""Real databases for the viewer's tests, and small helpers to look at a screen."""
import contextlib
import functools
import os
import tempfile
import warnings
from pathlib import Path

from covsight.analysis.pair_names import load_pair_names
from covsight.analysis.pss_space import load_pss_space
from covsight.cli.format_detection import detect_format, read_db
from covsight.cli.waivers import load_waivers
from covsight.core import testdata
from covsight.core.ncdb.ncdb_merger import NcdbMerger
from covsight.core.ncdb.ncdb_writer import NcdbWriter
from covsight.core.ncdb.testplan_yaml import load_testplan
from covsight.tui.app import ViewApp, screen_text
from covsight.tui.database import Database
from tests import pair_data

DATA = Path(__file__).resolve().parents[1] / "data" / "show"
PLAN = DATA.parent / "plan"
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
    "bench": PLAN / "bench.cdb",  # with the plan and the waivers below
    "many_bins": lambda out: NcdbWriter().write(testdata.many_bins(), out),  # 100,000
}
#: name -> the testplan and the waivers that the viewer gets with that database
PLANS = {"bench": (PLAN / "bench-plan.json", PLAN / "bench-waivers.json")}
#: The regressions to compare: options of ``drive``, on top of the first database, A.
#: Only the UVM one needs a names file. They are not in DATABASES, which has another "uvm".
PAIRS = {
    a: dict(pair=pair_data.DATA / "targeted.cdb", pss_space=pair_data.SPACE,
            names=pair_data.DATA / "names.yaml" if a == "uvm" else None)
    for a in ("random", "uvm")}
_made = tempfile.TemporaryDirectory(prefix="covsight-tui-")


@functools.lru_cache(maxsize=None)
def path_of(name) -> str:
    """The path of a database in DATABASES; a Path is one already."""
    if isinstance(name, Path):
        return str(name)
    source = DATABASES[name]
    if not callable(source):
        return str(source)
    out = os.path.join(_made.name, name + ".cdb")
    source(out)
    return out


@contextlib.contextmanager
def database(name, source_root=None, baseline=None, pair=None, names=None, pss_space=None):
    """The database ``name``, with its files in PLANS; ``baseline`` names the older
    one, if any, and ``pair`` the one to put beside it, with those two files."""
    paths = [path_of(n) for n in (name, baseline, pair) if n]
    dbs = [read_db(path, detect_format(path)) for path in paths]
    more = {}
    if name in PLANS:
        plan, waivers = PLANS[name]
        more = dict(plan=load_testplan(str(plan)), plan_path=plan.name,
                    waivers=load_waivers(waivers), waivers_path=waivers.name)
    if baseline:
        more.update(baseline=dbs[1], baseline_path=os.path.basename(paths[1]))
    if pair:
        more.update(pair=dbs[-1], pair_path=os.path.basename(paths[-1]))
    # The views show the paths, and must not show those of this machine
    if names:
        more["names"] = _without_folder(load_pair_names(str(names)))
    if pss_space:
        more["pss_space"] = _without_folder(load_pss_space(str(pss_space)))
    try:
        yield Database(dbs[0], os.path.basename(paths[0]), source_root=source_root, **more)
    finally:
        for db in dbs:
            db.close()


def _without_folder(loaded):
    return loaded._replace(path=os.path.basename(loaded.path))


def _wait_until_settled(app, pilot):
    """Make ``pilot`` wait until the screen no longer changes.

    Textual's own wait handles the messages queued now, not those that these cause: a
    longer text resizes the table, which then scrolls. After it, Textual takes a process
    that uses no CPU for idle, but on a busy machine it may just not have got its turn.
    """
    handled = pilot._wait_for_screen

    async def wait(*args, **kwargs):
        same, before = 0, None
        for _ in range(100):  # an animation would never settle
            if not await handled(*args, **kwargs):
                return False
            app.screen._on_timer_update()  # draws now what waits for the next frame
            now = (app.screen, screen_text(app))
            same = same + 1 if now == before else 0
            if same == 3:
                break
            before = now
        return True
    pilot._wait_for_screen = wait


def drive(name, script, size=(80, 24), source_root=None, view="gaps",
          baseline=None, **pairing):
    """Run ``await script(app, pilot)`` against the viewer on a real database,
    starting in ``view`` (None: the one the viewer starts in). ``pairing``: as in PAIRS.

    ``pilot.pause()`` and ``pilot.press()`` return when the screen has settled.
    """
    import asyncio

    async def go():
        with database(name, source_root, baseline, **pairing) as data:
            app = ViewApp(data)
            async with app.run_test(size=size) as pilot:
                _wait_until_settled(app, pilot)
                await pilot.pause()
                if view:
                    app.action_view(view)
                    await pilot.pause()
                await script(app, pilot)
    asyncio.run(go())


def lines(app):
    return screen_text(app).splitlines()
