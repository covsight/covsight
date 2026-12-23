"""Coverage queries: the data behind ``covsight show`` and ``testplan closure``.

Each function takes an open database (``compare`` and ``pairs`` take two), plus plain
keyword options, and returns dicts and lists that can be written as JSON.
``select`` filters and shortens the lists in a result.
Nothing here prints, reads command-line arguments or closes the database.
"""
from covsight.analysis.queries.assertions import assertions
from covsight.analysis.queries.bins import bins
from covsight.analysis.queries.closure import closure
from covsight.analysis.queries.code_coverage import code_coverage
from covsight.analysis.queries.compare import compare
from covsight.analysis.queries.covergroups import covergroups
from covsight.analysis.queries.gaps import gaps
from covsight.analysis.queries.hierarchy import hierarchy
from covsight.analysis.queries.hotspots import hotspots
from covsight.analysis.queries.metrics import metrics
from covsight.analysis.queries.pairs import pairs
from covsight.analysis.queries.runs import runs
from covsight.analysis.queries.select import select
from covsight.analysis.queries.source import source
from covsight.analysis.queries.summary import summary
from covsight.analysis.queries.tests import tests
from covsight.analysis.queries.toggle import toggle

__all__ = [
    "assertions",
    "bins",
    "closure",
    "code_coverage",
    "compare",
    "covergroups",
    "gaps",
    "hierarchy",
    "hotspots",
    "metrics",
    "pairs",
    "runs",
    "select",
    "source",
    "summary",
    "tests",
    "toggle",
]
