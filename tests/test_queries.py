"""covsight.analysis.queries: usable without the command line."""
import json
import os

import pytest

from covsight.analysis import queries
from covsight.core.ext import FormatRegistry

DATA = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "show")


def open_db(name):
    return FormatRegistry().get_db_format("ncdb").fmt_if.read(
        os.path.join(DATA, name + ".cdb"))


@pytest.mark.parametrize("name", [n for n in queries.__all__ if n != "compare"])
def test_query_returns_json_data_and_prints_nothing(name, capsys):
    db = open_db("pss1")
    try:
        query = getattr(queries, name)
        data = query(db)
        json.dumps(data)
        # The database stays open, and a second query gives the same answer.
        assert query(db) == data
    finally:
        db.close()
    out = capsys.readouterr()
    assert (out.out, out.err) == ("", "")
    if name != "source":  # its snapshot leaves out machine-dependent text
        with open(os.path.join(DATA, "expect", "pss1.%s.json" % name.replace("_", "-"))) as fp:
            expect = json.load(fp)
        del expect["database"]
        assert data == expect


def test_compare_takes_two_open_databases():
    db1, db2 = open_db("pss1"), open_db("pss2")
    try:
        data = queries.compare(db1, db2)
    finally:
        db1.close()
        db2.close()
    with open(os.path.join(DATA, "expect", "pss1-pss2.compare.json")) as fp:
        expect = json.load(fp)
    assert data == {k: expect[k] for k in data}
