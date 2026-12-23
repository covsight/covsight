"""The names file of ``covsight show pairs``: what is named differently in A and in B.

YAML, or JSON, with up to three lists. ``a`` and ``b`` are the two names; the
other keys say where the item is, by its name in A or in B::

    covergroups:
      - {a: cg_copy, b: cg_xfer}
    coverpoints:              # and crosses
      - {covergroup: cg_stop, a: target, b: tgt}
    bins:
      - {covergroup: cg_stop, coverpoint: target, a: none, b: idle}

Names are taken literally: nothing here is a pattern.
"""
from typing import Dict, List, NamedTuple

#: list -> the keys of its entries
_KEYS = {
    "covergroups": ("a", "b"),
    "coverpoints": ("covergroup", "a", "b"),
    "bins": ("covergroup", "coverpoint", "a", "b"),
}


class PairNames(NamedTuple):
    path: str
    covergroups: List[Dict[str, str]]
    coverpoints: List[Dict[str, str]]
    bins: List[Dict[str, str]]


def load_pair_names(path: str) -> PairNames:
    """The names file at ``path``; ValueError, saying why, when it is not one."""
    import yaml  # here: only a comparison with a names file needs it

    def wrong(what):
        return ValueError(f"{path}: not a names file: {what}")

    with open(path, "rb") as f:
        text = f.read()
    try:
        # Every value stays text: a bin may be named on, 1 or 0x10
        data = yaml.load(text, Loader=yaml.BaseLoader)
    except (yaml.YAMLError, UnicodeDecodeError, RecursionError) as e:
        raise wrong(" ".join(str(e).split()) or type(e).__name__) from e
    if not isinstance(data, dict):
        raise wrong("it has none of the lists " + ", ".join(_KEYS))
    for name in data:
        if name not in _KEYS:
            raise wrong(f'"{name}" is not one of the lists {", ".join(_KEYS)}')
    lists = {}
    for name, keys in _KEYS.items():
        entries = data.get(name) or []
        if not isinstance(entries, list):
            raise wrong(f'"{name}" is not a list')
        for i, e in enumerate(entries, 1):
            if (not isinstance(e, dict) or set(e) != set(keys)
                    or not all(isinstance(v, str) and v for v in e.values())):
                raise wrong(f"entry {i} of {name} needs a name for each of "
                            f"{', '.join(keys)}, and nothing else")
        lists[name] = entries
    return PairNames(path, **lists)
