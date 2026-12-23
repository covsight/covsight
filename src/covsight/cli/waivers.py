"""The --waivers option."""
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
