"""What closure says about each covergroup bin.

covsight-core decides (``evaluate_closure``), as for ``testplan closure``: a
waiver can cover a bin, and hits of failing runs do not count.
"""
from collections import defaultdict
from typing import Any, Dict, NamedTuple

from covsight.core.ncdb.closure import evaluate_closure
from covsight.core.ncdb.testplan import CoverageBinding, Testplan, Testpoint


class Verdicts(NamedTuple):
    #: id of a report's bin -> its "status", "reason" and "waiver"
    bins: Dict[int, Dict[str, str]]
    #: Hit, waived and infeasible bins of the database, and both percentages
    score: Dict[str, Any]
    #: What each waiver did, with its rationale
    waivers: list
    #: What to know about the counts, such as failing runs that are left out
    notes: list


def stored_waivers(db):
    """The waivers in the database, or None.

    Core reads a file into a database that has them, but no ``getWaivers``, and
    ``evaluate_closure`` then applies none.
    """
    get = getattr(db, "getWaivers", None)
    return get() if get else getattr(db, "_waivers", None)


def verdicts(db, report, waivers=None) -> Verdicts:
    """The verdict on every bin of ``report``, built from ``db``.

    ``waivers`` replaces the waivers stored in the database; an empty set
    applies none.
    """
    plan = Testplan(testpoints=[Testpoint(
        name="bins", stage="", coverage=[CoverageBinding("functional", "*")])])
    result = evaluate_closure(
        plan, db, stored_waivers(db) if waivers is None else waivers)
    whole = result.to_dict()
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
                bins[id(b)] = _verdict(b, same.pop() if same else None, why)
    return Verdicts(bins, whole["score"], whole["waivers"], whole["notes"])


def _verdict(b, v, why) -> Dict[str, str]:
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
        reason = "hit %d of %d times without the failing runs" % (v.count, v.at_least)
    else:
        reason = "hit only by failing runs"
    return {"status": v.status, "reason": reason, "waiver": v.waiver}
