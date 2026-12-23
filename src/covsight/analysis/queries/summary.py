"""Coverage summary."""
from typing import Any, Dict

from covsight.analysis.code_coverage import (
    DIRECTIVE_KINDS, CodeCoverage, kinds_dict, stats_dict,
)
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.queries._method import CODE_ITEMS, COVERGROUP_MEAN
from covsight.analysis.queries._verdicts import verdicts
from covsight.analysis.queries.tests import count_tests
from covsight.core.api import HistoryNodeKind, TestStatusT
from covsight.core.conversion import is_skipped_test


def summary(db, waivers=None, pss_space=None) -> Dict[str, Any]:
    """Overall coverage, coverage by type, counts and the test list.

    Overall coverage is functional when the database has covergroups
    (``overall_basis``: functional), else code coverage.
    ``overall_method`` says how it is worked out; ``bin_coverage`` in the
    statistics is covered bins of all bins, the overall figure of ``gaps``.

    "score" is the one of ``closure``: covergroup bins hit, without the hits of
    failing runs, and again without waived and infeasible bins. ``waivers``
    replaces the waivers stored in the database. Neither changes the figures
    above. ``pss_space`` is as for ``gaps``, and changes only "score".
    """
    # Build coverage report
    report = CoverageReportBuilder.build(db)
    code = CodeCoverage(db)

    if report.covergroups or not code.items:
        overall, basis = report.coverage, "functional"
        method = COVERGROUP_MEAN
    else:
        overall, basis = round(code.overall().coverage_pct, 2), "code"
        method = CODE_ITEMS

    judged = verdicts(db, report, waivers, pss_space)

    # Collect overall statistics
    summary = {
        **judged.extra(),
        "overall_coverage": overall,
        "overall_basis": basis,
        "overall_method": method,
        "coverage_by_type": _get_coverage_by_type(report, code),
        "statistics": _get_statistics(report),
        "tests": _get_test_info(db),
        "score": judged.score,
        "waivers": judged.waivers,
        "notes": judged.notes,
    }

    return summary


def _get_coverage_by_type(report, code) -> Dict[str, Any]:
    """Extract coverage percentages by type."""
    coverage_by_type = {}

    # Functional coverage (covergroups)
    if report.covergroups:
        total_weight = 0
        weighted_coverage = 0.0
        for cg in report.covergroups:
            weight = getattr(cg, 'weight', 1)
            total_weight += weight
            weighted_coverage += cg.coverage * weight

        coverage_by_type['functional'] = {
            'coverage': weighted_coverage / total_weight if total_weight > 0 else 0.0,
            'covergroups': len(report.covergroups)
        }
    else:
        coverage_by_type['functional'] = {
            'coverage': 0.0,
            'covergroups': 0
        }

    kinds = code.kinds_present()
    if kinds:
        coverage_by_type['code'] = dict(
            stats_dict(code.overall(kinds)),
            by_kind=kinds_dict(code.by_kind(kinds)))
    directives = code.by_kind(DIRECTIVE_KINDS)
    if directives['cover'].total:
        coverage_by_type['cover_directives'] = stats_dict(directives['cover'])

    return coverage_by_type


def _get_statistics(report) -> Dict[str, Any]:
    """Get coverage statistics."""
    stats = {
        'total_covergroups': len(report.covergroups) if report.covergroups else 0,
    }

    # Count coverpoints and bins
    total_coverpoints = 0
    total_crosses = 0
    total_bins = 0
    covered_bins = 0

    if report.covergroups:
        for cg in report.covergroups:
            total_coverpoints += len(cg.coverpoints)
            total_crosses += len(cg.crosses)
            for item in cg.items:
                total_bins += len(item.bins)
                covered_bins += sum(1 for bin in item.bins if bin.covered)

    stats['total_coverpoints'] = total_coverpoints
    stats['total_crosses'] = total_crosses
    stats['total_bins'] = total_bins
    stats['covered_bins'] = covered_bins
    stats['bin_coverage'] = covered_bins / total_bins * 100 if total_bins else 0.0

    return stats


def _get_test_info(db) -> Dict[str, Any]:
    """Get test execution information."""
    tests = []

    # Use individual getters — getTestData() only exists in the C-library
    # wrapper; MemHistoryNode and SqliteHistoryNode use per-field accessors.
    try:
        for node in db.historyNodes(HistoryNodeKind.TEST):
            entry = {'name': node.getLogicalName(), 'passed': True, 'skipped': False}
            if hasattr(node, 'getTestStatus'):
                entry['status'] = node.getTestStatus()
                entry['skipped'] = is_skipped_test(node)
                entry['passed'] = (entry['status'] == TestStatusT.OK
                                   and not entry['skipped'])
            if hasattr(node, 'getDate'):
                d = node.getDate()
                if d is not None:
                    entry['date'] = str(d)
            tests.append(entry)
    except Exception:
        pass

    return {
        'total_tests': len(tests),
        **count_tests(tests),
        'tests': tests
    }
