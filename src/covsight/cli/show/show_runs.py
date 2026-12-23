"""covsight show runs"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import name_last
from covsight.cli.show_base import ShowBase

_ORDER = {
    "database": "in database order",
    "seed": "in seed order",
    "best": "the run that helps most first",
}


class ShowRuns(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.runs(
            self.db, order=self.args.order, keep=self.args.keep))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Runs: %s\n" % data["database"])
        fp.write("%d runs, %d of %d covergroup bins covered\n" % (
            s["total_runs"], s["covered_bins"], s["total_bins"]))
        if "note" in data:
            fp.write(data["note"] + "\n")
        if s["runs_with_hits"]:
            if "note" in data:
                fp.write("The other %d runs cover %d bins.\n" % (
                    s["runs_with_hits"], s["covered_by_runs"]))
            if "kept_runs" in s:
                fp.write("Keep %d of the %d runs%s to cover the same %d bins. "
                         "A smaller set may exist.\n" % (
                             s["kept_runs"], s["runs_with_hits"],
                             " with recorded hits" if "note" in data else "",
                             s["covered_by_runs"]))
            fp.write("\nBins hit, bins added and running total, %s:\n" % _ORDER[data["order"]])
        name_last(fp, ("Hit", "Added", "Total", "Seed", "Run"), [
            (r["bins_hit"], r["bins_added"], r["covered_bins"], r.get("seed", "-"), r["name"])
            for r in data["runs"]])
        if s["runs_with_hits"] and data["runs_without_hits"]:
            fp.write("\nRuns without recorded hits:\n")
            for r in data["runs_without_hits"]:
                fp.write("  %s%s\n" % (r["name"], " (skipped)" if r["skipped"] else ""))
