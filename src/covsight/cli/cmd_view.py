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

    from covsight.cli.cmd_testplan import plan_file
    from covsight.cli.format_detection import detect_format, read_db

    from covsight.cli.waivers import option_pss_space, option_waivers

    for option, value in (("--names", args.names), ("--pss-space", args.pss_space)):
        if value is not None and args.pair is None:
            raise ValueError(f"{option} is for the Pairs view: give the other database "
                             f"with --pair")

    # Before the database, which can take longer to read
    plan, waivers = plan_file(args.testplan), option_waivers(args)
    names, space = None, option_pss_space(args)
    if args.names is not None:
        from covsight.analysis.pair_names import load_pair_names
        names = load_pair_names(args.names)

    def read(path):
        return read_db(path, args.input_format or detect_format(path))
    db, baseline, pair = read(args.db), None, None
    try:
        if args.baseline is not None:
            baseline = read(args.baseline)
        if args.pair is not None:
            pair = read(args.pair)
        if plan is None:
            from covsight.core.ncdb.testplan import get_testplan
            plan = get_testplan(db)
        from covsight.tui import script
        from covsight.tui.database import Database
        data = Database(db, args.db, args.input_format, args.source_root,
                        baseline, args.baseline or "", plan, args.testplan or "",
                        waivers, args.waivers or "",
                        pair, args.pair or "", names, space)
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
        if pair is not None:
            pair.close()


def register(subparsers):
    parser = subparsers.add_parser("view", help="Explore a coverage database in the terminal")
    parser.add_argument("--input-format", "-if", help="Input database format")
    parser.add_argument("--baseline", "-b", default=None, metavar="OLD_DB",
                        help="An older database; the Diff view shows what changed since")
    parser.add_argument("--pair", default=None, metavar="DB_B",
                        help="Another regression, such as a targeted one beside a random one; "
                             "the Pairs view shows what each of the two hits")
    parser.add_argument("--names", default=None, metavar="FILE",
                        help="With --pair: names file (YAML or JSON) that pairs what the two "
                             "databases name differently")
    parser.add_argument("--pss-space", default=None, metavar="FILE",
                        help="With --pair: JSON of `pssc cov space`; the Pairs view tells the "
                             "bins that it rules out from those that neither hits")
    parser.add_argument("--testplan", default=None, metavar="PATH",
                        help="Testplan file (YAML, JSON or Hjson) to use instead of the one "
                             "stored in the database")
    parser.add_argument("--waivers", default=None, metavar="PATH",
                        help="Waiver file (JSON) to apply instead of the waivers stored in "
                             "the database")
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
