"""covsight show gaps"""
from typing import Any, Dict

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowGaps(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.gaps(
            self.db, threshold=self.args.threshold))
