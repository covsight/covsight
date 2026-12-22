"""covsight show gaps"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import bin_name, item_kind, name_last, percent
from covsight.cli.show_base import ShowBase


class ShowGaps(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.gaps(
            self.db, threshold=self.args.threshold))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Gaps: %s\n" % data["database"])
        fp.write("%d of %d bins uncovered (%s covered)\n\n" % (
            s["uncovered_bins"], s["total_bins"], percent(s["overall_coverage"])))
        name_last(fp, ("Hits", "Goal", "Kind", "Uncovered bin"), [
            (b["count"], b["at_least"], item_kind(b), bin_name(b))
            for b in data["uncovered_bins"]])
