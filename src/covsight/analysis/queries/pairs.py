"""Two databases that measure the same things, side by side, covergroup by covergroup."""
from collections import Counter, defaultdict
from typing import Any, Dict, List, NamedTuple, Tuple

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.coverage_report_builder import CoverageReportBuilder
from covsight.analysis.pss_space import plan_note, report_key, ruled_out
from covsight.analysis.queries._covergroup import covergroup_id
from covsight.core.api import HistoryNodeKind, TestStatusT
from covsight.core.conversion import is_skipped_test

#: The lists of bins in "bins"; a bin is in exactly one of them
STATES = ("both", "only_a", "only_b", "neither", "infeasible", "unpaired_a", "unpaired_b")


class _Matched(NamedTuple):
    pairs: List[Tuple[Any, Any]]
    #: Items of each side without a partner
    rest: Tuple[List[Any], List[Any]]


def pairs(a, b, names=None, pss_space=None) -> Dict[str, Any]:
    """What the databases ``a`` and ``b`` hit in the covergroups that both have.

    Covergroups pair by the last part of their type name, then coverpoints,
    crosses and bins by their exact name. A name that one side has twice is not
    paired: "ambiguous" lists such covergroups. ``names``, from
    ``load_pair_names``, pairs what is named differently; it comes first, and
    "names" says which of its entries were not used, and why.

    A bin is hit when its hits reach its goal, whichever run they are from. No
    waiver is applied. Each row of "pairs" counts bins: "paired" is the sum of
    "both", "only_a", "only_b", "neither" and "infeasible". The bins themselves
    are under "bins", in a list for each of these and for the unpaired ones.
    Covergroups without a partner are in "unpaired_covergroups", not in "bins".

    ``pss_space``, from ``load_pss_space``, tells the infeasible bins, which no
    run hit and the model rules out, from "neither". It knows a bin by its name
    in either database. A bin that it rules out and that has a hit is listed in
    "contradictions" of the field "pss_space", with the hits of each side.
    """
    reports = [CoverageReportBuilder.build(db) for db in (a, b)]
    sides = [_side(db, r) for db, r in zip((a, b), reports)]
    renames = _Renames(names)
    space = _Space(pss_space)

    groups = [r.covergroups for r in reports]
    given = renames.covergroups(groups)
    matched = _match(*groups, given, lambda cg: _last_part(cg.name))
    renames.find_covergroups(matched.pairs, groups)
    labels = Counter(_last_part(x.name) for x, _ in matched.pairs)
    rows = []
    bins = {state: [] for state in STATES}
    for x, y in matched.pairs:
        label = _last_part(x.name)
        if labels[label] > 1:  # the names file settled which is which
            label = x.instname
        items = _match(x.items, y.items, renames.coverpoints(x, y), _name)
        renames.find_coverpoints(x, items.pairs)
        found = {state: [] for state in STATES}
        for ix, iy in items.pairs:
            by_name = _match(ix.bins, iy.bins, renames.bins(ix, iy), _name)
            for bx, by in by_name.pairs:
                state, row = _paired_bin(label, (ix, bx), (iy, by), space)
                found[state].append(row)
            for side, item, rest in zip("ab", (ix, iy), by_name.rest):
                found["unpaired_" + side] += [
                    _lone_bin(label, side, item, b, space) for b in rest]
        for side, rest in zip("ab", items.rest):
            found["unpaired_" + side] += [
                _lone_bin(label, side, item, b, space) for item in rest for b in item.bins]
        n = {state: len(found[state]) for state in STATES}
        rows.append({
            "covergroup": label,
            "a": covergroup_id(x),
            "b": covergroup_id(y),
            "paired": sum(n[s] for s in STATES[:5]),
            "hit_a": n["both"] + n["only_a"],
            "hit_b": n["both"] + n["only_b"],
            **n,
        })
        for state in STATES:
            bins[state] += found[state]

    ambiguous = _ambiguous(matched.rest)
    unclear = {entry["covergroup"] for entry in ambiguous}
    lone = []
    for side, rest in zip("ab", matched.rest):
        for cg in rest:
            own = [(item, b) for item in cg.items for b in item.bins]
            for item, own_bin in own:
                space.lone(covergroup_id(cg), side, item, own_bin)
            lone.append({
                "side": side, **covergroup_id(cg), "bins": len(own),
                "hit": sum(b.covered for _, b in own),
                "reason": "ambiguous" if _last_part(cg.name) in unclear else "no partner"})

    for key, side, rest in zip(("a", "b"), sides, matched.rest):
        side["unpaired_covergroups"] = len(rest)
        side["unpaired_bins_in_pairs"] = len(bins["unpaired_" + key])
        side["unpaired_bins"] = (len(bins["unpaired_" + key])
                                 + sum(r["bins"] for r in lone if r["side"] == key))
    result = {"a": sides[0], "b": sides[1]}
    if names is not None:
        result["names"] = renames.result()
    if pss_space is not None:
        result["pss_space"] = space.result((a, b))
    result.update({"pairs": rows, "ambiguous": ambiguous, "unpaired_covergroups": lone,
                   "bins": bins, "notes": _notes(sides)})
    return result


