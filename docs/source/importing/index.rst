##################
Importing Coverage
##################

covsight reads coverage from several formats and converts them all into the same
internal model. Once imported, every tool in
covsight works identically regardless of the original source.

Supported Sources
=================

.. list-table::
   :header-rows: 1
   :widths: 30 25 25 20

   * - Source
     - ``--input-format``
     - File extension
     - Guide
   * - Verilator
     - ``vltcov``
     - ``.dat``
     - :doc:`verilator`
   * - UCIS XML
     - ``xml``
     - ``.xml``
     - :doc:`../reference/formats/xml-interchange`
   * - NCDB
     - ``ncdb``
     - ``.cdb``, ``.ncdb``
     - :doc:`../reference/formats/ncdb-format`

``--input-format`` can be left out: covsight then finds the format from the
content of the file, or else from its extension.

Planned
=======

These are not available yet, and ``--input-format`` does not accept them:

* cocotb-coverage, XML and YAML: :doc:`cocotb`
* AVL, JSON: :doc:`avl`
* YAML: :doc:`../reference/formats/yaml-format`

.. toctree::
   :maxdepth: 1

   verilator
   cocotb
   avl
