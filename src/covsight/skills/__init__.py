"""The agent skill shipped with covsight.

ivpm finds it through the ``agent.skills`` entry point and links it for the
coding agents in use. The hook runs in a bare metadata sweep, so this module
must import nothing outside the standard library.
"""
import os
from typing import List

#: The skill's folder here, its ``name:`` in SKILL.md, and the entry-point name.
SKILL_NAME = "covsight"


def get_skill_dirs() -> List[str]:
    """The folders that hold a ``SKILL.md``."""
    return [os.path.join(os.path.dirname(os.path.abspath(__file__)), SKILL_NAME)]
