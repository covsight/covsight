"""What each run added to covergroup coverage."""
import heapq
from typing import Any, Dict, List, Optional

from covsight.analysis.queries._run_hits import (
    Run, RunHits, missing_hits_note, run_hits)


def runs(db, order: Optional[str] = None) -> Dict[str, Any]:
    """Every run with the bins it hit, the bins it added, and the running total.

    A bin is added by the run that brings its hits, summed over the runs so
    far, to its goal. ``order`` is "seed", "best" (next comes the run that
    brings the bins closest to their goals) or None (database order).

    Runs whose hits the database did not record are under "runs_without_hits"
    instead, and "note" says what to do about them.
    """
    if order not in (None, "seed", "best"):
        raise ValueError("order must be seed or best")
    data = run_hits(db)
    known = [r for r in data.runs if r.hits is not None]
    if order == "seed":
        known.sort(key=lambda r: _seed_key(r.info.get("seed")))
    elif order == "best":
        known = _best_first(data, known)

    counts = [0] * len(data.bins)
    covered = 0
    rows = []
    for run in known:
        added = 0
        for i, n in run.hits.items():
            added += counts[i] < data.goals[i] <= counts[i] + n
            counts[i] += n
        covered += added
        rows.append({**run.info, "bins_hit": len(run.hits),
                     "bins_added": added, "covered_bins": covered})

    result = {
        "order": order or "database",
        "runs": rows,
        "runs_without_hits": [r.info for r in data.runs if r.hits is None],
        "summary": {
            "total_runs": len(data.runs),
            "runs_with_hits": len(known),
            "total_bins": len(data.bins),
            "covered_bins": sum(b.covered for b in data.bins),
            "covered_by_runs": covered,
        },
    }
    note = missing_hits_note(len(data.runs) - len(known), len(data.runs))
    if note:
        result["note"] = note
    return result


def _seed_key(seed):
    """Seeds as numbers, then those that are not numbers, then runs without."""
    if seed is None:
        return (2, 0, "")
    for base in (10, 0):  # 0: with a prefix, such as 0x1f
        try:
            return (0, int(str(seed), base), "")
        except ValueError:
            pass
    return (1, 0, str(seed))


def _best_first(data: RunHits, known: List[Run]) -> List[Run]:
    """Greedy order: each time the run whose hits count most towards the goals.

    Hits above a bin's goal do not count. Of equal runs the first one goes
    first. A run's gain never grows as others are added, so the old gains are
    upper bounds, and only the run on top of the heap is worked out again.
    """
    left = list(data.goals)  # hits each bin still needs

    def gain(run):
        return sum(min(n, left[i]) for i, n in run.hits.items())

    heap = [(-gain(r), i) for i, r in enumerate(known)]
    heapq.heapify(heap)
    ordered = []
    while heap:
        _, i = heap[0]
        now = (-gain(known[i]), i)
        if now > heap[0]:
            heapq.heapreplace(heap, now)
            continue
        heapq.heappop(heap)
        ordered.append(known[i])
        for b, n in known[i].hits.items():
            left[b] = max(left[b] - n, 0)
    return ordered
