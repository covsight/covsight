"""``.. covsight-keys::`` lists the keys of ``covsight view``.

They come from the viewer's own key table (``covsight.tui.keys``), so the
manual cannot differ from the program.
"""
import re

from docutils import nodes
from docutils.parsers.rst import Directive
from docutils.statemachine import StringList

from covsight.tui import keys


def rst():
    """The key list as reStructuredText: a heading and a table for each place."""
    out = []
    for title, rows in keys.help_sections():
        out += [".. rubric:: " + title, "", ".. list-table::", "   :widths: 20 80", ""]
        for names, does in rows:
            out += ["   * - " + " ".join(":kbd:`%s`" % n for n in names.split()),
                    # As a literal, or Sphinx makes a dash of an option's "--"
                    "     - " + re.sub(r"--[\w-]+", r"``\g<0>``", does)]
        out.append("")
    return out


class KeysDirective(Directive):
    def run(self):
        self.state.document.settings.env.note_dependency(keys.__file__)
        node = nodes.container(classes=["covsight-keys"])
        self.state.nested_parse(StringList(rst(), source=keys.__file__), 0, node)
        return node.children


def setup(app):
    app.add_directive("covsight-keys", KeysDirective)
    return {"version": "0.1", "parallel_read_safe": True, "parallel_write_safe": True}
