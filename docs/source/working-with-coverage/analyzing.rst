######################
Analyzing Coverage
######################

The ``covsight show`` sub-commands extract coverage data from any supported
database and print it in text or JSON format. Use them for quick checks,
scripting, and CI/CD gates.

Recommended Workflow
====================

Work through these commands in order for an efficient analysis session:

1. Get an overall health check
2. Find what is not covered
3. Prioritize where to work next
4. Drill down into specific items

Step 1 — Summary
================

.. code-block:: bash

    covsight show summary coverage.ncdb

Prints overall coverage percentage and a breakdown by type (functional, code,
assertion, toggle). Add ``--output-format json`` for machine-readable output:

.. code-block:: bash

    covsight show summary coverage.ncdb --output-format json | jq '.overall_coverage'

Step 2 — Gaps
=============

.. code-block:: bash

    covsight show gaps coverage.ncdb

Lists every item below 100% coverage. Use ``--threshold`` to show only items
below a specific percentage, and ``--limit`` to cap the output (see
:ref:`limit-and-match`):

.. code-block:: bash

    covsight show gaps coverage.ncdb --threshold 80 --limit 20

.. _overall-percentages:

.. rubric:: Why ``summary`` and ``gaps`` give different percentages

Both have an ``overall_coverage``, worked out in two ways, and
``overall_method`` says which:

* ``covergroup_mean`` (``show summary``, ``show metrics``): the weighted mean
  over covergroups, where each covergroup is the weighted mean of its
  coverpoints and crosses. ``show compare`` uses it too.
* ``bins`` (``show gaps``): covered bins divided by all bins. ``show summary``
  gives the same number as ``statistics.bin_coverage``, and ``show metrics``
  as ``coverage_percentage``.

A covergroup with 2 bins counts as much as one with 200 in the first, and a
hundredth as much in the second, so the two agree only by chance or at 0% and
100%. Use the first for coverage goals and CI gates, and the second to see how
many bins are left. When a database has no covergroups, ``show summary``
reports code coverage: ``overall_basis`` is ``code`` and ``overall_method`` is
``code_items``, covered items divided by all items.

Step 3 — Hotspots
=================

.. code-block:: bash

    covsight show hotspots coverage.ncdb

Provides prioritized recommendations (P0/P1/P2) based on coverage percentage
and potential impact. The ``--target`` option sets the goal:

.. code-block:: bash

    covsight show hotspots coverage.ncdb --target 90

Step 4 — Drill Down
===================

.. rubric:: Covergroups

.. code-block:: bash

    covsight show covergroups coverage.ncdb
    covsight show covergroups coverage.ncdb --match "alu_*"

.. rubric:: Bins

.. code-block:: bash

    covsight show bins coverage.ncdb --covergroup addr_cg
    covsight show bins coverage.ncdb --status missed   # only uncovered bins

Crosses are listed with the coverpoints: ``show covergroups`` has a
``crosses`` list, and ``show bins`` and ``show gaps`` name the cross under
``coverpoint`` and mark its bins ``"cross": true``. ``show hotspots`` marks crosses the same way,
and ``show metrics`` counts complete, partial and empty crosses beside the
coverpoints.

.. rubric:: Tests

.. code-block:: bash

    covsight show tests coverage.ncdb

Shows per-test pass/fail status and test-specific coverage contribution, and
the random seed of each test that recorded one (``covsight convert --seed``).

.. rubric:: Hierarchy

.. code-block:: bash

    covsight show hierarchy coverage.ncdb --depth 3

.. rubric:: Code coverage on the source

.. code-block:: bash

    covsight show code-coverage coverage.ncdb -of text   # totals per kind, instance, file
    covsight show source coverage.ncdb -sr .             # each line with its hit count
    covsight show source coverage.ncdb -sr . -u          # only lines with something missed

