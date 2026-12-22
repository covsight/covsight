"""
Show Toggle Command

Toggle coverage per signal: whether each bit has risen (0->1) and fallen
(1->0).  A signal is fully toggled when every bit has done both.
"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.show_base import ShowBase


class ShowToggle(ShowBase):

    def get_data(self) -> Dict[str, Any]:
        return self.with_database(queries.toggle(
            self.db, uncovered=self.args.uncovered))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        s = data["summary"]
        fp.write("Toggle coverage: %s\n\n" % data["database"])
        if not s["total_signals"]:
            fp.write("No toggle coverage in this database.\n")
            return
        fp.write("Signals: %d (full %d, partial %d, none %d)\n" % (
            s["total_signals"], s["fully_toggled"], s["partially_toggled"],
            s["not_toggled"]))
        fp.write("Bins:    %.2f%% (%d/%d)\n\n" % (
            s["bins"]["coverage"], s["bins"]["covered"], s["bins"]["total"]))
        width = max([len(r["signal"]) for r in data["signals"]] + [6])
        fp.write("%-*s  %-7s  %s\n" % (width, "Signal", "Status", "Untoggled"))
        fp.write("%s  %s  %s\n" % ("-" * width, "-" * 7, "-" * 9))
        for r in data["signals"]:
            fp.write(("%-*s  %-7s  %s" % (width, r["signal"], r["status"],
                                           "; ".join(r["untoggled"]))).rstrip() + "\n")
