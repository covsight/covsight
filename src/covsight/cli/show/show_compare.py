"""covsight show compare"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.format_detection import read_db
from covsight.cli.show.text_table import covergroup_name, name_last, percent
from covsight.cli.show_base import ShowBase


class ShowCompare(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        # execute() has set input_format by the time this runs
        db2 = read_db(self.args.compare_db, self.args.input_format)
        try:
            return {
                "baseline": self.args.db,
                "comparison": self.args.compare_db,
                **queries.compare(self.db, db2),
            }
        finally:
            db2.close()

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s, b = data["summary"], data["bin_changes"]
        fp.write("Compare: %s -> %s\n" % (data["baseline"], data["comparison"]))
        fp.write("Overall: %s -> %s (%+.2f, mean over covergroups)\n" % (
            percent(s["baseline_coverage"]), percent(s["comparison_coverage"]), s["delta"]))
        fp.write("Bins: %d newly covered, %d no longer covered, %d new\n" % (
            b["newly_covered_count"], b["lost_coverage_count"], b["new_bins_count"]))
        if data["covergroup_changes"]:
            fp.write("\n")
        name_last(fp, ("Status", "Before", "After", "Change", "Covergroup"), [
            (c["status"], percent(c["baseline_coverage"]), percent(c["comparison_coverage"]),
             "-" if c["delta"] is None else "%+.2f" % c["delta"], covergroup_name(c))
            for c in data["covergroup_changes"]])
        for title, names in (("Newly covered bins", b["newly_covered_bins"]),
                             ("Bins no longer covered", b["lost_coverage_bins"]),
                             ("New bins", b["new_bins"])):
            if names:
                fp.write("\n%s\n" % title)
                for name in names:
                    fp.write("  %s\n" % name)
