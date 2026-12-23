###########
HTML Report
###########

``covsight report -of html`` writes the state of a project to **one HTML file**, for
people who do not have covsight. The file needs no web server, no network and no
JavaScript: attach it to an email, or keep it as an artifact of a CI job.

.. code-block:: bash

   covsight report coverage.cdb -of html -o report.html --testplan uart.yaml --waivers waivers.json

Without ``--testplan`` it uses the testplan stored in the database, and without
``--waivers`` the waivers stored there, as ``covsight testplan closure`` does. Without
any testplan the report says so, and shows the coverage only.

What It Shows
=============

* **Summary** — the overall coverage, each kind of coverage, how many testpoints are in
  each state, and the score for closure: covergroup bins hit of all bins. If bins are
  waived or infeasible, the adjusted score stands below it, with their number.
* **Stage gates** — whether the gate of each stage passed, and each testpoint that blocks
  it. Deferred and must-fail testpoints do not block a gate, but are not done either, so
  they are listed with their reason even when it passed.
* **Testpoints** — every testpoint of the plan with its stage, state and reason.
  :doc:`../working-with-coverage/testplan` explains the states.

The figures are those of ``covsight show summary`` and ``covsight testplan closure``. The
page follows the light or dark setting of the browser. It names the files it was made
from, without their folders.

.. seealso::

   * :doc:`../reference/report-formats/html-report-format` — how the file is built
   * :doc:`exporting` — export to CI/CD tool formats
   * :doc:`../cicd/github-actions` — publish coverage in GitHub Actions
