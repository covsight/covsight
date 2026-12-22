"""Covergroups, coverpoints and crosses."""
from typing import Any, Dict, List

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._covergroup import covergroup_id


def covergroups(db, include_bins: bool = False) -> Dict[str, Any]:
    """Every covergroup with its coverpoints and crosses.

    ``include_bins`` lists the bins; otherwise only their counts are given.
    """
    # Build coverage report
    report = CoverageReportBuilder.build(db)

    # Collect covergroup data
    result = {
        "covergroups": _get_covergroups(report, include_bins),
        "summary": {
            "total_covergroups": len(report.covergroups) if report.covergroups else 0,
            "overall_coverage": report.coverage,
        }
    }

    return result


def _get_covergroups(report, include_bins) -> List[Dict[str, Any]]:
    """Get detailed covergroup information."""
    covergroups = []

    if not report.covergroups:
        return covergroups

    for cg in report.covergroups:
        cg_data = {
            **covergroup_id(cg, "name"),
            "coverage": cg.coverage,
            "weight": getattr(cg, 'weight', 1),
            "coverpoints": _get_items(cg.coverpoints, include_bins),
            "crosses": _get_items(cg.crosses, include_bins),
        }

        # Add statistics
        total_bins = 0
        covered_bins = 0
        for item in cg.items:
            total_bins += len(item.bins)
            covered_bins += sum(1 for b in item.bins if b.covered)

        cg_data["statistics"] = {
            "total_coverpoints": len(cg.coverpoints),
            "total_crosses": len(cg.crosses),
            "total_bins": total_bins,
            "covered_bins": covered_bins,
        }

        covergroups.append(cg_data)

    return covergroups


def _get_items(items, include_bins) -> List[Dict[str, Any]]:
    """Get details of a covergroup's coverpoints or crosses."""
    ret = []

    for cp in items:
        cp_data = {
            "name": cp.name,
            "coverage": cp.coverage,
        }

        if isinstance(cp, CoverageReport.Cross):
            cp_data["crossed"] = cp.coverpoints

        # Add bin information if requested
        if include_bins:
            cp_data["bins"] = _get_bins(cp)
        else:
            # Just counts
            if hasattr(cp, 'bins') and cp.bins:
                cp_data["bin_count"] = len(cp.bins)
                cp_data["covered_bin_count"] = sum(1 for b in cp.bins if b.covered)

        ret.append(cp_data)

    return ret


def _get_bins(cp) -> List[Dict[str, Any]]:
    """Get bin details for a coverpoint."""
    bins = []

    if not hasattr(cp, 'bins') or not cp.bins:
        return bins

    for bin in cp.bins:
        bins.append({
            "name": bin.name,
            "count": bin.count,
            "at_least": getattr(bin, 'at_least', 1),
        })

    return bins
