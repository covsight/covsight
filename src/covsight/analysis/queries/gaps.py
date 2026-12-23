"""Coverage gaps: bins that were not hit often enough."""
from typing import Any, Dict, List, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._covergroup import covergroup_id
from covsight.analysis.queries._method import BINS
from covsight.analysis.queries._verdicts import verdicts

_ACCEPTED = ("waived", "infeasible")


def gaps(db, threshold: Optional[float] = None, waivers=None,
         waived: bool = False, pss_space=None) -> Dict[str, Any]:
    """Uncovered bins (count below at_least) of coverpoints and crosses.

    ``threshold`` keeps only those of items covered less than that percentage.
    A cross is named under "coverpoint" and its bins have "cross": True.

    Waived and infeasible bins are left out, unless ``waived`` is set; the
    summary counts them, and "waivers" gives the reasons. ``waivers`` replaces
    the waivers stored in the database. The summary also counts the bins that
    are covered only thanks to failing runs, which closure takes for not hit.

    ``pss_space``, from ``load_pss_space``, adds the bins that a PSS model rules
    out, and the field "pss_space". A bin that it rules out and that was hit has
    the status "contradiction".
    """
    # Build coverage report
    report = CoverageReportBuilder.build(db)

    judged = verdicts(db, report, waivers, pss_space)

    # Collect gaps
    gaps = {
        **judged.extra(),
        "summary": _get_gap_summary(report, judged.bins, judged.unhit),
        "uncovered_bins": _get_uncovered_bins(report, threshold, judged.bins, waived),
        "waivers": judged.waivers,
        "notes": judged.notes,
    }

    # Add filtering if requested
    if threshold is not None:
        gaps["filter"] = {
            "threshold": threshold,
            "description": f"Showing coverpoints with coverage < {threshold}%"
        }

    return gaps


def _get_gap_summary(report, verdict, unhit) -> Dict[str, Any]:
    """Calculate gap summary statistics."""
    total_bins = 0
    uncovered_bins = 0
    total_coverpoints = 0
    partial_coverpoints = 0
    total_crosses = 0
    partial_crosses = 0
    accepted = dict.fromkeys(_ACCEPTED, 0)
    only_failing = 0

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
                                status = verdict[id(bin)]["status"]
                                if status in accepted:
                                    accepted[status] += 1
                            elif verdict[id(bin)]["status"] == "unhit" or id(bin) in unhit:
                                only_failing += 1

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
        **accepted,
        "covered_only_with_failing_runs": only_failing,
    }


def _get_uncovered_bins(report, threshold, verdict, waived) -> List[Dict[str, Any]]:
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
                            judged = verdict[id(bin)]
                            if not bin.covered and (
                                    waived or judged["status"] not in _ACCEPTED):
                                entry = {
                                    **covergroup_id(cg),
                                    "coverpoint": cp.name,
                                    "bin": bin.name,
                                    "at_least": getattr(bin, 'at_least', 1),
                                    "count": bin.count,
                                    **judged,
                                }
                                if isinstance(cp, CoverageReport.Cross):
                                    entry["cross"] = True
                                uncovered.append(entry)

    return uncovered
