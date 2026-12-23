"""What closure says about each covergroup bin.

covsight-core decides (``evaluate_closure``), as for ``testplan closure``: a
waiver can cover a bin, and hits of failing or skipped runs do not count.
"""
from collections import defaultdict
from typing import Any, Dict, NamedTuple, Optional

from covsight.analysis.coverage_report import CoverageReport
from covsight.analysis.pss_space import plan_note, report_key, ruled_out
from covsight.analysis.queries._covergroup import covergroup_id
from covsight.core.api import HistoryNodeKind, TestStatusT
from covsight.core.conversion import is_skipped_test
from covsight.core.ncdb.closure import evaluate_closure
from covsight.core.ncdb.testplan import CoverageBinding, Testplan, Testpoint


class Verdicts(NamedTuple):
    #: id of a report's bin -> its "status", "reason" and "waiver"
    bins: Dict[int, Dict[str, str]]
    #: Hit, waived and infeasible bins of the database, and both percentages
    score: Dict[str, Any]
    #: What each waiver did, with its rationale
    waivers: list
    #: What to know about the counts, such as failing or skipped runs that are left out
    notes: list
    #: With a PSS export: what it says about this database
    pss_space: Optional[Dict[str, Any]] = None
    #: ids of the report's bins that contradict it and that closure counts as not hit
    unhit: frozenset = frozenset()

    def extra(self) -> Dict[str, Any]:
        """The field that a query's result has only with a PSS export."""
        return {} if self.pss_space is None else {"pss_space": self.pss_space}


def stored_waivers(db):
    """The waivers in the database, or None.

    Core reads a file into a database that has them, but no ``getWaivers``, and
    ``evaluate_closure`` then applies none.
    """
    get = getattr(db, "getWaivers", None)
    return get() if get else getattr(db, "_waivers", None)


def verdicts(db, report, waivers=None, pss_space=None) -> Verdicts:
    """The verdict on every bin of ``report``, built from ``db``.

    ``waivers`` replaces the waivers stored in the database; an empty set
    applies none. ``pss_space``, a ``PssSpace``, adds the bins that it rules out.
    """
    plan = Testplan(testpoints=[Testpoint(
        name="bins", stage="", coverage=[CoverageBinding("functional", "*")])])
    result = evaluate_closure(
        plan, db, stored_waivers(db) if waivers is None else waivers)
    whole = result.to_dict()
    left_out = _left_out(db)
    why = {w["id"]: " ".join(w["rationale"].split()) for w in whole["waivers"]}

    # Bins of the same path come in the same order in the report and in core
    by_path = defaultdict(list)
    for v in reversed(result.rows[0].bins):
        by_path[v.path].append(v)
    bins = {}
    for cg in report.covergroups:
        for item in cg.items:
            for b in item.bins:
                same = by_path.get(b.path)
                bins[id(b)] = _verdict(b, same.pop() if same else None, why, left_out)
    judged = Verdicts(bins, whole["score"], whole["waivers"], whole["notes"])
    return judged if pss_space is None else _apply_space(judged, db, report, pss_space, why)


def _apply_space(judged, db, report, space, why) -> Verdicts:
    """``judged`` with what a PSS export rules out.

    Not done with waivers: their patterns cannot name a bin that has a ``*``
    in its name, and the first waiver on a bin would decide its status.
    """
    bins, score = dict(judged.bins), dict(judged.score)
    contradictions, infeasible, found, unhit = [], [], set(), set()
    left_out = _left_out(db)
    for cg in report.covergroups:
        for item in cg.items:
            for b in item.bins:
                key = report_key(item, b)
                goal = space.goals.get(key)
                if goal is None:
                    continue
                found.add(key)
                if goal.excluded_by is None:
                    continue
                old = bins[id(b)]
                was, reason = old["status"], ruled_out(goal.excluded_by)
                if b.count:
                    # Any hit, also of a failing run or below the goal
                    status = "contradiction"
                    times = "once" if b.count == 1 else f"{b.count} times"
                    reason = f"hit {times}, although {reason}"
                    if was not in ("hit", "excluded"):
                        unhit.add(id(b))
                        if b.covered:
                            reason += f"; closure does not count hits of {left_out}"
                elif was == "excluded":
                    status = was
                    reason = f"{old['reason']}; {reason}"
                else:
                    status = "infeasible"
                if old["waiver"]:
                    reason += f"; waiver {old['waiver']} covers it too"
                    if why.get(old["waiver"]):
                        reason += f": {why[old['waiver']]}"
                if was in ("waived", "infeasible"):
                    score[was] -= 1
                if status == "infeasible":
                    score[status] += 1
                bins[id(b)] = {**old, "status": status, "reason": reason,
                               "excluded_by": goal.excluded_by}
                entry = {**covergroup_id(cg), "coverpoint": item.name, "bin": b.name,
                         "count": b.count, "at_least": b.at_least, **bins[id(b)]}
                if isinstance(item, CoverageReport.Cross):
                    entry["cross"] = True
                (contradictions if b.count else infeasible).append(entry)
    left = score["total"] - score["waived"] - score["infeasible"]
    score["adjusted_total"] = left
    score["adjusted_percent"] = 100.0 * score["hit"] / left if left else None

    claimed = {k: g for k, g in space.goals.items() if g.excluded_by is not None}
    notes = []
    if not found:
        notes.append("none of the export's goals are in the database: the file does not "
                     "belong to it, and rules out nothing here")
    return judged._replace(bins=bins, score=score, unhit=frozenset(unhit), pss_space={
        "file": space.path,
        "plan_hash": space.plan_hash,
        "contradictions": contradictions,
        "notes": notes + plan_note(space, db),
        "goals": len(space.goals),
        "goals_in_database": len(found),
        "infeasible": len(claimed),
        "infeasible_in_database": sum(k in found for k in claimed),
        "infeasible_bins": infeasible,
        "not_in_database": [g.id for k, g in claimed.items() if k not in found],
    })


def _left_out(db) -> str:
    """The runs whose hits closure does not count, for the reason of a verdict."""
    tests = list(db.historyNodes(HistoryNodeKind.TEST))
    skipped = [is_skipped_test(n) for n in tests]
    if not any(skipped):
        return "failing runs"
    if any(not s and n.getTestStatus() != TestStatusT.OK for n, s in zip(tests, skipped)):
        return "failing or skipped runs"
    return "skipped runs"


def _verdict(b, v, why, left_out) -> Dict[str, str]:
    if v is None:
        return {"status": "excluded", "reason": "excluded in the database",
                "waiver": ""}
    if v.status in ("waived", "infeasible"):
        reason = why[v.waiver] or "no reason given"
    elif v.stale:
        reason = "hit, although a waiver covers it"
    elif v.status == "hit":
        reason = ""
    elif not b.covered:
        reason = "hit %d of %d times" % (b.count, v.at_least) if b.count else "not hit"
    elif v.count:
        reason = "hit %d of %d times without the %s" % (v.count, v.at_least, left_out)
    else:
        reason = "hit only by " + left_out
    return {"status": v.status, "reason": reason, "waiver": v.waiver}
