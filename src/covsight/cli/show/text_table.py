"""Plain-text tables for the show commands' text output.

Stats cells are the dicts produced by
``covsight.analysis.code_coverage.stats_dict``
(``{"covered", "total", "coverage"}``).
"""
from typing import Any, Dict, List, Sequence, TextIO, Tuple

#: ``overall_method`` values in words
METHODS = {
    "covergroup_mean": "mean over covergroups",
    "bins": "covered bins of all bins",
    "code_items": "covered code items of all code items",
}


def _cell(st) -> str:
    if not st or not st.get("total"):
        return "-"
    return "%6.2f%% %d/%d" % (st["coverage"], st["covered"], st["total"])


def _write(fp: TextIO, header: Sequence[str], rows: List[Sequence[str]]):
    widths = [len(h) for h in header]
    for row in rows:
        widths = [max(w, len(c)) for w, c in zip(widths, row)]
    fmt = "  ".join("%%-%ds" % w if i == 0 else "%%%ds" % w
                    for i, w in enumerate(widths))
    fp.write((fmt % tuple(header)).rstrip() + "\n")
    fp.write("  ".join("-" * w for w in widths) + "\n")
    for row in rows:
        fp.write((fmt % tuple(row)).rstrip() + "\n")


def stats_table(fp: TextIO, label: str, rows: List[Tuple[str, Dict]]):
    """One row per (label, stats): covered, total and percentage columns."""
    _write(fp, (label, "Covered", "Total", "Coverage"),
           [(name, str(st["covered"]), str(st["total"]),
             "%.2f%%" % st["coverage"]) for name, st in rows])


def matrix_table(fp: TextIO, label: str, kinds: Sequence[str],
                 rows: List[Tuple[str, Dict[str, Dict]]]):
    """One row per (label, {kind: stats}), one column per kind."""
    _write(fp, [label] + list(kinds),
           [[name] + [_cell(by_kind.get(k)) for k in kinds]
            for name, by_kind in rows])


def name_last(fp: TextIO, header: Sequence[str], rows: List[Sequence[Any]]):
    """One row per entry: short right-aligned columns, then the name in full.

    The name is not padded, so long names cost nothing on the other rows.
    Writes nothing when there are no rows.
    """
    if not rows:
        return
    cells = [[str(c) for c in row] for row in [header, *rows]]
    widths = [max(len(row[i]) for row in cells) for i in range(len(header) - 1)]
    for row in cells:
        fp.write("  ".join([c.rjust(w) for w, c in zip(widths, row)] + [row[-1]]) + "\n")


def percent(value) -> str:
    return "-" if value is None else "%.2f%%" % value


def item_kind(entry: Dict[str, Any]) -> str:
    return "cross" if entry.get("cross") else "coverpoint"


def covergroup_name(entry: Dict[str, Any], key: str = "covergroup") -> str:
    """The covergroup's name, after its instance if the row gives one."""
    inst = entry.get("instance")
    return "%s.%s" % (inst, entry[key]) if inst else entry[key]


def bin_name(entry: Dict[str, Any]) -> str:
    return "%s.%s.%s" % (covergroup_name(entry), entry["coverpoint"], entry["bin"])


def run_status(test) -> str:
    """How a test of ``queries.tests`` or ``queries.summary`` ended.

    A skipped test may have the status OK or MISSING in the database.
    """
    return "SKIPPED" if test["skipped"] else test_status(test.get("status"))


def test_status(status) -> str:
    """A UCIS test status by name, such as OK or ERROR."""
    from covsight.core.api import TestStatusT
    try:
        return TestStatusT(status).name
    except ValueError:
        return "-" if status is None else str(status)
