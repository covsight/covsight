"""covsight show gaps"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import bin_name, item_kind, name_last, percent
from covsight.cli.show_base import ShowBase
from covsight.cli.waivers import (
    bin_remark, option_pss_space, option_waivers, write_contradictions, write_waivers_and_notes)


class ShowGaps(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.gaps(
            self.db, threshold=self.args.threshold,
            waivers=option_waivers(self.args), waived=self.args.waived,
            pss_space=option_pss_space(self.args)))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        write_contradictions(data, fp)
        fp.write("Gaps: %s\n" % data["database"])
        fp.write("%d of %d bins uncovered (%s covered)\n" % (
            s["uncovered_bins"], s["total_bins"], percent(s["overall_coverage"])))
        if s["waived"] or s["infeasible"]:
            fp.write("%d waived and %d infeasible of these %s\n" % (
                s["waived"], s["infeasible"],
                "are listed too" if self.args.waived else "are not listed; --waived lists them"))
        if s["covered_only_with_failing_runs"]:
            fp.write("%d more bins are covered only with the hits of runs that failed or "
                     "were skipped, and are not listed; show bins says which\n" % s["covered_only_with_failing_runs"])
        fp.write("\n")
        write_waivers_and_notes(data, fp)
        name_last(fp, ("Hits", "Goal", "Kind", "Uncovered bin"), [
            (b["count"], b["at_least"], item_kind(b), bin_name(b) + bin_remark(b))
            for b in data["uncovered_bins"]])
