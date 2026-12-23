"""The application: one main screen that holds the views, plus source and help."""
from typing import Any, Dict, Iterable, List, NamedTuple, Optional, Sequence, Set, Tuple

from rich.text import Text
from textual.app import App, ComposeResult
from textual.containers import Vertical, VerticalScroll
from textual.screen import Screen
from textual.widgets import ContentSwitcher, Input, Static

from covsight.cli.show.text_table import covergroup_name, percent, test_status
from covsight.cli.waivers import adjusted_score
from covsight.tui.database import Database, Place
from covsight.tui.keys import help_sections
from covsight.tui.text import clean, clean_lines, date_text, fit
from covsight.tui.widgets import Column, Folded, Hints, RowTable, Title, bindings


class FilterInput(Input):
    BINDINGS = bindings("filter")

    def action_accept(self):
        self.screen.query_one(ContentSwitcher).visible_content.activate()

    def action_cancel(self):
        self.value = ""
        self.action_accept()


class View(Vertical):
    """A view of one query: a summary line, rows, and more about the selected row.

    Its numbers are the query's own, so they are those of the CLI command it shows.
    """

    DEFAULT_CSS = """
    View > .summary { height: 1; }
    View > .detail { max-height: 3; border-top: solid $primary; }
    View > .command { max-height: 3; color: $text-muted; }
    """

    title = ""
    query_name = ""    # as in `covsight show <query_name>`
    flags: Sequence[str] = ()  # options of that command, without the --
    hints = ""         # the place in the key table with this view's own keys
    empty = "Nothing to show"
    columns: Sequence[Column] = ()

    def __init__(self, data: Database, **kwargs):
        super().__init__(**kwargs)
        self.data = data
        self.match: Optional[str] = None
        self.items: List[Dict[str, Any]] = []
        self.loaded = False

    def items_of(self, result) -> List[Dict[str, Any]]:
        raise NotImplementedError

    def cells(self, item) -> Sequence[str]:
        raise NotImplementedError

    def summary(self, result) -> str:
        raise NotImplementedError

    def detail(self, item) -> str:
        """What the pane below the rows says about the selected item."""
        raise NotImplementedError

    def compose(self) -> ComposeResult:
        yield Static(classes="summary", markup=False)
        yield RowTable(self.columns)
        yield Folded(classes="detail")
        yield Folded(classes="command")

    def activate(self):
        """The view comes to the front. Its query runs the first time only."""
        if not self.loaded:
            self.load()
        self.table.focus()
        self.screen.query_one(Hints).show(self.hints)

    @property
    def table(self) -> RowTable:
        return self.query_one(RowTable)

    @property
    def selected(self) -> Optional[Dict[str, Any]]:
        return self.items[self.table.cursor] if self.items else None

    def arguments(self) -> Dict[str, Any]:
        """What the view passes to the query, and so to the command it shows."""
        return {"match": self.match, "flags": self.flags}

    def command(self) -> str:
        return self.data.command(self.query_name, **self.arguments())

    def load(self):
        """Run the query and show its rows."""
        self.loaded = True
        result = self.data.query(self.query_name, **self.arguments())
        self.items = self.items_of(result)
        self.query_one(".summary", Static).update(clean_lines(self.summary(result)))
        self.query_one(".command", Folded).update("$ " + clean(self.command()))
        self.table.set_rows([self.cells(i) for i in self.items])
        self._show_detail()

    def load_nothing(self, summary: str, why: str):
        """Say that the query lacks an input, and how to give it."""
        self.loaded = True
        self.empty = why
        self.query_one(".summary", Static).update(summary)
        self.query_one(".command", Folded).update("$ " + clean(self.command()))
        self.query_one(".detail", Folded).update(why)

    def _show_detail(self):
        self.query_one(".detail", Folded).update(
            self.empty if self.selected is None else self.detail(self.selected))

    def on_row_table_moved(self):
        self._show_detail()


class ListView(View):
    """A view of one list in a query's result, with a filter."""

    BINDINGS = [b for b in bindings("list") if not hasattr(RowTable, "action_" + b.action)]
    DEFAULT_CSS = """
    ListView > FilterInput { height: 1; border: none; padding: 0 1; display: none; }
    ListView > FilterInput:focus { border: none; }
    ListView > .name { max-height: 2; }
    """

    hints = "list"
    list_name = ""     # the list in the query's result
    detail_keep = "end"  # which part of a too long detail stays

    def items_of(self, result):
        return result[self.list_name]

    def name_of(self, item) -> str:
        """The item's full name, which the list may have to cut."""
        raise NotImplementedError

    def compose(self) -> ComposeResult:
        yield Static(classes="summary", markup=False)
        # Keys typed quickly must not be selected and overwritten on focus
        yield FilterInput(placeholder="part of a name, or a pattern with * and ?",
                          select_on_focus=False)
        yield RowTable(self.columns)
        # The end of a path or of a bin's name says most
        yield Folded(classes="detail", keep=self.detail_keep)
        yield Folded(classes="name", keep="end")
        yield Folded(classes="command")

    def on_mount(self):
        self.query_one(FilterInput).cursor_blink = False

    def _show_detail(self):
        name = ""
        if self.selected is not None:
            text, name = self.detail(self.selected), self.name_of(self.selected)
        else:
            text = self.empty if self.match is None else "No name matches the filter"
        self.query_one(".detail", Folded).update(text)
        self.query_one(".name", Folded).update(clean(name))
        self.query_one(".name").display = bool(name)

    def on_input_changed(self, event):
        self.match = event.value or None
        self.load()

    def show_item(self, match: str, name: str):
        """Come to the front, filtered by ``match``, with the item ``name`` selected."""
        box = self.query_one(FilterInput)
        with box.prevent(Input.Changed):  # it would load again, and lose the row
            box.value = match
        self.match = match
        self.load()
        self.app.action_view(self.id)
        names = [self.name_of(i) for i in self.items]
        if name in names:
            self.table.move_to(names.index(name))

    def action_filter(self):
        box = self.query_one(FilterInput)
        box.display = True
        box.focus()
        self.screen.query_one(Hints).show("filter")

    def activate(self):
        self.query_one(FilterInput).display = self.match is not None
        super().activate()

    def action_clear_filter(self):
        box = self.query_one(FilterInput)
        box.value = ""
        box.display = False

    def filtered(self, text: str, result) -> str:
        """The summary ``text``, with how many rows the filter leaves."""
        if "list_counts" in result:
            text += "; filter shows %d" % result["list_counts"][self.list_name]["matched"]
        return text


