######################
Analyzing Coverage
######################

The ``covsight show`` sub-commands extract coverage data from any supported
database and print it as a short table, or as JSON for scripts and CI/CD gates
(``-of json``). To explore the same data with the keyboard, use the
:doc:`terminal viewer <viewer>`.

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

Prints the overall coverage percentage and a breakdown by type: functional
coverage, code coverage with each of its kinds, and cover directives, as far as
the database has them. Add ``-of json`` for a script:

.. code-block:: bash

    covsight show summary coverage.ncdb -of json | jq '.overall_coverage'

Step 2 — Gaps
=============

.. code-block:: bash

    covsight show gaps coverage.ncdb

Lists every uncovered bin. Use ``--threshold`` to show only the bins of
coverpoints and crosses below a specific percentage, and ``--limit`` to cap the output (see
:ref:`limit-and-match`):

.. code-block:: bash

    covsight show gaps coverage.ncdb --threshold 80 --limit 20

.. _waived-bins:

.. rubric:: Waived bins, and failing or skipped runs

Bins that a waiver accepts as not hit, or says cannot be hit, are left out of the
list. The lines above it say how many there are, and give each waiver with its
reason. ``--waived`` lists these bins too:

.. code-block:: bash

    covsight show gaps coverage.ncdb --waived
    covsight show gaps coverage.ncdb --waivers waivers.json

``--waivers`` takes the waivers from a file instead of the database; ``show bins``
and ``show summary`` have it too. See :ref:`waivers`.

Hits of failing runs, and any recorded for a skipped test, count in these lists, as in
every coverage percentage, but not for closure (``covsight testplan closure``).
``show gaps`` therefore says how many more bins only such runs brought to their goal, and
``show bins`` marks them. In
JSON each bin has a ``status`` (``hit``, ``unhit``, ``waived``, ``infeasible`` or
``excluded``), a ``reason`` and a ``waiver``.

``show summary`` prints the figure for closure next to the overall coverage when the
two count different bins, and once more without the waived and infeasible bins. In
JSON it is ``score``. ``overall_coverage`` does not depend on waivers.

.. _pss-space:

.. rubric:: Bins that a PSS model rules out

The constraints of a PSS model can make a bin impossible to hit. The PSS compiler
``pssc`` finds these bins, and the constraints that rule them out::

    pssc cov space wb_dma_cov.pss --json > space.json

.. note::

   ``pssc cov space`` is not in a released pssc yet.

Pass the file to ``show summary``, ``show gaps`` or ``show bins``:

.. code-block:: bash

    covsight show summary pss.cdb --pss-space space.json
    covsight show gaps pss.cdb --pss-space space.json

The bins become ``infeasible``, with the line of the constraint as the reason, such as
``ruled out by wb_dma_cov.pss:17``. This adds to the waivers. A bin that also has a
waiver is counted once, as infeasible, and its reason names both.

A bin that the file calls impossible but that **was hit**, even once or by a failing
run, is a contradiction: the model and the file disagree, or the bench broke a
constraint. All of them are at the top of the output, whatever ``--limit`` and
``--match`` say. Their status is ``contradiction``; their hits still count.

Bins are matched by their exact names. The output says which infeasible bins the
database does not have, and warns when the file does not belong to the database, or when
the runs name another plan (their attribute ``pssunit.plan``) than the file does.

In JSON all this is in ``pss_space``: ``contradictions``, ``infeasible_bins``,
``not_in_database``, ``notes`` and the counts. Bins that the file rules out have
``excluded_by``, a list of ``file`` and ``line``.

``covsight testplan closure`` with its gates and JUnit file, ``covsight view`` and
``covsight report`` do not read the file: there such a bin counts as not hit, and a
contradiction as an ordinary hit.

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

Prints three lists, each with the best place to start first, and a few lines of
advice:

* ``low_coverage_covergroups`` — covergroups below the threshold, by weight and
  missing coverage
* ``incomplete_coverpoints`` — coverpoints and crosses that are partly covered
* ``high_value_targets`` — coverpoints and crosses that need only a few more bins

``--threshold`` sets the percentage below which a covergroup is in the first
list (default 80):

.. code-block:: bash

    covsight show hotspots coverage.ncdb --threshold 90

Step 4 — Drill Down
===================

.. rubric:: Covergroups

.. code-block:: bash

    covsight show covergroups coverage.ncdb
    covsight show covergroups coverage.ncdb --match "alu_*"

.. rubric:: Bins

.. code-block:: bash

    covsight show bins coverage.ncdb --covergroup addr_cg
    covsight show bins coverage.ncdb --max-hits 0      # only bins never hit
    covsight show bins merged.cdb --tests --match "cg_arb.cp_pri.*"

