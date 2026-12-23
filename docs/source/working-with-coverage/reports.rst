.. _reports:

#############################
Reports and CI/CD Integration
#############################

These reports say which testpoints of a testplan are closed, for a CI system or a
script. They all start from one result, so they agree with each other and with
``covsight testplan closure``. :ref:`testplan` explains the states and the gate.

.. contents:: On this page
   :local:
   :depth: 2

-----------

************************
Closure and gate reports
************************

On the command line, with the verdicts as text or as JSON::

    covsight testplan import coverage.cdb uart.yaml
    covsight testplan closure coverage.cdb
    covsight testplan closure coverage.cdb -of json

The same in Python:

.. code-block:: python

    import json

    from covsight.core.ncdb.closure import evaluate_closure
    from covsight.core.ncdb.ncdb_ucis import NcdbUCIS
    from covsight.core.ncdb.testplan import get_testplan

    db = NcdbUCIS("coverage.cdb")
    plan = get_testplan(db)
    result = evaluate_closure(plan, db)

    for row in result.rows:
        print(row.stage, row.name, row.state.value, row.reason)

    # Evaluate a stage gate
    gate = result.gate("V2")
    print(gate.message)

    # Machine-readable JSON
    print(json.dumps(result.to_dict(), indent=2))

``evaluate_closure`` applies the waivers stored in the database. Pass others with
``waivers=WaiverSet.load("waivers.json")``.

.. note::

   ``compute_closure`` and ``stage_gate_status`` in
   ``covsight.core.ncdb.testplan_closure`` are deprecated: they close a testpoint when
   its tests pass, also if the bins it names are not hit. The closure, stage gate and
   regression delta functions of ``covsight.core.ncdb.reports`` take only their results.

-----------

**********************
Regression delta
**********************

Find the testpoints that changed state between two databases, with the ``plan`` from
above:

.. code-block:: python

    before = evaluate_closure(plan, NcdbUCIS("baseline.cdb"))
    after = evaluate_closure(plan, NcdbUCIS("coverage.cdb"))

    old = {row.name: row.state for row in before.rows}
    for row in after.rows:
        if row.state != old[row.name]:
            print(f"{row.name}: {old[row.name].value} -> {row.state.value} ({row.reason})")

-----------

**********************
JUnit XML export
**********************

Write the verdict of ``testplan closure`` on each testpoint as a JUnit XML file
for CI dashboards, once the testplan is in the database::

    covsight testplan export-junit coverage.cdb --out closure_results.xml

Each testpoint is a ``<testcase>``, with its reason in the message:

.. list-table::
   :header-rows: 1
   :widths: 60 40

   * - Testpoint
     - JUnit
   * - ``closed``, ``tests_only``
     - pass
   * - ``failing``, ``not_run``, ``open``, ``no_test``
     - ``<failure>``, also when the test was skipped (``not_run``)
   * - ``error``: the plan names coverage that is not in the database
     - ``<error>``
   * - ``deferred``, ``must_fail``, ``na``
     - ``<skipped>``: it does not block, but it is not done either

Waivers stored in the database apply; ``--waivers FILE`` takes them from a file
instead. The command exits 0 also when testpoints fail: the CI system reads that
from the file. Use ``testplan closure --stage`` for a gate.

From Python::

    from covsight.core.ncdb.testplan_export import export_junit_xml

    export_junit_xml(result, "closure_results.xml")

-----------

**********************
GitHub Annotations
**********************

Emit GitHub Actions workflow commands for inline PR annotations::

    from covsight.core.ncdb.testplan_export import export_github_annotations

    export_github_annotations(result)  # writes to stdout

Testpoints that are ``failing`` or ``error`` are errors, and the others that block a
gate are warnings. A waiver on a bin that is hit gives a notice.

In a GitHub Actions workflow::

    - name: Compute closure
      run: |
        python -c "
        from covsight.core.ncdb.ncdb_ucis import NcdbUCIS
        from covsight.core.ncdb.testplan import get_testplan
        from covsight.core.ncdb.closure import evaluate_closure
        from covsight.core.ncdb.testplan_export import export_github_annotations
        db = NcdbUCIS('coverage.cdb')
        plan = get_testplan(db)
        export_github_annotations(evaluate_closure(plan, db))
        "

-----------

**********************
GitHub Step Summary
**********************

Write a markdown table to ``$GITHUB_STEP_SUMMARY``::

    import os
    from covsight.core.ncdb.testplan_export import export_summary_markdown

    md = export_summary_markdown(result, stage_gate="V2")
    with open(os.environ["GITHUB_STEP_SUMMARY"], "a") as f:
        f.write(md)

It has the gate, the blocking testpoints with their reasons, and lists the deferred,
must-fail and waived ones apart. Without ``stage_gate`` it reports every gate.

.. seealso::

   * :ref:`testplan` — Testplan format and closure computation
   * :ref:`test-history` — Binary test history API
