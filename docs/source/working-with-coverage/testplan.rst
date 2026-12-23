.. _testplan:

####################
Testplan Integration
####################

covsight can embed a structured *testplan* inside each NCDB ``.cdb`` file.
A testplan describes the verification tasks (testpoints) and functional
coverage groups expected for a design. Together with the binary test
history (see :ref:`test-history`) it enables:

* **Closure reporting** — did every testpoint's tests pass, and hit the bins it names?
* **Stage gate evaluation** — are all V1/V2/V3 testpoints closed?
* **Merge propagation** — the testplan travels with the database so
  reports always use the correct plan.

.. contents:: On this page
   :local:
   :depth: 2

-----------

**********************
Quick-start
**********************

Author a testplan in YAML::

    # uart.yaml
    $schema: "https://schema.covsight.io/testplan/v1"
    format_version: 1
    name: uart
    owner: dv-team
    goals:
      - id: functional
        title: Functional verification
        status: in_progress
        goals:
          - id: reset
            title: Reset behaviour
            status: complete
            testpoints:
              - name: uart_reset
                stage: V1
                tests: [uart_smoke, uart_reset_test]
                coverage:
                  - type: covergroup
                    path: uart_env.uart_reset_cg

Validate and inspect it::

    covsight testplan validate uart.yaml
    covsight testplan show uart.yaml

Embed it in a database and compute closure::

    covsight testplan import coverage.cdb uart.yaml
    covsight testplan closure coverage.cdb

Export a JUnit report for CI::

    covsight testplan export-junit coverage.cdb --out results.xml

-----------

**********************
Testplan format
**********************

The preferred format is **YAML** (``$schema`` field enables editor validation).
JSON and Hjson are also accepted by all commands.

Reading Hjson needs a package that ``pip install covsight`` does not bring::

    pip install "covsight-core[hjson]"

A minimal example::

    $schema: "https://schema.covsight.io/testplan/v1"
    format_version: 1
    name: uart
    goals:
      - id: functional
        title: Functional verification
        testpoints:
          - name: uart_reset
            stage: V1
            tests: [uart_smoke, uart_reset_test]
            coverage:
              - type: covergroup
                path: uart_env.uart_reset_cg

Stages follow the V1 → V2 → V2S → V3 hierarchy; custom strings are also
accepted and sort after V3 in gate evaluation.

.. _testplan-exceptions:

Exceptions
==========

A plan can say that something is not expected yet, or is expected to fail::

    testpoints:
      - name: uart_baud
        stage: V1
        tests: [uart_smoke]
        coverage:
          - type: coverpoint
            path: cg_uart.cp_baud
          - type: coverpoint
            path: cg_uart.cp_parity
            deferred: parity is added in the next release
      - name: uart_dma
        stage: V2
        deferred: DMA is planned for the next chip
      - name: uart_break
        stage: V2
        must_fail_tests: [uart_break_bug_test]
      - name: uart_irda
        stage: V2
        na: true

* ``deferred`` gives the reason why a testpoint, or one of the things it covers, is
  not expected yet. A deferred name need not be in the database. A testpoint of which
  only some coverage is deferred is judged on the rest, and its reason names what was
  left out.
* ``must_fail_tests`` are tests that show a known bug. When one passes, the testpoint
  is ``failing``: the bug may be fixed, so move the test to ``tests``. When one did not
  run, the testpoint is ``not_run``.
* ``na`` says that the testpoint does not apply to this design.

To accept a single bin that is not hit, use a waiver (see :ref:`waivers`). The export of a
PSS model that ``show gaps --pss-space`` reads has no effect here (see :ref:`pss-space`).

-----------

***************************
Authoring and substitutions
***************************

Testplans support ``{key}`` substitution in test name templates.
A list value generates the cartesian product of all combinations::

    substitutions:
      intf: [a, b, c]

    testpoints:
      - name: uart_init_{intf}
        tests: ["uart_init_{intf}_test"]

This expands into three testpoints, one per interface value.
Substitution values can also be supplied on the CLI::

    covsight testplan show uart.yaml --sub intf=a

-----------

**********************
Validating
**********************

Run validation before embedding a testplan::

    covsight testplan validate uart.yaml

Validates against the JSON Schema **and** applies semantic checks
(e.g. weight must be ≥ 1, binding types). Exits non-zero on any error.
Multiple files can be validated in one invocation::

    covsight testplan validate plan_v1.yaml plan_v2.yaml

The schema check needs no extra package and always runs. A key the format does
not have (``coverge:`` for ``coverage:``) or a required one that is missing is a
warning, because the plan still loads without it; imported files are checked too.

Use ``--strict`` to fail on warnings as well, so that a mistyped key cannot drop
a requirement unnoticed::

    covsight testplan validate uart.yaml --strict

Machine-readable output for CI::

    covsight testplan validate uart.yaml -of json | jq .passed

-----------

**********************
Inspecting
**********************

Display the testplan tree::

    covsight testplan show uart.yaml

