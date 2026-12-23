############
Introduction
############

What is covsight?
=================

covsight is a coverage analysis and reporting toolkit for functional hardware
verification. It ingests coverage data produced by simulators and verification
frameworks, stores it in a unified internal model, and provides tools to explore,
merge, analyze, and report that data.

covsight is built on top of **covsight-core**, a C-extension library that
implements the Accellera Unified Coverage Interoperability Standard (UCIS) data
model. The ``covsight`` package adds the command-line interface, report
formatters, and analysis algorithms on top of that core.

Supported Input Formats
=======================

* **NCDB** — Native Coverage DataBase; compact ZIP-based binary format (default)
* **UCIS XML** — Accellera-defined interchange format
* **Verilator** — SystemC::Coverage-3 ``.dat`` files (functional + code coverage)

Planned, not available yet: :doc:`cocotb-coverage <importing/cocotb>` (XML and
YAML), :doc:`AVL <importing/avl>` (JSON) and
:doc:`YAML <reference/formats/yaml-format>`.

Command-Line Tools
==================

The ``covsight`` command provides several sub-commands for coverage analysis:

**Convert**
  Read coverage in any supported format and write an NCDB database::

      covsight convert --input-format vltcov coverage.dat -o coverage.ncdb

**Merge**
  Combine multiple coverage databases into one::

      covsight merge -o merged.ncdb test1.ncdb test2.ncdb

**Show**
  Extract and analyze coverage data as JSON or text:

  .. list-table::
     :header-rows: 1
     :widths: 30 70

     * - Sub-command
       - Purpose
     * - ``show summary``
       - Overall coverage percentage and per-type breakdown
     * - ``show gaps``
       - Uncovered bins
     * - ``show hotspots``
       - Where to work next: low covergroups, and coverpoints close to done
     * - ``show covergroups``
       - Detailed covergroup information
     * - ``show bins``
       - Bin-level hit counts and status, and which runs hit each bin
     * - ``show tests``
       - Pass/fail, date and seed of each test
     * - ``show runs``
       - What each run added to covergroup coverage
     * - ``show hierarchy``
       - Design hierarchy tree
     * - ``show metrics``
       - Statistical analysis
     * - ``show compare``
       - Regression detection against a baseline
     * - ``show pairs``
       - What two regressions that measure the same things each hit
     * - ``show code-coverage``
       - Code coverage per kind, instance and file; export to Cobertura or LCOV
     * - ``show source``
       - Source lines with their hit counts
     * - ``show assertions``
       - SVA/PSL assertion coverage
     * - ``show toggle``
       - Signal toggle coverage

**Report**
  Generate a coverage report in HTML, JSON or text format::

      covsight report coverage.ncdb -of html -o report.html
      covsight report coverage.ncdb -of json -o report.json

**History**
  Query per-test run history stored in NCDB databases.

**Testplan**
  Import, evaluate, and export testplan closure results.

Quick Example
=============

.. code-block:: bash

    # Import Verilator coverage
    covsight convert --input-format vltcov coverage.dat -o coverage.ncdb

    # Merge several runs
    covsight merge -o regression.ncdb test_*.ncdb

    # Check overall coverage
    covsight show summary regression.ncdb

    # Code coverage per instance and per file
    covsight show code-coverage regression.ncdb

Architecture
============

.. code-block:: text

    ┌────────────────────────────────────────┐
    │  covsight  (this package)              │
    │  CLI · report formatters · analysis    │
    └────────────────┬───────────────────────┘
                     │ uses
    ┌────────────────▼───────────────────────┐
    │  covsight-core                         │
    │  UCIS data model · format I/O · merge  │
    │  Python: covsight.core.*               │
    └────────────────────────────────────────┘

The ``covsight.core`` namespace is populated by the ``covsight-core`` package
and is the stable Python API for programmatic access to coverage data.
See :doc:`reference/python-api/index` for the full API reference.
