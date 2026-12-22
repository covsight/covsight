"""Fitting names from a database into a terminal. Does not import Textual."""
from rich.cells import cell_len, set_cell_size


def clean(text) -> str:
    """``text`` with control characters, which could upset the terminal, replaced."""
    text = str(text)
    if text.isprintable():
        return text
    return "".join(c if c.isprintable() else "\N{REPLACEMENT CHARACTER}" for c in text)


def clean_lines(text: str) -> str:
    """``clean`` for text of several lines."""
    return "\n".join(clean(line) for line in text.split("\n"))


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
