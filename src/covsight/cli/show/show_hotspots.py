"""covsight show hotspots"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import covergroup_name, item_kind, name_last, percent
from covsight.cli.show_base import ShowBase


class ShowHotspots(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        # --limit is applied by ShowBase, which needs the full lists to count
        return self.with_database(queries.hotspots(
            self.db, threshold=self.args.threshold, limit=None))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        h = data["hotspots"]
        fp.write("Hotspots: %s\n" % data["database"])
        for text in data["recommendations"]:
            fp.write("%s\n" % text)

        def section(title, header, rows):
            if rows:
                fp.write("\n%s\n" % title)
                name_last(fp, header, rows)

        def item(entry):
            return "%s.%s" % (covergroup_name(entry), entry["coverpoint"])

        section("Covergroups with low coverage", ("Coverage", "Weight", "Impact", "Covergroup"), [
            (percent(r["coverage"]), r["weight"], "%.2f" % r["impact_score"], covergroup_name(r))
            for r in h["low_coverage_covergroups"]])
        section("Incomplete coverpoints and crosses",
                ("Coverage", "Uncovered", "Total", "Effort", "Kind", "Name"), [
                    (percent(r["coverage"]), r["uncovered_bins"], r["total_bins"],
                     r["effort_estimate"], item_kind(r), item(r))
                    for r in h["incomplete_coverpoints"]])
        section("Closest to complete", ("Coverage", "Bins left", "Value", "Kind", "Name"), [
            (percent(r["current_coverage"]), r["remaining_bins"], "%.2f" % r["value_score"],
             item_kind(r), item(r))
            for r in h["high_value_targets"]])