``show source`` prints each source line with its hit count, and under the
line the branch arms and expression rows that start on it. ``#`` marks a
line, arm or row never hit; ``~`` a line that ran but has an arm or row
under it that did not. ``--source-root`` / ``-sr`` is the directory the
recorded source paths are read from; ``--file`` / ``-f`` picks files.
:doc:`../examples/01-code-basics` walks through reading it.

.. rubric:: Assertions and Toggle

.. code-block:: bash

    covsight show assertions coverage.ncdb
    covsight show toggle coverage.ncdb

.. _limit-and-match:

Shorter Lists
=============

Every ``show`` command that prints a list takes the same two options:

* ``--limit N`` / ``-l N`` — at most ``N`` entries of each list. ``0`` gives
  only the counts.
* ``--match PATTERN`` / ``-m PATTERN`` — only entries whose name matches.

.. code-block:: bash

    covsight show gaps coverage.ncdb --match addr_cg --limit 20
    covsight show bins coverage.ncdb --match "cg_*.cp_len.*"
    covsight show tests coverage.ncdb --match smoke

The name is the whole path of the entry, such as ``covergroup.coverpoint.bin``
for a bin, or the instance path for a signal. Case is ignored.

* Plain text matches anywhere in the name.
* With ``*`` (any text) or ``?`` (one character), the pattern must match whole
  parts of the name, separated by ``.``, ``::`` or ``/``: ``cg_*`` finds
  ``pkg::cg_arb`` but not ``my_cg_arb``. Quote it, so that the shell leaves it
  alone.
* Brackets are ordinary characters: ``--match "ch[3]"`` finds the bin ``ch[3]``.

``--match`` is applied before ``--limit``. The output then has ``list_counts``,
which gives for each list how many entries are ``shown``, how many ``matched``,
and the ``total`` the command lists without these two options:

.. code-block:: json

    "list_counts": {
      "uncovered_bins": {"shown": 20, "matched": 41, "total": 330}
    }

Text output ends with the same counts. All other numbers, such as those under
``summary``, still describe the whole database.

``show hotspots`` shows 10 entries of each list unless ``--limit`` says
otherwise. ``show hierarchy`` keeps the parents of each matching scope, without
counting them. ``show source`` and ``show code-coverage`` choose files (and
instances), not lines, and the LCOV and Cobertura exports are always complete.
``show metrics`` prints no list and has neither option.

Other Options
=============

All ``show`` commands accept:

* ``--output-format`` / ``-of`` — ``json``, ``text`` (default varies by command)
* ``--out`` / ``-o`` — write output to a file instead of stdout
* ``--input-format`` / ``-if`` — source format (default: auto-detected)
* ``--debug`` — print the Python traceback when the command fails

Text output has one row per entry, with the name in full at the end of the row,
so it is shorter than JSON and works with ``grep`` and ``head``:

.. code-block:: bash

    covsight show gaps coverage.ncdb -of text | head -20

In ``show covergroups --include-bins -of text``, the two numbers of a bin are its
hits and its goal. JSON has every field; text leaves some out, such as the
physical name of a test.

An error is one line on stderr, starting with ``Error:``, and the exit status
is 1. A mistake in the options also prints the usage, and exits with 2.

Coverage Gate Script
====================

Check whether coverage meets a threshold in CI/CD:

.. code-block:: bash

    #!/bin/bash
    COVERAGE=$(covsight show summary coverage.ncdb -of json | jq -r '.overall_coverage')
    THRESHOLD=80
    if (( $(echo "$COVERAGE < $THRESHOLD" | bc -l) )); then
        echo "Coverage ${COVERAGE}% is below ${THRESHOLD}%"
        exit 1
    fi

See the full parameter reference in :doc:`../reference/cli`.

Next Steps
==========

* :doc:`comparing` — compare two databases to detect regressions
* :doc:`../reporting/exporting` — export to Cobertura or LCOV
* :doc:`../cicd/index` — ready-to-use CI/CD pipeline examples
