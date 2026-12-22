"""How query rows say which covergroup they are about."""
from typing import Any, Dict


def covergroup_id(cg, key: str = "covergroup") -> Dict[str, Any]:
    """The covergroup's name under ``key``, and "instance" when it needs one.

    "instance" is left out for a covergroup of a top-level instance, unless
    two top-level instances have a covergroup of that name.
    """
    ret = {key: cg.name}
    if cg.instance:
        ret["instance"] = cg.instance
    return ret


def is_covergroup(cg, name: str) -> bool:
    """Whether ``name`` is the covergroup's name, with or without instance."""
    return name in (cg.name, cg.instname)
