"""covsight show bins"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import bin_name, name_last
from covsight.cli.show_base import ShowBase
from covsight.cli.waivers import (
    bin_remark, option_pss_space, option_waivers, write_contradictions, write_waivers_and_notes)

#: Runs listed under each bin, unless there is only one bin
_RUNS_PER_BIN = 5


class ShowBins(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.bins(
            self.db, covergroup=self.args.covergroup,
            coverpoint=self.args.coverpoint, min_hits=self.args.min_hits,
            max_hits=self.args.max_hits, sort=self.args.sort,
            tests=self.args.tests, waivers=option_waivers(self.args),
            pss_space=option_pss_space(self.args)))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        write_contradictions(data, fp)
        fp.write("Bins: %s\n%d bins\n\n" % (data["database"], data["total_bins"]))
        write_waivers_and_notes(data, fp)
        if self.args.tests:
            self._write_tests(data, fp)
            return
        name_last(fp, ("Hits", "Goal", "Bin"), [
            (b["count"], b["at_least"], bin_name(b) + bin_remark(b)) for b in data["bins"]])

    def _write_tests(self, data: Dict[str, Any], fp: TextIO):
        if "note" in data:
            fp.write(data["note"] + "\n\n")
        bins = data["bins"]
        most = None if len(bins) == 1 else _RUNS_PER_BIN
        for b in bins:
            tests = b["tests"]
            rest = b.get("hits_without_run", 0)
            fp.write("%s: %d hits, goal %d" % (bin_name(b), b["count"], b["at_least"]))
            if tests or not rest:
                fp.write(", %d of %d runs" % (len(tests), data["total_runs"]))
            fp.write(bin_remark(b))
            fp.write("\n")
            shown = tests[:most]
            width = len(str(max([t["hits"] for t in shown] + [rest])))
            for t in shown:
                seed = " (seed %s)" % t["seed"] if "seed" in t else ""
                fp.write("  %*d  %s%s\n" % (width, t["hits"], t["name"], seed))
            if len(shown) < len(tests):
                fp.write("  and %d more runs\n" % (len(tests) - len(shown)))
            if rest:
                fp.write("  %*d  not known from which run\n" % (width, rest))
