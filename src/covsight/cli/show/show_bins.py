"""covsight show bins"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import bin_name, name_last
from covsight.cli.show_base import ShowBase


class ShowBins(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.bins(
            self.db, covergroup=self.args.covergroup,
            coverpoint=self.args.coverpoint, min_hits=self.args.min_hits,
            max_hits=self.args.max_hits, sort=self.args.sort))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        fp.write("Bins: %s\n%d bins\n\n" % (data["database"], data["total_bins"]))
        name_last(fp, ("Hits", "Goal", "Bin"), [
            (b["count"], b["at_least"], bin_name(b)) for b in data["bins"]])
