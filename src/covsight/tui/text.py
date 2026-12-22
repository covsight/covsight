"""Fitting names from a database into a terminal. Does not import Textual."""
from datetime import datetime, timedelta, timezone
from typing import List

from rich.cells import cell_len, chop_cells, set_cell_size


def clean(text) -> str:
    """``text`` with control characters, which could upset the terminal, replaced."""
    text = str(text)
    if text.isprintable():
        return text
    return "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in text)


def clean_lines(text: str) -> str:
    """``clean`` for text of several lines."""
    return "\n".join(clean(line) for line in text.split("\n"))


def date_text(date) -> str:
    """A test's date to read. Databases hold Unix seconds, or ``YYYYMMDDhhmmss``
    in a time zone they do not record; anything else is shown as it is."""
    try:
        if isinstance(date, (int, float)):
            when = datetime(1970, 1, 1, tzinfo=timezone.utc) + timedelta(seconds=date)
            return when.strftime("%Y-%m-%d %H:%M:%S UTC")
        if len(date or "") == 14:
            return datetime.strptime(date, "%Y%m%d%H%M%S").strftime("%Y-%m-%d %H:%M:%S")
    except (ValueError, OverflowError):
        pass
    return "-" if date is None else str(date)


def fit(text: str, width: int, keep: str = "start") -> str:
    """``text`` in exactly ``width`` cells: padded, or cut with an ellipsis.

    ``keep`` is the part that stays: "start" or "end". The end of a bin's full
    name tells it from its neighbours; the start is often the same for all.
    """
    if width <= 0:
        return ""
    size = cell_len(text)
    if size <= width:
        return text + " " * (width - size)
    if width == 1:
        return "…"
    if keep == "start":
        return set_cell_size(text, width - 1) + "…"
    tail, used = [], 0
    for c in reversed(text[-width:]):
        n = cell_len(c)
        if used + n > width - 1:
            break
        tail.append(c)
        used += n
    return "…" + "".join(reversed(tail)) + " " * (width - 1 - used)


def fit_branch(text: str, width: int) -> str:
    """``fit`` for a row of a tree: an indent, a mark, a space and a name. The
    indent gets at most a third of the width, so that deep names can still be read; the
    mark and the end of the name stay."""
    name = text.lstrip(" ")
    lead = min(len(text) - len(name), max(0, width // 3))
    return fit(" " * lead + name[:2] + fit(name[2:], width - lead - 2, "end"), width)


def bar(percent: float, width: int) -> str:
    """``percent`` as a bar of ``width`` cells: full only at 100, empty only at 0."""
    if width <= 0:
        return ""
    full = int(percent * width / 100)
    if 0 < percent < 100 and width > 1:
        full = max(1, min(full, width - 1))
    full = max(0, min(full, width))
    return "█" * full + "░" * (width - full)


def fold(text: str, width: int, height: int, keep: str = "start") -> List[str]:
    """``text`` in lines of at most ``width`` cells, broken anywhere, so nothing
    is lost at a line's end. If it needs more than ``height`` lines, only the
    ``keep`` part ("start" or "end") is left, with an ellipsis where it was cut.
    """
    if width <= 0 or height <= 0:
        return []
    lines = [part for line in text.split("\n") for part in chop_cells(line, width) or [""]]
    if len(lines) <= height:
        return lines
    if keep == "start":
        lines = lines[:height]
        lines[-1] = fit(lines[-1] + " " * width + ".", width)
    else:
        lines = lines[-height:]
        lines[0] = "…" + lines[0][1:]
    return lines
