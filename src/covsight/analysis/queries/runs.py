"""What each run added to covergroup coverage."""
import heapq
from typing import Any, Dict, List, Optional

from covsight.analysis.queries._run_hits import (
    Run, RunHits, missing_hits_note, run_hits)


def runs(db, order: Optional[str] = None, keep: bool = False) -> Dict[str, Any]:
    """Every run with the bins it hit, the bins it added, and the running total.

    A bin is added by the run that brings its hits, summed over the runs so
    far, to its goal. ``order`` is "seed", "best" (next comes the run that
    brings the bins closest to their goals) or None (database order).

    ``keep`` returns only a small set of runs that together cover every bin all
    the runs cover, best first. It has no run that could be left out, but a
    smaller set may exist.

    Runs whose hits the database did not record are under "runs_without_hits"
    instead, and "note" says what to do about them. Skipped tests are there too,
    with "skipped" true; they did not run, so the note leaves them out.
    """
    if order not in (None, "seed", "best"):
        raise ValueError("order must be seed or best")
    if keep:
        if order not in (None, "best"):
            raise ValueError("the runs to keep are listed best first, not in %s order" % order)
        order = "best"
    data = run_hits(db)
    known = [r for r in data.runs if r.hits is not None]
    with_hits = len(known)
    if keep:
        known = _keep(data, known)
    elif order == "seed":
        known.sort(key=lambda r: _seed_key(r.info.get("seed")))
    elif order == "best":
        known = _best_first(data.goals, known)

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
            "runs_with_hits": with_hits,
            "total_bins": len(data.bins),
            "covered_bins": sum(b.covered for b in data.bins),
            "covered_by_runs": covered,
        },
    }
    if keep:
        result["summary"]["kept_runs"] = len(known)
    note = missing_hits_note(data.runs)
    if note:
        if keep:
            note += " Until then, do not drop them: they may cover bins no other run does."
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


def _keep(data: RunHits, known: List[Run]) -> List[Run]:
    """Runs that cover together what all of ``known`` cover, best first."""
    total = [0] * len(data.bins)
    for run in known:
        for i, n in run.hits.items():
            total[i] += n
    # Hits on a bin that stays below its goal are no reason to keep a run
    goals = [goal if n >= goal else 0 for goal, n in zip(data.goals, total)]
    left_out = set()
    # From the least helpful run on, leave out each one the others make up for
    for run in reversed(_best_first(goals, known)):
        if all(total[i] - n >= goals[i] for i, n in run.hits.items()):
            for i, n in run.hits.items():
                total[i] -= n
            left_out.add(id(run))
    return _best_first(goals, [r for r in known if id(r) not in left_out])


def _best_first(goals: List[int], known: List[Run]) -> List[Run]:
    """Greedy order: each time the run whose hits count most towards the goals.

    Hits above a bin's goal do not count. Of equal runs the first one goes
    first. A run's gain never grows as others are added, so the old gains are
    upper bounds, and only the run on top of the heap is worked out again.
    """
    left = list(goals)  # hits each bin still needs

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