def _count(n: int, one: str) -> str:
    return "%d %s%s" % (n, one, "" if n == 1 else "s")


class DashboardView(View):
    title = "Dashboard"
    query_name = "summary"
    empty = "Nothing here has been measured"
    columns = (Column("Coverage", right=True), Column("Covered", right=True),
               Column("Total", right=True), Column("Kind"), Column("", bar=True))

    def items_of(self, result):
        """A row for each kind of coverage the database has: name, coverage,
        covered and total (None for a mean), and what it means."""
        kinds, stats = result["coverage_by_type"], result["statistics"]
        rows = []

        def add(name, coverage, covered, total, meaning):
            rows.append(dict(name=name, coverage=coverage, covered=covered, total=total,
                             meaning=meaning))

        def add_counted(name, s, what):
            add(name, s["coverage"], s["covered"], s["total"],
                "%d of %s covered" % (s["covered"], _count(s["total"], what)))

        if kinds["functional"]["covergroups"]:
            add("Covergroups", kinds["functional"]["coverage"], None, None,
                "The mean of %s, whatever their number of bins" % _count(kinds["functional"]["covergroups"], "covergroup"))
            add("Covergroup bins", stats["bin_coverage"], stats["covered_bins"],
                stats["total_bins"], "%d of %s covered, in %s and %s" % (
                    stats["covered_bins"], _count(stats["total_bins"], "bin"),
                    _count(stats["total_coverpoints"], "coverpoint"),
                    "1 cross" if stats["total_crosses"] == 1
                    else "%d crosses" % stats["total_crosses"]))
        if "code" in kinds:
            add_counted("Code", kinds["code"], "code item")
            for kind, s in kinds["code"]["by_kind"].items():
                add_counted("  " + kind, s, kind + " item")
        if "cover_directives" in kinds:
            add_counted("Cover directives", kinds["cover_directives"], "cover directive")
        return rows

    def cells(self, k):
        return ("%.2f%%" % k["coverage"],
                *("" if n is None else str(n) for n in (k["covered"], k["total"])),
                k["name"], str(k["coverage"]))

    def summary(self, result) -> str:
        kinds = result["coverage_by_type"]
        tests = _count(result["tests"]["total_tests"], "test")
        if kinds["functional"]["covergroups"]:
            basis = "the mean of the covergroups"
        elif "code" in kinds:
            basis = "from code coverage"
        else:
            return "No covergroups and no code coverage; " + tests
        return "Overall %.2f%%, %s; %s" % (result["overall_coverage"], basis, tests)

    def detail(self, k) -> str:
        return k["meaning"]


class Branch(NamedTuple):
    """A row of the hierarchy."""
    node: Dict[str, Any]     # as in the query's result
    path: Tuple[int, ...]    # its place among its siblings, at each level: names can repeat
    name: str                # the full name, as --match sees it


class HierarchyView(ListView):
    """The scopes as a tree. ``items`` are the rows on show: those in open scopes."""

    BINDINGS = bindings("tree")
    hints = "tree"
    title = "Hierarchy"
    query_name = "hierarchy"
    list_name = "hierarchy"
    empty = "No scope is recorded in this database"
    columns = (Column("Coverage", right=True), Column("Covered", right=True),
               Column("Total", right=True), Column("Scope", tree=True))

    def __init__(self, data: Database, **kwargs):
        super().__init__(data, **kwargs)
        self._roots: List[Dict[str, Any]] = []
        self._open: Optional[Set[Tuple[int, ...]]] = None    # paths
        self._open_unfiltered: Optional[Set[Tuple[int, ...]]] = None

    def items_of(self, result):
        self._roots = result[self.list_name]
        if self.match is not None:
            # All that is left leads to a match. A path means another scope here.
            self._open = None
            self._open = {b.path for b in self._branches()}
        else:
            if self._open_unfiltered is None:
                self._open_unfiltered = {(i,) for i in range(len(self._roots))}
            self._open = self._open_unfiltered
        return self._branches()

    def _branches(self) -> List[Branch]:
        """The rows in open scopes; all rows when ``_open`` is None."""
        rows: List[Branch] = []

        def walk(nodes, path, prefix):
            for i, node in enumerate(nodes):
                b = Branch(node, path + (i,), prefix + str(node["name"]))
                rows.append(b)
                if self._open is None or b.path in self._open:
                    walk(node.get("children", ()), b.path, b.name + ".")
        walk(self._roots, (), "")
        return rows

    def cells(self, b):
        n = b.node
        if "children" not in n:
            mark = "·"
        else:
            mark = "▾" if b.path in self._open else "▸"
        numbers = (("%.2f%%" % n["coverage"], str(n["covered"]), str(n["total"]))
                   if "total" in n else ("-", "-", "-"))
        return (*numbers, "%s%s %s" % ("  " * (len(b.path) - 1), mark, n["name"]))

    def name_of(self, b) -> str:
        return b.name

    def summary(self, result) -> str:
        return self.filtered(_count(result["summary"]["total_scopes"], "scope"), result)

    def detail(self, b) -> str:
        facts = [b.node["type"]]
        if "total" not in b.node:
            facts.append("no bins")
        if "children" in b.node:
            facts.append("%s in it" % _count(b.node["child_count"], "scope"))
        return ", ".join(facts)

    def _set_open(self, b: Branch, is_open: bool):
        """Open or close the selected scope ``b``; the cursor stays on it."""
        (self._open.add if is_open else self._open.discard)(b.path)
        self.items = self._branches()
        self.table.set_rows([self.cells(i) for i in self.items], self.table.cursor)

    def action_expand(self):
        b = self.selected
        if b is None or "children" not in b.node:
            return
        if b.path in self._open:
            self.table.move_to(self.table.cursor + 1)
        else:
            self._set_open(b, True)

    def action_collapse(self):
        b = self.selected
        if b is None:
            return
        if "children" in b.node and b.path in self._open:
            self._set_open(b, False)
        elif len(b.path) > 1:
            self.table.move_to(next(i for i, p in enumerate(self.items) if p.path == b.path[:-1]))

    def action_toggle(self):
        b = self.selected
        if b is not None and "children" in b.node:
            self._set_open(b, b.path not in self._open)

    def on_row_table_opened(self):
        self.action_toggle()