def _name(x) -> str:
    return x.name


def _last_part(name: str) -> str:
    return name.rsplit("::", 1)[-1]


def _side(db, report) -> Dict[str, Any]:
    tests = list(db.historyNodes(HistoryNodeKind.TEST))
    skipped = [is_skipped_test(n) for n in tests]
    return {
        "runs": len(tests),
        # The skipped ones are among those that did not pass
        "runs_not_passed": sum(s or n.getTestStatus() != TestStatusT.OK
                               for n, s in zip(tests, skipped)),
        "runs_skipped": sum(skipped),
        "covergroups": len(report.covergroups),
        "bins": sum(len(item.bins) for cg in report.covergroups for item in cg.items),
    }


def _notes(sides) -> List[str]:
    notes = []
    if sides[0]["runs"] != sides[1]["runs"]:
        notes.append(f"A has {sides[0]['runs']} runs and B has {sides[1]['runs']}: that one "
                     f"side hits more does not make it the better way to test")
    for name, side in zip("AB", sides):
        failed = side["runs_not_passed"] - side["runs_skipped"]
        if failed:
            notes.append(f"{failed} of the {side['runs']} runs of {name} did "
                         f"not pass; their hits count here")
        if side["runs_skipped"]:
            was = "was" if side["runs_skipped"] == 1 else "were"
            notes.append(f"{side['runs_skipped']} of the {side['runs']} runs of {name} {was} "
                         f"skipped; any hits recorded for them count here")
    return notes


def _match(xs, ys, given, key) -> _Matched:
    """``given`` pairs, then pairs of the same ``key`` if each side has it once."""
    used = {id(i) for pair in given for i in pair}
    left = [[i for i in items if id(i) not in used] for items in (xs, ys)]
    count = [Counter(map(key, items)) for items in left]
    partner = {key(y): y for y in left[1]}
    partner_of = {id(x): y for x, y in given}
    for x in left[0]:
        if count[0][key(x)] == count[1][key(x)] == 1:
            partner_of[id(x)] = partner[key(x)]
    found = [(x, partner_of[id(x)]) for x in xs if id(x) in partner_of]
    used = {id(i) for pair in found for i in pair}
    return _Matched(found, tuple([i for i in items if id(i) not in used] for items in (xs, ys)))


def _ambiguous(rest) -> List[Dict[str, Any]]:
    """Covergroups left over although both sides have their last name part."""
    by_name = [defaultdict(list), defaultdict(list)]
    for groups, found in zip(rest, by_name):
        for cg in groups:
            found[_last_part(cg.name)].append(covergroup_id(cg))
    return [{"covergroup": name, "a": found, "b": by_name[1][name]}
            for name, found in by_name[0].items() if name in by_name[1]]