Filter by stage, goal status, owner, or tag::

    covsight testplan show uart.yaml --stage V1
    covsight testplan show uart.yaml --status in_progress
    covsight testplan show uart.yaml --owner alice

Limit depth and show coverage bindings::

    covsight testplan show uart.yaml -d 2 --show-coverage

Show only a section (``goals``, ``testpoints``, ``covergroups``)::

    covsight testplan show uart.yaml -s goals

Output as YAML or JSON for scripting::

    covsight testplan show uart.yaml -of yaml
    covsight testplan show uart.yaml -of json | jq .goals

-----------

**********************
Stats
**********************

Print a summary of testpoint counts, coverage bindings, and goals::

    covsight testplan stats uart.yaml

JSON output for dashboards::

    covsight testplan stats uart.yaml -of json

-----------

**********************
Converting
**********************

Convert between YAML, JSON, and Hjson formats::

    covsight testplan convert uart.hjson                  # → YAML (default)
    covsight testplan convert uart.yaml -of json          # → JSON
    covsight testplan convert uart.yaml -o out.json       # write to file

Preserve ``imports`` without resolving them::

    covsight testplan convert uart.yaml --no-resolve-imports

-----------

**********************
Closure computation
**********************

``covsight testplan closure`` gives each testpoint a state, from its tests, the
bins it names and the waivers, and says why::

    covsight testplan closure coverage.cdb

.. list-table::
   :header-rows: 1
   :widths: 15 65 20

   * - State
     - Meaning
     - Stage gate
   * - ``error``
     - The plan names coverage that is not in the database
     - blocks
   * - ``failing``
     - A test failed, or a test that must fail passed
     - blocks
   * - ``deferred``
     - The plan says that it is not expected yet, and why
     - passes, listed
   * - ``not_run``
     - A test of the testpoint, ordinary or one that must fail, has no run in the
       database or was :ref:`skipped <skipped-tests>`
     - blocks
   * - ``open``
     - The tests passed, but a bin it names is not hit and not waived
     - blocks
   * - ``closed``
     - All tests passed, and every bin is hit, waived or infeasible
     - passes
   * - ``tests_only``
     - All tests passed; the plan names no coverage for it
     - passes
   * - ``must_fail``
     - It has only tests that must fail, and they failed
     - passes, listed
   * - ``no_test``
     - No test is mapped to it, or none of the coverage it names was seen
     - blocks
   * - ``na``
     - The plan says that it does not apply (``na: true``)
     - passes

The first state in this table that fits is the one reported. Seeds of one test count
as one test, which fails if any of its runs failed. Hits of failing or skipped runs do
not count; when they cannot be told apart, a note below the table says so.

Below the table are the number of testpoints in each state, the coverage score, and
every waiver with its reason. The score counts all bins. When there are waivers, a
second number leaves out the waived and infeasible bins and says how many they are.

``--show-coverage`` lists the bins of each testpoint, and ``--show-goals`` groups the
testpoints by goal::

    covsight testplan closure coverage.cdb --show-goals --show-coverage

Use a plan from a file (YAML, JSON or Hjson) instead of the embedded one::

    covsight testplan closure coverage.cdb --testplan uart.yaml

List only some testpoints, by state, by name, or the first few::

    covsight testplan closure coverage.cdb --filter-status not_run --filter-status failing
    covsight testplan closure coverage.cdb --match "uart_*" --limit 20

-----------

**********************
Stage gate evaluation
**********************

A stage gate says whether a regression is ready for the next stage. Name the stage
with ``--stage``::

    covsight testplan closure coverage.cdb --stage V2 || echo "not ready for V2"

The gate looks at the testpoints of that stage **and all stages below it**
(V1 < V2 < V2S < V3), and passes when none of them is in a state that blocks. It
lists every blocking testpoint, and the deferred and must-fail ones that it let pass.

The command exits with status 1 when the gate fails, after writing its report, so
it can stop a CI job. Without ``--stage`` the exit status does not depend on the
verdicts. With ``-of json`` the result is in the ``stage_gate`` field:
``passed``, ``message`` and the ``blocking``, ``deferred`` and ``must_fail``
testpoints. ``--filter-status``, ``--match`` and ``--limit`` shorten the list of
testpoints but do not change the gate. When the plan has no testpoint at or below the
stage, the command reports an error instead of a pass.

The same check in Python::

    from covsight.core.ncdb.closure import evaluate_closure

    gate = evaluate_closure(plan, db).gate("V2")
    print(gate.message)
    for row in gate.blocking:
        print(f"  BLOCKING: {row.name}: {row.reason}")

.. _skipped-tests:

Skipped tests
=============

A test that was skipped did not run, so it never closes a testpoint. The testpoint is
``not_run`` and the reason names the test, which tells it from one that is absent::

    V1     XFERS  not_run     not run: pss_top::t_xfers (skipped)

* When a name in the plan stands for several tests or seeds, each of them must have run:
  ``not run: t_* (skipped: t_b)``.
