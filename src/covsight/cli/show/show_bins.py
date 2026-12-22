"""covsight show bins"""
from typing import Any, Dict

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowBins(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.bins(
            self.db, covergroup=self.args.covergroup,
            coverpoint=self.args.coverpoint, min_hits=self.args.min_hits,
            max_hits=self.args.max_hits, sort=self.args.sort))
