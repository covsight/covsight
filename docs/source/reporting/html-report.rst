#######################
Interactive HTML Report
#######################

.. warning::

   **Planned, not yet available.** ``covsight report`` does not have an
   ``html`` output format yet; this page describes the intended report. It is
   being built as a JavaScript-free single file (and a multi-page variant)
   rather than the JavaScript-based design below; this page will be
   rewritten when it ships.

The report will be a **single self-contained HTML file** with expandable
hierarchy and bin-level details. It can be opened in any modern browser and
shared via email or file hosting — no web server required.

Until then, use the tables of ``covsight show code-coverage -of text``, or an
export that another tool can display (:doc:`exporting`).

Report Features
===============

* **Coverage summary** — overall percentage with a pie/bar chart breakdown by type
* **Expandable hierarchy** — tree view of design units and instances; click to expand
* **Coverpoint bin details** — hit counts, goal, and hit/miss status per bin
* **Search and filter** — filter the hierarchy by name or coverage level
* **Self-contained** — all JavaScript and styles are embedded in the single file

Sharing
=======

Because the report is a single file it will be easy to:

* Attach to a pull request or email
* Publish as a CI/CD artifact (e.g. GitHub Actions ``upload-artifact``)
* Archive alongside the test results

See :doc:`../reference/report-formats/html-report-format` for the full technical
specification of the HTML report format.

Next Steps
==========

* :doc:`exporting` — export to CI/CD tool formats
* :doc:`../cicd/github-actions` — publish coverage in GitHub Actions
