"""
Show Hierarchy Command

The instance tree with every scope's type and the covered/total bins in its
subtree.  Ignore and illegal bins are not counted.
"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowHierarchy(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.hierarchy(
            self.db, max_depth=self.args.max_depth))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        def emit(node, indent):
            cov = ""
            if "total" in node:
                cov = "  %.2f%% (%d/%d)" % (node["coverage"], node["covered"], node["total"])
            fp.write("%s%s [%s]%s\n" % ("  " * indent, node["name"], node["type"], cov))
            for c in node.get("children", []):
                emit(c, indent + 1)
        for node in data["hierarchy"]:
            emit(node, 0)