* A test that was skipped in one regression and ran in another has run, once the two
  databases are merged.
* A failed test comes first: the testpoint is then ``failing``.
* A test that must fail and was skipped, or is not in the database, has not run either. The
  testpoint is ``not_run``, also when its ordinary tests passed:
  ``must-fail test not run: t_bug (skipped)``.

To pass the gate, run the test, take it out of the plan, or defer the testpoint in the
plan with a reason. ``testplan export-junit``, the HTML report and the viewer give the same
verdict.

A database marks a skipped test with the test status ``MISSING``, or with the status ``OK``
and the attribute ``pssunit.status`` set to ``skip``, as ``pssc test`` up to 0.8.0 does.

.. _closure-0-9-2:

Gates that changed in 0.9.2
===========================

Up to covsight 0.9.1 a testpoint whose ordinary tests passed did not block its gate when one
of its ``must_fail_tests`` was skipped or absent from the database; only the reason said so.
It is now ``not_run`` and blocks. Run the test, or take it out of the plan.

.. _closure-0-9-1:

Gates that changed in 0.9.1
===========================

Up to covsight 0.9.0 a skipped test marked with ``pssunit.status`` counted as passed, so a
gate could pass although a test in the plan had not run. The same database and plan can
pass a gate in 0.9.0 and fail it in 0.9.1; the reason then says ``skipped``.

``merge`` in covsight 0.9.0 with covsight-core 0.3.2 or older could lose the mark, or put it
on another test, when the databases had the same design. A file merged that way cannot be
repaired: merge its sources again.

.. _closure-0-6:

Gates that changed in 0.6.0
===========================

Up to covsight 0.5.0 a testpoint was closed when its tests passed, and the coverage it
names was not looked at. The same database and plan can therefore pass a gate in 0.5.0
and fail it in 0.6.0:

.. list-table::
   :header-rows: 1
   :widths: 50 50

   * - The gate now fails because
     - What to do
   * - a bin that the plan names is not hit (``open``)
     - hit it, waive it with a reason, or defer that coverage in the plan
   * - some tests of a testpoint passed, but another has no run (``not_run``)
     - run it, or take it out of the plan
   * - the plan names coverage that is not in the database (``error``)
     - correct the name, or defer it if it is not written yet
   * - a testpoint has no test (``no_test``)
     - map a test to it, defer it, or mark it ``na``

The states have new names, also in JSON and for ``--filter-status``: ``PARTIAL`` and
``UNIMPLEMENTED`` are gone. ``testplan export-junit`` follows the same verdicts, and
``testplan validate --strict`` fails for keys that the format does not have.

-----------

************************
Embedding and extracting
************************

Embed a testplan in a ``.cdb`` (accepts YAML, JSON, or Hjson)::

    covsight testplan import coverage.cdb uart.yaml

Extract the embedded testplan back to a file::

    covsight testplan export coverage.cdb -o uart_extracted.yaml
    covsight testplan export coverage.cdb -of json

-----------

.. _waivers:

**********************
Waivers
**********************

A waiver accepts that a bin is not hit, and says why. With ``kind="infeasible"`` it
says that the bin cannot be hit. ``covsight testplan closure`` applies the waivers
stored in the database, or those in a file instead::

    covsight testplan closure coverage.cdb --waivers waivers.json

The report lists every waiver with its reason and what it did:

* ``applied``: it covers at least one bin that is not hit
* ``stale``: all bins it covers are hit, so it can go
* ``unmatched``: it covers no bin in this database
* ``expired`` or ``revoked``: it was not applied

A hit bin counts as hit, also when a waiver covers it. A testpoint whose bins are
all waived is not closed by passing tests. A waiver on an instance does not reach the
covergroups inside it; end the pattern with ``**`` for that.

.. warning::

   Merging databases of different designs, or of one design that changed between the
   runs, drops the stored waivers without a message. Their bins then count as not hit.
   Keep the waivers in a file, and pass it with ``--waivers`` after such a merge.

The file is what ``WaiverSet.save`` writes. Each waiver needs an ``id`` and a
``scope_pattern``:

.. code-block:: json

   {"format_version": 1,
    "waivers": [{"id": "W-001", "scope_pattern": "cg_uart/cp_baud",
                 "bin_pattern": "b115200", "rationale": "not on this board"}]}

Store a :class:`~covsight.core.ncdb.waivers.WaiverSet` in a database::

    from covsight.core.ncdb.waivers import Waiver, WaiverSet

    ws = WaiverSet([
        Waiver(
            id="W-001",
            scope_pattern="top/uart/**",
            bin_pattern="reset_*",
            rationale="Reset coverage deferred to V2",
            approver="eng",
            approved_at="2025-01-01T00:00:00",
            expires_at="2026-01-01T00:00:00",
        )
    ])

    db.setWaivers(ws)
    NcdbWriter().write(db, "coverage.cdb")

.. seealso::

   * :ref:`test-history` — Binary test history API
   * :ref:`ncdb-format` — NCDB binary format specification
