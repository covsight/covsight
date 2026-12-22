"""Only ``covsight view`` loads Textual, which takes longer than a ``show`` command."""
import subprocess
import sys

import pytest

from tests.tui.support import path_of

RUN = """\
import sys
from covsight.cli.main import main
sys.argv = ["covsight", *sys.argv[1:]]
try:
    code = main()
except SystemExit as e:
    code = e.code
print(code or 0, *sorted({"textual", "rich"} & set(sys.modules)), file=sys.stderr)
"""


def loaded(*args):
    done = subprocess.run([sys.executable, "-c", RUN, *args], capture_output=True, text=True)
    code, *modules = done.stderr.splitlines()[-1].split()
    assert code == "0", done.stderr
    return modules


@pytest.mark.parametrize("args", [
    ["--help"], ["view", "--help"], ["show", "summary", "DB"], ["show", "gaps", "DB"],
], ids=" ".join)
def test_other_commands_do_not_load_textual(args):
    assert loaded(*(path_of("regress") if a == "DB" else a for a in args)) == []


def test_view_loads_textual():
    """So the check above can fail."""
    assert "textual" in loaded("view", "--screen", path_of("regress"))
