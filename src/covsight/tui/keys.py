"""The key table: every key of ``covsight view``, in one place.

The key bindings, the hint line, the help screen, the manual's key list and the
key tests all come from ``KEYS``. Does not import Textual, so the docs can use it.
"""
from typing import Dict, List, NamedTuple, Optional, Tuple


class Key(NamedTuple):
    #: Where the key works; one of ``PLACES``.
    place: str
    #: Textual's names for the keys that do this, the main one first.
    keys: Tuple[str, ...]
    #: The Textual action it runs.
    action: str
    #: What it does, for the help screen and the manual.
    help: str
    #: One word for the hint line, or for a view the title line; empty: not shown.
    hint: str = ""


#: Place -> heading in the help screen and the manual.
PLACES: Dict[str, str] = {
    "everywhere": "Everywhere",
    "list": "In a list",
    "tree": "In the hierarchy",
    "bins": "In a list of bins",
    "testplan": "In the testplan",
    "pairs": "In the pairs",
    "pair": "In an open pair",
    "pair_notes": "In what the pairs leave out",
    "gates": "In the stage gates",
    "testpoint": "In an open testpoint",
    "filter": "While typing a filter",
    "source": "In the source window",
    "help": "In the help",
}

#: Place -> the place whose keys work there too.
WITHIN = {"bins": "list", "tree": "list", "testplan": "list", "pairs": "list"}

KEYS: List[Key] = [
    Key("everywhere", ("q",), "quit", "Quit (while typing a filter, press Escape first)", "Quit"),
    Key("everywhere", ("question_mark",), "help", "Show the help", "Help"),
    Key("everywhere", ("ctrl+c",), "force_quit", "Quit, also while typing a filter"),
    Key("everywhere", ("1",), "view('dashboard')", "Dashboard: overall coverage at a glance",
        "Home"),
    Key("everywhere", ("2",), "view('hierarchy')", "Hierarchy: the coverage of each scope, as a tree",
        "Tree"),
    Key("everywhere", ("3",), "view('gaps')", "Gaps: the bins that were not hit often enough",
        "Gaps"),
    Key("everywhere", ("4",), "view('tests')", "Tests: the runs in the database", "Tests"),
    Key("everywhere", ("5",), "view('bins')", "Bins: every bin, and the runs that hit it", "Bins"),
    Key("everywhere", ("6",), "view('growth')", "Growth: how coverage grew from run to run",
        "Grow"),
    Key("everywhere", ("7",), "view('diff')", "Diff: what changed since the --baseline database",
        "Diff"),
    Key("everywhere", ("8",), "view('testplan')",
        "Testplan: which testpoints are closed, and why the others are not", "Plan"),
    Key("everywhere", ("9",), "view('pairs')",
        "Pairs: what this database and the --pair one each hit", "Pairs"),

    Key("list", ("slash",), "filter", "Filter by name, as --match does", "Filter"),
    Key("list", ("escape",), "clear_filter", "Remove the filter"),
    Key("list", ("down", "j"), "cursor_down", "Next row"),
    Key("list", ("up", "k"), "cursor_up", "Previous row"),
    Key("list", ("pagedown",), "page_down", "One page down"),
    Key("list", ("pageup",), "page_up", "One page up"),
    Key("list", ("home", "g"), "first", "First row"),
    Key("list", ("end", "G"), "last", "Last row"),

    Key("tree", ("right",), "expand", "Open the scope; when it is open, go to the first one in it",
        "Open"),
    Key("tree", ("left",), "collapse", "Close the scope; when it is closed, go to the one it is in"),
    Key("tree", ("enter",), "toggle", "Open or close the scope"),

    Key("bins", ("enter",), "open", "Show where the selected bin is declared", "Source"),

    Key("testplan", ("enter",), "open", "Show the tests and bins of the selected testpoint",
        "Open"),
    Key("testplan", ("s",), "next_state", "Only testpoints in the next state; after the last, all",
        "State"),
    Key("testplan", ("t",), "next_stage", "Only testpoints of the next stage; after the last, all",
        "Stage"),
    Key("testplan", ("v",), "gates", "Show the gate of each stage, and what blocks it", "Gates"),

    Key("gates", ("escape",), "close", "Back to the testplan", "Back"),
    Key("gates", ("enter",), "open", "Show the tests and bins of the selected testpoint", "Open"),

    Key("testpoint", ("escape",), "close", "Back to the testplan, or to the gates", "Back"),
    Key("testpoint", ("enter",), "go", "Go to the selected test in Tests, or bin in Bins", "Go to"),

    Key("pairs", ("enter",), "open", "Show the bins of the selected covergroup", "Open"),
    Key("pairs", ("v",), "notes", "Show what is not compared, contradictions and notes",
        "Left out"),

    Key("pair", ("escape",), "close", "Back to the pairs", "Back"),
    Key("pair", ("s",), "next_state", "Only bins in the next state; after the last, all",
        "State"),

    Key("pair_notes", ("escape",), "close", "Back to the pairs", "Back"),

    Key("filter", ("enter",), "accept", "Keep the filter and go back to the list", "Keep"),
    Key("filter", ("escape",), "cancel", "Remove the filter and go back to the list", "Remove"),

    Key("source", ("escape",), "close", "Back to the list", "Back"),
    Key("source", ("n",), "next_place", "Next place, when a bin is declared in several"),
    Key("source", ("down", "j"), "cursor_down", "Next line"),
    Key("source", ("up", "k"), "cursor_up", "Previous line"),
    Key("source", ("pagedown",), "page_down", "One page down"),
    Key("source", ("pageup",), "page_up", "One page up"),
    Key("source", ("home", "g"), "first", "First line"),
    Key("source", ("end", "G"), "last", "Last line"),

    Key("help", ("escape",), "close", "Back", "Back"),
    Key("help", ("down", "j"), "scroll_down", "Scroll down"),
    Key("help", ("up", "k"), "scroll_up", "Scroll up"),
]

_NAMES = {
    "question_mark": "?", "slash": "/", "enter": "Enter", "escape": "Escape",
    "down": "↓", "up": "↑", "left": "←", "right": "→",
    "pagedown": "PgDn", "pageup": "PgUp", "home": "Home", "end": "End",
    "ctrl+c": "Ctrl+C", "space": "Space", "tab": "Tab",
}


def key_name(key: str) -> str:
    """``key`` as printed on a keyboard."""
    return _NAMES.get(key, key)


def keys_in(place: Optional[str]) -> List[Key]:
    return [k for k in KEYS if k.place == place]


def help_sections() -> List[Tuple[str, List[Tuple[str, str]]]]:
    """[(heading, [(keys, what they do)])], for the help screen and the manual."""
    return [(title, [(" ".join(key_name(n) for n in k.keys), k.help)
                     for k in keys_in(place)])
            for place, title in PLACES.items()]


def view_keys() -> List[Key]:
    """The keys that go to a view, for the title line."""
    return [k for k in keys_in("everywhere") if k.action.startswith("view(")]


def hints(place: str) -> List[Tuple[str, str]]:
    """The hint line, most important first: Quit is the last one to be dropped."""
    here = [(key_name(k.keys[0]), k.hint) for p in (WITHIN.get(place), place)
            for k in keys_in(p) if k.hint]
    if place == "filter":  # the keys that work everywhere type their letter here
        return [(key_name("ctrl+c"), "Quit")] + here
    return [(key_name(k.keys[0]), k.hint) for k in keys_in("everywhere")
            if k.hint and k not in view_keys()] + here
