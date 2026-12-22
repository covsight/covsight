"""covsight show metrics"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show.text_table import METHODS, name_last, percent
from covsight.cli.show_base import ShowBase


class ShowMetrics(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.metrics(self.db))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        m = data["metrics"]
        o, f, d = m["overall"], m["functional"], m["bin_distribution"]
        fp.write("Metrics: %s\n" % data["database"])
        fp.write("Overall: %s (%s)\n" % (
            percent(o["overall_coverage"]), METHODS[o["overall_method"]]))
        fp.write("Bins: %d of %d covered (%s), %d uncovered\n" % (
            o["covered_bins"], o["total_bins"], percent(o["coverage_percentage"]),
            o["uncovered_bins"]))
        fp.write("Bins by hits: %d never hit, %d hit once, %d hit more than once\n" % tuple(
            d.get("bins_with_%s" % k, 0) for k in ("zero_hits", "single_hit", "multiple_hits")))
        fp.write("Hits: %d, %.2f per covered bin; per bin min %d, median %d, max %d\n" % (
            o["total_hits"], o["average_hits_per_bin"],
            d["min_hits"], d["median_hits"], d["max_hits"]))
        fp.write("Covergroups: %d\n" % f["total_covergroups"])
        for title, one, many in (("Coverpoints", "coverpoint", "coverpoints"),
                                 ("Crosses", "cross", "crosses")):
            fp.write("%s: %d; %d full (%s), %d partial, %d empty\n" % (
                title, f["total_" + many], f["fully_covered_" + many],
                percent(f[one + "_completion_rate"]), f["partially_covered_" + many],
                f["empty_" + many]))
        if "code" in m:
            rows = [(percent(k["coverage"]), k["covered"], k["total"],
                     k["min_hits"], k["median_hits"], k["max_hits"], kind)
                    for kind, k in m["code"]["by_kind"].items()]
            c = m["code"]["overall"]
            rows.append((percent(c["coverage"]), c["covered"], c["total"], "", "", "", "all code"))
            fp.write("\n")
            name_last(fp, ("Coverage", "Covered", "Total", "Min hits", "Median", "Max",
                           "Code kind"), rows)
