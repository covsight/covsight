"""covsight show summary"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import METHODS, name_last, percent, stats_table, test_status
from covsight.cli.show_base import ShowBase
from covsight.cli.waivers import (
    adjusted_score, option_pss_space, option_waivers, write_contradictions, write_waivers_and_notes)


class ShowSummary(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.summary(
            self.db, waivers=option_waivers(self.args),
            pss_space=option_pss_space(self.args)))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        st, by_type = data["statistics"], data["coverage_by_type"]
        write_contradictions(data, fp)
        fp.write("Summary: %s\n" % data["database"])
        fp.write("Overall: %s (%s)\n" % (
            percent(data["overall_coverage"]), METHODS[data["overall_method"]]))
        score = data["score"]
        if score["hit"] != st["covered_bins"]:
            fp.write("Closure: %s (%d of %d bins hit, not counting failing runs)\n" % (
                percent(score["percent"]), score["hit"], score["total"]))
        if score["waived"] or score["infeasible"]:
            fp.write("Closure: %s\n" % adjusted_score(score))
        fp.write("%d covergroups, %d coverpoints, %d crosses, %d tests\n\n" % (
            st["total_covergroups"], st["total_coverpoints"], st["total_crosses"],
            data["tests"]["total_tests"]))
        write_waivers_and_notes(data, fp)
        rows = []
        if st["total_bins"]:
            rows.append(("covergroup bins", {"covered": st["covered_bins"], "total": st["total_bins"],
                                             "coverage": st["bin_coverage"]}))
        if "code" in by_type:
            rows.append(("code", by_type["code"]))
            rows.extend(("  " + kind, k) for kind, k in by_type["code"]["by_kind"].items())
        if "cover_directives" in by_type:
            rows.append(("cover directives", by_type["cover_directives"]))
        if rows:
            stats_table(fp, "Coverage", rows)
        tests = data["tests"]["tests"]
        if tests:
            fp.write("\n")
        name_last(fp, ("Status", "Date", "Test"), [
            (test_status(t.get("status")), t.get("date") or "-", t["name"]) for t in tests])
