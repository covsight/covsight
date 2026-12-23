"""The --waivers option, and what the reports say about waivers."""
import json


def load_waivers(path):
    """The waivers in the file at ``path``.

    ValueError when it is not a waiver file. Core would take a missing list for
    no waivers, and a waiver without a scope for one that covers everything.
    """
    from covsight.core.ncdb.waivers import WaiverSet

    with open(path, "rb") as f:
        text = f.read()
    try:
        data = json.loads(text)
    except ValueError as e:
        raise ValueError(f"{path}: not a waiver file, which is JSON: {e}") from e
    waivers = data.get("waivers") if isinstance(data, dict) else None
    if not isinstance(waivers, list):
        raise ValueError(f'{path}: not a waiver file: it has no "waivers" list')
    for i, w in enumerate(waivers, 1):
        for key in ("id", "scope_pattern"):
            if not isinstance(w, dict) or not isinstance(w.get(key), str) or not w[key]:
                raise ValueError(f'{path}: waiver {i} has no "{key}"')
    try:
        return WaiverSet.from_dict(data)
    except ValueError as e:
        raise ValueError(f"{path}: {e}") from e


def add_waivers_option(parser):
    parser.add_argument("--waivers", default=None, metavar="FILE",
                        help="JSON file with waivers, used in place of those stored in "
                             "the database")


def option_waivers(args):
    """The waivers of --waivers; None, for those of the database, without it."""
    return None if args.waivers is None else load_waivers(args.waivers)


def adjusted_score(score) -> str:
    """The score of the bins that are neither waived nor infeasible."""
    adjusted = score["adjusted_percent"]
    pct = "no bins" if adjusted is None else f"{adjusted:.1f}%"
    return (f"{pct} ({score['hit']} of {score['adjusted_total']}) without "
            f"{score['waived']} waived and {score['infeasible']} infeasible bins")


def write_waivers(waivers, out):
    """Every waiver with what it did and its reason; nothing if there are none."""
    if waivers:
        out.write(f"Waivers ({len(waivers)}):\n")
    for w in waivers:
        bins = f"{len(w['bins'])} not hit"
        if w["stale_bins"]:
            bins += f", {len(w['stale_bins'])} hit without it"
        out.write(f"  {w['id']}  {w['status']}, {w['kind']}, bins: {bins}  "
                  f"{' '.join(w['rationale'].split()) or '(no reason given)'}\n")


def write_waivers_and_notes(data, out):
    """The end of the header of a show command, before its table."""
    write_waivers(data["waivers"], out)
    for note in data["notes"]:
        out.write(f"Note: {note}\n")
    if data["waivers"] or data["notes"]:
        out.write("\n")


def bin_remark(entry) -> str:
    """What the hits and the goal of a bin do not say about it, after its name."""
    if entry["status"] in ("waived", "infeasible"):
        return f"  ({entry['status']} by {entry['waiver']}: {entry['reason']})"
    if entry["waiver"]:
        return f"  (waiver {entry['waiver']} is stale)"
    if entry["status"] == "excluded" or entry["status"] == "unhit" and entry.get("goal_met"):
        return f"  ({entry['reason']})"
    return ""
