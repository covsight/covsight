"""Which run hit which covergroup bin, and how often."""
from typing import Any, Dict, List, NamedTuple, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.core.api import CoverTypeT, HistoryNodeKind, TestStatusT
from covsight.core.conversion import is_skipped_test


class Run(NamedTuple):
    #: "name", "passed", "skipped", and "seed" when the run recorded one
    info: Dict[str, Any]
    #: position in ``RunHits.bins`` -> hits, for the bins this run hit.
    #: None: the database does not say what this run hit.
    hits: Optional[Dict[int, int]]


class RunHits(NamedTuple):
    #: The report ``bins`` come from
    report: CoverageReport
    #: The bins every covergroup view counts, in report order
    bins: List[CoverageReport.CoverBin]
    #: Hits each bin needs, over all runs together, to be covered
    goals: List[int]
    #: Every run, in database order
    runs: List[Run]


def run_hits(db) -> RunHits:
    """The hits of each run, for the bins of ``CoverageReportBuilder``."""
    report = CoverageReportBuilder.build(db)
    bins = [b for cg in report.covergroups for item in cg.items for b in item.bins]
    goals = [max(b.at_least or 0, 1) for b in bins]

    # Read after the report is built: some databases load on first use.
    recorded = getattr(db, "_per_test_data", None) or {}
    position = _positions(db, bins) if recorded else {}
    runs = []
    # The recorded hits number the runs among all history nodes
    for i, node in enumerate(db.historyNodes(HistoryNodeKind.ALL)):
        if node.getKind() != HistoryNodeKind.TEST:
            continue
        hits = None
        if recorded.get(i):
            hits = {position[flat]: n for flat, n in recorded[i].items()
                    if n > 0 and flat in position}
        runs.append(Run(_run_info(node), hits))
    return RunHits(report, bins, goals, runs)


def missing_hits_note(runs: List[Run]) -> Optional[str]:
    """One line on the runs without recorded hits, with the fix; None if none.

    A skipped test did not run, so there is nothing to record for it.
    """
    ran = [r for r in runs if not r.info["skipped"]]
    missing, total = sum(r.hits is None for r in ran), len(ran)
    if not missing:
        return None
    return ("%d of %d runs have no recorded hits, so what they covered is unknown. "
            "To record it, import their coverage files again with covsight 0.4.0 "
            "or later, and merge." % (missing, total))


def _run_info(node) -> Dict[str, Any]:
    info = {"name": node.getLogicalName()}
    seed = node.getSeed()
    if seed not in (None, ""):
        info["seed"] = seed
    info["skipped"] = is_skipped_test(node)
    info["passed"] = node.getTestStatus() == TestStatusT.OK and not info["skipped"]
    return info


def _positions(db, bins) -> Dict[int, int]:
    """The number a bin has in the recorded hits -> its position in ``bins``."""
    from covsight.core.ncdb.dfs_util import (
        dfs_scope_list, local_bin_indices, scope_bin_bases)

    by_item = {id(b.item): i for i, b in enumerate(bins)}
    # The numbering is cached on the database, and may be older than its scopes
    db._dfs_scope_cache = db._scope_bin_base_cache = None
    bases = scope_bin_bases(db)
    ret = {}
    for scope in dfs_scope_list(db):
        items = [by_item.get(id(ci)) for ci in scope.coverItems(CoverTypeT.ALL)]
        if any(i is not None for i in items):
            for i, local in zip(items, local_bin_indices(scope)):
                if i is not None:
                    ret[bases[id(scope)] + local] = i
    return ret
