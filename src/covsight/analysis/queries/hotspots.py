"""Coverage hotspots: where more coverage is needed or cheap to get."""
from typing import Any, Dict, List, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._covergroup import covergroup_id


def hotspots(db, threshold: float = 80.0, limit: Optional[int] = 10) -> Dict[str, Any]:
    """Covergroups below ``threshold``, items close to done, and advice.

    ``limit`` applies to each list; None lists everything. A cross is named under "coverpoint" and
    has "cross": True.
    """
    # Build coverage report
    report = CoverageReportBuilder.build(db)

    result = {
        "hotspots": {
            "low_coverage_covergroups": _find_low_coverage_groups(report, threshold, limit),
            "incomplete_coverpoints": _find_incomplete_coverpoints(report, limit),
            "high_value_targets": _find_high_value_targets(report, limit),
        },
        "recommendations": _generate_recommendations(report),
    }

    return result


def _find_low_coverage_groups(report, threshold, limit) -> List[Dict[str, Any]]:
    """Find covergroups with low coverage."""
    low_groups = []

    if not report.covergroups:
        return low_groups

    for cg in report.covergroups:
        if cg.coverage < threshold:
            # Calculate impact on overall coverage
            weight = getattr(cg, 'weight', 1)
            impact = (100 - cg.coverage) * weight

            low_groups.append({
                **covergroup_id(cg),
                "coverage": cg.coverage,
                "weight": weight,
                "impact_score": impact,
                "gap": 100 - cg.coverage,
            })

    # Sort by impact score
    low_groups.sort(key=lambda x: x['impact_score'], reverse=True)

    # Limit results
    return low_groups[:limit]


def _find_incomplete_coverpoints(report, limit) -> List[Dict[str, Any]]:
    """Find coverpoints with partial coverage."""
    incomplete = []

    if not report.covergroups:
        return incomplete

    for cg in report.covergroups:
        if cg.items:
            for cp in cg.items:
                if 0 < cp.coverage < 100:
                    # Count bins
                    total_bins = 0
                    uncovered_bins = 0
                    if hasattr(cp, 'bins') and cp.bins:
                        for bin in cp.bins:
                            total_bins += 1
                            if not bin.covered:
                                uncovered_bins += 1

                    entry = {
                        **covergroup_id(cg),
                        "coverpoint": cp.name,
                        "coverage": cp.coverage,
                        "total_bins": total_bins,
                        "uncovered_bins": uncovered_bins,
                        "effort_estimate": uncovered_bins,
                    }
                    if isinstance(cp, CoverageReport.Cross):
                        entry["cross"] = True
                    incomplete.append(entry)

    # Sort by effort (fewer uncovered bins = easier to complete)
    incomplete.sort(key=lambda x: x['effort_estimate'])

    # Limit results
    return incomplete[:limit]


def _find_high_value_targets(report, limit) -> List[Dict[str, Any]]:
    """Find high-value coverage targets."""
    targets = []

    if not report.covergroups:
        return targets

    for cg in report.covergroups:
        if cg.items:
            for cp in cg.items:
                if cp.coverage < 100:
                    # Calculate value score based on:
                    # - How close to completion (higher coverage = higher value)
                    # - Number of remaining bins (fewer = easier)
                    remaining_bins = 0
                    if hasattr(cp, 'bins') and cp.bins:
                        remaining_bins = sum(1 for b in cp.bins if not b.covered)

                    if remaining_bins > 0 and remaining_bins <= 5:
                        # High value if close to completion
                        value_score = cp.coverage / remaining_bins

                        entry = {
                            **covergroup_id(cg),
                            "coverpoint": cp.name,
                            "current_coverage": cp.coverage,
                            "remaining_bins": remaining_bins,
                            "value_score": value_score,
                            "reason": f"Only {remaining_bins} bins left to reach 100%",
                        }
                        if isinstance(cp, CoverageReport.Cross):
                            entry["cross"] = True
                        targets.append(entry)

    # Sort by value score
    targets.sort(key=lambda x: x['value_score'], reverse=True)

    # Limit results
    return targets[:limit]


def _generate_recommendations(report) -> List[str]:
    """Generate actionable recommendations."""
    recommendations = []

    # Overall coverage check
    if report.coverage < 80:
        recommendations.append(
            f"Overall coverage is {report.coverage:.1f}%. Focus on low-coverage covergroups first."
        )
    elif report.coverage >= 95:
        recommendations.append(
            "Excellent coverage! Focus on completing partially-covered coverpoints."
        )
    else:
        recommendations.append(
            f"Good progress at {report.coverage:.1f}%. Target high-value coverpoints for quick wins."
        )

    # Count gaps
    total_bins = 0
    uncovered_bins = 0
    if report.covergroups:
        for cg in report.covergroups:
            if cg.items:
                for cp in cg.items:
                    if hasattr(cp, 'bins') and cp.bins:
                        for bin in cp.bins:
                            total_bins += 1
                            if not bin.covered:
                                uncovered_bins += 1

    if uncovered_bins > 0:
        recommendations.append(
            f"{uncovered_bins} of {total_bins} bins uncovered. "
            f"Use 'covsight show gaps --threshold 100' to see details."
        )

    return recommendations
