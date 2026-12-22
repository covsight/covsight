"""View command: the terminal viewer. Imports Textual only when it runs."""
import argparse
import sys


def _size(text):
    try:
        width, height = (int(n) for n in text.lower().split("x"))
    except ValueError:
        raise argparse.ArgumentTypeError("must be WIDTHxHEIGHT, such as 80x24")
    if not (1 <= width <= 1000 and 1 <= height <= 1000):
        raise argparse.ArgumentTypeError("width and height must be 1 to 1000")
    return width, height


def view(args):
    if not args.screen and not (sys.stdin.isatty() and sys.stdout.isatty()):
        raise ValueError("covsight view needs a terminal; --screen prints the screen as text")

    from covsight.cli.format_detection import detect_format, read_db

    def read(path):
        return read_db(path, args.input_format or detect_format(path))
    db, baseline = read(args.db), None
    try:
        if args.baseline is not None:
            baseline = read(args.baseline)
        from covsight.tui import script
        from covsight.tui.database import Database
        data = Database(db, args.db, args.input_format, args.source_root,
                        baseline, args.baseline or "")
        if args.screen:
            import asyncio
            sys.stdout.write(asyncio.run(
                script.screen_after(data, args.keys, args.size)))
        else:
            code = script.run(data, args.keys)
            if code:
                sys.exit(code)
    finally:
        db.close()
        if baseline is not None:
            baseline.close()


def register(subparsers):
    parser = subparsers.add_parser("view", help="Explore a coverage database in the terminal")
    parser.add_argument("--input-format", "-if", help="Input database format")
    parser.add_argument("--baseline", "-b", default=None, metavar="OLD_DB",
                        help="An older database; the Diff view shows what changed since")
    parser.add_argument("--source-root", "-sr", default=None,
                        help="Directory the recorded source paths are read from")
    parser.add_argument("--keys", "-k", default="", metavar="KEYS",
                        help="Press these keys first, separated by spaces, such as "
                             "'3 / cg_stop enter'; a word that is not a key's name is typed")
    parser.add_argument("--screen", action="store_true",
                        help="Print the resulting screen as text and exit")
    parser.add_argument("--size", type=_size, default=(80, 24), metavar="WxH",
                        help="Screen size for --screen (default: 80x24)")
    parser.add_argument("db", help="Path to the coverage database")
    parser.set_defaults(func=view)
