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


#: The queries that judge bins, and so take waivers
_WITH_WAIVERS = ("summary", "gaps", "bins", "closure")


class Database:
    """``db`` with the path the user gave, so views can show the CLI command."""

    def __init__(self, db, path: str, input_format: Optional[str] = None,
                 source_root: Optional[str] = None, baseline=None, baseline_path: str = "",
                 plan=None, plan_path: str = "", waivers=None, waivers_path: str = "",
                 pair=None, pair_path: str = "", names=None, pss_space=None):
        self.db = db
        self.baseline = baseline  # an older database that ``compare`` starts from, or None
        self.baseline_path = baseline_path
        self.path = path
        self.input_format = input_format  # None: detected
        self.source_root = source_root
        self.plan = plan  # the testplan of ``closure``, or None
        self.plan_path = plan_path  # "": the plan is the one stored in the database
        self.waivers = waivers  # None: those stored in the database
        self.waivers_path = waivers_path
        self.pair = pair  # the database B that ``pairs`` puts beside this one, or None
        self.pair_path = pair_path
        self.names = names  # the names file for ``pairs``, or None
        self.pss_space = pss_space  # the PSS export for ``pairs``, or None
        self._results: Dict[Tuple[str, ...], Dict[str, Any]] = {}
        self._places: Optional[Dict[Tuple[str, str], List[Place]]] = None
        self._bins: Optional[Dict[str, Dict[str, Any]]] = None

    @property
    def name(self) -> str:
        return os.path.basename(self.path) or self.path

    def query(self, name: str, match: Optional[str] = None,
              flags: Sequence[str] = (), states: Sequence[str] = ()) -> Dict[str, Any]:
        """What ``covsight show <name> --<flag> --match <match>`` prints as JSON.

        "closure" is ``covsight testplan closure``, and needs a plan.
        ``states`` are its ``--filter-status`` options.
        """
        key = (name, *flags, *("filter-status=" + s for s in states))
        if key not in self._results:
            query = getattr(queries, name.replace("-", "_"))
            args = {"compare": (self.baseline, self.db),
                    "pairs": (self.db, self.pair),
                    "closure": (self.db, self.plan)}.get(name, (self.db,))
            options = {f: True for f in flags}
            if name in _WITH_WAIVERS:
                options["waivers"] = self.waivers
            if name == "pairs":
                options.update(names=self.names, pss_space=self.pss_space)
            if states:
                options["states"] = states
            self._results[key] = query(*args, **options)
        return queries.select(name, self._results[key], match=match)

    def command(self, name: str, match: Optional[str] = None,
                flags: Sequence[str] = (), states: Sequence[str] = ()) -> str:
        """The command that prints the data of ``query`` with the same arguments."""
        paths = [self.path]
        if name == "compare":
            paths.insert(0, self.baseline_path or "BASELINE")
        if name == "pairs":
            paths.append(self.pair_path or "B")
        words = ["covsight", "testplan" if name == "closure" else "show", name, *paths]
        words += ["--" + f for f in flags]
        if name == "closure":  # it has no --input-format
            words += _option("--testplan", self.plan_path or ("" if self.plan else "PLAN"))
        elif self.input_format:
            words += ["--input-format", self.input_format]
        if name in _WITH_WAIVERS:
            words += _option("--waivers", self.waivers_path)
        if name == "pairs":
            words += _option("--names", self.names.path if self.names else "")
            words += _option("--pss-space", self.pss_space.path if self.pss_space else "")
        for s in states:
            words += ["--filter-status", s]
        if match is not None:
            words += _option("--match", match) or ["--match", ""]
        return shlex.join(words)

    def bins_by_name(self) -> Dict[str, Dict[str, Any]]:
        """The rows of the Bins view, by covergroup, coverpoint and bin."""
        if self._bins is None:
            self._bins = {"%s.%s.%s" % (b["covergroup"], b["coverpoint"], b["bin"]): b
                          for b in self.query("bins", flags=("tests",))["bins"]}
        return self._bins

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


def _option(name: str, value: str) -> List[str]:
    """The words of an option on the command line; none without a value."""
    if value.startswith("-"):
        return [name + "=" + value]
    return [name, value] if value else []


def _place(scope) -> Optional[Place]:
    info = scope.getSourceInfo()
    if info is None or info.file is None or not info.line or info.line < 0:
        return None
    name = info.file.getFileName()
    return Place(name, info.line) if name else None
