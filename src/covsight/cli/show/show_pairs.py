"""covsight show pairs"""
from typing import Any, Dict, TextIO

from covsight.analysis import queries
from covsight.cli.format_detection import detect_format, read_db
from covsight.cli.show.text_table import bin_name, covergroup_name, name_last
from covsight.cli.show_base import ShowBase
from covsight.cli.waivers import option_pss_space, write_contradictions

#: What --list takes: the lists of "bins", then the covergroups -> their titles
LISTED = {
    "both": "Hit in both",
    "only_a": "Hit only in A",
    "only_b": "Hit only in B",
    "neither": "Hit in neither",
    "infeasible": "Infeasible",
    "unpaired_a": "Bins of A without a partner, in the pairs above",
    "unpaired_b": "Bins of B without a partner, in the pairs above",
    "unpaired_covergroups": "Covergroups without a partner",
}


class ShowPairs(ShowBase):

    def __init__(self, args):
        super().__init__(args)
        # execute() sets input_format to that of A; B may have another
        self.format_b = args.input_format
        asked = set(args.list or ())
        # A bin that is excused is always listed, with its reason
        self.listed = [name for name in LISTED
                       if name in asked or "all" in asked or name == "infeasible"]
        self.full: Dict[str, Any] = {}

    def get_data(self) -> Dict[str, Any]:
        names = None
        if self.args.names is not None:
            from covsight.analysis.pair_names import load_pair_names
            names = load_pair_names(self.args.names)
        space = option_pss_space(self.args)
        db_b = read_db(self.args.db_b, self.format_b or detect_format(self.args.db_b))
        try:
            data = queries.pairs(self.db, db_b, names=names, pss_space=space)
        finally:
            db_b.close()
        for side, path in (("a", self.args.db), ("b", self.args.db_b)):
            data[side] = {"database": path, **data[side]}
        return data

    def _select(self, data: Dict[str, Any]) -> Dict[str, Any]:
        self.full = data  # what is left out is counted before --limit and --match
        return super()._select(data)

    def _write_list_counts(self, counts, fp: TextIO):
        """Only for the lists that were printed."""
        super()._write_list_counts({
            name: n for name, n in counts.items()
            if name.split(".")[-1] not in LISTED or self._prints(name.split(".")[-1])}, fp)

    def _prints(self, name: str) -> bool:
        asked = self.args.list or ()
        return name in self.listed and (
            name != "infeasible" or name in asked or "all" in asked
            or bool(self.full["bins"]["infeasible"]))

    def _write_text(self, data: Dict[str, Any], fp: TextIO):
        write_contradictions(data, fp)
        for side in "ab":
            s = data[side]
            failed = f" ({s['runs_not_passed']} did not pass)" if s["runs_not_passed"] else ""
            fp.write(f"{side.upper()}: {s['database']}  {_count(s['runs'], 'run')}{failed}, "
                     f"{_count(s['covergroups'], 'covergroup')}, {_count(s['bins'], 'bin')}\n")
        self._write_names(data, fp)
        self._write_space(data, fp)
        for note in data["notes"]:
            fp.write(f"Note: {note}\n")
        fp.write("\n")
        self._write_pairs(data, fp)
        self._write_left_out(data, fp)
        for name in filter(self._prints, self.listed):
            fp.write(f"\n{LISTED[name]}\n")
            self._write_list(name, data, fp)
        if self.args.list is None and self.args.out is None:
            fp.write("\nUse --list NAME for the bins behind a number: only_a, only_b, neither, "
                     "unpaired_a, ... or all.\n")

    def _write_names(self, data, fp: TextIO):
        names = data.get("names")
        if names:
            fp.write(f"Names file: {names['file']}, {names['used']} of its "
                     f"{names['entries']} entries used\n")
            for p in names["problems"]:
                fp.write(f"Warning: entry {p['entry']} of {p['list']} is not used: "
                         f"{p['problem']}\n")

    def _write_space(self, data, fp: TextIO):
        space = data.get("pss_space")
        if not space:
            return
        fp.write(f"PSS space: {space['file']}, {space['goals_in_databases']} of its "
                 f"{space['goals']} goals are in the databases; it calls "
                 f"{space['infeasible']} infeasible\n")
        for note in space["notes"]:
            fp.write(f"Warning: {note}\n")
        missing = space["infeasible"] - space["infeasible_in_databases"]
        if missing:
            fp.write(f"{missing} of its {space['infeasible']} infeasible bins are in neither "
                     f"database:\n")
            for name in space["not_in_databases"]:
                fp.write(f"  {name}\n")

    def _write_pairs(self, data, fp: TextIO):
        if not self.full["pairs"]:
            fp.write("No covergroup of A has a partner in B: nothing is compared.\n")
        elif not data["pairs"]:
            fp.write(f"{_count(len(self.full['pairs']), 'pair')} of covergroups, none shown\n")
        # Without an export nobody has looked for impossible bins, so 0 would be wrong
        known = "pss_space" in data
        name_last(fp, ("Paired", "Hit in A", "Hit in B", "Both", "Only A", "Only B", "Neither",
                       "Infeasible", "Unpaired A", "Unpaired B", "Covergroup"), [
            (r["paired"], r["hit_a"], r["hit_b"], r["both"], r["only_a"], r["only_b"],
             r["neither"], r["infeasible"] if known else "-", r["unpaired_a"], r["unpaired_b"],
             _pair_name(r))
            for r in data["pairs"]])

    def _write_left_out(self, data, fp: TextIO):
        """What the table does not compare, of the whole databases."""
        if data["ambiguous"]:
            fp.write("\nAmbiguous names, not paired; a names file (--names) can settle them:\n")
        for entry in data["ambiguous"]:
            fp.write(f"  {entry['covergroup']}\n")
            for side in "ab":
                fp.write("    %s: %s\n" % (
                    side.upper(), ", ".join(covergroup_name(c) for c in entry[side])))
        lines = []
        for side in "ab":
            s, name = data[side], side.upper()
            inside = s["unpaired_bins_in_pairs"]
            if inside:
                lines.append(f"{_count(inside, 'bin')} of {name} {_have(inside)} no partner in "
                             f"the pairs above")
            if s["unpaired_covergroups"]:
                n = s["unpaired_covergroups"]
                lines.append(f"{_count(n, 'covergroup')} of {name} {_have(n)} no partner, with "
                             f"{_count(s['unpaired_bins'] - inside, 'bin')}")
        if lines:
            fp.write("\nNot compared:\n" + "".join(f"  {line}\n" for line in lines))

    def _write_list(self, name, data, fp: TextIO):
        lone = name == "unpaired_covergroups"
        rows = data[name] if lone else data["bins"][name]
        if not rows:
            total = len(self.full[name] if lone else self.full["bins"][name])
            unknown = name == "infeasible" and "pss_space" not in data
            fp.write("  not known without --pss-space\n" if unknown else
                     "  none shown\n" if total else "  none\n")
        elif lone:
            name_last(fp, ("Side", "Bins", "Hit", "Reason", "Covergroup"), [
                (r["side"].upper(), r["bins"], r["hit"], r["reason"], covergroup_name(r))
                for r in rows])
        else:
            sides = [s for s in "ab" if "hits_" + s in rows[0]]
            name_last(fp, [h for s in sides for h in (f"Hits {s.upper()}", "Goal")] + ["Bin"], [
                [r[k + s] for s in sides for k in ("hits_", "goal_")] + [_bin_text(r)]
                for r in rows])


def _count(n: int, what: str) -> str:
    return f"{n} {what}" if n == 1 else f"{n} {what}s"


def _have(n: int) -> str:
    return "has" if n == 1 else "have"


def _pair_name(row) -> str:
    """The pair's name, then the names in A and B if they say more."""
    a, b = covergroup_name(row["a"]), covergroup_name(row["b"])
    if a == b == row["covergroup"]:
        return a
    return f"{row['covergroup']}  " + (f"({a} in both)" if a == b else f"(A: {a}, B: {b})")


def _bin_text(row) -> str:
    text = bin_name(row)
    if "coverpoint_b" in row or "bin_b" in row:
        text += "  (B: %s.%s)" % (row.get("coverpoint_b", row["coverpoint"]),
                                  row.get("bin_b", row["bin"]))
    return text + (f"  ({row['reason']})" if "reason" in row else "")
