######################
JSON Coverage Report
######################

The JSON coverage-report format simplifies post-processing of a covsight
coverage report. It is easily read by Python and JSON libraries in other
languages, and is a direct transcription of the Coverage Report Object API.

Generating JSON Reports
=======================

.. code-block:: bash

   covsight report coverage.cdb -of json -o report.json

Python API
==========

You can build a coverage report object programmatically using the
``CoverageReportBuilder`` class from ``covsight.analysis``:

.. autoclass:: covsight.analysis.coverage_report_builder.CoverageReportBuilder
   :members: build

CoverageReport Object
======================

The ``CoverageReport`` object is a tree of covergroups and coverpoints.

.. autoclass:: covsight.analysis.coverage_report.CoverageReport
   :members: covergroups, coverage

.. autoclass:: covsight.analysis.coverage_report.CoverageReport.Covergroup
   :members:

.. autoclass:: covsight.analysis.coverage_report.CoverageReport.CoverItem
   :members:

.. autoclass:: covsight.analysis.coverage_report.CoverageReport.Coverpoint
   :show-inheritance:
   :inherited-members:
   :members:

.. autoclass:: covsight.analysis.coverage_report.CoverageReport.Cross
   :show-inheritance:
   :inherited-members:
   :members:

JSON Schema Overview
====================

The top-level JSON object has a ``coverage`` percentage and a ``covergroups``
array:

.. code-block:: json

   {
     "coverage": 50.0,
     "covergroups": [
       {
         "name": "my_covergroup",
         "instname": "my_covergroup",
         "coverage": 50.0,
         "weight": 1,
         "coverpoints": [
           {
             "name": "cp1",
             "coverage": 50.0,
             "weight": 1,
             "bins": [
               {"name": "a", "goal": 1, "count": 5, "hit": true},
               {"name": "b", "goal": 1, "count": 0, "hit": false}
             ]
           }
         ]
       }
     ]
   }

``instname`` is the name, with the path of the instance before it when the
covergroup is below a top-level instance (``top.u_dma.cg_len``), or when two
top-level instances have a covergroup of that name.

``goal`` is the number of hits the bin needs (``at_least``). These arrays are
present only when they have entries:

* in a covergroup: ``coverpoints``, ``crosses`` (``name``, ``coverage``,
  ``weight`` and ``bins``), and ``covergroups``, its instances, each with the
  same fields as a covergroup
* in a coverpoint: ``bins``, ``ignorebins`` and ``illegalbins``

.. seealso::

   * :doc:`html-report-format` — The planned HTML report
   * :doc:`../formats/ncdb-format` — Primary storage format
