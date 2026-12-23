"""Shorten a query's lists: keep the rows whose name matches, at most so many.

The one place that knows which lists each query returns and what the rows in
them are called, so ``--limit`` and ``--match`` behave the same everywhere.
"""
import re
from typing import Any, Callable, Dict, List, Optional, Tuple

_ITEM = ("covergroup", "coverpoint", "bin")

# The lists that a query has besides with a PSS export. Its contradictions are not here:
# they are always listed, every one.
_PSS_SPACE = {"pss_space.infeasible_bins": _ITEM, "pss_space.not_in_database": ()}
_PSS_SPACE_OF = {"pairs": {"pss_space.not_in_databases": ()}}  # where they differ

# query -> {list, as a dotted path: the fields that make up a row's name}.
# No fields: the row is a plain string, and is its own name.
LISTS: Dict[str, Dict[str, Tuple[str, ...]]] = {
    "assertions": {"assertions": ("name",)},
    "bins": {"bins": _ITEM},
    "closure": {"testpoints": ("name",)},
    "code-coverage": {"instances": ("instance",), "files": ("file",)},
    "compare": {
        "covergroup_changes": ("covergroup",),
        "bin_changes.newly_covered_bins": (),
        "bin_changes.lost_coverage_bins": (),
        "bin_changes.new_bins": (),
    },
    "covergroups": {"covergroups": ("name",)},
    "gaps": {"uncovered_bins": _ITEM},
    "hierarchy": {"hierarchy": ("name",)},  # a tree: see _prune
    "hotspots": {
        "hotspots.low_coverage_covergroups": _ITEM[:1],
        "hotspots.incomplete_coverpoints": _ITEM[:2],
        "hotspots.high_value_targets": _ITEM[:2],
    },
    "pairs": {
        "pairs": ("covergroup",),
        "unpaired_covergroups": ("covergroup",),
        **{f"bins.{state}": _ITEM for state in (
            "both", "only_a", "only_b", "neither", "infeasible", "unpaired_a", "unpaired_b")},
    },
    "runs": {"runs": ("name",), "runs_without_hits": ("name",)},
    "source": {"files": ("file",)},
    "summary": {"tests.tests": ("name",)},
    "tests": {"tests": ("name",)},
    "toggle": {"signals": ("signal",)},
}


def select(query: str, data: Dict[str, Any], limit: Optional[int] = None,
           match: Optional[str] = None) -> Dict[str, Any]:
    """``data``, as returned by ``query``, with its lists filtered and cut.

    ``match`` is applied first, then ``limit``, to each list on its own; see
    ``name_matcher`` for the patterns. Order is kept. Everything outside the
    lists still describes the whole database. "list_counts" is added: for each
    list, how many rows are "shown", "matched" and there in "total". Without
    ``limit`` and ``match``, ``data`` is returned as it is.
    """
    if limit is None and match is None:
        return data
    if limit is not None and limit < 0:
        raise ValueError("limit must be 0 or more")
    ok = name_matcher(match)
    data = dict(data)
    counts = {}
    # The bins of a pair have its name only, which may be the name in neither database
    found = {r["covergroup"] for r in data["pairs"] if any(map(ok, _names(r, _ITEM[:1])))
             } if query == "pairs" else ()
    lists = {**LISTS[query], **(_PSS_SPACE_OF.get(query, _PSS_SPACE) if "pss_space" in data else {})}
    for path, fields in lists.items():
        *parents, key = path.split(".")
        holder = data
        for p in parents:
            holder[p] = dict(holder[p])
            holder = holder[p]
        rows = holder[key]
        if query == "hierarchy":
            holder[key], counts[path] = _prune(rows, ok, limit)
            continue
        kept = [r for r in rows if any(map(ok, _names(r, fields)))
                or path.startswith("bins.") and r["covergroup"] in found]
        holder[key] = kept[:limit]
        counts[path] = _counts(len(holder[key]), len(kept), len(rows))
    data["list_counts"] = counts
    return data


def name_matcher(pattern: Optional[str]) -> Callable[[str], bool]:
    """A test for names, ignoring case.

    Plain text matches anywhere in the name. With ``*`` (any text) or ``?``
    (one character) the pattern must cover whole parts of the name, where
    parts are separated by ``.``, ``::`` or ``/``: ``cg_*`` matches
    ``pkg::cg_arb.cp_a`` but not ``my_cg_arb``. Brackets are ordinary
    characters, since bins are named like ``ch[3]``.
    """
    if pattern is None:
        return lambda name: True
    if "*" not in pattern and "?" not in pattern:
        text = pattern.lower()
        return lambda name: text in name.lower()
    body = "".join({"*": ".*", "?": "."}.get(c) or re.escape(c)
                   for c in re.sub(r"\*+", "*", pattern))
    rx = re.compile(r"(?:^|\.|::|/)%s(?:$|\.|::|/)" % body,
                    re.IGNORECASE | re.DOTALL)
    return lambda name: rx.search(name) is not None


def _name(row, fields: Tuple[str, ...]) -> str:
    if not fields:
        return row
    name = ".".join(str(row[f]) for f in fields)
    # Covergroup rows have an instance only when their name needs one
    if fields[0] in ("covergroup", "name") and row.get("instance"):
        name = "%s.%s" % (row["instance"], name)
    return name


def _names(row, fields: Tuple[str, ...]) -> List[str]:
    """Every name of a row: one of ``pairs`` may have another name in each database."""
    names = [_name(row, fields)]
    if fields == _ITEM and ("coverpoint_b" in row or "bin_b" in row):
        names.append(_name({**row, **{f: row.get(f + "_b", row[f]) for f in _ITEM}}, fields))
    elif fields == _ITEM[:1] and "a" in row and "b" in row:
        names += [_name(row[side], fields) for side in "ab"]
    return names


def _counts(shown: int, matched: int, total: int) -> Dict[str, int]:
    return {"shown": shown, "matched": matched, "total": total}


def _prune(roots: List[Dict[str, Any]], ok, limit: Optional[int]):
    """The tree cut to the first ``limit`` nodes whose path matches, parents
    before children. The parents of a kept node stay, and are not counted;
    "child_count" still counts all children."""
    shown = matched = total = 0

    def walk(nodes, prefix):
        nonlocal shown, matched, total
        kept = []
        for node in nodes:
            path = prefix + str(node["name"])
            total += 1
            keep = False
            if ok(path):
                matched += 1
                if limit is None or shown < limit:
                    shown += 1
                    keep = True
            children = walk(node.get("children", ()), path + ".")
            if keep or children:
                kept.append({k: children if k == "children" else v
                             for k, v in node.items()
                             if k != "children" or children})
        return kept

    tree = walk(roots, "")
    return tree, _counts(shown, matched, total)