class BinListView(ListView):
    """A list of bins. Enter shows where the selected one is declared."""

    BINDINGS = bindings("bins")
    hints = "bins"

    def name_of(self, b) -> str:
        return "%s.%s.%s" % (b["covergroup"], b["coverpoint"], b["bin"])

    def waiver_of(self, b) -> List[str]:
        """The waiver that covers a bin, with its reason, as lines of the pane."""
        if not b["waiver"]:
            return []
        if b["status"] in ("waived", "infeasible"):
            return ["%s by %s: %s" % (b["status"].capitalize(), b["waiver"],
                                      " ".join(b["reason"].split()))]
        return ["Waiver %s is stale: %s" % (b["waiver"], b["reason"])]

    def on_row_table_opened(self):
        self.action_open()

    def action_open(self):
        if self.selected is not None:
            b = self.selected
            self.app.push_screen(SourceScreen(
                self.data, self.name_of(b), self.data.places(b["covergroup"], b["coverpoint"])))


class GapsView(BinListView):
    # Room for the reason of a waiver
    DEFAULT_CSS = "GapsView > .detail { max-height: 35%; }"
    detail_keep = "start"

    title = "Gaps"
    query_name = "gaps"
    flags = ("waived",)  # the line above the list counts them
    list_name = "uncovered_bins"
    empty = "No gaps: there is no covergroup bin below its goal"
    columns = (Column("Hits", right=True), Column("Goal", right=True), Column("Kind"),
               Column("Uncovered bin", keep="end"))

    def cells(self, b):
        return (str(b["count"]), str(b["at_least"]),
                "cross" if b.get("cross") else "point", self.name_of(b))

    def summary(self, result) -> str:
        s = result["summary"]
        if not s["total_bins"]:
            return "This database has no covergroup bins"
        return self.filtered("%d of %d bins uncovered, %.2f%% covered" % (
            s["uncovered_bins"], s["total_bins"], s["overall_coverage"]), result)

    def detail(self, b) -> str:
        places = self.data.places(b["covergroup"], b["coverpoint"])
        where = "%s:%d" % places[0] if places else "no source position recorded"
        if len(places) > 1:
            where += " and %d more" % (len(places) - 1)
        return "\n".join([where] + self.waiver_of(b))


class BinsView(BinListView):
    """Every bin, with the runs that hit the selected one."""

    # A third of the view, so that rows stay visible on a small screen
    DEFAULT_CSS = "BinsView > .detail { max-height: 35%; }"
    MOST_RUNS = 5  # in the pane, as in the CLI's text

    title = "Bins"
    query_name = "bins"
    flags = ("tests",)
    list_name = "bins"
    detail_keep = "start"  # the runs with most hits
    empty = "This database has no covergroup bins"
    columns = (Column("Hits", right=True), Column("Goal", right=True),
               Column("Runs", right=True), Column("Bin", keep="end"))

    def cells(self, b):
        runs = str(len(b["tests"]))
        if "hits_without_run" in b:  # there may be more
            runs = runs + "+" if b["tests"] else "?"
        return str(b["count"]), str(b["at_least"]), runs, self.name_of(b)

    def summary(self, result) -> str:
        self.note = result.get("note", "")
        text = "%s, %s" % (_count(result["total_bins"], "bin"), _count(result["total_runs"], "run"))
        missing = len(result["runs_without_hits"])
        if missing:
            text += " (%s without recorded hits)" % (
                "all" if missing == result["total_runs"] else missing)
        return self.filtered(text, result)

    def detail(self, b) -> str:
        return "\n".join(self.waiver_of(b) + [self._runs_of(b)])

    def _runs_of(self, b) -> str:
        tests, rest = b["tests"], b.get("hits_without_run", 0)
        if not tests:
            if not rest:
                return "No run hit this bin"
            return self.note or "The database does not say which run hit this bin"
        shown = tests[:self.MOST_RUNS]
        width = len(str(max(shown[0]["hits"], rest)))
        ret = ["%*d  %s%s" % (width, t["hits"], t["name"],
                              " (seed %s)" % t["seed"] if "seed" in t else "") for t in shown]
        if len(shown) < len(tests):
            ret.append("and " + _count(len(tests) - len(shown), "more run"))
        if rest:
            ret.append("%*d  not known from which run" % (width, rest))
        return "\n".join(ret)


