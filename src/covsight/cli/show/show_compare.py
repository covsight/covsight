"""covsight show compare"""
from typing import Any, Dict

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase
from covsight.core.ext import FormatRegistry


class ShowCompare(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        # execute() has set input_format by the time this runs
        fmt = FormatRegistry().get_db_format(self.args.input_format)
        db2 = fmt.fmt_if.read(self.args.compare_db)
        try:
            return {
                "baseline": self.args.db,
                "comparison": self.args.compare_db,
                **queries.compare(self.db, db2),
            }
        finally:
            db2.close()
