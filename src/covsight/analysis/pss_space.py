"""The bins that a PSS model rules out: the export of ``pssc cov space FILE.pss --json``.

Only the fields named here are read; the export may have others.
"""
import json
from typing import Any, Dict, List, NamedTuple, Tuple

#: The run attribute in which pssc stores the hash of the plan it ran
PLAN_ATTRIBUTE = "pssunit.plan"

#: Covergroup path, coverpoint or cross, bin
Key = Tuple[str, str, str]


class Goal(NamedTuple):
    id: str
    #: "file" and "line" of the constraints that rule the bin out; None when
    #: the export does not say that it is impossible
    excluded_by: Any


class PssSpace(NamedTuple):
    path: str
    plan_hash: str
    goals: Dict[Key, Goal]


def bin_key(covergroup: str, item: str, name: str) -> Key:
    """What a goal and a bin of the database have in common.

    The export writes ``pss_top::xfer_a::cg`` where the database has the
    covergroup ``xfer_a::cg`` in ``pss_top``. Nothing here is a pattern.
    """
    return covergroup.replace("::", "."), item, name


def report_key(item, b) -> Key:
    """The key of bin ``b`` of the coverpoint or cross ``item``, from a coverage report."""
    return bin_key(b.path[:-len(f".{item.name}.{b.name}")], item.name, b.name)


def load_pss_space(path: str) -> PssSpace:
    """The export at ``path``; ValueError, saying why, when it is not one."""
    def wrong(what):
        return ValueError(f"{path}: not an export of `pssc cov space --json`: {what}")

    with open(path, "rb") as f:
        text = f.read()
    try:
        data = json.loads(text)
    except (ValueError, RecursionError) as e:
        raise wrong(f"it is not JSON: {e}") from e
    if not isinstance(data, dict) or not isinstance(data.get("goals"), list):
        raise wrong('it has no "goals" list')
    if not isinstance(data.get("plan_hash"), str):
        raise wrong('it has no "plan_hash"')
    goals = {}
    for i, g in enumerate(data["goals"], 1):
        if not isinstance(g, dict) or not isinstance(g.get("id"), str):
            raise wrong(f'goal {i} has no "id"')
        parts = g["id"].split("/", 2)  # a bin's name may hold a "/"
        if len(parts) != 3:
            raise wrong(f'the id of goal {i}, "{g["id"]}", is not covergroup/coverpoint/bin')
        if not isinstance(g.get("infeasible"), bool) or not isinstance(g.get("status"), str):
            raise wrong(f'goal "{g["id"]}" has no "infeasible" or no "status"')
        why = None
        # Any other status, such as "unknown", claims nothing
        if g["infeasible"] and g["status"] == "infeasible":
            why = g.get("excluded_by") or []
            if not isinstance(why, list) or not all(
                    isinstance(c, dict) and isinstance(c.get("file"), str)
                    and type(c.get("line")) is int for c in why):
                raise wrong(f'"excluded_by" of goal "{g["id"]}" is not a list of '
                            f'"file" and "line"')
            why = [{"file": c["file"], "line": c["line"]} for c in why]
        key = bin_key(*parts)
        if key in goals:
            raise wrong(f'goal "{g["id"]}" is there twice')
        goals[key] = Goal(g["id"], why)
    return PssSpace(path, data["plan_hash"], goals)


def ruled_out(excluded_by: List[Dict[str, Any]]) -> str:
    """Why a bin is impossible, in words."""
    if not excluded_by:
        return "ruled out by the PSS model (the export names no constraint)"
    return "ruled out by " + " and ".join(f"{c['file']}:{c['line']}" for c in excluded_by)


def plan_note(space: PssSpace, db) -> List[str]:
    """A warning when runs in ``db`` are of another plan than the export."""
    from covsight.core.api import HistoryNodeKind

    plans = []
    for node in db.historyNodes(HistoryNodeKind.TEST):
        get = getattr(node, "getAttribute", None)
        plan = get(PLAN_ATTRIBUTE) if get else None
        if plan:
            plans.append(plan)
    other = sum(p != space.plan_hash for p in plans)
    if not other:
        return []
    return [f"{other} of the {len(plans)} runs that name their plan ({PLAN_ATTRIBUTE}) ran "
            f"another one than the export's: the export may be from another version of the "
            f"model, and its infeasible bins wrong for this database"]
