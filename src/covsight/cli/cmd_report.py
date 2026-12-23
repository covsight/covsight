"""Report command."""
import os
import shutil
import sys

from covsight.cli.cmd_testplan import plan_file
from covsight.cli.format_detection import detect_format, read_db
from covsight.cli.waivers import option_waivers
from covsight.core.ext import FormatRegistry, FormatRptOutFlags


def report(args):
    registry = FormatRegistry()
    if args.input_format is None:
        args.input_format = detect_format(args.db, registry)
    if args.output_format is None:
        args.output_format = "text"

    output_desc = registry.get_rpt_format(args.output_format)
    # Before the database, which can take longer to read
    if args.output_format == "html":
        args.plan, args.waiver_set = plan_file(args.testplan), option_waivers(args)
    elif args.testplan is not None or args.waivers is not None:
        # Not dropped silently: the report would look as if they had been applied
        raise ValueError("--testplan and --waivers need the html output format (-of html)")
    in_db = read_db(args.db, args.input_format, registry)

    fp = None
    try:
        if args.output_format == "html" and args.plan is None:
            from covsight.core.ncdb.testplan import get_testplan
            args.plan = get_testplan(in_db)
        if args.out is None:
            if (output_desc.out_flags & FormatRptOutFlags.Stream) == 0:
                raise Exception(f"Output format {args.output_format} requires an explicit destination")
            fp = sys.stdout
        elif (output_desc.out_flags & FormatRptOutFlags.Stream) != 0:
            fp = open(args.out, "w", encoding="utf-8" if args.output_format == "html" else None)
        elif (output_desc.out_flags & FormatRptOutFlags.Dir) != 0:
            if os.path.exists(args.out):
                if not os.path.isdir(args.out):
                    raise Exception(f"Output format {args.output_format} requires a directory destination")
                shutil.rmtree(args.out)
            os.makedirs(args.out)
            fp = args.out
        else:
            raise Exception(f"Unsupported output flags for {args.output_format}: {output_desc.out_flags}")

        output_desc.fmt_if.report(in_db, fp, args)
    finally:
        if fp not in (None, sys.stdout) and hasattr(fp, "close"):
            fp.close()
        in_db.close()


def register(subparsers):
    parser = subparsers.add_parser("report", help="Generate a coverage report")
    parser.add_argument("--out", "-o", help="Output report path")
    parser.add_argument("--input-format", "-if", help="Input database format")
    parser.add_argument("--output-format", "-of", choices=["text", "json", "html"], help="Report output format (default: text)")
    parser.add_argument("--testplan", default=None, metavar="PATH",
                        help="With html: testplan file (YAML, JSON or Hjson) to use instead of "
                             "the one stored in the database")
    parser.add_argument("--waivers", default=None, metavar="PATH",
                        help="With html: waiver file (JSON) to apply instead of the waivers "
                             "stored in the database")
    parser.add_argument("db", help="Coverage database path")
    parser.set_defaults(func=report)
