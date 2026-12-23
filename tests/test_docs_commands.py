"""Every covsight command the docs show runs as written.

The literal blocks of each page run in bash, in page order, in one directory that
holds files with the names the docs use. So pipes, loops and jq filters are tested
too. `make` and `pip` do nothing here, and `covsight view` prints its first screen,
as there is no terminal.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import textwrap
from pathlib import Path
from typing import NamedTuple

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs" / "source"
DATA = Path(__file__).parent / "data"

COMMAND = re.compile(
    r"(?<![\w`./-])covsight (?:convert|merge|show|report|history|testplan|view|--help)\b")
OK = (0, 141)  # 141: the reader of a pipe, such as `head`, stopped early


class Block(NamedTuple):
    line: int      # 1-based line of the first line of the block
    language: str  # "" for a plain `::` block
    text: str


def rst_blocks(text):
    """The literal blocks of a page: `.. code-block::` and paragraphs ending in `::`."""
    lines = text.split("\n")
    i = 0
    while i < len(lines):
        head = lines[i]
        i += 1
        directive = re.match(r"\s*\.\. ([\w-]+)::\s*(\S*)", head)
        if directive:
            if directive.group(1) not in ("code-block", "code", "sourcecode"):
                continue
        elif not head.rstrip().endswith("::"):
            continue
        indent = len(head) - len(head.lstrip())
        start = i
        while i < len(lines) and (
                not lines[i].strip() or len(lines[i]) - len(lines[i].lstrip()) > indent):
            i += 1
        body = lines[start:i]
        while body and (not body[0].strip() or (directive and re.match(r"\s+:\w", body[0]))):
            body.pop(0)
            start += 1
        yield Block(start + 1, directive.group(2) if directive else "",
                    textwrap.dedent("\n".join(body)).strip("\n"))


def md_blocks(text):
    """The fenced blocks of a Markdown file."""
    for m in re.finditer(r"^```(\w*)\n(.*?)^```", text, re.M | re.S):
        yield Block(text.count("\n", 0, m.start(2)) + 1, m.group(1), m.group(2))


def blocks(page):
    text = page.read_text(encoding="utf-8")
    return list(md_blocks(text) if page.suffix == ".md" else rst_blocks(text))


def _yaml_scripts(node):
    """The shell scripts of a GitHub (`run`) or GitLab (`script`) pipeline."""
    if isinstance(node, list):
        for item in node:
            if isinstance(item, str):  # lines of a `script`, shown on their own
                yield item
            else:
                yield from _yaml_scripts(item)
    elif isinstance(node, dict):
        for key, value in node.items():
            if key == "run" and isinstance(value, str):
                yield value
            elif key == "script" and isinstance(value, list):
                yield from value
            else:
                yield from _yaml_scripts(value)


def scripts(block):
    """The shell scripts in a block that run covsight."""
    if block.language in ("yaml", "yml"):
        found = _yaml_scripts(yaml.safe_load(block.text))
    elif block.language == "groovy":
        found = (a or b for a, b in re.findall(
            r"\bsh '''(.*?)'''|\bsh '([^'\n]+)'", block.text, re.S))
    else:
        found = [block.text]
    # The one expression the docs use: the checkout, which is where a step runs
    return [re.sub(r"\$\{\{ github\.workspace \}\}", ".", s)
            for s in found if COMMAND.search(s)]


PAGES = [p for p in [ROOT / "README.md", *sorted(DOCS.rglob("*.rst"))]
         if any(COMMAND.search(b.text) for b in blocks(p))]


def _name(page):
    return page.relative_to(DOCS if DOCS in page.parents else ROOT).as_posix()


def test_no_command_is_missed():
    """A command at the start of a line is in a block, and every block is understood."""
    assert len(PAGES) > 10
    missed = []
    for page in [ROOT / "README.md", *DOCS.rglob("*.rst")]:
        found = blocks(page)
        for b in found:
            if len(COMMAND.findall(b.text)) != sum(len(COMMAND.findall(s)) for s in scripts(b)):
                missed.append(f"{_name(page)}:{b.line}")
        inside = {n for b in found for n in range(b.line, b.line + b.text.count("\n") + 1)}
        for n, line in enumerate(page.read_text(encoding="utf-8").split("\n"), 1):
            if n not in inside and re.match(r"\s*(\$ )?covsight ", line) and COMMAND.search(line):
                missed.append(f"{_name(page)}:{n}")
    assert not missed


def _uart_yaml():
    """The testplan that the testplan page tells the reader to write."""
    page = DOCS / "working-with-coverage" / "testplan.rst"
    return next(b.text for b in blocks(page) if b.text.startswith("# uart.yaml"))


def _make_files(cwd):
    """Files with the names that the docs use."""
    pss1, pss2 = DATA / "show" / "pss1.cdb", DATA / "show" / "pss2.cdb"
    dat = DATA / "vltcov" / "labs_opts.dat"
    plan = _uart_yaml()
    files = {
        "coverage.cdb": pss1, "coverage.ncdb": pss1,
        "merged.cdb": pss1, "merged.ncdb": pss1,
        "regression.ncdb": pss1,
        "baseline.ncdb": pss1, "current.ncdb": pss2,
        "test1.ncdb": pss1, "test2.ncdb": pss2, "test3.ncdb": pss2,
        "test_1.ncdb": pss1, "test_2.ncdb": pss2,
        "tests/test_1.cdb": pss1, "tests/test_2.cdb": pss2,
        "coverage.dat": dat,
        "test1/coverage.dat": dat, "test2/coverage.dat": dat, "test3/coverage.dat": dat,
        "tests/a/coverage.dat": dat, "tests/b/coverage.dat": dat,
        "pss.cdb": DATA / "pss_space" / "targeted.cdb",
        "uvm.cdb": DATA / "pss_space" / "uvm.cdb",
        "random.cdb": DATA / "pss_space" / "random.cdb",
        "space.json": DATA / "pss_space" / "space.json",
        "coverage.xml": DATA / "docs" / "coverage.xml",
    }
    for name, source in files.items():
        (cwd / name).parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, cwd / name)
    for name in ("uart.yaml", "plan_v1.yaml", "plan_v2.yaml"):
        (cwd / name).write_text(plan, encoding="utf-8")
    page = DOCS / "working-with-coverage" / "testplan.rst"
    (cwd / "waivers.json").write_text(
        next(b.text for b in blocks(page) if b.language == "json" and '"waivers"' in b.text))
    page = DOCS / "working-with-coverage" / "comparing.rst"
    (cwd / "names.yaml").write_text(
        next(b.text for b in blocks(page) if b.text.startswith("# names.yaml")))
    # JSON is valid Hjson
    (cwd / "uart.hjson").write_text(json.dumps(yaml.safe_load(plan)), encoding="utf-8")


def _make_tools(bindir, log):
    """This checkout's covsight, which notes its exit status, and the stand-ins."""
    bindir.mkdir()
    python = f'exec "{sys.executable}" "$@"'
    tools = {
        "covsight": '[ "$1" = view ] && set -- "$@" --screen\n'
                    f'"{sys.executable}" -m covsight.cli "$@"\n'
                    f'rc=$?\necho "$rc covsight $*" >> "{log}"\nexit $rc',
        "python": python, "python3": python,
        "make": "exit 0", "pip": "exit 0",
    }
    for name, body in tools.items():
        (bindir / name).write_text(f"#!/bin/bash\n{body}\n")
        (bindir / name).chmod(0o755)


