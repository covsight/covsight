"""covsight show covergroups"""
from typing import Any, Dict

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowCovergroups(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.covergroups(
            self.db, include_bins=self.args.include_bins))
