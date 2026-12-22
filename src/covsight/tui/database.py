"""The open database behind the views: query results, and where bins are declared."""
import os
import shlex
from typing import Any, Dict, List, NamedTuple, Optional, Sequence, Tuple

from covsight.analysis import queries
from covsight.analysis.source_view import _find, _read
from covsight.core.api import ScopeTypeT


class Place(NamedTuple):
    """A source line, as recorded in the database."""
    file: str
    line: int


class Database:
    """``db`` with the path the user gave, so views can show the CLI command."""

    def __init__(self, db, path: str, input_format: Optional[str] = None,
                 source_root: Optional[str] = None, baseline=None, baseline_path: str = ""):
        self.db = db
        self.baseline = baseline  # an older database that ``compare`` starts from, or None
        self.baseline_path = baseline_path
        self.path = path
        self.input_format = input_format  # None: detected
        self.source_root = source_root
        self._results: Dict[Tuple[str, ...], Dict[str, Any]] = {}
        self._places: Optional[Dict[Tuple[str, str], List[Place]]] = None

    @property
    def name(self) -> str:
        return os.path.basename(self.path) or self.path

    def query(self, name: str, match: Optional[str] = None,
              flags: Sequence[str] = ()) -> Dict[str, Any]:
        """What ``covsight show <name> --<flag> --match <match>`` prints as JSON."""
        key = (name, *flags)
        if key not in self._results:
            query = getattr(queries, name.replace("-", "_"))
            dbs = (self.baseline, self.db) if name == "compare" else (self.db,)
            self._results[key] = query(*dbs, **{f: True for f in flags})
        return queries.select(name, self._results[key], match=match)

    def command(self, name: str, match: Optional[str] = None,
                flags: Sequence[str] = ()) -> str:
        """The command that prints the data of ``query(name, match, flags)``."""
        paths = [self.path]
        if name == "compare":
            paths.insert(0, self.baseline_path or "BASELINE")
        words = ["covsight", "show", name, *paths] + ["--" + f for f in flags]
        if self.input_format:
            words += ["--input-format", self.input_format]
        if match is not None:
            words += ["--match=" + match if match.startswith("-") else "--match"]
            words += [] if match.startswith("-") else [match]
        return shlex.join(words)

    def places(self, covergroup: str, coverpoint: str) -> List[Place]:
        """Where a coverpoint or cross is declared; its covergroup's line if it
        has none of its own. Several, when scopes share the two names."""
        if self._places is None:
            self._places = self._find_places()
        return self._places.get((covergroup, coverpoint), [])

    def _find_places(self):
        ret: Dict[Tuple[str, str], List[Place]] = {}
        for inst in self.db.scopes(ScopeTypeT.INSTANCE):
            for cg in inst.scopes(ScopeTypeT.COVERGROUP):
                cg_place = _place(cg)
                for kind in (ScopeTypeT.COVERPOINT, ScopeTypeT.CROSS):
                    for cp in cg.scopes(kind):
                        found = ret.setdefault((cg.getScopeName(), cp.getScopeName()), [])
                        place = _place(cp) or cg_place
                        if place and place not in found:
                            found.append(place)
        return ret

    def source_lines(self, place: Place) -> Optional[List[str]]:
        """The text of the file, or None when it can't be read here."""
        return _read(_find(place.file, self.source_root))


def _place(scope) -> Optional[Place]:
    info = scope.getSourceInfo()
    if info is None or info.file is None or not info.line or info.line < 0:
        return None
    name = info.file.getFileName()
    return Place(name, info.line) if name else None