@pytest.mark.skipif(not (shutil.which("bash") and shutil.which("jq"))
                    and not os.environ.get("CI"),  # there, fail instead
                    reason="the commands in the docs need bash and jq")
@pytest.mark.parametrize("page", PAGES, ids=_name)
def test_commands_run(page, tmp_path):
    cwd, bindir, log = tmp_path / "work", tmp_path / "bin", tmp_path / "log"
    cwd.mkdir()
    _make_files(cwd)
    _make_tools(bindir, log)
    env = dict(os.environ, PATH=f"{bindir}{os.pathsep}{os.environ['PATH']}")

    def run(script):
        log.write_text("")
        r = subprocess.run(["bash", "-e", "-c", script], cwd=cwd, env=env, text=True,
                           stdin=subprocess.DEVNULL, capture_output=True, timeout=120)
        return r, [(int(rc), c) for rc, c in
                   (line.split(" ", 1) for line in log.read_text().splitlines())]

    problems = []
    for block in blocks(page):
        for script in scripts(block):
            r, ran = run(script)
            closed = "gate BLOCKED" in r.stderr  # a testplan stage gate: a verdict
            bad = [f"exit {rc}: {c}" for rc, c in ran
                   if rc not in OK and not (rc == 1 and closed and "--stage" in c)]
            if not ran:
                bad.append("no covsight command ran")
            # A coverage gate may close, but on a number
            gate = re.search(r"Coverage:? [\d.]+%", r.stdout) and "below" in r.stdout
            if r.returncode not in OK and not (r.returncode == 1 and gate):
                bad.append(f"the script exits {r.returncode}")
            if re.search(r"^null$|\bnull%", r.stdout, re.M):
                bad.append("a jq filter names a field that does not exist")
            if bad:
                problems.append(f"{_name(page)}:{block.line}: {'; '.join(bad)}\n"
                                f"{r.stderr[-800:]}")
    assert not problems, "\n".join(problems)