class TestsView(ListView):
    title = "Tests"
    query_name = "tests"
    list_name = "tests"
    empty = "No test is recorded in this database"
    columns = (Column("Status"), Column("Seed", right=True), Column("Date"),
               Column("Test", keep="end"))

    def cells(self, t):
        return (test_status(t["status"]), str(t.get("seed", "-")),
                date_text(t.get("date"))[:10], self.name_of(t))  # the pane has the time

    def name_of(self, t) -> str:
        return str(t["name"])

    def summary(self, result) -> str:
        s = result["summary"]
        return self.filtered("%s: %d passed, %d failed" % (
            _count(s["total_tests"], "test"), s["passed"], s["failed"]), result)

    def detail(self, t) -> str:
        status = test_status(t["status"])
        # Only OK is a pass, which is not obvious for a WARNING
        facts = [status if t["passed"] else status + " (counted as failed)"]
        if "date" in t:
            facts.append(date_text(t["date"]))
        if "tool" in t:
            facts.append(str(t["tool"]))
        if t.get("simtime", -1) >= 0:  # -1: not known
            facts.append("simulated %.15g %s" % (t["simtime"], t.get("timeunit", "")))
        return ", ".join(facts).rstrip() + "\n" + str(t["physical_name"] or "no file recorded")


class GrowthView(ListView):
    """The runs in database order, with the coverage reached after each."""

    # Room for the note on runs without hits, below what the run added
    DEFAULT_CSS = "GrowthView > .detail { max-height: 35%; }"

    title = "Growth"
    query_name = "runs"
    list_name = "runs"
    detail_keep = "start"
    columns = (Column("Added", right=True), Column("Covered", right=True),
               Column("Growth", bar=True), Column("Run", keep="end"))

    def _percent(self, r) -> float:
        return 100.0 * r["covered_bins"] / self.total if self.total else 0.0

    def cells(self, r):
        return str(r["bins_added"]), str(r["covered_bins"]), str(self._percent(r)), self.name_of(r)

    def name_of(self, r) -> str:
        return str(r["name"])

    def summary(self, result) -> str:
        s = result["summary"]
        self.total, self.note = s["total_bins"], result.get("note", "")
        self.empty = self.note or "No run is recorded in this database"
        if not self.total:
            return self.filtered("This database has no covergroup bins", result)
        text = "%s, %d of %d bins covered" % (
            _count(s["total_runs"], "run"), s["covered_bins"], self.total)
        if s["runs_with_hits"] and s["covered_by_runs"] != s["covered_bins"]:
            text += ", %d by the runs listed" % s["covered_by_runs"]
        return self.filtered(text, result)

    def detail(self, r) -> str:
        text = "Hit %s%s, added %d: %d of %d covered so far (%.2f%%)" % (
            _count(r["bins_hit"], "bin"), " (seed %s)" % r["seed"] if "seed" in r else "",
            r["bins_added"], r["covered_bins"], self.total, self._percent(r))
        if not r["passed"]:
            text += "; the run failed"
        return text + ("\n" + self.note if self.note else "")


class DiffView(ListView):
    """What changed in each covergroup since an older database, the baseline."""

    # Room for the bins that changed, below the rows
    DEFAULT_CSS = "DiffView > .detail { max-height: 35%; }"

    title = "Diff"
    query_name = "compare"
    list_name = "covergroup_changes"
    detail_keep = "start"
    columns = (Column("Before", right=True), Column("After", right=True),
               Column("Change", right=True), Column("Covergroup", keep="end"))
    #: Title in the pane -> list of bins in the result. What got worse comes first.
    BINS = {"No longer covered": "lost_coverage_bins", "Newly covered": "newly_covered_bins",
            "New bins": "new_bins"}
    MAX_BINS = 20  # named in the pane, of each list

    def load(self):
        if self.data.baseline is not None:
            super().load()
            return
        self.load_nothing(
            "No baseline to compare with",
            "To see what changed, start the viewer with --baseline and an older database")

    def cells(self, c):
        change = {"unchanged": "same", "modified": "%+.2f" % (c["delta"] or 0)}
        return (percent(c["baseline_coverage"]), percent(c["comparison_coverage"]),
                change.get(c["status"], c["status"]), self.name_of(c))

    def name_of(self, c) -> str:
        return covergroup_name(c)

    def summary(self, result) -> str:
        s, b = result["summary"], result["bin_changes"]
        # The filter is for covergroups: the pane names all the bins of one
        everything = self.data.query(self.query_name)
        names = {self.name_of(c) for c in everything[self.list_name]}
        self.bins = {title: _by_covergroup(everything["bin_changes"][key], names)
                     for title, key in self.BINS.items()}
        self.empty = "Neither database has covergroups"
        return self.filtered("%s -> %s (%+.2f); bins: %d gained, %d lost, %d new" % (
            percent(s["baseline_coverage"]), percent(s["comparison_coverage"]), s["delta"],
            b["newly_covered_count"], b["lost_coverage_count"], b["new_bins_count"]), result)

    def detail(self, c) -> str:
        text = {"added": ["Not in the baseline"], "removed": ["Only in the baseline"]}.get(
            c["status"], [])
        for title, by_covergroup in self.bins.items():
            bins = by_covergroup.get(self.name_of(c))
            if bins:
                more = len(bins) - self.MAX_BINS
                text.append("%s (%d): %s%s" % (title, len(bins), ", ".join(bins[:self.MAX_BINS]),
                                               ", and %d more" % more if more > 0 else ""))
        return "\n".join(text or ["No bin was gained or lost"])


def _by_covergroup(bins: List[str], covergroups: Set[str]) -> Dict[str, List[str]]:
    """Full names of bins, as ``coverpoint.bin`` under their covergroup's name."""
    ret: Dict[str, List[str]] = {}
    for name in bins:
        # The longest name that fits: one covergroup's name may start another's
        end = name.rfind(".")
        while end > 0 and name[:end] not in covergroups:
            end = name.rfind(".", 0, end)
        ret.setdefault(name[:max(end, 0)], []).append(name[end + 1:])
    return ret


