"""Widgets shared by the views."""
from typing import List, NamedTuple, Sequence

from rich.segment import Segment
from rich.style import Style
from textual.binding import Binding
from textual.geometry import Size
from textual.message import Message
from textual.scroll_view import ScrollView
from textual.strip import Strip
from textual.widget import Widget

from covsight.tui.keys import hints, key_name, keys_in, view_keys
from covsight.tui.text import bar, clean, clean_lines, fit, fit_branch, fold


_BOLD = Style(bold=True)


def bindings(place: str, priority: bool = False) -> List[Binding]:
    """Textual bindings for the keys of ``place`` in the key table."""
    return [Binding(",".join(k.keys), k.action, k.help, show=False, priority=priority)
            for k in keys_in(place)]


class Column(NamedTuple):
    title: str
    right: bool = False  # align right
    keep: str = "start"  # which part of a long text stays; last column only
    bar: bool = False    # the cell is a percentage, drawn as a bar
    tree: bool = False   # the cell is a row of a tree, see fit_branch; last column only


class RowTable(ScrollView, can_focus=True, inherit_bindings=False):
    """Rows with a cursor. Draws only the rows on screen, so 100,000 are no slower.

    All columns but the last are as wide as their longest cell, always; a bar
    takes a quarter of the width, at most ``MAX_BAR``. The last one, a name or a line
    of source, gets the rest and is cut to fit.
    """

    MAX_BAR = 30  # cells, when it is not the last column
    COMPONENT_CLASSES = {"table--header", "table--cursor", "table--row"}
    DEFAULT_CSS = """
    RowTable { height: 1fr; overflow-x: hidden; overflow-y: auto; scrollbar-size-vertical: 1; }
    RowTable > .table--row { color: $foreground; }
    RowTable > .table--header { text-style: bold; color: $primary; }
    RowTable > .table--cursor { background: $primary 30%; text-style: bold; }
    RowTable:focus > .table--cursor { background: $primary; color: $text; }
    """

    class Moved(Message):
        """The cursor is on another row, or the rows changed."""

    class Opened(Message):
        """The user clicked the row the cursor was on."""

    def __init__(self, columns: Sequence[Column], place: str = "list", **kwargs):
        super().__init__(**kwargs)
        self.columns = list(columns)
        self.rows: List[Sequence[str]] = []
        self.cursor = 0
        self._widths: List[int] = []
        self._lead = False  # keep lines above the cursor, until it is moved
        for k in keys_in(place):
            if hasattr(self, "action_" + k.action):
                for key in k.keys:
                    self._bindings.bind(key, k.action, k.help, show=False)
        self.set_rows([])

    def set_rows(self, rows: Sequence[Sequence[str]], cursor: int = 0,
                 lead: bool = False):
        """Show ``rows``; the last cell of a row may be of any length. ``lead``
        puts ``cursor`` a third down the page, with the rows before it above."""
        self.rows = [[clean(c) for c in row] for row in rows]
        self._widths = [max([len(col.title)] + [len(r[i]) for r in self.rows])
                        for i, col in enumerate(self.columns[:-1])]
        self.virtual_size = Size(0, len(self.rows) + 1)
        self.cursor = 0
        self.move_to(cursor)
        self._lead = lead
        self._show_cursor()

    def move_to(self, row: int):
        self._lead = False
        self.cursor = max(0, min(row, len(self.rows) - 1))
        self._show_cursor()
        self.refresh()
        if self.is_mounted:
            self.post_message(self.Moved())

    @property
    def page(self) -> int:
        """How many rows fit below the header."""
        return max(1, self.size.height - 1)

    def _show_cursor(self):
        top = self.scroll_offset.y
        if self._lead:
            top = max(0, self.cursor - self.page // 3)
        elif self.cursor < top:
            top = self.cursor
        elif self.cursor >= top + self.page:
            top = self.cursor - self.page + 1
        self.scroll_to(y=top, animate=False, force=True)

    def on_resize(self):
        self._show_cursor()

    def render_line(self, y: int) -> Strip:
        width = self.scrollable_content_region.width  # without the scrollbar
        index = self.scroll_offset.y + y - 1
        if y == 0:
            cells, name = [c.title for c in self.columns], "table--header"
        elif index < len(self.rows):
            cells = self.rows[index]
            name = "table--cursor" if index == self.cursor else "table--row"
        else:
            return Strip.blank(width, self.rich_style)
        parts = []
        for c, w, col in zip(cells, self._widths, self.columns[:-1]):
            if col.bar:
                w = max(len(col.title), min(width // 4, self.MAX_BAR))
                c = bar(float(c), w) if y > 0 else c
            parts.append(c.rjust(w) if col.right else c.ljust(w))
        left = "".join(" " + p + " " for p in parts) + " "
        last, space = self.columns[-1], width - len(left)
        if last.bar and y > 0:
            text = left + bar(float(cells[-1]), min(space, 50))
        elif last.tree and y > 0:
            text = left + fit_branch(cells[-1], space)
        else:
            text = left + fit(cells[-1], space, "start" if y == 0 else last.keep)
        return Strip([Segment(fit(text, width), self.get_component_rich_style(name))], width)

    def on_click(self, event):
        row = self.scroll_offset.y + event.y - 1
        if event.y >= 1 and row < len(self.rows):
            if row == self.cursor:
                self.post_message(self.Opened())
            else:
                self.move_to(row)

    def action_cursor_down(self): self.move_to(self.cursor + 1)
    def action_cursor_up(self): self.move_to(self.cursor - 1)
    def action_page_down(self): self.move_to(self.cursor + self.page)
    def action_page_up(self): self.move_to(self.cursor - self.page)
    def action_first(self): self.move_to(0)
    def action_last(self): self.move_to(len(self.rows) - 1)


class Folded(Widget):
    """Text broken at the widget's edge, not between words, as names and paths
    have none. Text that needs more than ``max-height`` is cut with an ellipsis."""

    DEFAULT_CSS = "Folded { height: auto; }"

    def __init__(self, text: str = "", keep: str = "start", **kwargs):
        super().__init__(**kwargs)
        self.text = clean_lines(text)
        self.keep = keep  # which part of a too long text stays: "start" or "end"

    def update(self, text: str):
        self.text = clean_lines(text)
        self.refresh(layout=True)

    def get_content_height(self, container, viewport, width) -> int:
        return len(fold(self.text, width, len(self.text) + 1))

    def render_line(self, y: int) -> Strip:
        width, height = self.size
        lines = fold(self.text, width, height, self.keep)
        text = lines[y] if y < len(lines) else ""
        return Strip([Segment(fit(text, width), self.rich_style)], width)


class Title(Widget):
    """The top line: what is shown, and at its right the keys of all views.

    On a narrow screen the keys are left out; the help has them. A view in ``without``
    is not named, as it has nothing to show. When all the others are, there are too many
    for 80 columns: then only the current one is named, the others are just a key."""

    DEFAULT_CSS = "Title { height: 1; background: $panel; }"
    MIN_TEXT = 20

    def __init__(self, without: Sequence[str] = (), **kwargs):
        super().__init__(**kwargs)
        self.text = self.current = ""
        self.without = without

    def show(self, text: str, view: str):
        self.text, self.current = clean(text), view
        self.refresh()

    def render_line(self, y: int) -> Strip:
        width, style = self.size.width, self.rich_style
        keys = self._keys(style)
        space = width - sum(len(s.text) for s in keys)
        if space < self.MIN_TEXT and not self.without:
            keys = self._keys(style, short=True)
            space = width - sum(len(s.text) for s in keys)
        if space < self.MIN_TEXT:
            keys, space = [], width
        text = fit(" " + self.text, space - 1).ljust(space)
        return Strip([Segment(text, style + _BOLD)] + keys, width)

    def _keys(self, style, short: bool = False) -> List[Segment]:
        keys = []
        for k in view_keys():
            here = k.action == "view('%s')" % self.current
            if k.action in ["view('%s')" % name for name in self.without]:
                continue
            keys += [Segment(key_name(k.keys[0]), style + _BOLD), Segment(" ", style)]
            if here or not short:
                keys += [Segment(k.hint, style + Style(bold=here, underline=here)),
                         Segment(" ", style)]
        return keys[:-1]  # without the space after the last one


class Hints(Widget):
    """The bottom line: as many whole hints as fit, the most important first."""

    DEFAULT_CSS = "Hints { height: 1; background: $panel; }"

    def __init__(self, place: str, **kwargs):
        super().__init__(**kwargs)
        self.place = place

    def show(self, place: str):
        self.place = place
        self.refresh()

    def render_line(self, y: int) -> Strip:
        width, used, segments = self.size.width, 0, []
        style = self.rich_style
        for key, label in hints(self.place):
            size = len(key) + len(label) + 3
            if used + size > width:
                break
            segments += [Segment(" " + key, style + _BOLD), Segment(" %s " % label, style)]
            used += size
        return Strip(segments, used).adjust_cell_length(width, style)


