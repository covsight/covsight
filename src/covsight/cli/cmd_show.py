"""Show command registration and dispatch."""
import argparse
from importlib import import_module

# Entries of each list that a command prints when not told how many
SHORT_LIST = 20


_SHOW_IMPLS = {
    "summary": ("covsight.cli.show.show_summary", "ShowSummary"),
    "gaps": ("covsight.cli.show.show_gaps", "ShowGaps"),
    "covergroups": ("covsight.cli.show.show_covergroups", "ShowCovergroups"),
    "bins": ("covsight.cli.show.show_bins", "ShowBins"),
    "tests": ("covsight.cli.show.show_tests", "ShowTests"),
    "runs": ("covsight.cli.show.show_runs", "ShowRuns"),
    "hierarchy": ("covsight.cli.show.show_hierarchy", "ShowHierarchy"),
    "metrics": ("covsight.cli.show.show_metrics", "ShowMetrics"),
    "compare": ("covsight.cli.show.show_compare", "ShowCompare"),
    "pairs": ("covsight.cli.show.show_pairs", "ShowPairs"),
    "hotspots": ("covsight.cli.show.show_hotspots", "ShowHotspots"),
    "code-coverage": ("covsight.cli.show.show_code_coverage", "ShowCodeCoverage"),
    "assertions": ("covsight.cli.show.show_assertions", "ShowAssertions"),
    "toggle": ("covsight.cli.show.show_toggle", "ShowToggle"),
    "source": ("covsight.cli.show.show_source", "ShowSource"),
}


def show(args):
    module_name, class_name = _SHOW_IMPLS[args.show_cmd]
    cls = getattr(import_module(module_name), class_name)
    cls(args).execute()


def _count(text):
    n = int(text)
    if n < 0:
        raise argparse.ArgumentTypeError("must be 0 or more")
    return n


def _add_format_option(parser, *more, more_help=""):
    """--output-format, None when not given: ShowBase then prints a short table."""
    parser.add_argument("--output-format", "-of", default=None,
                        choices=["json", "text", "txt", *more],
                        help="json has every field, text is a table of every entry%s "
                             "(default: text, with at most %d entries of each list "
                             "unless --out or --limit is given)" % (more_help, SHORT_LIST))


def _add_list_options(parser, limit=None):
    """The options of every command that prints a list; ShowBase applies them."""
    parser.add_argument("--limit", "-l", type=_count, default=limit, metavar="N",
                        help="Show at most N entries of each list, and how many there are"
                             + ("" if limit is None else " (default: %d)" % limit))
    parser.add_argument("--match", "-m", default=None, metavar="PATTERN",
                        help="Only entries whose name contains PATTERN, ignoring case; "
                             "with * or ? it must match whole parts of the name")


