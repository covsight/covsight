"""Bin-level coverage."""
from typing import Any, Dict, List, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._covergroup import covergroup_id, is_covergroup
from covsight.analysis.queries._run_hits import RunHits, missing_hits_note, run_hits
from covsight.analysis.queries._verdicts import verdicts


def bins(db, covergroup: Optional[str] = None, coverpoint: Optional[str] = None,
         min_hits: Optional[int] = None, max_hits: Optional[int] = None,
         sort: Optional[str] = None, tests: bool = False,
         waivers=None, pss_space=None) -> Dict[str, Any]:
    """Bins of coverpoints and crosses, filtered by exact name and hit count.

    ``sort`` is "count" (highest first), "name" or None (database order).

    "status" is what closure says about a bin: hit, unhit, waived, infeasible,
    or excluded; "reason" says why and "waiver" names the waiver. Hits of
    failing runs do not count there, so a bin can have "goal_met" and be unhit.
    ``waivers`` replaces the waivers stored in the database. ``pss_space`` is as
    for ``gaps``; it adds the status "contradiction".

    ``tests`` adds to each bin the runs that hit it, under "tests", most hits
    first. Hits that no run is recorded for are counted in "hits_without_run",
    there only when it is not 0. Runs whose hits the database did not record
    are under "runs_without_hits", and "note" says what to do about them.
    """
    # Build coverage report
    data = run_hits(db) if tests else None
    report = data.report if data else CoverageReportBuilder.build(db)
    by_bin = _tests_by_bin(data) if data else None
    judged = verdicts(db, report, waivers, pss_space)

    # Collect bin data
    result = {
        **judged.extra(),
        "bins": _get_bins(report, covergroup, coverpoint, min_hits, max_hits, sort,
                          judged.bins, by_bin),
    }

    # Add filter metadata
    filters = []
    if covergroup:
        filters.append(f"covergroup={covergroup}")
    if coverpoint:
        filters.append(f"coverpoint={coverpoint}")
    if min_hits is not None:
        filters.append(f"min_hits={min_hits}")
    if max_hits is not None:
        filters.append(f"max_hits={max_hits}")

    if filters:
        result["filters"] = filters

    result["total_bins"] = len(result["bins"])
    result["waivers"] = judged.waivers
    result["notes"] = judged.notes

    if data:
        missing = [r.info for r in data.runs if r.hits is None]
        result["total_runs"] = len(data.runs)
        result["runs_without_hits"] = missing
        note = missing_hits_note(len(missing), len(data.runs))
        if note:
            result["note"] = note

    return result


def _tests_by_bin(data: RunHits) -> Dict[int, List[Dict[str, Any]]]:
    """id of a report's bin -> the runs that hit it, most hits first."""
    by_position = [[] for _ in data.bins]
    for run in data.runs:
        who = {k: run.info[k] for k in ("name", "seed") if k in run.info}
        for i, n in (run.hits or {}).items():
            by_position[i].append({**who, "hits": n})
    for hit_by in by_position:
        hit_by.sort(key=lambda t: t["hits"], reverse=True)
    return {id(b): hit_by for b, hit_by in zip(data.bins, by_position)}


def _get_bins(report, cg_filter, cp_filter, min_hits, max_hits, sort_by,
              verdict, by_bin=None) -> List[Dict[str, Any]]:
    """Get all bins with filtering."""
    bins = []

    if not report.covergroups:
        return bins

    for cg in report.covergroups:
        # Filter by covergroup
        if cg_filter and not is_covergroup(cg, cg_filter):
            continue

        if cg.items:
            for cp in cg.items:
                # Filter by coverpoint
                if cp_filter and cp.name != cp_filter:
                    continue

                if hasattr(cp, 'bins') and cp.bins:
                    for bin in cp.bins:
                        # Filter by hit count
                        if min_hits is not None and bin.count < min_hits:
                            continue
                        if max_hits is not None and bin.count > max_hits:
                            continue

                        entry = {
                            **covergroup_id(cg),
                            "coverpoint": cp.name,
                            "bin": bin.name,
                            "count": bin.count,
                            "at_least": getattr(bin, 'at_least', 1),
                            "goal_met": bin.covered,
                            **verdict[id(bin)],
                        }
                        if isinstance(cp, CoverageReport.Cross):
                            entry["cross"] = True
                        if by_bin is not None:
                            entry["tests"] = by_bin[id(bin)]
                            rest = bin.count - sum(t["hits"] for t in entry["tests"])
                            if rest > 0:
                                entry["hits_without_run"] = rest
                        bins.append(entry)

    # Sort if requested
    if sort_by == 'count':
        bins.sort(key=lambda x: x['count'], reverse=True)
    elif sort_by == 'name':
        bins.sort(key=lambda x: (x['covergroup'], x['coverpoint'], x['bin']))

    return bins
