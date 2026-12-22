############################
Comparing Coverage Databases
############################

``covsight show compare`` compares two coverage databases and reports what changed.
Use it in nightly regressions to detect coverage regressions before they accumulate.
To look through the changes with the keyboard, use ``covsight view`` with
``--baseline``; see :doc:`viewer`.

Basic Usage
===========

.. code-block:: bash

    covsight show compare baseline.ncdb current.ncdb

The output is JSON; add ``-of text`` for tables. It shows:

* The overall coverage of both databases, and the difference
* Each covergroup with its coverage before and after, and a status:
  ``modified``, ``unchanged``, ``added`` (only in ``current``) or ``removed``
  (only in ``baseline``)
* The bins that are newly covered, those no longer covered, and those that are
  new in ``current``

A covergroup below a top-level instance is compared with the one in the same
instance; its ``instance`` field and its bins' names give the path.

JSON Output
===========

.. code-block:: bash

    # Did the overall coverage go down?
    covsight show compare baseline.ncdb current.ncdb | jq '.summary.regression'

    # Covergroups that lost coverage
    covsight show compare baseline.ncdb current.ncdb \
        | jq '.covergroup_changes[] | select(.delta != null and .delta < 0)'

    # Bins that were covered and no longer are
    covsight show compare baseline.ncdb current.ncdb \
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
    covsight show compare regression_baseline.ncdb regression.ncdb -of text

For a full CI/CD example see :doc:`../cicd/github-actions`.

Next Steps
==========

* :doc:`../reporting/html-report` — the planned HTML report
* :doc:`../cicd/index` — automate comparison in your pipeline