class TestplanView(ListView):
    """The verdict on each testpoint of the plan, with its reason."""

    # Room for the totals, and for a long reason and the gate below the rows
    DEFAULT_CSS = """
    TestplanView > .summary { height: auto; max-height: 25%; }
    TestplanView > .detail { max-height: 25%; }
    """
    BINDINGS = bindings("testplan")

    title = "Testplan"
    query_name = "closure"
    list_name = "testpoints"
    hints = "testplan"
    detail_keep = "start"
    columns = (Column("Stage"), Column("State"), Column("Testpoint"), Column("Reason"))
    #: States that read badly as they are in the JSON
    STATES = {"must_fail": "must-fail", "na": "N/A"}
    MAX_NAME = 24  # cells in the list, so that the reason is seen; the pane has all of it

    def __init__(self, data: Database, **kwargs):
        super().__init__(data, **kwargs)
        self.state: Optional[str] = None  # only rows in this state
        self.stage: Optional[str] = None  # only rows of this stage; "": those without one

    def arguments(self):
        return {**super().arguments(), "states": (self.state,) if self.state else ()}

    def command(self) -> str:
        text = super().command()
        # Its --stage is for the gate, which looks at the stages before it too
        return text if self.stage is None else text + "  # all stages"

    def load(self):
        if self.data.plan is not None:
            super().load()
            return
        self.load_nothing(
            "No testplan to check",
            "To see which testpoints are closed, start the viewer with --testplan PLAN, or "
            "store the plan in the database with: covsight testplan import")

    def items_of(self, result):
        rows = super().items_of(result)
        return rows if self.stage is None else [t for t in rows if t["stage"] == self.stage]

    def state_name(self, state: str) -> str:
        return self.STATES.get(state, state.replace("_", " "))

    def cells(self, t):
        name = clean(self.name_of(t))
        return (t["stage"] or "-", self.state_name(t["status"]),
                fit(name, self.MAX_NAME) if len(name) > self.MAX_NAME else name, t["reason"])

    def name_of(self, t) -> str:
        return str(t["name"])

    def summary(self, result) -> str:
        states, score = result["by_state"], result["score"]
        self.gates = result["gates"]
        total = sum(states.values())
        if not total:
            self.empty = "Nothing is checked: is this file a testplan?"
            return "This testplan has no testpoints"
        self.empty = "No testpoint matches the filter"
        only = [self.state_name(self.state)] if self.state else []
        if self.stage is not None:
            only.append("stage " + self.stage if self.stage else "without a stage")
        if self.match is not None:
            only.append("name " + self.match)
        text = ["Filter shows %d: %s" % (len(self.items), ", ".join(only))] if only else []
        # Each state by its name: "closed" alone would hide those without coverage
        text.append("%s: %s" % (_count(total, "testpoint"), ", ".join(
            "%d %s" % (n, self.state_name(s)) for s, n in states.items())))
        if score["total"]:
            text.append("%d of %d bins hit, %.1f%%" % (
                score["hit"], score["total"], score["percent"]))
            if score["waived"] or score["infeasible"]:
                text.append(adjusted_score(score))
        return "\n".join(text)

    def detail(self, t) -> str:
        text = [self.state_name(t["status"]) + ": " + t["reason"]]
        if t["stage"] in self.gates:
            text.append(self.gates[t["stage"]]["message"])
        return "\n".join(text)

    def _show_detail(self):
        super()._show_detail()
        if self.selected is None:  # it may be the state or the stage that leaves none
            self.query_one(".detail", Folded).update(self.empty)
        elif len(self.name_of(self.selected)) <= self.MAX_NAME:
            # The list shows it whole; again it would only take a row from the list
            self.query_one(".name").display = False

    def on_row_table_opened(self):
        self.action_open()

    def action_open(self):
        if self.selected is not None:
            self.open_testpoint(self.selected)

    def open_testpoint(self, t):
        self.app.push_screen(TestpointScreen(
            self.data, t, self.state_name(t["status"]),
            self.data.query(self.query_name)["waivers"]))

    def action_gates(self):
        if self.data.plan is not None:
            self.app.push_screen(GatesScreen(self, self.data.query(self.query_name)))

    def select(self, t):
        """Move to the testpoint ``t``. Filters that hide it are removed."""
        if t not in self.items:
            self.state = self.stage = self.match = None
            box = self.query_one(FilterInput)
            with box.prevent(Input.Changed):  # it would load again, and lose the row
                box.value = ""
            box.display = False
            self.load()
        self.table.move_to(self.items.index(t))

    def action_next_state(self):
        if self.data.plan is not None:
            self.state = _next(self.state, self.data.query(self.query_name)["by_state"])
            self.load()

    def action_next_stage(self):
        if self.data.plan is not None:
            result = self.data.query(self.query_name)
            stages = dict.fromkeys(t["stage"] for t in result[self.list_name])
            order = [*result["gates"], *stages]  # the gates are in the order of the stages
            self.stage = _next(self.stage, sorted(stages, key=order.index))
            self.load()

    def action_clear_filter(self):
        changed = self.state is not None or self.stage is not None
        self.state = self.stage = None
        super().action_clear_filter()
        if changed:
            self.load()


def _next(value: Optional[str], values: Iterable[str]) -> Optional[str]:
    """The one after ``value``; None stands before the first and after the last."""
    ring = [None, *values]
    return ring[(ring.index(value) + 1) % len(ring)]


#: In key order. The number keys are in the key table.
VIEWS = {"dashboard": DashboardView, "hierarchy": HierarchyView, "gaps": GapsView, "tests": TestsView,
         "bins": BinsView, "growth": GrowthView, "diff": DiffView,
         "testplan": TestplanView}
FIRST_VIEW = "dashboard"


