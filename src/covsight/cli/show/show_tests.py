"""covsight show tests"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries, words
from covsight.cli.show.text_table import name_last, run_status
from covsight.cli.show_base import ShowBase


class ShowTests(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.tests(self.db))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Tests: %s\n" % data["database"])
        fp.write("%d tests: %s\n\n" % (s["total_tests"], words.test_counts(s)))
        name_last(fp, ("Status", "Seed", "Date", "Test"), [
            (run_status(t), t.get("seed", "-"), t.get("date", "-"), t["name"])
            for t in data["tests"]])
