"""Testplan closure: which rows of the plan are done, and why the others are not.

covsight-core decides (``evaluate_closure``); this only puts its answer in the
JSON form of ``covsight testplan closure``.
"""
from collections import Counter
from typing import Any, Collection, Dict, Optional

from covsight.analysis.queries._verdicts import stored_waivers
from covsight.core.ncdb.closure import ClosureRow, RowState, evaluate_closure

_CLOSED = (RowState.CLOSED, RowState.TESTS_ONLY)


def closure(db, plan, waivers=None, at: Optional[str] = None,
            stage: Optional[str] = None,
            states: Optional[Collection[str]] = None) -> Dict[str, Any]:
    """The verdict on each testpoint of ``plan``.

    ``waivers`` replaces the waivers stored in the database; an empty set
    applies none. ``at`` is the UTC time at which they must be valid (default:
    now). ``stage`` adds "stage_gate"; ValueError when the plan and core know
    no such stage. ``states`` keeps only the testpoints in these states, and
    "total", "total_closed", "total_na" and "by_stage" then count only those;
    "by_state", the score and the gates always describe the whole plan.
    """
    if waivers is None:
        waivers = stored_waivers(db)
    result = evaluate_closure(plan, db, waivers, at)
    rows = [r for r in result.rows if states is None or r.state.value in states]
    by_state = Counter(r.state for r in result.rows)
    whole = result.to_dict()
    data = {
        "total": len(rows),
        "total_closed": sum(r.state in _CLOSED for r in rows),
        "total_na": sum(r.state is RowState.NA for r in rows),
        "by_stage": _by_stage(rows),
        "by_state": {s.value: by_state[s] for s in RowState if by_state[s]},
        "testpoints": [_testpoint(r) for r in rows],
        "gates": whole["gates"],
        "score": whole["score"],
        "waivers": whole["waivers"],
        "notes": whole["notes"],
    }
    if stage is not None:
        gate = result.gate(stage)
        data["stage_gate"] = {
            "stage": gate.stage,
            "passed": gate.passed,
            "message": gate.message,
            "covered": gate.covered,
            "not_covered": gate.not_covered,
            "blocking": [_brief(r) for r in gate.blocking],
            "deferred": [_brief(r) for r in gate.deferred],
            "must_fail": [_brief(r) for r in gate.must_fail],
        }
    return data


def _brief(row: ClosureRow) -> Dict[str, Any]:
    return {"name": row.name, "stage": row.stage, "status": row.state.value,
            "reason": row.reason}


def _testpoint(row: ClosureRow) -> Dict[str, Any]:
    d = row.to_dict()
    return {
        **_brief(row),
        "priority": d["priority"],
        "pass_count": sum(t.passed for t in row.tests),
        "fail_count": sum(t.failed for t in row.tests),
        "matched_tests": list(dict.fromkeys(n for t in row.tests for n in t.runs)),
        "tests": d["tests"],
        "bins": d["bins"],
        "deferred_coverage": d["deferred_coverage"],
        "errors": d["errors"],
    }


def _by_stage(rows) -> Dict[str, Dict[str, Any]]:
    """Closed and all rows of each stage, without those that do not apply."""
    stages: Dict[str, Dict[str, Any]] = {}
    for r in rows:
        n = stages.setdefault(r.stage or "unknown", {"closed": 0, "total": 0, "pct": 0.0})
        if r.state is not RowState.NA:
            n["total"] += 1
            n["closed"] += r.state in _CLOSED
    for n in stages.values():
        if n["total"]:
            n["pct"] = round(100.0 * n["closed"] / n["total"], 2)
    return stages
