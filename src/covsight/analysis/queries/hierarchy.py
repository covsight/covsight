"""The instance tree with every scope's type and the covered/total bins in its
subtree.  Ignore and illegal bins are not counted.
"""
from typing import Any, Dict, List, Optional

from covsight.core.api import CoverTypeT, ScopeTypeT


def hierarchy(db, max_depth: Optional[int] = None) -> Dict[str, Any]:
    """The scope tree, ``max_depth`` levels deep, with the bins of each subtree."""
    tops = list(db.scopes(ScopeTypeT.ALL))
    roots = [s for s in tops if s.getScopeType() == ScopeTypeT.INSTANCE] or tops
    hierarchy = [_traverse_scope(s, 0, max_depth)[0] for s in roots]
    return {
        "hierarchy": hierarchy,
        "summary": {"total_scopes": _count_scopes(hierarchy)},
    }


def _traverse_scope(scope, depth: int, max_depth: Optional[int]):
    """Returns (node or None when beyond max depth, covered, total)."""
    covered = total = 0
    for ci in scope.coverItems(CoverTypeT.ALL):
        cd = ci.getCoverData()
        if cd.type in (CoverTypeT.IGNOREBIN, CoverTypeT.ILLEGALBIN):
            continue
        total += 1
        covered += cd.data >= max(cd.at_least or 0, 1)

    children: List[Dict[str, Any]] = []
    for child in scope.scopes(ScopeTypeT.ALL):
        node, c, t = _traverse_scope(child, depth + 1, max_depth)
        covered += c
        total += t
        if node is not None:
            children.append(node)

    if max_depth is not None and depth >= max_depth:
        return None, covered, total
    node: Dict[str, Any] = {
        "name": scope.getScopeName(),
        "type": _get_scope_type_name(scope.getScopeType()),
        "depth": depth,
    }
    if total:
        node["covered"] = covered
        node["total"] = total
        node["coverage"] = round(100.0 * covered / total, 2)
    if children:
        node["children"] = children
        node["child_count"] = len(children)
    return node, covered, total


def _get_scope_type_name(scope_type) -> str:
    try:
        return ScopeTypeT(scope_type).name.lower()
    except ValueError:
        return "unknown_%#x" % int(scope_type)


def _count_scopes(hierarchy: List[Dict[str, Any]]) -> int:
    count = len(hierarchy)
    for item in hierarchy:
        if "children" in item:
            count += _count_scopes(item["children"])
    return count