def _bin_id(label, item, b) -> Dict[str, Any]:
    ret = {"covergroup": label, "coverpoint": item.name, "bin": b.name}
    if isinstance(item, CoverageReport.Cross):
        ret["cross"] = True
    return ret


def _paired_bin(label, x, y, space):
    """The state of a pair of bins, and its row: named as in A, and as in B
    where that differs."""
    (ix, bx), (iy, by) = x, y
    row = _bin_id(label, ix, bx)
    if ix.name != iy.name:
        row["coverpoint_b"] = iy.name
    if bx.name != by.name:
        row["bin_b"] = by.name
    row.update({"hits_a": bx.count, "goal_a": bx.at_least,
                "hits_b": by.count, "goal_b": by.at_least})
    excluded_by = space.excluded_by(x, y)
    state = {(True, True): "both", (True, False): "only_a", (False, True): "only_b",
             (False, False): "neither"}[bx.covered, by.covered]
    if excluded_by is not None:
        if bx.count or by.count:
            space.contradiction(row, excluded_by)
        else:
            state = "infeasible"
        row.update(reason=ruled_out(excluded_by), excluded_by=excluded_by)
    return state, row


def _lone_bin(label, side, item, b, space) -> Dict[str, Any]:
    return space.lone({"covergroup": label}, side, item, b)


class _Space:
    """What the export says about the bins of either database."""

    def __init__(self, space):
        self.space = space
        self.goals = space.goals if space else {}
        self.found = set()
        self.contradictions: List[Dict[str, Any]] = []

    def excluded_by(self, *bins):
        """The constraints that rule out a bin, given as (item, bin) of each
        side that has it; None when the export does not rule it out."""
        why = None
        for item, b in bins if self.goals else ():
            key = report_key(item, b)
            goal = self.goals.get(key)
            if goal is not None:
                self.found.add(key)
                if why is None:
                    why = goal.excluded_by
        return why

    def lone(self, covergroup, side, item, b) -> Dict[str, Any]:
        """The row of a bin that only ``side`` has."""
        row = {**covergroup, **_bin_id(covergroup["covergroup"], item, b),
               "hits_" + side: b.count, "goal_" + side: b.at_least}
        why = self.excluded_by((item, b))
        if why is not None:
            if b.count:
                self.contradiction(row, why)
            row.update(reason=ruled_out(why), excluded_by=why)
        return row

    def contradiction(self, row, excluded_by):
        hits = [(s, row.get("hits_" + s)) for s in "ab"]
        by = " and ".join(f"{'once' if n == 1 else f'{n} times'} in {s.upper()}"
                          for s, n in hits if n)
        self.contradictions.append({
            **row, "sides": [s for s, n in hits if n],
            "reason": f"hit {by}, although {ruled_out(excluded_by)}",
            "excluded_by": excluded_by})

    def result(self, dbs) -> Dict[str, Any]:
        claimed = {k: g for k, g in self.goals.items() if g.excluded_by is not None}
        notes = []
        if not self.found:
            notes.append("none of the export's goals are in either database: the file does "
                         "not belong to them, and rules out nothing here")
        for side, db in zip("AB", dbs):
            notes += [f"{side}: {note}" for note in plan_note(self.space, db)]
        return {
            "file": self.space.path,
            "plan_hash": self.space.plan_hash,
            "contradictions": self.contradictions,
            "notes": notes,
            "goals": len(self.goals),
            "goals_in_databases": len(self.found),
            "infeasible": len(claimed),
            "infeasible_in_databases": sum(k in self.found for k in claimed),
            "not_in_databases": [g.id for k, g in claimed.items() if k not in self.found],
        }


