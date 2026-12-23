###########################
HTML Coverage Report Format
###########################

``covsight report -of html`` writes one HTML file. :doc:`../../reporting/html-report`
describes what it shows.

.. code-block:: bash

   covsight report coverage.cdb -of html -o report.html

* **One file** — the styles are in the page. It loads nothing, has no scripts, and links
  only to its own sections.
* **Encoding** — UTF-8. Written to a terminal or pipe with another encoding, the page has
  only ASCII characters, and character references for the others.
* **Names from the database and the plan** — always shown as text, never read as HTML.
  Characters that cannot be seen are replaced by U+FFFD.
* **Sections** — ``summary``, with a testplan ``gates`` and ``testpoints``, then ``gaps``,
  ``waived`` and ``runs``. These are the ``id`` of their headings, so ``report.html#gates``
  opens the gates. With ``--pair``, ``pairs`` comes before them and ``pair-bins`` after.

The layout of the page may change from version to version. For a script, use
``covsight testplan closure -of json`` and ``covsight show summary -of json``.

.. seealso::

   * :doc:`json-report-format` — machine-readable report format