def register(subparsers):
    from covsight.cli.waivers import add_pss_space_option, add_waivers_option

    parser = subparsers.add_parser("show", help="Query and display coverage information")
    show_sub = parser.add_subparsers(dest="show_cmd", required=True)

    summary = show_sub.add_parser("summary", help="Display overall coverage summary")
    summary.add_argument("--out", "-o", help="Output location")
    summary.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(summary)
    _add_list_options(summary)
    add_waivers_option(summary)
    add_pss_space_option(summary)
    summary.add_argument("db", help="Path to the coverage database")

    gaps = show_sub.add_parser("gaps", help="Display coverage gaps")
    gaps.add_argument("--out", "-o", help="Output location")
    gaps.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(gaps)
    gaps.add_argument("--threshold", "-t", type=float, default=None, help="Only show coverpoints below this threshold")
    _add_list_options(gaps)
    add_waivers_option(gaps)
    add_pss_space_option(gaps)
    gaps.add_argument("--waived", action="store_true",
                      help="List waived and infeasible bins too, with the reason")
    gaps.add_argument("db", help="Path to the coverage database")

    covergroups = show_sub.add_parser("covergroups", help="Display detailed covergroup information")
    covergroups.add_argument("--out", "-o", help="Output location")
    covergroups.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(covergroups)
    covergroups.add_argument("--include-bins", "-b", action="store_true", default=False, help="Include detailed bin information")
    _add_list_options(covergroups)
    covergroups.add_argument("db", help="Path to the coverage database")

    bins = show_sub.add_parser("bins", help="Display bin-level coverage details")
    bins.add_argument("--out", "-o", help="Output location")
    bins.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(bins)
    bins.add_argument("--covergroup", "-cg", help="Filter by covergroup name")
    bins.add_argument("--coverpoint", "-cp", help="Filter by coverpoint name")
    bins.add_argument("--min-hits", type=int, default=None, help="Minimum hit count")
    bins.add_argument("--max-hits", type=int, default=None, help="Maximum hit count")
    bins.add_argument("--sort", "-s", choices=["count", "name"], default=None, help="Sort bins")
    bins.add_argument("--tests", action="store_true",
                      help="List the runs that hit each bin, and how often")
    _add_list_options(bins)
    add_waivers_option(bins)
    add_pss_space_option(bins)
    bins.add_argument("db", help="Path to the coverage database")

    tests = show_sub.add_parser("tests", help="Display test execution information")
    tests.add_argument("--out", "-o", help="Output location")
    tests.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(tests)
    _add_list_options(tests)
    tests.add_argument("db", help="Path to the coverage database")

    runs = show_sub.add_parser("runs", help="Display what each run added to covergroup coverage")
    runs.add_argument("--out", "-o", help="Output location")
    runs.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(runs)
    runs.add_argument("--order", choices=["seed", "best"], default=None,
                      help="Add up the runs by seed, or the run that helps most first "
                           "(default: as in the database)")
    runs.add_argument("--keep", action="store_true",
                      help="List only a small set of runs that together cover the same "
                           "covergroup bins as all runs")
    _add_list_options(runs)
    runs.add_argument("db", help="Path to the coverage database")

    hierarchy = show_sub.add_parser("hierarchy", help="Display design hierarchy structure")
    hierarchy.add_argument("--out", "-o", help="Output location")
    hierarchy.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(hierarchy)
    hierarchy.add_argument("--max-depth", "-d", type=int, default=None, help="Maximum depth to traverse")
    _add_list_options(hierarchy)
    hierarchy.add_argument("db", help="Path to the coverage database")

    metrics = show_sub.add_parser("metrics", help="Display coverage metrics and statistics")
    metrics.add_argument("--out", "-o", help="Output location")
    metrics.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(metrics)
    metrics.add_argument("db", help="Path to the coverage database")

    compare = show_sub.add_parser("compare", help="Compare coverage between two databases")
    compare.add_argument("--out", "-o", help="Output location")
    compare.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(compare)
    _add_list_options(compare)
    compare.add_argument("db", help="Path to the baseline coverage database")
    compare.add_argument("compare_db", help="Path to the comparison database")

    pairs = show_sub.add_parser(
        "pairs", help="Put two databases that measure the same things side by side",
        description="What A and B hit in the covergroups that both have. Covergroups pair by "
                    "the last part of their type name; coverpoints, crosses and bins by name.")
    pairs.add_argument("--out", "-o", help="Output location")
    pairs.add_argument("--input-format", "-if",
                       help="Format of both databases (default: detected for each)")
    _add_format_option(pairs)
    pairs.add_argument("--names", default=None, metavar="FILE",
                       help="YAML or JSON file that pairs what A and B name differently")
    pairs.add_argument("--list", action="append", default=None, metavar="NAME",
                       choices=["both", "only_a", "only_b", "neither", "infeasible",
                                "unpaired_a", "unpaired_b", "unpaired_covergroups", "all"],
                       help="List these bins or covergroups in the text output too: both, "
                            "only_a, only_b, neither, infeasible (always listed), unpaired_a, "
                            "unpaired_b, unpaired_covergroups or all; may be repeated. "
                            "JSON has every list")
    _add_list_options(pairs)
    add_pss_space_option(pairs)
    pairs.add_argument("db", metavar="A", help="Path to a coverage database")
    pairs.add_argument("db_b", metavar="B", help="Path to the database to put beside it")

    hotspots = show_sub.add_parser("hotspots", help="Identify coverage hotspots")
    hotspots.add_argument("--out", "-o", help="Output location")
    hotspots.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(hotspots)
    hotspots.add_argument("--threshold", "-t", type=float, default=80.0, help="Coverage threshold")
    _add_list_options(hotspots, limit=10)
    hotspots.add_argument("db", help="Path to the coverage database")

    code_cov = show_sub.add_parser("code-coverage", help="Display code coverage information")
    code_cov.add_argument("--out", "-o", help="Output location")
    code_cov.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(code_cov, "lcov", "cobertura",
                       more_help="; lcov and cobertura write an LCOV tracefile or Cobertura "
                                 "XML (line and branch coverage) for CI tools")
    code_cov.add_argument("--source-root", "-sr", default=None,
                          help="Report source files under this directory relative to it "
                               "(e.g. the repository root)")
    _add_list_options(code_cov)
    code_cov.add_argument("db", help="Path to the coverage database")

    assertions = show_sub.add_parser("assertions", help="Display assertion coverage information")
    assertions.add_argument("--out", "-o", help="Output location")
    assertions.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(assertions)
    _add_list_options(assertions)
    assertions.add_argument("db", help="Path to the coverage database")

    toggle = show_sub.add_parser("toggle", help="Display toggle coverage information")
    toggle.add_argument("--out", "-o", help="Output location")
    toggle.add_argument("--input-format", "-if", help="Input database format")
    _add_format_option(toggle)
    toggle.add_argument("--uncovered", "-u", action="store_true", default=False,
                        help="Only list signals with an untoggled bit")
    _add_list_options(toggle)
    toggle.add_argument("db", help="Path to the coverage database")

    source = show_sub.add_parser(
        "source", help="Display source files annotated with code coverage")
    source.add_argument("--out", "-o", help="Output location")
    source.add_argument("--input-format", "-if", help="Input database format")
    source.add_argument("--output-format", "-of", default="text",
                        choices=["json", "text", "txt"],
                        help="text (the default) lists every line; json has every field")
    source.add_argument("--source-root", "-sr", default=None,
                        help="Directory the recorded source paths are read from "
                             "(and reported relative to)")
    source.add_argument("--file", "-f", action="append", default=None,
                        help="Only this file (matched against the end of the "
                             "recorded path); may be repeated")
    source.add_argument("--uncovered", "-u", action="store_true", default=False,
                        help="Only lines that were missed or partly hit")
    _add_list_options(source)
    source.add_argument("db", help="Path to the coverage database")

    parser.set_defaults(func=show)
