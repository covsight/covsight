"""The installed program in a real (pseudo-)terminal, and its command line.

The other tests run the viewer inside pytest from the source tree. Here a wheel
is built and installed in a new environment, as a user gets it, and the program
runs under a shell on a terminal that `pyte` emulates.
"""
import os
import re
import select
import shutil
import signal
import socket
import struct
import subprocess
import sys
import time
from pathlib import Path

import pytest

fcntl = pytest.importorskip("fcntl", reason="needs a Unix terminal")
termios = pytest.importorskip("termios", reason="needs a Unix terminal")
import pyte  # noqa: E402

from tests import pair_data
from tests.tui.support import PLANS, path_of  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
REGRESS = path_of("regress")
DEADLINE = 60  # seconds; only a failing test waits this long
FIRST = "wb_dma_env_pkg::wb_dma_coverage::cg_arb.takeover_x_chk.<between_chunks,zero>"
SECOND = "wb_dma_env_pkg::wb_dma_coverage::cg_bus_err.port.if0"


# ---- the installed program

def _online():
    try:
        socket.create_connection(("pypi.org", 443), timeout=5).close()
        return True
    except OSError:
        return False


def _install(folder: Path):
    """Build and install covsight in ``folder/venv``. Returns an error or ''."""
    # From a copy: a `build` folder in the checkout could add stale files.
    source = folder / "source"
    shutil.copytree(ROOT / "src", source / "src",
                    ignore=shutil.ignore_patterns("*.egg-info", "__pycache__"))
    for name in ("pyproject.toml", "README.md", "LICENSE"):
        if (ROOT / name).exists():
            shutil.copy(ROOT / name, source)
    python = str(folder / "venv" / "bin" / "python")
    uv = shutil.which("uv")
    if uv:
        steps = [[uv, "venv", "-q", "--python", sys.executable, str(folder / "venv")],
                 [uv, "build", "-q", "--wheel", "-o", str(folder), str(source)],
                 [uv, "pip", "install", "-q", "--python", python]]
    else:
        steps = [[sys.executable, "-m", "venv", str(folder / "venv")],
                 [python, "-m", "pip", "wheel", "-q", "--no-deps", "-w", str(folder), str(source)],
                 [python, "-m", "pip", "install", "-q"]]
    env = dict(_environment(), SETUPTOOLS_SCM_PRETEND_VERSION="0.0.1")
    for step in steps:
        if step is steps[-1]:
            step.append(str(next(folder.glob("covsight-*.whl"))))
        done = subprocess.run(step, cwd=folder, env=env, text=True,
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
        if done.returncode:
            return "%s\n%s" % (" ".join(step), done.stdout)
    return ""


@pytest.fixture(scope="session")
def installed(tmp_path_factory):
    """The ``bin`` folder of a new environment; made once for all xdist workers."""
    base = tmp_path_factory.getbasetemp()
    if "PYTEST_XDIST_WORKER" in os.environ:
        base = base.parent
    folder = base / "covsight-installed"
    result = base / "covsight-installed.result"
    with open(base / "covsight-installed.lock", "w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        if not result.exists():
            folder.mkdir()
            result.write_text(_install(folder))
    error = result.read_text()
    if error:
        if not os.environ.get("CI") and not _online():
            pytest.skip("no network to install covsight's dependencies")
        pytest.fail("covsight does not install: " + error)
    return folder / "venv" / "bin"


def _environment():
    """Ours, without what would change the program or its screen."""
    drop = ("TEXTUAL", "PYTHON", "COLUMNS", "LINES", "NO_COLOR", "FORCE_COLOR", "VIRTUAL_ENV")
    env = {k: v for k, v in os.environ.items() if not k.startswith(drop)}
    return dict(env, TERM="xterm-256color", LANG="C.UTF-8", LC_ALL="C.UTF-8")


# ---- the terminal

class Terminal:
    """A command run by a shell on a terminal.

    The shell matters: when a terminal's session leader ends, the kernel resets
    the terminal's modes, which would hide a program that leaves them changed.
    """

    def __init__(self, command, folder, size=(80, 24)):
        self.folder = folder
        self.output = b""
        self.screen = pyte.Screen(*size)
        self.stream = pyte.ByteStream(self.screen)
        self.master, slave = os.openpty()
        self._set_size(size)
        script = 'stty -g >before; "$@"; echo $? >code; stty -g >after'
        self.shell = subprocess.Popen(
            ["sh", "-c", script, "sh", *map(str, command)], cwd=folder, env=_environment(),
            stdin=slave, stdout=slave, stderr=slave, start_new_session=True,
            preexec_fn=lambda: fcntl.ioctl(0, termios.TIOCSCTTY, 0))
        os.close(slave)

    def __enter__(self):
        return self

    def __exit__(self, *_):
        if self.shell.poll() is None:
            os.killpg(self.shell.pid, signal.SIGKILL)
        self.shell.wait()
        os.close(self.master)

    def _set_size(self, size):
        fcntl.ioctl(self.master, termios.TIOCSWINSZ, struct.pack("HHHH", size[1], size[0], 0, 0))

    def resize(self, width, height):
        self.screen.resize(height, width)
        self._set_size((width, height))  # the kernel sends SIGWINCH

    def send(self, text):
        os.write(self.master, text.encode())

    def _read(self, deadline):
        """Take in some output; False at its end."""
        ready, _, _ = select.select([self.master], [], [], max(0, deadline - time.monotonic()))
        assert ready, "nothing more after %d s; the screen is:\n%s" % (DEADLINE, self.text())
        try:
            data = os.read(self.master, 65536)
        except OSError:  # Linux: nobody has the terminal open any more
            return False
        self.output += data
        self.stream.feed(data)
        return bool(data)

    def text(self):
        return "\n".join(line.rstrip() for line in self.screen.display)

    def wait_for(self, condition):
        deadline = time.monotonic() + DEADLINE
        while not condition(self.screen.display):
            assert self._read(deadline), "the program ended; its output:\n%s" % self.text()

    def wait_selected(self, name):
        """Wait until the pane under the list shows ``name`` as the selected bin."""
        self.wait_for(lambda lines: name in [line.strip() for line in lines])

    def open_gaps(self):
        self.wait_for(lambda lines: "Dashboard: " in lines[0])
        self.send("3")
        self.wait_selected(FIRST)

    def is_raw(self):
        return not termios.tcgetattr(self.master)[3] & termios.ICANON

    def finish(self):
        """Read to the end. Returns the program's exit code."""
        deadline = time.monotonic() + DEADLINE
        while self._read(deadline):
            pass
        self.shell.wait(DEADLINE)
        return int((self.folder / "code").read_text())

    def modes(self):
        """The last setting of each private mode the program changed."""
        ret = {}
        for numbers, setting in re.findall(rb"\x1b\[\?([\d;]+)([hl])", self.output):
            for number in numbers.split(b";"):
                ret[int(number)] = setting == b"h"
        return ret

    def assert_restored(self):
        assert (self.folder / "after").read_text() == (self.folder / "before").read_text()
        modes = self.modes()
        assert {1049, 25, 1000, 1003} <= set(modes), "the viewer did not start"
        assert modes.pop(25), "the cursor stays hidden"
        assert modes.pop(7, True), "long lines no longer wrap"
        left_on = [number for number, on in modes.items() if on]
        assert not left_on, "terminal modes left on (1049: other screen, 10xx: mouse)"
        # The keyboard protocol is a stack: push is `>`, pop is `<`
        assert (len(re.findall(rb"\x1b\[>\d+u", self.output))
                == len(re.findall(rb"\x1b\[<\d*u", self.output)))


@pytest.fixture
def terminal(installed, tmp_path):
    def start(*args, **kwargs):
        return Terminal([installed / "covsight", "view", *args], tmp_path, **kwargs)
    return start


def test_start_move_resize_quit(terminal):
    with terminal(REGRESS) as term:
        term.open_gaps()
        assert "Gaps: regress.cdb" in term.screen.display[0]
        assert term.is_raw()

        term.send("\x1b[B")  # down
        term.wait_selected(SECOND)

        term.resize(130, 40)
        # The key hints are on the new last line, and the long name now fits its row
        term.wait_for(lambda lines: "Quit" in lines[39]
                      and any("cross" in line and FIRST in line for line in lines))
        term.wait_selected(SECOND)

        term.send("q")
        assert term.finish() == 0
        term.assert_restored()


def test_ctrl_c_quits(terminal):
    with terminal(REGRESS) as term:
        term.open_gaps()
        term.send("/")
        term.send("\x03")
        assert term.finish() == 0
        term.assert_restored()


def test_keys_are_pressed_first(terminal):
    with terminal(REGRESS, "--keys", "3 down") as term:
        term.wait_selected(SECOND)
        term.send("q")
        assert term.finish() == 0
        term.assert_restored()


def test_testplan_gates_and_testpoint(terminal):
    plan, waivers = PLANS["bench"]
    with terminal(path_of("bench"), "--testplan", plan, "--waivers", waivers) as term:
        term.wait_for(lambda lines: "Dashboard: " in lines[0])
        term.send("8")
        term.wait_for(lambda lines: "Testplan: " in lines[0])
        term.send("v")
        term.wait_for(lambda lines: "Stage gates: " in lines[0]
                      and any("V2" in line and "BLOCKED" in line for line in lines))
        term.send("\x1b[B" * 2)  # V1 has no testpoints listed: to the one that blocks V2
        term.wait_for(lambda lines: any("It blocks the gate of stage V2" in line for line in lines))
        term.send("\r")
        term.wait_for(lambda lines: "PAUSE-1" in lines[0])
        term.send("\x1b")
        term.wait_for(lambda lines: "Stage gates: " in lines[0])
        term.send("q")
        assert term.finish() == 0
        term.assert_restored()


@pytest.mark.parametrize("method, key", [
    ("GapsView.action_open", "\r"),
    ("MainScreen.compose", None),
])
def test_a_crash_restores_the_terminal(installed, tmp_path, method, key):
    wrapper = (
        "import sys, covsight.tui.app as app\n"
        "from covsight.cli.main import main\n"
        "def broken(self): raise RuntimeError('broken on purpose')\n"
        "app.%s = broken\n"
        "sys.argv[0] = 'covsight'\n"
        "main()\n" % method)
    command = [installed / "python", "-c", wrapper, "view", REGRESS]
    with Terminal(command, tmp_path) as term:
        if key:
            term.open_gaps()
            term.send(key)
        assert term.finish() == 1
        term.assert_restored()
        after = term.output.rsplit(b"\x1b[?1049l", 1)[1]
        assert b"broken on purpose" in after, "the error is not left on the normal screen"


# ---- the command line, without a terminal

def _view(installed, *args):
    return subprocess.run([installed / "covsight", "view", *args], env=_environment(),
                          stdin=subprocess.DEVNULL, capture_output=True, text=True,
                          timeout=DEADLINE)


def test_the_wheel_is_what_runs(installed):
    done = subprocess.run([installed / "python", "-c", "import covsight.tui as t; print(t.__file__)"],
                          env=_environment(), cwd=installed, capture_output=True, text=True)
    assert Path(done.stdout.strip()).is_relative_to(installed.parent)


def test_screen_prints_text(installed):
    done = _view(installed, REGRESS, "--screen", "--keys", "3 down", "--size", "100x30")
    assert (done.returncode, done.stderr) == (0, "")
    lines = done.stdout.splitlines()
    assert len(lines) == 30
    assert max(map(len, lines)) <= 100
    assert SECOND in [line.strip() for line in lines]
    assert "\x1b" not in done.stdout


def test_baseline_shows_what_changed(installed):
    old, new = path_of("pss1"), path_of("pss2")
    done = _view(installed, new, "--baseline", old, "--screen", "--keys", "7", "--size", "200x30")
    assert (done.returncode, done.stderr) == (0, "")
    assert "36.87% -> 36.61% (-0.26); bins: 3 gained, 4 lost, 0 new" in done.stdout
    assert "$ covsight show compare %s %s" % (old, new) in done.stdout.replace("\n", "")


def test_testplan_and_waivers(installed):
    """--input-format is the database's, not the plan's."""
    db, (plan, waivers) = path_of("bench"), PLANS["bench"]
    done = _view(installed, db, "--input-format", "ncdb", "--testplan", plan, "--waivers", waivers,
                 "--screen", "--keys", "3", "--size", "200x40")
    assert (done.returncode, done.stderr) == (0, "")
    assert "Waived by DI-1: " in done.stdout
    assert "--waivers %s" % waivers in done.stdout.replace("\n", "")


def test_pair_shows_what_each_of_two_regressions_hits(installed):
    data = pair_data.DATA
    files = [str(data / n) for n in ("targeted.cdb", "names.yaml", "space.json")]
    done = _view(installed, str(data / "uvm.cdb"), "--pair", files[0], "--names", files[1],
                 "--pss-space", files[2], "--screen", "--keys", "9", "--size", "200x30")
    assert (done.returncode, done.stderr) == (0, "")
    assert "Not compared (v): 170 bins of A have no partner" in done.stdout
    assert "$ covsight show pairs %s %s --names %s --pss-space %s" % (
        data / "uvm.cdb", *files) in done.stdout.replace("\n", "")


@pytest.mark.parametrize("size, message", [
    ("80", "must be WIDTHxHEIGHT, such as 80x24"),
    ("80xhigh", "must be WIDTHxHEIGHT, such as 80x24"),
    ("0x24", "width and height must be 1 to 1000"),
    ("80x1001", "width and height must be 1 to 1000"),
])
def test_wrong_size(installed, size, message):
    done = _view(installed, REGRESS, "--screen", "--size", size)
    assert (done.returncode, done.stdout) == (2, "")
    assert done.stderr.splitlines()[-1].endswith("argument --size: " + message)


@pytest.mark.parametrize("args, message", [
    (["--screen", "--keys", "ctrl+nokey"], "--keys: unknown key 'ctrl+nokey'"),
    (["--screen", "--baseline", "no.cdb"], "no.cdb"),
    (["--screen", "--pair", "no.cdb"], "no.cdb"),
    (["--screen", "--names", "n.yaml"],
     "--names is for the Pairs view: give the other database with --pair"),
    (["--screen", "--pss-space", "s.json"],
     "--pss-space is for the Pairs view: give the other database with --pair"),
    (["--screen", "--pair", REGRESS, "--names", "no.yaml"], "no.yaml"),
    (["--screen", "--pair", REGRESS, "--pss-space", "no.json"], "no.json"),
    (["--screen", "--testplan", "no.json"], "testplan file not found: no.json"),
    (["--screen", "--testplan", REGRESS], "Error loading testplan"),
    (["--screen", "--waivers", "no.json"], "no.json: No such file or directory"),
    (["--screen", "--waivers", REGRESS], "not a waiver file"),
    (["--screen", "--waivers", str(PLANS["bench"][0])], 'it has no "waivers" list'),
    ([], "covsight view needs a terminal; --screen prints the screen as text"),
])
def test_errors_are_one_line(installed, args, message):
    done = _view(installed, REGRESS, *args)
    assert (done.returncode, done.stdout) == (1, "")
    assert len(done.stderr.splitlines()) == 1
    assert message in done.stderr
