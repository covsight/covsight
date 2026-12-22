"""What must be readable on every screen, whatever the pictures show."""
import pytest

from tests.tui.support import DATABASES, drive, lines

WIDTHS = [(80, 24), (130, 40), (60, 15), (40, 12)]


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("name", ["regress", "long_names", "uvm"])
def test_numbers_are_never_squeezed(name, size):
    """pyucis showed `…` for the coverage column at 80x24."""
    async def script(app, pilot):
        view, screen = app.main.view, lines(app)
        head = next(i for i, l in enumerate(screen) if "Hits  Goal" in l)
        shown = screen[head + 1:head + 1 + min(view.table.page, len(view.items))]
        assert shown
        for item, line in zip(view.items, shown):
            assert line.split()[:2] == [str(item["count"]), str(item["at_least"])]
            assert item["bin"][-8:] in line  # and the bin can be told apart
    drive(name, script, size=size)


@pytest.mark.parametrize("size", WIDTHS, ids="{0[0]}x{0[1]}".format)
@pytest.mark.parametrize("keys", [[], ["slash"], ["enter"], ["question_mark"]],
                         ids=["list", "filter", "source", "help"])
@pytest.mark.parametrize("name", ["regress", "long_names"])
def test_quit_hint_is_on_the_bottom_line(name, keys, size):
    """pyucis cut off its quit hint at 80x24."""
    async def script(app, pilot):
        await pilot.press(*keys)
        bottom = lines(app)[size[1] - 1]
        assert ("Ctrl+C Quit" if keys == ["slash"] else "q Quit") in bottom
    drive(name, script, size=size)


@pytest.mark.parametrize("name", DATABASES)
def test_command_is_shown_whole_at_80x24(name):
    async def script(app, pilot):
        assert "$ covsight show gaps %s.cdb" % name in "\n".join(lines(app))
    drive(name, script)


@pytest.mark.parametrize("name,text", [
    ("empty", "no covergroup bins"), ("code_only", "no covergroup bins"),
    ("fully_covered", "No gaps")])
def test_a_list_without_rows_says_why(name, text):
    async def script(app, pilot):
        assert text in "\n".join(lines(app))
        await pilot.press("enter", "down", "end", "pageup")
        assert app.main.view.selected is None
    drive(name, script)


def test_filter_text_is_readable_while_typing():
    """A border once covered it; only the picture showed that."""
    async def script(app, pilot):
        await pilot.press("slash", *"cg_stop")
        assert any(line.strip() == "cg_stop" for line in lines(app))
    drive("regress", script)
