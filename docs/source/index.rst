covsight
========

covsight is a Python toolkit for **importing, merging, analyzing, and reporting
functional verification coverage data** in the
`Unified Coverage Interoperability Standard (UCIS) <https://www.accellera.org/activities/committees/ucis>`_
format. It works with coverage from Verilator and UCIS XML files, and provides a
command-line interface, JSON and text reports, and CI/CD format export. Import
from cocotb-coverage and AVL is planned, and so is an HTML report.

.. rubric:: Where do you want to start?

.. list-table::
   :widths: 40 60

   * - :doc:`getting-started/quickstart`
     - I have a coverage file and want to view or report it in 5 minutes
   * - :doc:`importing/index`
     - I need to import coverage from Verilator or UCIS XML
   * - :doc:`cicd/index`
     - I want to integrate coverage into a CI/CD pipeline
   * - :doc:`examples/index`
     - I want to see covsight on real SystemVerilog, run through Verilator
   * - :doc:`reference/index`
     - I'm writing Python code against the covsight API

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Getting Started

   introduction
   getting-started/index

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Examples

   examples/index

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Importing Coverage

   importing/index

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Working with Coverage

   working-with-coverage/index

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Reporting

   reporting/index

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: CI/CD Integration

   cicd/index

.. toctree::
   :maxdepth: 2
   :hidden:
   :caption: Reference

   reference/index
