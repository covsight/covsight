"""covsight show tests"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import name_last, test_status
from covsight.cli.show_base import ShowBase


class ShowTests(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.tests(self.db))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Tests: %s\n" % data["database"])
        fp.write("%d tests: %d passed, %d failed\n\n" % (
            s["total_tests"], s["passed"], s["failed"]))
        name_last(fp, ("Status", "Seed", "Date", "Test"), [
            (test_status(t["status"]), t.get("seed", "-"), t.get("date", "-"), t["name"])
            for t in data["tests"]])
