"""Test records."""
from typing import Any, Dict

from covsight.core.api import HistoryNodeKind, TestStatusT


def tests(db) -> Dict[str, Any]:
    """Every test recorded in the database, with pass and fail totals."""
    tests = []

    # Get all test history nodes
    try:
        for node in db.historyNodes(HistoryNodeKind.TEST):
            test_info = _get_test_info(node)
            if test_info:
                tests.append(test_info)
    except Exception:
        # If historyNodes fails, just return empty
        pass

    result = {
        "tests": tests,
        "summary": {
            "total_tests": len(tests),
            "passed": sum(1 for t in tests if t.get('passed', False)),
            "failed": sum(1 for t in tests if not t.get('passed', True)),
        }
    }

    return result


def _get_test_info(node) -> Dict[str, Any]:
    """Extract information from a test history node."""
    # SqliteHistoryNode doesn't have getTestData(), use individual getters
    try:
        info = {
            "name": node.getLogicalName(),
            "physical_name": node.getPhysicalName() if hasattr(node, 'getPhysicalName') else None,
            "status": node.getTestStatus() if hasattr(node, 'getTestStatus') else 0,
            "passed": True,  # Default to True if we don't have status info
        }

        # Get status
        if hasattr(node, 'getTestStatus'):
            test_status = node.getTestStatus()
            info["status"] = test_status
            info["passed"] = test_status == TestStatusT.OK

        # Add optional fields if available
        if hasattr(node, 'getDate'):
            date = node.getDate()
            if date:
                info["date"] = date

        if hasattr(node, 'getSeed'):
            seed = node.getSeed()
            if seed not in (None, ""):
                info["seed"] = seed

        if hasattr(node, 'getToolCategory'):
            tool = node.getToolCategory()
            if tool:
                info["tool"] = tool

        if hasattr(node, 'getSimTime'):
            simtime = node.getSimTime()
            if simtime:
                info["simtime"] = simtime

        if hasattr(node, 'getTimeUnit'):
            timeunit = node.getTimeUnit()
            if timeunit:
                info["timeunit"] = timeunit

        if hasattr(node, 'getCmd'):
            cmd = node.getCmd()
            if cmd:
                info["comment"] = cmd

        return info
    except Exception:
        # If we can't get test info, return None
        return None