class MainScreen(Screen):
    CSS = """
    MainScreen > ContentSwitcher { height: 1fr; }
    """

    def __init__(self, data: Database):
        super().__init__()
        self.data = data

    def compose(self) -> ComposeResult:
        yield Title()
        with ContentSwitcher(initial=FIRST_VIEW):
            for name, cls in VIEWS.items():
                yield cls(self.data, id=name)
        yield Hints("")

    def on_mount(self):
        self.show_view(FIRST_VIEW)

    @property
    def view(self) -> View:
        return self.query_one(ContentSwitcher).visible_content

    def show_view(self, name: str):
        self.query_one(ContentSwitcher).current = name
        self.query_one(Title).show("%s: %s" % (self.view.title, self.data.name), name)
        self.view.activate()


class SourceScreen(Screen):
    """The file a bin is declared in, at that line."""

    BINDINGS = [b for b in bindings("source") if not hasattr(RowTable, "action_" + b.action)]
    CSS = """
    SourceScreen > .title { max-height: 50%; background: $panel; text-style: bold; }
    SourceScreen > .where { max-height: 4; }
    """

    def __init__(self, data: Database, name: str, places: List[Place]):
        super().__init__()
        self.data = data
        self.bin = name
        self.places = places
        self.index = 0

    def compose(self) -> ComposeResult:
        yield Folded(clean(self.bin), classes="title", keep="end")
        yield Folded(classes="where", keep="end")
        yield RowTable([Column("Line", right=True), Column("Source")], place="source")
        yield Hints("source")

    def on_mount(self):
        self.query_one(RowTable).focus()
        self.show_place()

    def show_place(self):
        table, where = self.query_one(RowTable), self.query_one(".where", Folded)
        if not self.places:
            where.update("The database does not record where this bin is declared.")
            return
        place = self.places[self.index]
        text = "%s:%d" % place
        if len(self.places) > 1:
            text += " (place %d of %d)" % (self.index + 1, len(self.places))
        lines = self.data.source_lines(place)
        if lines is None:
            text += "\nThis file is not here. Give its folder with --source-root."
        elif place.line > len(lines):
            text += "\nThis file has only %d lines; it may have changed." % len(lines)
        where.update(text)
        table.set_rows([(str(n), line.expandtabs(4)) for n, line in enumerate(lines or (), 1)],
                       cursor=place.line - 1, lead=True)

    def action_next_place(self):
        if self.places:
            self.index = (self.index + 1) % len(self.places)
            self.show_place()

    def action_close(self):
        self.app.pop_screen()


