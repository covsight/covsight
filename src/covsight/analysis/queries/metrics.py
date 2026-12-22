"""Coverage metrics and hit-count statistics."""
from typing import Any, Dict

from covsight.analysis.code_coverage import CodeCoverage, stats_dict
from covsight.analysis.coverage_report_builder import CoverageReportBuilder


def metrics(db) -> Dict[str, Any]:
    """Bin totals, coverpoint completion, hit distribution and code coverage."""
    # Build coverage report
    report = CoverageReportBuilder.build(db)

    result = {
        "metrics": {
            "overall": _get_overall_metrics(report),
            "functional": _get_functional_metrics(report),
            "bin_distribution": _get_bin_distribution(report),
        }
    }
    code = _get_code_metrics(db)
    if code:
        result["metrics"]["code"] = code

    return result


def _get_code_metrics(db) -> Dict[str, Any]:
    """Code coverage per kind, with hit-count distribution of each."""
    cc = CodeCoverage(db)
    ret = {}
    for kind in cc.kinds_present():
        counts = sorted(it.count for it in cc.items if it.kind == kind)
        entry = stats_dict(cc.by_kind((kind,))[kind])
        entry.update(min_hits=counts[0], max_hits=counts[-1],
                     median_hits=counts[len(counts) // 2])
        ret[kind] = entry
    if ret:
        ret = dict(overall=stats_dict(cc.overall()), by_kind=ret)
    return ret


def _get_overall_metrics(report) -> Dict[str, Any]:
    """Calculate overall coverage metrics."""
    total_bins = 0
    covered_bins = 0
    total_hits = 0

    if report.covergroups:
        for cg in report.covergroups:
            if cg.items:
                for cp in cg.items:
                    if hasattr(cp, 'bins') and cp.bins:
                        for bin in cp.bins:
                            total_bins += 1
                            if bin.covered:
                                covered_bins += 1
                            total_hits += bin.count

    return {
        "overall_coverage": report.coverage,
        "total_bins": total_bins,
        "covered_bins": covered_bins,
        "uncovered_bins": total_bins - covered_bins,
        "coverage_percentage": (covered_bins / total_bins * 100) if total_bins > 0 else 0,
        "total_hits": total_hits,
        "average_hits_per_bin": (total_hits / covered_bins) if covered_bins > 0 else 0,
    }


def _get_functional_metrics(report) -> Dict[str, Any]:
    """Calculate functional coverage metrics."""
    total_covergroups = len(report.covergroups) if report.covergroups else 0
    total_coverpoints = 0
    fully_covered_coverpoints = 0
    partial_coverpoints = 0
    empty_coverpoints = 0

    if report.covergroups:
        for cg in report.covergroups:
            if hasattr(cg, 'coverpoints') and cg.coverpoints:
                for cp in cg.coverpoints:
                    total_coverpoints += 1
                    if cp.coverage == 100.0:
                        fully_covered_coverpoints += 1
                    elif cp.coverage > 0:
                        partial_coverpoints += 1
                    else:
                        empty_coverpoints += 1

    return {
        "total_covergroups": total_covergroups,
        "total_crosses": sum(len(cg.crosses) for cg in report.covergroups or []),
        "total_coverpoints": total_coverpoints,
        "fully_covered_coverpoints": fully_covered_coverpoints,
        "partially_covered_coverpoints": partial_coverpoints,
        "empty_coverpoints": empty_coverpoints,
        "coverpoint_completion_rate": (fully_covered_coverpoints / total_coverpoints * 100) if total_coverpoints > 0 else 0,
    }


def _get_bin_distribution(report) -> Dict[str, Any]:
    """Analyze bin hit distribution."""
    hit_counts = []

    if report.covergroups:
        for cg in report.covergroups:
            if cg.items:
                for cp in cg.items:
                    if hasattr(cp, 'bins') and cp.bins:
                        for bin in cp.bins:
                            hit_counts.append(bin.count)

    if not hit_counts:
        return {
            "min_hits": 0,
            "max_hits": 0,
            "median_hits": 0,
        }

    hit_counts_sorted = sorted(hit_counts)
    n = len(hit_counts_sorted)

    return {
        "min_hits": hit_counts_sorted[0],
        "max_hits": hit_counts_sorted[-1],
        "median_hits": hit_counts_sorted[n // 2] if n > 0 else 0,
        "bins_with_zero_hits": sum(1 for h in hit_counts if h == 0),
        "bins_with_single_hit": sum(1 for h in hit_counts if h == 1),
        "bins_with_multiple_hits": sum(1 for h in hit_counts if h > 1),
    }