class _Renames:
    """The entries of a names file, each used once or reported."""

    def __init__(self, names):
        self.names = names
        self.problems: List[Dict[str, Any]] = []
        #: list -> id of the covergroup, coverpoint or cross in A -> entries for it
        self.of = {"coverpoints": defaultdict(list), "bins": defaultdict(list)}
        self.bins_in = defaultdict(list)  # id of the covergroup in A -> entries of bins

    def result(self) -> Dict[str, Any]:
        total = (len(self.names.covergroups) + len(self.names.coverpoints)
                 + len(self.names.bins))
        order = {"covergroups": 0, "coverpoints": 1, "bins": 2}
        found = sorted(self.problems, key=lambda p: (order[p["list"]], p["entry"]))
        return {"file": self.names.path, "entries": total,
                "used": total - len(found), "problems": found}

    def _problem(self, kind, number, entry, what):
        self.problems.append({"list": kind, "entry": number, **entry, "problem": what})

    def covergroups(self, groups):
        if self.names is None:
            return []
        return self._pairs("covergroups", enumerate(self.names.covergroups, 1),
                           groups, _find_covergroup)

    def find_covergroups(self, paired, groups):
        """Give each entry for a coverpoint or bin to the pair that it names."""
        for kind, of in (("coverpoints", self.of["coverpoints"]), ("bins", self.bins_in)):
            for number, entry in enumerate(getattr(self.names, kind, ()), 1):
                name = entry["covergroup"]
                found = (_find_covergroup([x for x, _ in paired], name)
                         or [x for x, y in paired if _find_covergroup([y], name)])
                if len(found) == 1:
                    of[id(found[0])].append((number, entry))
                    continue
                what = ("is in neither database" if not any(
                            _find_covergroup(g, name) for g in groups)
                        else "names %d pairs" % len(found) if found else "has no partner")
                self._problem(kind, number, entry, f'covergroup "{name}" {what}')

    def find_coverpoints(self, x, paired):
        """Give each entry for a bin in covergroup ``x`` to its coverpoint or cross."""
        for number, entry in self.bins_in[id(x)]:
            name = entry["coverpoint"]
            found = ([i for i, _ in paired if i.name == name]
                     or [i for i, j in paired if j.name == name])
            if len(found) == 1:
                self.of["bins"][id(found[0])].append((number, entry))
            else:
                self._problem("bins", number, entry, f'covergroup "{entry["covergroup"]}" has '
                              f'{len(found) or "no"} paired coverpoint or cross "{name}"')

    def coverpoints(self, x, y):
        return self._pairs("coverpoints", self.of["coverpoints"][id(x)],
                           (x.items, y.items), _find_named)

    def bins(self, ix, iy):
        return self._pairs("bins", self.of["bins"][id(ix)], (ix.bins, iy.bins), _find_named)

    def _pairs(self, kind, entries, sides, find):
        """The items that each entry names; the first entry for an item counts."""
        used, ret = {}, []
        for number, entry in entries:
            chosen, wrong = [], []
            for side, items in zip("ab", sides):
                found = find(items, entry[side])
                if len(found) != 1:
                    wrong.append(f'{side.upper()} has no "{entry[side]}"' if not found else
                                 f'{side.upper()} has {len(found)} of the name "{entry[side]}"')
                elif id(found[0]) in used:
                    wrong.append(f'entry {used[id(found[0])]} names "{entry[side]}" of '
                                 f'{side.upper()} already')
                chosen += found
            if wrong:
                self._problem(kind, number, entry, " and ".join(wrong))
                continue
            used.update((id(item), number) for item in chosen)
            ret.append(tuple(chosen))
        return ret


def _find_covergroup(groups, name):
    """The covergroups that go by ``name``; the fullest name that fits decides."""
    for of in (lambda cg: cg.instname, lambda cg: cg.name, lambda cg: _last_part(cg.name)):
        found = [cg for cg in groups if of(cg) == name]
        if found:
            return found
    return []


def _find_named(items, name):
    return [i for i in items if i.name == name]
