"""covsight CLI entry point."""
import argparse
import os
import sys
import traceback
from importlib.metadata import entry_points


def build_parser():
    parser = argparse.ArgumentParser(prog="covsight", description="Coverage analysis and UCIS database tooling")
    parser.add_argument("--version", "-V", action="store_true", help="Print version and exit")
    subparsers = parser.add_subparsers(dest="command")

    from covsight.cli.cmd_convert import register as reg_convert
    from covsight.cli.cmd_merge import register as reg_merge
    from covsight.cli.cmd_show import register as reg_show
    from covsight.cli.cmd_report import register as reg_report
    from covsight.cli.cmd_history import register as reg_history
    from covsight.cli.cmd_testplan import register as reg_testplan
    from covsight.cli.cmd_view import register as reg_view

    reg_convert(subparsers)
    reg_merge(subparsers)
    reg_show(subparsers)
    reg_report(subparsers)
    reg_history(subparsers)
    reg_testplan(subparsers)
    reg_view(subparsers)

    for ep in entry_points(group="covsight.cli"):
        try:
            plugin = ep.load()
            plugin.register(subparsers)
        except Exception:
            pass

    _add_debug(parser)
    return parser


def _add_debug(parser):
    """--debug on ``parser`` and all its subcommands, so it works in any place."""
    if "--debug" not in parser._option_string_actions:
        # No default here: a subcommand's would overwrite `covsight --debug show ...`
        parser.add_argument("--debug", action="store_true", default=argparse.SUPPRESS,
                            help="Print the Python traceback when a command fails")
    for action in parser._actions:
        if isinstance(action, argparse._SubParsersAction):
            for sub in action.choices.values():
                _add_debug(sub)


def error_line(e):
    """What to tell the user about ``e``, on one line."""
    if isinstance(e, OSError) and e.strerror and e.filename is not None:
        text = "%s: %s" % (e.filename, e.strerror)
    elif isinstance(e, KeyError) and len(e.args) == 1 and " " in str(e.args[0]):
        text = str(e.args[0])  # a message; str(e) would put it in quotes
    elif type(e) in (Exception, ValueError, RuntimeError, NotImplementedError) and str(e):
        text = str(e)
    else:
        # Not written for the user, so say what it is
        text = "%s: %s (use --debug for the traceback)" % (type(e).__name__, e)
    return "Error: " + " ".join(text.split())


def main():
    try:
        try:
            _run()
        finally:
            # Here and not at exit, where Python would complain about a closed pipe
            sys.stdout.flush()
    except BrokenPipeError:
        # The reader, such as `head`, has seen enough. End like other tools do
        # (128 + SIGPIPE), with nothing left for Python to flush at exit.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        sys.exit(141)


def _run():
    parser = build_parser()
    if len(sys.argv) >= 2 and sys.argv[1] in ("--version", "-V"):
        try:
            from importlib.metadata import version
            print(version("covsight"))
        except Exception:
            print("covsight (unknown version)")
        return

    args = parser.parse_args()
    if not hasattr(args, "func"):
        parser.print_help()
        sys.exit(1)

    try:
        args.func(args)
    except BrokenPipeError:
        raise
    except Exception as e:
        if getattr(args, "debug", False):
            traceback.print_exc()
        print(error_line(e), file=sys.stderr)
        sys.exit(1)
