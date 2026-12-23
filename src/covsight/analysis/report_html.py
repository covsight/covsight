"""HTML report format plugin: one file that needs no network and no JavaScript."""
import html
import os
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Dict, Iterable, List, Optional, Sequence

from covsight.analysis import queries, words
from covsight.cli.waivers import adjusted_score
from covsight.core.api import UCIS
from covsight.core.ext import FormatDescRpt, FormatIfRpt, FormatRptOutFlags

# Colour only repeats what a word says
_CSS = """
:root { color-scheme: light dark; --fg: #1c1e21; --bg: #ffffff; --soft: #f2f4f7;
  --line: #ccd1d9; --dim: #555c66; --good: #14692f; --bad: #b3141d; --except: #7d4e00; }
@media (prefers-color-scheme: dark) { :root { --fg: #e4e7eb; --bg: #15181c;
  --soft: #21262d; --line: #3c444f; --dim: #a5adb8; --good: #6fd08c; --bad: #ff8d8d;
  --except: #e8b75a; } }
body { font: 15px/1.45 system-ui, sans-serif; color: var(--fg); background: var(--bg);
  max-width: 75rem; margin: 0 auto; padding: 1rem; }
h1 { font-size: 1.5rem; margin: 0; } h2 { font-size: 1.2rem; margin: 2rem 0 .5rem; }
h3 { font-size: 1rem; margin: 1.2rem 0 .3rem; }
h1, td, p, li { overflow-wrap: anywhere; }
p { margin: .3rem 0; } nav a { margin-right: 1rem; } a { color: inherit; }
.dim { color: var(--dim); }
table { border-collapse: collapse; width: 100%; margin: .5rem 0; }
th, td { text-align: left; vertical-align: top; padding: .25rem .6rem;
  border-bottom: 1px solid var(--line); }
th { background: var(--soft); }
td.n, th.n { text-align: right; width: 9%; } td.w { white-space: nowrap; width: 9%; }
td.stage { width: 7%; min-width: 2.5rem; } td.name { width: 18%; min-width: 6rem; }
.good, .bad, .except { font-weight: 600; }
.good { color: var(--good); } .bad { color: var(--bad); } .except { color: var(--except); }
"""

#: Colour of a testpoint's state; those not here are not closed, and block a gate
_COLOURS = {"closed": "good", "tests_only": "good", "deferred": "except",
            "must_fail": "except", "na": "except"}

#: List in a gate's JSON -> its heading
_GROUPS = {"blocking": "Blocking the gate",
           "deferred": "Deferred: put off, so not blocking, but not done",
           "must_fail": "Must-fail: the test must fail, and did, so not blocking"}


def _text(value) -> str:
    """``value`` as HTML text, also fit for an attribute.

    Characters that cannot be seen, or that turn the text around, are replaced.
    """
    return html.escape("".join(
        c if c.isprintable() or c in "\n\t" else "\N{REPLACEMENT CHARACTER}"
        for c in str(value)), quote=True)


def _paragraphs(lines: Iterable[str], css: str = "") -> List[str]:
    return ["<p%s>%s</p>" % (css and ' class="%s"' % css, _text(line)) for line in lines]


def _cell(value, css: str = "", tag: str = "td") -> str:
    return "<%s%s>%s</%s>" % (tag, css and ' class="%s"' % css, _text(value), tag)


def _table(heads: Sequence[str], rows: Iterable[Sequence[str]]) -> List[str]:
    """``heads`` and ``rows`` are cells: HTML from ``_cell``."""
    return ["<table>", "<thead><tr>%s</tr></thead>" % "".join(heads), "<tbody>",
            *("<tr>%s</tr>" % "".join(r) for r in rows), "</tbody>", "</table>"]


def _head(*names: str) -> List[str]:
    return [_cell(n, tag="th") for n in names]


def _state(testpoint) -> str:
    return _cell(words.state_name(testpoint["status"]),
                 "w " + _COLOURS.get(testpoint["status"], "bad"))


