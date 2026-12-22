############################
Use with a Coding Agent
############################

covsight comes with an *agent skill*: a short guide that tells a coding agent
which command answers which question, how to list the top gaps, and how to keep
the output short. Once it is installed you can ask, for example, "what are the
top coverage gaps in ``regress.cdb``?".

Install the Skill
=================

`ivpm <https://github.com/fvutils/ivpm>`_ installs it for the agents you use. In
your project, with covsight installed in the project's Python environment:

.. code-block:: bash

    ivpm skills install covsight --python path/to/venv/bin/python

``--agent claude`` or ``--agent cursor`` installs it for that agent only. A
project that has covsight among the dependencies in its ``ivpm.yaml`` gets the
skill from ``ivpm update``, with no further step.

The agent runs the ``covsight`` command itself, so it must be on the ``PATH`` the
agent uses.

Without ivpm
============

The skill is one file, ``SKILL.md``. This prints the folder that holds it, to copy
or link to where your agent looks for skills:

.. code-block:: bash

    python -c "from covsight.skills import get_skill_dirs; print(*get_skill_dirs())"
