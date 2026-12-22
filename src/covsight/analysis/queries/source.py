"""Source files annotated with code coverage."""
from typing import Any, Dict, Optional, Sequence

from covsight.analysis.code_coverage import CodeCoverage
from covsight.analysis.source_view import annotate, to_dict


def source(db, source_root: Optional[str] = None,
           files: Sequence[str] = (), uncovered: bool = False) -> Dict[str, Any]:
    """Source lines with their hit counts, branch arms and expression rows.

    ``files`` keeps files whose recorded name ends with one of the names;
    ``uncovered`` keeps only lines missed or partly hit.
    """
    cc = CodeCoverage(db)
    if source_root:
        cc.relocate(source_root)
    ret = [to_dict(sf) for sf in
           annotate(cc, source_root, files or ())]
    if uncovered:
        for f in ret:
            f["lines"] = [ln for ln in f["lines"]
                          if ln["status"] in ("missed", "partial")]
            f["uncovered_only"] = True
    data = {"files": ret}
    if not ret:
        data["note"] = "No line, branch or expression coverage%s." % (
            " in the selected files" if files else "")
    return data
