"""A regression with 100,000 bins, 25,000 of them uncovered, stays quick."""
import time

from covsight.tui.widgets import RowTable
from tests.tui.support import drive, lines


def test_a_key_draws_only_the_rows_on_the_screen(monkeypatch):
    """Counts work, not time, so a busy machine can't make it fail."""
    drawn = []
    render_line = RowTable.render_line
    monkeypatch.setattr(RowTable, "render_line",
                        lambda self, y: drawn.append(y) or render_line(self, y))

    async def script(app, pilot):
        table = app.main.view.table
        assert len(table.rows) == 25_000
        for key, row in [("down", 1), ("end", 24_999), ("pageup", 24_999 - table.page),
                         ("home", 0)]:
            drawn.clear()
            await pilot.press(key)
            assert table.cursor == row
            assert 0 < len(drawn) <= 3 * table.size.height
    drive("many_bins", script)


def test_open_and_filter_take_seconds_at_most():
    """About 0.5 s in all; the limit only catches work that grows with rows squared."""
    start = time.monotonic()

    async def script(app, pilot):
        await pilot.press("slash", *"b9999", "enter")
        assert "filter shows 2" in lines(app)[1]
        await pilot.press("enter", "escape", "escape", "end")
        assert app.main.view.table.cursor == 24_999
    drive("many_bins", script)
    assert time.monotonic() - start < 20


def test_every_bin_with_its_runs_takes_seconds_at_most():
    """The limit only catches work that grows with rows squared."""
    start = time.monotonic()

    async def script(app, pilot):
        assert len(app.main.view.items) == 100_000
        await pilot.press("end", "slash", *"b9999", "enter")
        assert "filter shows" in lines(app)[1]
    drive("many_bins", script, view="bins")
    assert time.monotonic() - start < 20
