########################################
Importing cocotb-coverage Data (planned)
########################################

.. warning::

   **Planned, not yet available.** ``covsight convert`` and ``covsight merge``
   cannot read files from cocotb-coverage yet.

`cocotb-coverage <https://github.com/mciepluc/cocotb-coverage>`_ can export
functional coverage in XML or YAML format. The plan is to import both, with
covergroups, coverpoints, crosses, and bins with their hit counts and
``at_least`` thresholds. Its XML is not UCIS XML, so ``--input-format xml`` does
not read it either.

:doc:`index` lists the formats that work today.
