"""How the viewer and the HTML report put query results into words and rows.

Nothing here works out a number or a verdict: they are the queries' own.
"""
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List

#: States that read badly as they are in the JSON
_STATES = {"must_fail": "must-fail", "na": "N/A"}

#: The lists of testpoints in a gate's JSON
GATE_GROUPS = ("blocking", "deferred", "must_fail")


def count(n: int, one: str) -> str:
    return "%d %s%s" % (n, one, "" if n == 1 else "s")


def date_text(date) -> str:
    """A test's date to read. Databases hold Unix seconds, or ``YYYYMMDDhhmmss``
    in a time zone they do not record; anything else is shown as it is."""
    try:
        if isinstance(date, (int, float)):
            when = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=date)
            return when.strftime("%Y-%m-%d %H:%M:%S UTC")
        if len(date or "") == 14:
            return datetime.strptime(date, "%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError):
        pass
    return "-" if date is None else str(date)


def state_name(state: str) -> str:
    """The state of a testpoint, as people read it."""
    return _STATES.get(state, state.replace("_", " "))


def coverage_rows(summary) -> List[Dict[str, Any]]:
    """A row for each kind of coverage in the result of ``summary``: name, coverage,
    covered and total (None for a mean), and what it means."""
    kinds, stats = summary["coverage_by_type"], summary["statistics"]
    rows = []

    def add(name, coverage, covered, total, meaning):
        rows.append(dict(name=name, coverage=coverage, covered=covered, total=total,
                         meaning=meaning))

    def add_counted(name, s, what):
        add(name, s["coverage"], s["covered"], s["total"],
            "%d of %s covered" % (s["covered"], count(s["total"], what)))

    if kinds["functional"]["covergroups"]:
        add("Covergroups", kinds["functional"]["coverage"], None, None,
            "The mean of %s, whatever their number of bins"
            % count(kinds["functional"]["covergroups"], "covergroup"))
        add("Covergroup bins", stats["bin_coverage"], stats["covered_bins"],
            stats["total_bins"], "%d of %s covered, in %s and %s" % (
                stats["covered_bins"], count(stats["total_bins"], "bin"),
                count(stats["total_coverpoints"], "coverpoint"),
                "1 cross" if stats["total_crosses"] == 1
                else "%d crosses" % stats["total_crosses"]))
    if "code" in kinds:
        add_counted("Code", kinds["code"], "code item")
        for kind, s in kinds["code"]["by_kind"].items():
            add_counted("  " + kind, s, kind + " item")
    if "cover_directives" in kinds:
        add_counted("Cover directives", kinds["cover_directives"], "cover directive")
    return rows


def overall(summary) -> str:
    """The overall coverage in the result of ``summary``, and what it is."""
    kinds = summary["coverage_by_type"]
    if kinds["functional"]["covergroups"]:
        basis = "the mean of the covergroups"
    elif "code" in kinds:
        basis = "from code coverage"
    else:
        return "No covergroups and no code coverage"
    return "Overall %.2f%%, %s" % (summary["overall_coverage"], basis)


def testpoint_states(closure) -> str:
    """How many testpoints are in each state. Each by its name: "closed" alone would
    hide those without coverage."""
    states = closure["by_state"]
    return "%s: %s" % (count(sum(states.values()), "testpoint"), ", ".join(
        "%d %s" % (n, state_name(s)) for s, n in states.items()))


def gate_rows(closure) -> List[Dict[str, Any]]:
    """Each gate, then the testpoints in its lists: {"gate", "group", "testpoint"}.
    The row of the gate itself has neither group nor testpoint."""
    rows, stages = [], []
    for stage, gate in closure["gates"].items():
        stages.append(stage)
        rows.append({"gate": gate, "group": None, "testpoint": None})
        for group in GATE_GROUPS:
            # The gate has only names, and nothing keeps a plan from using one twice
            found: Dict[str, List[Dict[str, Any]]] = {}
            for t in closure["testpoints"]:
                if t["stage"] in stages and group == (
                        t["status"] if t["status"] in GATE_GROUPS else "blocking"
                        if t["status"] not in ("closed", "tests_only", "na") else None):
                    found.setdefault(t["name"], []).append(t)
            rows += [{"gate": gate, "group": group, "testpoint": found[name].pop(0)}
                     for name in gate[group]]
    return rows


def gate_verdict(gate) -> str:
    return "PASSED" if gate["passed"] else "BLOCKED"


def gate_counts(gate) -> str:
    text = "%d of %s blocking" % (len(gate["blocking"]), count(gate["covered"], "row"))
    # A narrow screen cuts the end: the deferred and must-fail rows are listed below
    for n, what in ((gate["not_covered"], "not covered"), (len(gate["deferred"]), "deferred"),
                    (len(gate["must_fail"]), "must-fail")):
        text += ", %d %s" % (n, what) if n else ""
    return text


def gates_summary(closure) -> List[str]:
    """Lines on all gates together, and on the testpoints that none of them checks."""
    gates, rows = closure["gates"], closure["testpoints"]
    if not gates:
        return ["No gate was checked"]
    text = ["%d of %s passed" % (
        sum(g["passed"] for g in gates.values()), count(len(gates), "gate"))]
    # No gate lists these, so a passed one would hide them
    for n, what in ((sum(not t["stage"] for t in rows), "without a stage: in no gate"),
                    (sum(t["status"] == "na" for t in rows),
                     "marked as not applicable: not checked")):
        if n:
            text.append("%s %s" % (count(n, "testpoint"), what))
    return text