class TestpointScreen(Screen):
    """What a testpoint's verdict comes from: its tests, its bins and what is put off."""

    BINDINGS = bindings("testpoint")
    # Shares of the height, so that a small screen has room for some rows too
    VERTICAL_BREAKPOINTS = [(0, "-short"), (24, "-tall")]
    CSS = """
    TestpointScreen > .title { max-height: 10%; background: $panel; text-style: bold; }
    TestpointScreen > .reason { max-height: 20%; }
    TestpointScreen > .counts { max-height: 15%; }
    TestpointScreen > .detail { max-height: 40%; border-top: solid $primary; }
    TestpointScreen > .name { max-height: 10%; }
    TestpointScreen.-short > .counts { max-height: 8%; }
    TestpointScreen.-short > .detail { max-height: 25%; }
    """
    COLUMNS = (Column("Kind"), Column("State"), Column("Hits", right=True),
               Column("Goal", right=True), Column("Name", keep="end"))
    #: Kind -> what one is called in the counts
    KINDS = {"error": "error", "test": "test", "must-fail": "must-fail test", "bin": "bin",
             "deferred": "deferred coverage item"}
    MOST_RUNS = 5  # in the pane, as in the Bins view

    def __init__(self, data: Database, testpoint: Dict[str, Any], state: str,
                 waivers: List[Dict[str, Any]]):
        super().__init__()
        self.data = data
        self.testpoint = testpoint
        self.state = state
        self.waivers = waivers
        self.items = self.items_of(testpoint)

    @staticmethod
    def items_of(t) -> List[Dict[str, Any]]:
        """Everything the verdict looks at, each with its "kind": first what keeps the
        testpoint open, then the exceptions, then what is as it should be."""
        items = [{"kind": "error", "status": "error", "name": e, "rank": 0} for e in t["errors"]]
        for test in t["tests"]:
            if test["must_fail"]:
                rank = 1 if test["status"] == "failed" else 0
            else:
                rank = 2 if test["status"] == "passed" else 0
            items.append({**test, "kind": "must-fail" if test["must_fail"] else "test",
                          "rank": rank})
        items += [{**b, "kind": "bin", "rank": {"unhit": 0, "hit": 2}.get(b["status"], 1)}
                  for b in t["bins"]]
        items += [{"kind": "deferred", "status": "deferred", "name": n, "why": why, "rank": 1}
                  for n, why in t["deferred_coverage"].items()]
        return sorted(items, key=lambda i: i["rank"])

    def compose(self) -> ComposeResult:
        t = self.testpoint
        facts = ["stage " + t["stage"]] if t["stage"] else []
        facts += ["priority " + t["priority"]] if t["priority"] else []
        yield Folded(clean(" ".join([t["name"]] + (["(%s)" % ", ".join(facts)] if facts else []))),
                     classes="title")
        yield Folded("%s: %s" % (self.state, t["reason"]), classes="reason")
        yield Folded(self.counts(), classes="counts")
        yield RowTable(self.COLUMNS)
        yield Folded(classes="detail")
        yield Folded(classes="name", keep="end")
        yield Hints("testpoint")

    def on_mount(self):
        table = self.query_one(RowTable)
        table.set_rows([self.cells(i) for i in self.items])
        table.focus()
        self.on_row_table_moved()

    def cells(self, i):
        is_bin = i["kind"] == "bin"
        return (i["kind"], i["status"].replace("_", " "), str(i["count"]) if is_bin else "",
                str(i["at_least"]) if is_bin else "", i["name"])

    def counts(self) -> str:
        """How many of each kind there are, in each state."""
        text = []
        for kind, one in self.KINDS.items():
            states = [i["status"].replace("_", " ") for i in self.items if i["kind"] == kind]
            if not states:
                continue
            line = _count(len(states), one)
            if kind not in ("error", "deferred"):
                line += ": " + ", ".join(
                    "%d %s" % (states.count(s), s) for s in dict.fromkeys(states))
            stale = sum(bool(i.get("stale")) for i in self.items) if kind == "bin" else 0
            text.append(line + (", %d with a stale waiver" % stale if stale else ""))
        return "; ".join(text) or "No test and no bin was checked"

    @property
    def selected(self) -> Optional[Dict[str, Any]]:
        return self.items[self.query_one(RowTable).cursor] if self.items else None

    def on_row_table_moved(self):
        i = self.selected
        if i is None:
            text = ("The plan says that this testpoint does not apply"
                    if self.testpoint["status"] == "na" else
                    "The plan names no test and no coverage for this testpoint")
        else:
            text = {"error": self._error, "bin": self._bin,
                    "deferred": self._deferred}.get(i["kind"], self._test)(i)
        self.query_one(".detail", Folded).update(text)
        name = self.query_one(".name", Folded)
        name.update(clean(i.get("path", i["name"])) if i and i["kind"] != "error" else "")
        name.display = bool(name.text)

    def _error(self, i) -> str:
        return i["name"]

    def _deferred(self, i) -> str:
        return "Deferred, so it was not checked: " + (i["why"] or "no reason given")

    def _test(self, i) -> str:
        if i["status"] == "not_run":
            return "No run of this test is in the database"
        text = "%s passed, %d failed" % (_count(i["passed"], "run"), i["failed"])
        if i["must_fail"]:
            text += ("; it must fail, and did" if i["status"] == "failed" else
                     "; it must fail, but passed")
        if i["runs"] != [i["name"]]:
            more = len(i["runs"]) - self.MOST_RUNS
            text += "\nRuns: " + ", ".join(i["runs"][:self.MOST_RUNS])
            text += " and %d more" % more if more > 0 else ""
        return text

    def _bin(self, i) -> str:
        text = []
        if i["waiver"]:
            if i["stale"]:
                text.append("Waiver %s is stale: the bin is hit, although it covers it"
                            % i["waiver"])
            else:
                text.append("%s by %s: %s" % (
                    i["status"].capitalize(), i["waiver"], self._rationale(i)))
        elif i["status"] == "unhit":
            text.append("Not hit often enough, and no waiver covers it")
        else:
            text.append("Hit often enough")
        row = self._row_in_bins(i)
        if row is None:
            text.append("It is not in the Bins view, which has the bins of covergroups only")
        elif row["count"] != i["count"]:
            text.append("Bins shows %d hits; those of failing runs do not count here"
                        % row["count"])
        return "\n".join(text)

    def _rationale(self, i) -> str:
        """Why the waiver was given. Two waivers may have one id."""
        same = [w for w in self.waivers if w["id"] == i["waiver"]]
        same = [w for w in same if i["name"] in w["bins"]] or same
        return " ".join(same[0]["rationale"].split() if same else ()) or "no reason given"

    def _row_in_bins(self, i) -> Optional[Dict[str, Any]]:
        """The same bin in the Bins view, which names it by the end of its path."""
        rows, name = self.data.bins_by_name(), i["path"]
        while name not in rows and "." in name:
            name = name.split(".", 1)[1]
        return rows.get(name)

    def on_row_table_opened(self):
        self.action_go()

    def action_go(self):
        i = self.selected
        if i is None:
            return
        if i["kind"] == "bin":
            row = self._row_in_bins(i)
            if row is not None:
                view = self.app.main.query_one(BinsView)
                name = view.name_of(row)
                view.show_item(i["name"] if i["name"] in name else name, name)
        elif i.get("runs"):
            # The plan's name of several runs is the start of theirs, or has a * for the rest
            view = self.app.main.query_one(TestsView)
            view.show_item(i["runs"][0] if len(i["runs"]) == 1 else i["name"], i["runs"][0])

    def action_close(self):
        self.app.pop_screen()