def _summary(summary, closure: Optional[Dict[str, Any]]) -> List[str]:
    out = ['<h2 id="summary">Summary</h2>']
    tests = words.count(summary["tests"]["total_tests"], "test")
    out += _paragraphs([words.overall(summary) + "; " + tests])
    score = summary["score"]
    if score["total"]:
        out += _paragraphs(["Score for closure: %d of %d bins hit, %.1f%%" % (
            score["hit"], score["total"], score["percent"])])
        if score["waived"] or score["infeasible"]:
            out += _paragraphs(["Adjusted score: " + adjusted_score(score)])
    if closure is None:
        out += _paragraphs(["No testplan was given, so no testpoint and no gate was checked"])
    elif not closure["by_state"]:
        out += _paragraphs(["This testplan has no testpoints: nothing was checked"])
    else:
        out += _paragraphs([words.testpoint_states(closure)])
    notes = dict.fromkeys(summary["notes"] + (closure["notes"] if closure else []))
    out += _paragraphs("Note: " + n for n in notes)
    rows = words.coverage_rows(summary)
    if rows:
        out += _table(
            [_cell("Kind", tag="th"), _cell("Coverage", "n", "th"), _cell("Meaning", tag="th")],
            [(_cell(r["name"].strip(), "name"), _cell("%.2f%%" % r["coverage"], "n"),
              _cell(r["meaning"])) for r in rows])
    return out


def _gates(closure) -> List[str]:
    out = ['<h2 id="gates">Stage gates</h2>', *_paragraphs(words.gates_summary(closure))]
    rows = words.gate_rows(closure)
    gates = [r["gate"] for r in rows if r["group"] is None]
    if gates:
        out += _table(_head("Stage", "Gate", "Testpoints"), [
            (_cell(g["stage"], "stage"),
             _cell(words.gate_verdict(g), "w " + ("good" if g["passed"] else "bad")),
             _cell(words.gate_counts(g))) for g in gates])
    for r in rows:
        if r["group"] is None:
            for group, meaning in _GROUPS.items():
                # The same gate, not one like it: nothing else tells two apart
                listed = [i["testpoint"] for i in rows
                          if i["gate"] is r["gate"] and i["group"] == group]
                if listed:
                    out.append("<h3>%s</h3>" % _text(
                        "Stage %s: %s" % (r["gate"]["stage"], meaning)))
                    out += _testpoints(listed)
    return out


def _testpoints(testpoints) -> List[str]:
    return _table(_head("Stage", "State", "Testpoint", "Reason"), [
        (_cell(t["stage"] or "-", "stage"), _state(t), _cell(t["name"], "name"), _cell(t["reason"]))
        for t in testpoints])


def _version() -> str:
    try:
        return "covsight " + version("covsight")
    except PackageNotFoundError:
        return "covsight"


def render(db, path: str, plan=None, plan_path: str = "", waivers=None,
           waivers_path: str = "") -> str:
    """The report on ``db`` as one HTML page.

    ``plan``: a testplan, or None. ``waivers``: None for those stored in the database.
    Of the paths only the file names are shown, as the report is made to be sent on.
    """
    summary = queries.summary(db, waivers=waivers)
    closure = None if plan is None else queries.closure(db, plan, waivers=waivers)
    name = os.path.basename(path) or path
    sources = ["Database: " + name]
    if plan is not None:
        sources.append("Testplan: " + (os.path.basename(plan_path) or "stored in the database"))
    if waivers is not None:
        sources.append("Waivers: " + os.path.basename(waivers_path))
    elif summary["waivers"]:
        sources.append("Waivers: stored in the database")
    sources.append("Made by %s on %s" % (
        _version(), datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")))

    sections = [("summary", "Summary", _summary(summary, closure))]
    if closure is not None:
        sections += [
            ("gates", "Stage gates", _gates(closure)),
            ("testpoints", "Testpoints", ['<h2 id="testpoints">Testpoints</h2>'] + (
                _testpoints(closure["testpoints"]) if closure["testpoints"]
                else _paragraphs(["This testplan has no testpoints"])))]
    title = "Coverage report: " + name
    return "\n".join([
        "<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s</title>" % _text(title), "<style>%s</style>" % _CSS, "</head>", "<body>",
        "<header>", "<h1>%s</h1>" % _text(title), *_paragraphs(sources, "dim"), "</header>",
        "<nav>%s</nav>" % " ".join('<a href="#%s">%s</a>' % s[:2] for s in sections),
        "<main>", *(line for s in sections for line in s[2]), "</main>",
        "</body>", "</html>", ""])


class HtmlReportPlugin(FormatIfRpt):
    @staticmethod
    def describe() -> FormatDescRpt:
        return FormatDescRpt(
            fmt_if=HtmlReportPlugin(),
            name="html",
            out_flags=FormatRptOutFlags.Stream,
            description="Produces one HTML file with the coverage and the testplan's closure",
        )

    def report(self, db: UCIS, out, args):
        page = render(db, args.db, args.plan, args.testplan or "", args.waiver_set,
                      args.waivers or "")
        if (out.encoding or "").lower().replace("-", "") != "utf8":
            # A terminal or pipe in another encoding: ASCII is the same in all of them
            page = page.encode("ascii", "xmlcharrefreplace").decode("ascii")
        out.write(page)
