"""Databases and exports for the tests of the comparison of two regressions."""
import json
from pathlib import Path

DATA = Path(__file__).parent / "data" / "pss_space"
SPACE = DATA / "space.json"
CONTRADICTED = "pss_top::xfer_a::cg_xfer/tot_sz/zero"


def contradicted(tmp_path):
    """The export, with a bin that uvm and targeted hit marked as impossible."""
    space = json.loads(SPACE.read_text())
    for g in space["goals"]:
        if g["id"] == CONTRADICTED:
            g.update(infeasible=True, status="infeasible",
                     excluded_by=[{"file": "m.pss", "line": 5}])
    path = tmp_path / "space.json"
    path.write_text(json.dumps(space))
    return path


def maker(tmp_path):
    """A function that writes {covergroup: {coverpoint: {bin: hits}}}, each bin with goal 2."""
    from covsight.core.api import (
        FlagsT, HistoryNodeKind, ScopeTypeT, SourceInfo, SourceT, TestStatusT)
    from covsight.core.mem.mem_ucis import MemUCIS
    from covsight.core.ncdb.ncdb_writer import NcdbWriter

    def run(name, covergroups, status=TestStatusT.OK):
        db = MemUCIS()
        db.createHistoryNode(None, "t", "t.cdb", HistoryNodeKind.TEST).setTestStatus(status)
        src = SourceInfo(db.createFileHandle("t.sv", "/rtl"), 1, 0)
        du = db.createScope("work.top", src, 1, SourceT.SV, ScopeTypeT.DU_MODULE,
                            FlagsT.INST_ONCE | FlagsT.SCOPE_UNDER_DU)
        top = db.createInstance("top", src, 1, SourceT.SV, ScopeTypeT.INSTANCE, du,
                                FlagsT.INST_ONCE)
        for cg, points in covergroups.items():
            scope = top.createCovergroup(cg, src, 1, SourceT.SV)
            for cp, bins in points.items():
                point = scope.createCoverpoint(cp, src, 1, SourceT.SV)
                for b, hits in bins.items():
                    point.createBin(b, src, 2, hits, b)
        path = tmp_path / f"{name}.cdb"
        NcdbWriter().write(db, str(path))
        return path
    return run
