"""
Show Assertions Command

Cover directives (``cover property``) and assertions.

* A cover directive is *covered* when its cover count reaches its goal.
* An assertion is *failed* if it has any failure count, *passed* if it has a
  pass count, and *not exercised* otherwise.  Vacuous, attempt and other
  counts are reported as recorded.
"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowAssertions(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.assertions(self.db))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Assertions: %s\n\n" % data["database"])
        if not s["cover"]["total"] and not s["assert"]["total"]:
            fp.write("No cover directives or assertions in this database.\n")
            return
        c, a = s["cover"], s["assert"]
        if c["total"]:
            fp.write("Cover directives: %.2f%% (%d/%d)\n" % (c["coverage"], c["covered"], c["total"]))
        if a["total"]:
            fp.write("Assertions: %d (passed %d, failed %d, not exercised %d)\n" % (
                a["total"], a["passed"], a["failed"], a["not_exercised"]))
        fp.write("\n")
        width = max(len(r["name"]) for r in data["assertions"]) if data["assertions"] else 0
        for r in data["assertions"]:
            counts = " ".join("%s=%d" % kv for kv in r["counts"].items())
            loc = " (%s:%d)" % (r["file"], r["line"]) if "file" in r else ""
            fp.write("%-*s  %-6s  %-13s  %s%s\n" % (
                width, r["name"], r["kind"], r["status"], counts, loc))