class GatesScreen(Screen):
    """The gate of each stage, with every testpoint that blocks it or is an exception."""

    BINDINGS = bindings("gates")
    VERTICAL_BREAKPOINTS = [(0, "-short"), (24, "-tall")]
    CSS = """
    GatesScreen > .title { max-height: 10%; background: $panel; text-style: bold; }
    GatesScreen > .totals { max-height: 25%; }
    GatesScreen > .detail { max-height: 30%; border-top: solid $primary; }
    GatesScreen.-short > .totals { max-height: 17%; }
    GatesScreen.-short > .detail { max-height: 34%; }
    """
    COLUMNS = (Column("Gate"), Column("State"), Column("Testpoint"), Column("Reason"))
    #: List in a gate's JSON -> what being in it means for the gate
    GROUPS = {"blocking": "It blocks the gate of stage %s",
              "deferred": "It was put off, so it does not block the gate of stage %s",
              "must_fail": "Its test must fail, and did, so it does not block the gate of stage %s"}

    def __init__(self, plan: TestplanView, result: Dict[str, Any]):
        super().__init__()
        self.plan = plan
        self.result = result
        self.items = self.items_of(result)

    @classmethod
    def items_of(cls, result) -> List[Dict[str, Any]]:
        """Each gate, then the testpoints in its lists: {"gate", "group", "testpoint"}.
        The item of the gate itself has neither group nor testpoint."""
        items, stages = [], []
        for stage, gate in result["gates"].items():
            stages.append(stage)
            items.append({"gate": gate, "group": None, "testpoint": None})
            for group in cls.GROUPS:
                # The gate has only names, and nothing keeps a plan from using one twice
                rows: Dict[str, List[Dict[str, Any]]] = {}
                for t in result["testpoints"]:
                    if t["stage"] in stages and group == (
                            t["status"] if t["status"] in cls.GROUPS else "blocking"
                            if t["status"] not in ("closed", "tests_only", "na") else None):
                        rows.setdefault(t["name"], []).append(t)
                items += [{"gate": gate, "group": group, "testpoint": rows[name].pop(0)}
                          for name in gate[group]]
        return items

    def compose(self) -> ComposeResult:
        yield Folded("Stage gates: " + clean(self.plan.data.name), classes="title")
        yield Folded(self.totals(), classes="totals")
        yield RowTable(self.COLUMNS)
        yield Folded(classes="detail")
        yield Hints("gates")

    def on_mount(self):
        table = self.query_one(RowTable)
        table.set_rows([self.cells(i) for i in self.items])
        table.focus()
        self.on_row_table_moved()

    def cells(self, i):
        gate, t = i["gate"], i["testpoint"]
        if t is None:
            return gate["stage"], self.verdict(gate), "", self.counts(gate)
        name = clean(self.plan.name_of(t))
        return (gate["stage"], self.plan.state_name(t["status"]),
                fit(name, self.plan.MAX_NAME) if len(name) > self.plan.MAX_NAME else name,
                t["reason"])

    @staticmethod
    def verdict(gate) -> str:
        return "PASSED" if gate["passed"] else "BLOCKED"

    @staticmethod
    def counts(gate) -> str:
        text = "%d of %s blocking" % (len(gate["blocking"]), _count(gate["covered"], "row"))
        # A narrow screen cuts the end: the deferred and must-fail rows are listed below
        for n, what in ((gate["not_covered"], "not covered"), (len(gate["deferred"]), "deferred"),
                        (len(gate["must_fail"]), "must-fail")):
            text += ", %d %s" % (n, what) if n else ""
        return text

    def totals(self) -> str:
        gates, rows = self.result["gates"], self.result["testpoints"]
        text = []
        if gates:
            text.append("%d of %s passed" % (
                sum(g["passed"] for g in gates.values()), _count(len(gates), "gate")))
            # No gate lists these, so a passed one would hide them
            for n, what in ((sum(not t["stage"] for t in rows), "without a stage: in no gate"),
                            (sum(t["status"] == "na" for t in rows),
                             "marked as not applicable: not checked")):
                if n:
                    text.append("%s %s" % (_count(n, "testpoint"), what))
        else:
            text.append("No gate was checked")
        return "\n".join(text + ["Note: " + n for n in self.result["notes"]])

    @property
    def selected(self) -> Optional[Dict[str, Any]]:
        return self.items[self.query_one(RowTable).cursor] if self.items else None

    def on_row_table_moved(self):
        i = self.selected
        if i is None:
            text = ("No testpoint of this plan has a stage" if self.result["testpoints"] else
                    "This testplan has no testpoints")
        elif i["testpoint"] is None:
            text = i["gate"]["message"]
            if i is not self.items[0]:
                text += "\nIt covers the stages before it too"
        else:
            t = i["testpoint"]
            text = "%s, %s: %s\n%s" % (
                clean(self.plan.name_of(t)), self.plan.state_name(t["status"]), t["reason"],
                self.GROUPS[i["group"]] % i["gate"]["stage"])
        self.query_one(".detail", Folded).update(text)

    def on_row_table_opened(self):
        self.action_open()

    def action_open(self):
        i = self.selected
        if i is not None and i["testpoint"] is not None:
            self.plan.select(i["testpoint"])  # so that key 8 comes back to it
            self.plan.open_testpoint(i["testpoint"])

    def action_close(self):
        self.app.pop_screen()


class HelpScreen(Screen):
    BINDINGS = bindings("help")
    CSS = "HelpScreen > .title { height: 1; background: $panel; text-style: bold; }"

    def compose(self) -> ComposeResult:
        yield Static(" Keys", classes="title")
        with VerticalScroll(can_focus=False):
            yield Static(self.text(), markup=False)
        yield Hints("help")

    @staticmethod
    def text() -> Text:
        text = Text()
        for title, keys in help_sections():
            text.append(title + "\n", "bold")
            for names, what in keys:
                text.append("  %-10s %s\n" % (names, what))
        return text

    def action_scroll_down(self):
        self.query_one(VerticalScroll).scroll_down(animate=False)

    def action_scroll_up(self):
        self.query_one(VerticalScroll).scroll_up(animate=False)

    def action_close(self):
        self.app.pop_screen()


class ViewApp(App):
    ENABLE_COMMAND_PALETTE = False
    BINDINGS = ([b for b in bindings("everywhere") if b.key != "ctrl+c"]
                + [b for b in bindings("everywhere", priority=True) if b.key == "ctrl+c"])

    def __init__(self, data: Database):
        super().__init__()
        self.data = data
        self.animation_level = "none"  # smoother over SSH, and tests need not wait

    def on_mount(self):
        self.main = MainScreen(self.data)
        self.push_screen(self.main)

    def action_force_quit(self):
        self.exit()

    def action_view(self, name: str):
        while self.screen is not self.main:
            self.pop_screen()
        self.main.show_view(name)

    def action_help(self):
        if not isinstance(self.screen, HelpScreen):
            self.push_screen(HelpScreen())


def screen_text(app: App) -> str:
    """What is on the screen, one line per terminal line."""
    # Textual has no public way to get plain text; the tests would notice a change.
    strips = app.screen._compositor.render_strips()
    return "".join(s.text.rstrip() + "\n" for s in strips)
