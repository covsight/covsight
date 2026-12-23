"""The --waivers option, and what the reports say about waivers."""
import json

from covsight.cli.show.text_table import bin_name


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


def add_pss_space_option(parser):
    parser.add_argument("--pss-space", default=None, metavar="FILE",
                        help="JSON of `pssc cov space`: its infeasible bins are not gaps, "
                             "and those that were hit are reported as contradictions")


def option_pss_space(args):
    """The export of --pss-space, or None."""
    if args.pss_space is None:
        return None
    from covsight.analysis.pss_space import load_pss_space
    return load_pss_space(args.pss_space)


def write_contradictions(data, out):
    """The very top of a show command: hit bins that the PSS export calls impossible."""
    found = data.get("pss_space", {}).get("contradictions")
    if found:
        out.write(f"CONTRADICTIONS ({len(found)}): hit, but impossible according to "
                  f"{data['pss_space']['file']}\n")
        for b in found:
            out.write(f"  {bin_name(b)}  {b['reason']}\n")
        out.write("The model and the export disagree, or the bench broke a constraint.\n\n")


def _write_pss_space(space, out):
    out.write(f"PSS space: {space['file']}\n")
    for note in space["notes"]:
        out.write(f"Warning: {note}\n")
    out.write(f"{space['goals_in_database']} of its {space['goals']} goals are in the database; "
              f"it calls {space['infeasible']} infeasible\n")
    for b in space["infeasible_bins"]:
        out.write(f"  {bin_name(b)}  {b['reason']}\n")
    missing = space["infeasible"] - space["infeasible_in_database"]
    if missing:
        out.write(f"{missing} of its {space['infeasible']} infeasible bins are not in the "
                  f"database:\n")
        for name in space["not_in_database"]:
            out.write(f"  {name}\n")
    out.write("\n")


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
    if "pss_space" in data:
        _write_pss_space(data["pss_space"], out)
    write_waivers(data["waivers"], out)
    for note in data["notes"]:
        out.write(f"Note: {note}\n")
    if data["waivers"] or data["notes"]:
        out.write("\n")


def bin_remark(entry) -> str:
    """What the hits and the goal of a bin do not say about it, after its name."""
    if "excluded_by" in entry:
        return f"  ({entry['status']}: {entry['reason']})"
    if entry["status"] in ("waived", "infeasible"):
        return f"  ({entry['status']} by {entry['waiver']}: {entry['reason']})"
    if entry["waiver"]:
        return f"  (waiver {entry['waiver']} is stale)"
    if entry["status"] == "excluded" or entry["status"] == "unhit" and entry.get("goal_met"):
        return f"  ({entry['reason']})"
    return ""
