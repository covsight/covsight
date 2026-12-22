"""covsight show metrics"""
from typing import Any, Dict

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowMetrics(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.metrics(self.db))
