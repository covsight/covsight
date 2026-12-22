"""The manual's key list, made by docs/source/_ext/covsight_keys.py."""
import html
import re
import subprocess
import sys
from pathlib import Path

import pytest

from covsight.tui.keys import help_sections

pytest.importorskip("sphinx")

DOCS = Path(__file__).resolve().parents[2] / "docs" / "source"


def test_manual_lists_every_key(tmp_path):
    src = tmp_path / "src"
    src.mkdir()
    (src / "conf.py").write_text(
        "import sys\nsys.path.insert(0, %r)\nextensions = ['covsight_keys']\n"
        % str(DOCS / "_ext"))
    page = DOCS / "working-with-coverage" / "viewer.rst"
    (src / "index.rst").write_text(page.read_text(encoding="utf-8"), encoding="utf-8")
    done = subprocess.run(
        [sys.executable, "-m", "sphinx", "-q", "-b", "html", str(src), str(tmp_path / "out")],
        capture_output=True, text=True)
    assert done.returncode == 0, done.stderr
    assert "covsight_keys" not in done.stderr and "keys.py" not in done.stderr, done.stderr

    text = html.unescape(re.sub(
        r"<[^>]+>", "", (tmp_path / "out" / "index.html").read_text(encoding="utf-8")))
    text = " ".join(text.split())
    at = 0
    for title, rows in help_sections():
        for part in [title, *(p for row in rows for p in row)]:
            at = text.find(part, at)
            assert at >= 0, "not in the manual, or not in order: " + part
            at += len(part)