Crosses are listed with the coverpoints: ``show covergroups`` has a
``crosses`` list, and ``show bins`` and ``show gaps`` name the cross under
``coverpoint`` and mark its bins ``"cross": true``. ``show hotspots`` marks crosses the same way,
and ``show metrics`` counts complete, partial and empty crosses beside the
coverpoints.

``--tests`` adds the runs that hit each bin, most hits first: ``name``, ``seed``
and ``hits`` under ``tests``. Text output lists the first 5 runs of each bin, and
all of them when only one bin is listed. Hits that come from no known run are
counted in ``hits_without_run``. The database must say which run hit each bin,
as for `What each run added`_ below; ``runs_without_hits`` and ``note`` are the
same.

Covergroups count wherever they are in the design. One below a top-level
instance has an ``instance`` field with the path of the instance that holds it,
such as ``"instance": "top.u_dma"``, and text output puts that path before the
name: ``top.u_dma.cg_len``. So does a covergroup of a top-level instance, when
another top-level instance has one of the same name. ``--covergroup`` takes the
name with or without the path; without it, every covergroup of that name is
listed.

.. rubric:: Tests

.. code-block:: bash

    covsight show tests coverage.ncdb

Shows whether each test passed, its date, and the random seed of each test that
recorded one (``covsight convert --seed``). A skipped test is listed as ``SKIPPED`` and
counted apart, here and in ``show summary``::

    6 tests: 4 passed, 2 skipped, 0 failed

In JSON its ``passed`` is false and its ``skipped`` is true, and the totals have a
``skipped`` count. See :ref:`skipped-tests` for what it means for a testplan.

.. _What each run added:

.. rubric:: What each run added

.. code-block:: bash

    covsight show runs merged.cdb --order seed
    covsight show runs merged.cdb --order best --limit 10
    covsight show runs merged.cdb --keep

Lists the runs of a merged database with three numbers each: the covergroup
bins the run hit (``bins_hit``), the bins it added (``bins_added``), and the
bins covered so far (``covered_bins``). A run adds a bin when its hits, together
with those of the runs listed before it, reach the bin's goal. A bin with a goal
of 10 can so be covered by several runs together, and the last of them adds it.

``--order`` says how the runs are added up:

* ``seed`` — by seed number. When the last runs add nothing, more seeds of the
  same test are unlikely to help.
* ``best`` — next comes the run that brings the bins closest to their goals. The
  top of the list is where most of the coverage comes from.
* without it, the order in the database.

``--keep`` lists only a small set of runs that together cover the same bins as
all of them, best first; ``kept_runs`` in the summary counts them. None of these
runs can be left out without losing a bin, but another, smaller set may exist.
The set looks at covergroup bins only: a run that is not in it may still find a
bug or cover other code.

The database must say which run hit each bin. Runs for which it does not are
listed under ``runs_without_hits``, never as adding 0, and ``note`` says how to
get them: import their coverage files again with covsight 0.4.0 or later, and
merge.

.. rubric:: Hierarchy

.. code-block:: bash

    covsight show hierarchy coverage.ncdb --max-depth 3

.. rubric:: Code coverage on the source

.. code-block:: bash

    covsight show code-coverage coverage.ncdb           # totals per kind, instance, file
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

Without other options, a ``show`` command prints at most 20 entries of each list. When
that leaves some out, the last lines say how many there are:

.. code-block:: text

    uncovered_bins: 20 of 330 shown
    Use --limit N to show more, or -of text to show all.

Nothing is left out with ``-of text`` or ``-of json``, or when ``--out`` writes a
file. Use one of them before a pipe: ``| grep`` sees only what is printed. ``show source`` always prints every line.

Every ``show`` command that prints a list takes the same two options:

* ``--limit N`` / ``-l N`` — at most ``N`` entries of each list. ``0`` gives
  only the counts.
* ``--match PATTERN`` / ``-m PATTERN`` — only entries whose name matches.

.. code-block:: bash

    covsight show gaps coverage.ncdb --match addr_cg --limit 20
    covsight show bins coverage.ncdb --match "cg_*.cp_len.*"
    covsight show tests coverage.ncdb --match smoke

The name is the whole path of the entry, such as ``covergroup.coverpoint.bin``
for a bin, or the instance path for a signal. When a covergroup has an
``instance``, its path comes first. Case is ignored.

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

``show hotspots`` shows 10 entries of each list, in every format, unless
``--limit`` says otherwise. ``show hierarchy`` keeps the parents of each matching scope, without
counting them. ``show source`` and ``show code-coverage`` choose files (and
instances), not lines, and the LCOV and Cobertura exports are always complete.
``show metrics`` prints no list and has neither option.

Other Options
=============

All ``show`` commands accept:

* ``--output-format`` / ``-of`` — ``text`` for tables with every entry, or ``json``
  with every field. Without it you get the same tables, cut to 20 entries of
  each list (see :ref:`limit-and-match`). Scripts that read JSON
  must give ``-of json``; before version 0.4.0 it was the default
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
