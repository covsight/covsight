"""covsight show hotspots"""
from typing import Any, Dict

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowHotspots(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.hotspots(
            self.db, threshold=self.args.threshold, limit=self.args.limit))
