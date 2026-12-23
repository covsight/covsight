"""The agent skill reaches an installed environment, and what it says works."""
import re
import shlex
from pathlib import Path

import pytest

from covsight import skills
from covsight.cli.main import build_parser, main

ROOT = Path(__file__).resolve().parents[1]
DATA = Path(__file__).parent / "data"
SKILL = Path(skills.get_skill_dirs()[0]) / "SKILL.md"
TEXT = SKILL.read_text(encoding="utf-8")

# Every whole command in the skill. "VIEW" marks a template, not a command.
COMMANDS = [c for c in re.findall(r"`(covsight [^`]+)`", TEXT) if "VIEW" not in c]


def _pyproject():
    tomllib = pytest.importorskip("tomllib")  # Python 3.11+
    return tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))


def test_entry_point_names_the_skill():
    group = _pyproject()["project"]["entry-points"]["agent.skills"]
    assert group == {skills.SKILL_NAME: "covsight.skills:get_skill_dirs"}


def test_package_data_covers_every_skill_file():
    package = Path(skills.__file__).parent
    patterns = _pyproject()["tool"]["setuptools"]["package-data"]["covsight.skills"]
    shipped = {p for pat in patterns for p in package.glob(pat)}
    files = {p for p in package.rglob("*")
             if p.is_file() and p.suffix not in (".py", ".pyc")}
    assert files == shipped == {SKILL}


def test_frontmatter():
    m = re.match(r"---\nname: (.+)\ndescription: (.+)\n---\n", TEXT)
    assert m, "SKILL.md must start with a name and a one-line description"
    assert m.group(1) == skills.SKILL_NAME == SKILL.parent.name
    assert len(m.group(2)) <= 1024  # the limit agents and ivpm apply


def test_skill_covers_every_show_view():
    show = next(a for a in build_parser()._actions if a.choices).choices["show"]
    views = next(a for a in show._actions if a.choices).choices
    shown = {shlex.split(c)[2] for c in COMMANDS if c.startswith("covsight show")}
    assert shown == set(views)


@pytest.mark.parametrize("command", COMMANDS)
def test_command_runs(command, tmp_path, monkeypatch, capsys):
    """Each command works as written, but for the names of the databases."""
    show = DATA / "show"
    plan = tmp_path / "plan.yaml"
    plan.write_text("{format_version: 1, name: p, testpoints: "
                    "[{name: t, stage: V1, tests: [no_such_test]}]}")
    files = {
        "cov.cdb": show / "regress.cdb",
        "old.cdb": show / "pss1.cdb",
        "new.cdb": show / "pss2.cdb",
        "t1.cdb": show / "pss1.cdb",
        "t2.cdb": show / "pss2.cdb",
        "plan.yaml": plan,
        **{n: DATA / "pss_space" / n for n in ("uvm.cdb", "names.yaml", "space.json")},
        "pss.cdb": DATA / "pss_space" / "targeted.cdb",
        "coverage.dat": DATA / "vltcov" / "labs_opts.dat",
    }
    args = shlex.split(command)[1:]
    out = None
    if "-o" in args:
        at = args.index("-o") + 1
        out = tmp_path / args[at]
        args[at] = str(out)
    args = [str(files.get(a, a)) for a in args]
    if "source" in args:  # the regression database has no code coverage
        args[2] = str(show / "pss1.cdb")
        args[args.index("dma.sv")] = "dma.pss"

    if args[0] == "view":  # there is no terminal here
        args.append("--screen")

    monkeypatch.setattr("sys.argv", ["covsight"] + args)
    try:
        code = main()
    except SystemExit as e:
        code = e.code
    captured = capsys.readouterr()
    if "--stage" in args:  # nothing ran, so the gate fails, and says so
        assert code == 1 and "gate BLOCKED" in captured.err
    else:
        assert not code, captured.err
    assert out.is_file() if out else captured.out.strip()
