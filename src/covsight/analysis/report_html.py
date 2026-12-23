"""HTML report format plugin: one file that needs no network and no JavaScript."""
import html
import os
from datetime import datetime, timezone
from importlib.metadata import PackageNotFoundError, version
from typing import Any, Dict, Iterable, List, Optional, Sequence

from covsight.analysis import queries, words
from covsight.cli.show.text_table import bin_name, run_status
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
td.n, th.n { text-align: right; white-space: nowrap; width: 9%; } td.w { white-space: nowrap; width: 9%; }
td.stage { width: 7%; min-width: 2.5rem; } td.name { width: 18%; min-width: 6rem; }
td.id, td.state { width: 11%; } td.state { min-width: 4.5rem; } td.why { width: 24%; } td.bins { width: 36%; }
td.seed { width: 18%; } td.date { width: 24%; }
.good, .bad, .except { font-weight: 600; }
.good { color: var(--good); } .bad { color: var(--bad); } .except { color: var(--except); }
@media print {
  :root { color-scheme: light; --fg: #000000; --bg: #ffffff; --soft: #f2f4f7;
    --line: #b5bac2; --dim: #444a52; --good: #14692f; --bad: #b3141d; --except: #7d4e00; }
  @page { margin: 1.5cm; }
  body { font-size: 9.5pt; max-width: none; padding: 0; }
  nav { display: none; }
  thead { display: table-header-group; }
  tr { break-inside: avoid; }
  h2, h3 { break-after: avoid; }
}
"""

#: Only in a page with a comparison: one without it stays as it was
_PAIR_CSS = """
table.pairs td.n, table.pairs th.n { width: 5%; white-space: normal; padding: .25rem .4rem; }
td.kind { width: 14%; } td.about { width: 38%; }
"""

#: Column of the pairs -> field of a row; the covergroup comes first
_PAIR_COUNTS = (("Paired", "paired"), ("Hit in A", "hit_a"), ("Hit in B", "hit_b"),
                ("Both", "both"), ("Only A", "only_a"), ("Only B", "only_b"),
                ("Neither", "neither"), ("Infeasible", "infeasible"),
                ("Unpaired A", "unpaired_a"), ("Unpaired B", "unpaired_b"))

#: The lists of bins in their order: what needs a look comes first
_PAIR_STATES = ("only_a", "only_b", "neither", "infeasible", "unpaired_a", "unpaired_b", "both")

#: Colour of a testpoint's state; those not here are not closed, and block a gate
_COLOURS = {"closed": "good", "tests_only": "good", "deferred": "except",
            "must_fail": "except", "na": "except"}

#: What a waiver did -> what that means; "applied" needs no words
_WAIVER_USES = {"stale": "stale: its bins are hit, so it can go",
                "unmatched": "unmatched: there is no such bin",
                "expired": "expired: not applied", "revoked": "revoked: not applied"}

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


def _lines_cell(lines: Iterable[str], css: str) -> str:
    return '<td class="%s">%s</td>' % (css, "<br>".join(_text(line) for line in lines))


def _table(heads: Sequence[str], rows: Iterable[Sequence[str]], css: str = "") -> List[str]:
    """``heads`` and ``rows`` are cells: HTML from ``_cell``."""
    return ["<table%s>" % (css and ' class="%s"' % css), "<thead><tr>%s</tr></thead>" % "".join(heads), "<tbody>",
            *("<tr>%s</tr>" % "".join(r) for r in rows), "</tbody>", "</table>"]


def _head(*names: str) -> List[str]:
    return [_cell(n, tag="th") for n in names]


def _state(testpoint) -> str:
    return _cell(words.state_name(testpoint["status"]),
                 "w " + _COLOURS.get(testpoint["status"], "bad"))


def _summary(summary, closure: Optional[Dict[str, Any]]) -> List[str]:
    out = ['<h2 id="summary">Summary</h2>']
    tests = words.count(summary["tests"]["total_tests"], "test")
    if summary["tests"]["skipped"]:
        tests += " (%s)" % words.test_counts(summary["tests"])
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


def _gaps(bins, summary) -> List[str]:
    """The bins that closure takes for not hit. The gaps query leaves out those
    covered only by failing runs, so this takes the rows of the bins query."""
    out = ['<h2 id="gaps">Gaps</h2>']
    gaps = [b for b in bins["bins"] if b["status"] == "unhit"]
    if gaps:
        out += _paragraphs(["%s not hit often enough" % words.count(len(gaps), "covergroup bin")])
        out += _table(
            [_cell("Hits", "n", "th"), *_head("Bin", "Reason")],
            [(_cell("%d of %d" % (b["count"], b["at_least"]), "n"), _cell(bin_name(b)),
              _cell(b["reason"], "why")) for b in gaps])
    elif bins["bins"]:
        out += _paragraphs(["No covergroup bin is left to hit"])
    else:
        out += _paragraphs(["This database has no covergroup bins"])
    others = [what for key, what in (("code", "code coverage"),
                                     ("cover_directives", "cover directives"))
              if key in summary["coverage_by_type"]]
    if others:
        out += _paragraphs(["Gaps in %s are not listed here" % " and ".join(others)])
    return out


def _waived(bins) -> List[str]:
    """Every waiver with its reason, also one that did nothing, and the excluded bins."""
    out = ['<h2 id="waived">Waived bins</h2>']
    waivers = bins["waivers"]
    excluded = [b for b in bins["bins"] if b["status"] == "excluded"]
    if waivers:
        out += _table(_head("Waiver", "State", "Reason", "Bins"), [
            (_cell(w["id"], "id"),
             _cell("%s, %s" % (w["kind"], _WAIVER_USES.get(w["status"], w["status"])),
                   "state" + (" except" if w["status"] == "applied" else "")),
             _cell(" ".join(w["rationale"].split()) or "no reason given"),
             _lines_cell(w["bins"] + ["%s (hit without the waiver)" % b
                                      for b in w["stale_bins"]] or ["none"], "bins"))
            for w in waivers])
    else:
        out += _paragraphs(["There are no waivers"])
    if excluded:
        out += _paragraphs(["%s excluded in the database, and not in the score" % (
            words.count(len(excluded), "bin"))])
        out += _table(_head("Excluded bin"), [(_cell(bin_name(b)),) for b in excluded])
    return out


def _run_colour(test) -> str:
    return "good" if test["passed"] else "except" if test["skipped"] else "bad"


def _runs(tests) -> List[str]:
    out = ['<h2 id="runs">Runs</h2>']
    total = tests["summary"]
    if not tests["tests"]:
        return out + _paragraphs(["No run is recorded in this database"])
    first = ", listed first" if total["failed"] else ""
    if total["skipped"]:
        first = "; %sskipped ones%s" % (
            ("failed ones first, then ", "") if total["failed"] else ("", " first"))
    out += _paragraphs(["%s: %s%s" % (
        words.count(total["total_tests"], "run"), words.test_counts(total), first)])
    return out + _table(_head("Status", "Run", "Seed", "Date"), [
        (_cell(run_status(t), "w " + _run_colour(t)),
         _cell(t["name"]), _cell(t.get("seed", "-"), "seed"),
         _cell(words.date_text(t.get("date")), "date"))
        for t in sorted(tests["tests"], key=lambda t: (t["passed"], t["skipped"]))])


def _pairs(pairs) -> List[str]:
    """What A and B each hit. Contradictions come first, then what is not compared."""
    out = ['<h2 id="pairs">Comparison of two regressions</h2>']
    space = pairs.get("pss_space")
    if space and space["contradictions"]:
        found = space["contradictions"]
        out += _paragraphs(["CONTRADICTIONS (%d): hit, but impossible according to %s" % (
            len(found), space["file"])], "bad")
        out += _table(_head("Contradiction", "Reason"), [
            (_cell(words.pair_bin(b)), _cell(b["reason"], "about")) for b in found])
    left_out = words.pairs_left_out(pairs, "below")
    out += _paragraphs(["Not compared: " + "; ".join(left_out)] if left_out else [], "except")
    out += _paragraphs("%s: %s, %s" % (s.upper(), pairs[s]["database"], words.pair_side(pairs[s]))
                       for s in "ab")
    if pairs["pairs"]:
        # Without an export nobody has looked for impossible bins, so 0 would be wrong
        out += _table(
            _head("Covergroup") + [_cell(title, "n", "th") for title, _ in _PAIR_COUNTS],
            [[_cell(words.pair_name(r))]
             + [_cell("-" if field == "infeasible" and not space else r[field], "n")
                for _, field in _PAIR_COUNTS] for r in pairs["pairs"]], "pairs")
    else:
        out += _paragraphs(["No covergroup of A has a partner in B: nothing is compared"])
    if not space:
        out += _paragraphs(["Infeasible bins are not known: no export of pssc cov space "
                            "(--pss-space) was given"])
    out += _paragraphs(["The bins behind these numbers are at the end of this page. The sections "
                        "in between are about A only" + (
                            ", and do not use %s" % space["file"] if space else "")])
    notes = [n for n in words.pair_notes(pairs) if n["kind"] != "contradiction"]
    if notes:
        out.append("<h3>Notes on the comparison</h3>")
        out += _table(_head("Kind", "Name", "Note"), [
            (_cell(n["kind"], "kind"), _cell(n["name"]), _cell(n["text"], "about"))
            for n in notes])
    return out


def _pair_bins(pairs) -> List[str]:
    """Every bin of the pairs, by what A and B each hit."""
    out = ['<h2 id="pair-bins">Compared bins</h2>']
    for state in _PAIR_STATES:
        bins = pairs["bins"][state]
        out.append("<h3>%s</h3>" % _text(words.PAIR_LISTS[state]))
        if not bins:
            out += _paragraphs(["Not known without --pss-space"
                                if state == "infeasible" and "pss_space" not in pairs else "None"])
            continue
        sides = [s for s in "ab" if "hits_" + s in bins[0]]
        why = any("reason" in b for b in bins)
        out += _table(
            [_cell("Hits in " + s.upper(), "n", "th") for s in sides]
            + _head("Bin", *["Reason"] * why),
            [[_cell("%d of %d" % (b["hits_" + s], b["goal_" + s]), "n") for s in sides]
             + [_cell(words.pair_bin(b))]
             + [_cell(_pair_reason(b, sides), "about")] * why for b in bins])
    return out


def _pair_reason(b, sides) -> str:
    hit = "reason" in b and any(b["hits_" + s] for s in sides)
    return ("Contradiction: hit, although " if hit else "") + b.get("reason", "")


def _file_names(pairs, path_a: str, path_b: str) -> Dict[str, Any]:
    """``pairs`` with the names of its files, and no folders."""
    ret = dict(pairs)
    for side, path in (("a", path_a), ("b", path_b)):
        ret[side] = {**pairs[side], "database": os.path.basename(path) or path}
    for key in ("names", "pss_space"):
        if key in pairs:
            ret[key] = {**pairs[key], "file": os.path.basename(pairs[key]["file"])}
    return ret


def _version() -> str:
    try:
        return "covsight " + version("covsight")
    except PackageNotFoundError:
        return "covsight"


def render(db, path: str, plan=None, plan_path: str = "", waivers=None,
           waivers_path: str = "", pair=None, pair_path: str = "", names=None,
           pss_space=None) -> str:
    """The report on ``db`` as one HTML page.

    ``plan``: a testplan, or None. ``waivers``: None for those stored in the database.
    ``pair``: another database to compare with, as ``queries.pairs`` does with ``names`` and
    ``pss_space``, or None.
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
    pairs = None
    if pair is not None:
        pairs = _file_names(queries.pairs(db, pair, names=names, pss_space=pss_space),
                            path, pair_path)
        sources.append("Compared with: " + pairs["b"]["database"])
        sources += [title + pairs[key]["file"] for title, key in (
            ("Names file: ", "names"), ("PSS space: ", "pss_space")) if key in pairs]
    sources.append("Made by %s on %s" % (
        _version(), datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")))

    sections = [("summary", "Summary", _summary(summary, closure))]
    if closure is not None:
        sections += [
            ("gates", "Stage gates", _gates(closure)),
            ("testpoints", "Testpoints", ['<h2 id="testpoints">Testpoints</h2>'] + (
                _testpoints(closure["testpoints"]) if closure["testpoints"]
                else _paragraphs(["This testplan has no testpoints"])))]
    bins = queries.bins(db, waivers=waivers)
    sections += [("gaps", "Gaps", _gaps(bins, summary)),
                 ("waived", "Waived bins", _waived(bins)),
                 ("runs", "Runs", _runs(queries.tests(db)))]
    if pairs is not None:
        sections = [("pairs", "Comparison", _pairs(pairs)), *sections,
                    ("pair-bins", "Compared bins", _pair_bins(pairs))]
    title = "Coverage report: " + name
    css = _CSS if pairs is None else _CSS + _PAIR_CSS
    return "\n".join([
        "<!DOCTYPE html>", '<html lang="en">', "<head>", '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width, initial-scale=1">',
        "<title>%s</title>" % _text(title), "<style>%s</style>" % css, "</head>", "<body>",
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
                      args.waivers or "", args.pair_db, args.pair or "", args.pair_names,
                      args.space)
        if (out.encoding or "").lower().replace("-", "") != "utf8":
            # A terminal or pipe in another encoding: ASCII is the same in all of them
            page = page.encode("ascii", "xmlcharrefreplace").decode("ascii")
        out.write(page)
