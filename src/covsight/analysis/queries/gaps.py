"""Coverage gaps: bins that were not hit often enough."""
from typing import Any, Dict, List, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._covergroup import covergroup_id
from covsight.analysis.queries._method import BINS


def gaps(db, threshold: Optional[float] = None) -> Dict[str, Any]:
    """Uncovered bins (count below at_least) of coverpoints and crosses.

    ``threshold`` keeps only those of items covered less than that percentage.
    A cross is named under "coverpoint" and its bins have "cross": True.
    """
    # Build coverage report
    report = CoverageReportBuilder.build(db)

    # Collect gaps
    gaps = {
        "summary": _get_gap_summary(report),
        "uncovered_bins": _get_uncovered_bins(report, threshold),
    }

    # Add filtering if requested
    if threshold is not None:
        gaps["filter"] = {
            "threshold": threshold,
            "description": f"Showing coverpoints with coverage < {threshold}%"
        }

    return gaps


def _get_gap_summary(report) -> Dict[str, Any]:
    """Calculate gap summary statistics."""
    total_bins = 0
    uncovered_bins = 0
    total_coverpoints = 0
    partial_coverpoints = 0
    total_crosses = 0
    partial_crosses = 0

    if report.covergroups:
        for cg in report.covergroups:
            if cg.items:
                for cp in cg.items:
                    is_cross = isinstance(cp, CoverageReport.Cross)
                    if is_cross:
                        total_crosses += 1
                    else:
                        total_coverpoints += 1

                    if hasattr(cp, 'bins') and cp.bins:
                        cp_has_gap = False
                        for bin in cp.bins:
                            total_bins += 1
                            if not bin.covered:
                                uncovered_bins += 1
                                cp_has_gap = True

                        if cp_has_gap and cp.coverage > 0:
                            if is_cross:
                                partial_crosses += 1
                            else:
                                partial_coverpoints += 1

    coverage_pct = 0.0
    if total_bins > 0:
        coverage_pct = ((total_bins - uncovered_bins) / total_bins) * 100

    return {
        "overall_coverage": coverage_pct,
        "overall_method": BINS,
        "total_bins": total_bins,
        "covered_bins": total_bins - uncovered_bins,
        "uncovered_bins": uncovered_bins,
        "total_coverpoints": total_coverpoints,
        "partial_coverpoints": partial_coverpoints,
        "total_crosses": total_crosses,
        "partial_crosses": partial_crosses,
    }


def _get_uncovered_bins(report, threshold) -> List[Dict[str, Any]]:
    """Get list of all uncovered bins."""
    uncovered = []

    if report.covergroups:
        for cg in report.covergroups:
            if cg.items:
                for cp in cg.items:
                    # Check if coverpoint meets threshold criteria
                    if threshold is not None and cp.coverage >= threshold:
                        continue

                    if hasattr(cp, 'bins') and cp.bins:
                        for bin in cp.bins:
                            if not bin.covered:
                                entry = {
                                    **covergroup_id(cg),
                                    "coverpoint": cp.name,
                                    "bin": bin.name,
                                    "at_least": getattr(bin, 'at_least', 1),
                                    "count": bin.count,
                                }
                                if isinstance(cp, CoverageReport.Cross):
                                    entry["cross"] = True
                                uncovered.append(entry)

    return uncovered
