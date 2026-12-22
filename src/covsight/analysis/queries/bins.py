"""Bin-level coverage."""
from typing import Any, Dict, List, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._covergroup import covergroup_id, is_covergroup


def bins(db, covergroup: Optional[str] = None, coverpoint: Optional[str] = None,
         min_hits: Optional[int] = None, max_hits: Optional[int] = None,
         sort: Optional[str] = None) -> Dict[str, Any]:
    """Bins of coverpoints and crosses, filtered by exact name and hit count.

    ``sort`` is "count" (highest first), "name" or None (database order).
    """
    # Build coverage report
    report = CoverageReportBuilder.build(db)

    # Collect bin data
    result = {
        "bins": _get_bins(report, covergroup, coverpoint, min_hits, max_hits, sort),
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

    return result


def _get_bins(report, cg_filter, cp_filter, min_hits, max_hits, sort_by) -> List[Dict[str, Any]]:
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
                        }
                        if isinstance(cp, CoverageReport.Cross):
                            entry["cross"] = True
                        bins.append(entry)

    # Sort if requested
    if sort_by == 'count':
        bins.sort(key=lambda x: x['count'], reverse=True)
    elif sort_by == 'name':
        bins.sort(key=lambda x: (x['covergroup'], x['coverpoint'], x['bin']))

    return bins
