"""Line, branch, expression, condition, toggle and FSM coverage."""
from typing import Any, Dict, Optional

from covsight.analysis.code_coverage import (
    CodeCoverage, kinds_dict, stats_dict,
)


def code_coverage(db, source_root: Optional[str] = None) -> Dict[str, Any]:
    """Code coverage totals per kind, then per instance and per source file.

    Files under ``source_root`` are named relative to it.
    """
    cc = CodeCoverage(db)
    if source_root:
        cc.relocate(source_root)
    kinds = cc.kinds_present()
    data = {
        "overall": stats_dict(cc.overall(kinds)),
        "by_kind": kinds_dict(cc.by_kind(kinds)),
        "instances": [
            {"instance": inst or "(root)", "by_kind": kinds_dict(stats)}
            for inst, stats in cc.by_instance(kinds).items()],
        "files": [
            {"file": fname or "(unknown)", "by_kind": kinds_dict(stats)}
            for fname, stats in cc.by_file(kinds).items()],
    }
    if not kinds:
        data["note"] = "No code coverage in this database."
    return data
