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
any testplan the report says so, and leaves out the gates and testpoints.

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
* **Gaps** — every covergroup bin that closure takes for not hit, with its hits, its goal
  and the reason. Bins that only failing or skipped runs hit are among them. Gaps in code
  coverage and cover directives are not listed.
* **Waived bins** — every waiver with its reason and the bins it covers, also one that is
  stale, matches no bin, or no longer applies. Bins excluded in the database follow.
* **Runs** — every test run with its status, seed and date, failed runs first, then
  skipped ones. The line above them counts the passed, skipped and failed ones apart.

The figures are those of ``covsight show summary``, ``covsight show bins``, ``covsight
show tests`` and ``covsight testplan closure``. No list is shortened. The page follows the
light or dark setting of the browser. It names the files it was made from, without their
folders.

Two Regressions in One Report
=============================

``--pair`` adds what two regressions each hit, such as a random and a targeted one:

.. code-block:: bash

   covsight report uvm.cdb -of html -o report.html --pair pss.cdb --names names.yaml --pss-space space.json

The first database is A, the ``--pair`` one is B. ``--names`` pairs what the two name
differently, and ``--pss-space`` tells the bins that are impossible from those that neither
hits; both are optional. :ref:`show-pairs` explains the columns and the files. The page gets
two more sections:

* **Comparison**, at the top — bins that are hit although the PSS model rules them out, what
  is not compared, and the table of covergroups. Its notes list the infeasible bins with
  the reason, and the covergroups without a partner. Without ``--pss-space`` the
  Infeasible column shows ``-``, as nobody has looked for such bins.
* **Compared bins**, at the end — the bins behind each number, with the hits and the goal in
  A and in B.

The sections in between are about A only, and do not use the ``--pss-space`` file: a bin that
it rules out is still among the gaps there. The figures of the comparison are those of
``covsight show pairs``. Without ``--pair`` the report has none of this.

To get a PDF, print the page from the browser. On paper it is always light, the heads of
the tables are repeated on each page, and rows are kept whole.

.. seealso::

   * :doc:`../reference/report-formats/html-report-format` — how the file is built
   * :doc:`exporting` — export to CI/CD tool formats
   * :doc:`../cicd/github-actions` — publish coverage in GitHub Actions
