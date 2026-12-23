############################
Comparing Coverage Databases
############################

``covsight show compare`` compares two coverage databases and reports what changed.
Use it in nightly regressions to detect coverage regressions before they accumulate.
To look through the changes with the keyboard, use ``covsight view`` with
``--baseline``; see :doc:`viewer`.

To see what two regressions of the same design each hit, such as a random and a
targeted one, use ``covsight show pairs``: see :ref:`show-pairs`.

Basic Usage
===========

.. code-block:: bash

    covsight show compare baseline.ncdb current.ncdb

The output is a set of tables, at most 20 rows each; ``-of text`` prints every
row, and ``-of json`` is for scripts. It shows:

* The overall coverage of both databases, and the difference
* Each covergroup with its coverage before and after, and a status:
  ``modified``, ``unchanged``, ``added`` (only in ``current``) or ``removed``
  (only in ``baseline``)
* The bins that are newly covered, those no longer covered, and those that are
  new in ``current``

A bin is covered when its hits reach its goal (``at_least``). With a goal of 3, a
bin that goes from 1 hit to 3 is newly covered, and one that goes from 0 to 1 is
not listed. A bin that one database doesn't have is not covered there, so a new
bin that is covered is in both lists.

A covergroup below a top-level instance is compared with the one in the same
instance; its ``instance`` field and its bins' names give the path.

JSON Output
===========

.. code-block:: bash

    # Did the overall coverage go down?
    covsight show compare baseline.ncdb current.ncdb -of json | jq '.summary.regression'

    # Covergroups that lost coverage
    covsight show compare baseline.ncdb current.ncdb -of json \
        | jq '.covergroup_changes[] | select(.delta != null and .delta < 0)'

    # Bins that were covered and no longer are
    covsight show compare baseline.ncdb current.ncdb -of json \
        | jq '.bin_changes.lost_coverage_bins'

The exit status is 0 whether or not coverage went down, so a script must check
``summary.regression`` itself.

Typical Regression Integration
===============================

Save the previous run's database as the baseline, then compare after each run:

.. code-block:: bash

    # After tests pass
    cp regression.ncdb regression_baseline.ncdb
    make run_all_tests
    covsight merge -o regression.ncdb test_*.ncdb

    # Check for regressions
    covsight show compare regression_baseline.ncdb regression.ncdb

For a full CI/CD example see :doc:`../cicd/github-actions`.

.. _show-pairs:

Two Regressions Side by Side
============================

A random UVM bench and a targeted PSS run often measure the same things in
covergroups with the same names, in different places. ``covsight show pairs`` tells
for each of these covergroups what only one of them hits, and what neither does:

.. code-block:: bash

    covsight show pairs random.cdb pss.cdb

The first database is A, the second is B. Neither is the older or the better one, and
they are not merged. The heading gives the number of runs of each: a side with many more
runs hits more for that reason alone.

**What pairs.** Covergroups pair by the last part of their type name:
``wb_dma_env_pkg::wb_dma_coverage::cg_xfer`` with ``xfer_a::cg_xfer``. Their coverpoints,
crosses and bins pair when the names are equal. When one database has the last part twice,
the name is reported as ambiguous, with the candidates, and is not paired.

**What the columns count.** ``Paired`` bins are in both databases. Each is in one of
``Both``, ``Only A``, ``Only B``, ``Neither`` and ``Infeasible``. A bin is hit when its
hits reach its goal (``at_least``) in that database. Hits of runs that did not pass
or were skipped count, and a note says so. Waivers are not applied.

**What is left out.** ``Unpaired`` bins are in one database only and are in none of the
other columns. Below the table, ``Not compared`` counts them, and the covergroups
without a partner. No percentage is given, as it would not say what was left out.

The bins behind a number are listed with ``--list``, which may be repeated: ``both``,
``only_a``, ``only_b``, ``neither``, ``infeasible``, ``unpaired_a``, ``unpaired_b``,
``unpaired_covergroups`` or ``all``. ``--match`` finds an item by its name in A or in B, and
a covergroup that is found brings all its bins:

.. code-block:: bash

    covsight show pairs random.cdb pss.cdb --list only_b --list neither
    covsight show pairs random.cdb pss.cdb --list all --match cg_xfer -of text

To look around in the same comparison, use ``covsight view random.cdb --pair pss.cdb``
and press :kbd:`9` (see :doc:`viewer`). To send it to someone, use ``covsight report
random.cdb -of html -o report.html --pair pss.cdb`` (see :doc:`../reporting/html-report`).

Items With Different Names
--------------------------

A names file pairs what the two databases name differently. Here the coverpoint
``target`` of A is ``tgt`` in B:

.. code-block:: yaml

    # names.yaml
    coverpoints:
      - {covergroup: cg_stop, a: target, b: tgt}

.. code-block:: bash

    covsight show pairs uvm.cdb pss.cdb --names names.yaml

The file is YAML or JSON, with one or more of these lists. Every key is required:

.. list-table::
   :header-rows: 1
   :widths: 20 40 40

   * - List
     - Keys
     - Pairs
   * - ``covergroups``
     - ``a``, ``b``
     - Two covergroups; also settles an ambiguous name
   * - ``coverpoints``
     - ``covergroup``, ``a``, ``b``
     - Two coverpoints or two crosses
   * - ``bins``
     - ``covergroup``, ``coverpoint``, ``a``, ``b``
     - Two bins of a coverpoint or cross

``a`` and ``b`` are the names in A and in B. ``covergroup`` and ``coverpoint`` say where
the item is, by the name in either. A covergroup goes by its full name or its last part.
Names are taken literally, so there are no patterns. An entry that matches nothing, or
that names an item a second time, is not used, and a warning says why.

Impossible Bins
---------------

``--pss-space`` reads the same export of a PSS model as ``show gaps`` (see
:ref:`pss-space`):

.. code-block:: bash

    covsight show pairs uvm.cdb pss.cdb --names names.yaml --pss-space space.json

A bin that no run hit and that the model rules out is then ``Infeasible`` and not
``Neither``, and is listed with the line of the constraint. The export has the names of
the PSS side; it applies to the other side through the pairs. A bin that either side
hit although the model rules it out is a contradiction. These come first in the output,
with the side and its hits. Without the option the column shows ``-``, and ``Neither``
may count bins that nothing can hit.

In JSON
-------

``-of json`` always has every list, whatever ``--list`` says: ``pairs``, ``ambiguous``,
``unpaired_covergroups`` and ``bins``, with a list for each column, and ``names`` and
``pss_space`` when these files are given.

.. code-block:: bash

    # What the targeted runs add to the random ones
    covsight show pairs random.cdb pss.cdb -of json \
        | jq -r '.bins.only_b[] | "\(.covergroup).\(.coverpoint).\(.bin)"'

Next Steps
==========

* :doc:`../reporting/html-report` — one HTML file to share the result
* :doc:`../cicd/index` — automate comparison in your pipeline
