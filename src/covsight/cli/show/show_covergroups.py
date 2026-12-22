"""covsight show covergroups"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import covergroup_name, name_last, percent
from covsight.cli.show_base import ShowBase


class ShowCovergroups(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.covergroups(
            self.db, include_bins=self.args.include_bins))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Covergroups: %s\n" % data["database"])
        fp.write("%d covergroups, %s (mean over covergroups)\n\n" % (
            s["total_covergroups"], percent(s["overall_coverage"])))
        rows = []
        for cg in data["covergroups"]:
            st = cg["statistics"]
            cg_name = covergroup_name(cg, "name")
            rows.append((percent(cg["coverage"]), st["covered_bins"], st["total_bins"],
                         cg["weight"], "covergroup", cg_name))
            for kind, items in (("coverpoint", cg["coverpoints"]), ("cross", cg["crosses"])):
                for it in items:
                    name = "%s.%s" % (cg_name, it["name"])
                    bins = it.get("bins", [])
                    covered = sum(b["count"] >= b["at_least"] for b in bins)
                    rows.append((percent(it["coverage"]),
                                 it.get("covered_bin_count", covered),
                                 it.get("bin_count", len(bins)), "", kind, name))
                    # A bin's columns are its hits and its goal
                    rows.extend(("", b["count"], b["at_least"], "", "bin",
                                 "%s.%s" % (name, b["name"])) for b in bins)
        name_last(fp, ("Coverage", "Covered", "Total", "Weight", "Kind", "Name"), rows)
