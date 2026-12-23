###############
Terminal Viewer
###############

``covsight view`` opens a coverage database in the terminal, to explore it with
the keyboard:

.. code-block:: bash

    covsight view coverage.cdb

It starts with the overall coverage. Press :kbd:`1` to :kbd:`9` to change the
view, :kbd:`?` for the list of keys and :kbd:`q` to quit. The viewer never
changes the database.

This is the list of uncovered bins, after pressing :kbd:`3`:

.. literalinclude:: ../../../tests/tui/pictures/gaps-80x24.txt
   :language: none

The top line lists the views, and the line below it sums up this one. Under the
rows is more about the selected row, with its name in full. The line that starts
with ``$`` is the command that prints the same data, ready to copy into a script
or a report.

The Views
=========

.. list-table::
   :header-rows: 1
   :widths: 8 17 45 30

   * - Key
     - View
     - What it answers
     - Same data
   * - :kbd:`1`
     - Dashboard
     - How good is coverage overall, and for each kind of coverage?
     - ``show summary``
   * - :kbd:`2`
     - Hierarchy
     - Which part of the design or testbench is behind? :kbd:`→` opens a scope
       and :kbd:`←` closes it.
     - ``show hierarchy``
   * - :kbd:`3`
     - Gaps
     - Which bins were not hit often enough?
     - ``show gaps``
   * - :kbd:`4`
     - Tests
     - Which tests ran, with which seed, and did they pass?
     - ``show tests``
   * - :kbd:`5`
     - Bins
     - How often was each bin hit, and by which runs?
     - ``show bins --tests``
   * - :kbd:`6`
     - Growth
     - What did each run add, and do more runs still help?
     - ``show runs``
   * - :kbd:`7`
     - Diff
     - What changed since an older database?
     - ``show compare``
   * - :kbd:`8`
     - Testplan
     - Which testpoints are closed, and why are the others not?
     - ``testplan closure``
   * - :kbd:`9`
     - Pairs
     - What does each of two regressions hit that the other does not?
     - ``show pairs``

Bins and Growth need to know which run hit which bin. When a database does not
record that, they say so, and how to record it.

Finding a Name
==============

In every view but the dashboard, press :kbd:`/` and type a part of a name. The
list gets shorter while you type. :kbd:`Enter` keeps the filter and goes back to
the list; :kbd:`Escape` removes it. ``*`` and ``?`` work as in the ``--match``
option; see "Shorter Lists" in :doc:`analyzing`.

Seeing the Source
=================

In Gaps and Bins, :kbd:`Enter` shows where the selected bin is declared, if the
database records it. When the database was made on another machine or in another
directory, say where the source files are now:

.. code-block:: bash

    covsight view coverage.cdb --source-root rtl

A relative path in the database is looked up below that directory. A file that
is not found under its recorded path is looked for by its name alone, directly
in that directory.

Seeing Why a Bin Is Waived
==========================

A waiver accepts that a bin is not hit. When one covers the selected bin, Gaps and
Bins show which waiver it is and its reason. The waivers are those stored in the
database, or those in a file:

.. code-block:: bash

    covsight view coverage.cdb --waivers waivers.json

Gaps lists waived bins too. See :ref:`waivers` for the file.

Seeing What the Testplan Still Needs
====================================

Give the testplan with ``--testplan``, then press :kbd:`8`. Without the option, the
viewer uses the plan stored in the database, if there is one:

.. code-block:: bash

    covsight view coverage.cdb --testplan uart.yaml --waivers waivers.json

.. literalinclude:: ../../../tests/tui/pictures/testplan-80x24.txt
   :language: none

Each testpoint has its state and the reason for it. Above the list is how many
testpoints are in each state, and how many of all bins were hit. Below it are the
whole reason and the gate of the testpoint's stage. :doc:`testplan` explains the states
and the gates.

:kbd:`s` lists only the testpoints in one state, and goes to the next state each time.
:kbd:`t` does the same for the stages. :kbd:`Escape` shows all testpoints again. The
command below the list has no option for the testpoints of one stage, so it then
prints those of all stages, and says so.

:kbd:`Enter` opens the selected testpoint and shows what its state comes from:

.. literalinclude:: ../../../tests/tui/pictures/testplan-open-80x24.txt
   :language: none

What keeps the testpoint open comes first, then the exceptions: waived and infeasible
bins, tests that must fail, and deferred coverage. The rest follows. Below the list is
the reason for the selected exception. :kbd:`Enter` goes to the selected test in the
Tests view, or to the bin in the Bins view, and sets the filter there; :kbd:`8` comes
back to the testplan. Bins of code coverage are not in the Bins view, so :kbd:`Enter`
does nothing on them.

:kbd:`v` in the testplan shows the gate of each stage:

.. literalinclude:: ../../../tests/tui/pictures/testplan-gates-80x24.txt
   :language: none

A gate covers its own stage and the stages before it. Below each gate are the testpoints
that block it, then those that do not although they are exceptions: deferred ones, and
those whose test must fail. A gate that passed lists its exceptions too, and says how many
testpoints it does not cover. The notes at the top say what was left out of the result, such
as the hits of failing or skipped runs. :kbd:`Enter` opens the selected testpoint, and
:kbd:`Escape` comes back to the gates.

Comparing Two Databases
=======================

Give the older database with ``--baseline``, then press :kbd:`7`:

.. code-block:: bash

    covsight view current.ncdb --baseline baseline.ncdb

Each covergroup has its coverage before and after. Below the rows are the bins
of the selected covergroup that are no longer covered, newly covered, or new.
A covered bin that the older database does not have is in both of the last two lists.
The other views show the newer database. :doc:`comparing` has the same
comparison for scripts.

Two Regressions Side by Side
============================

To see what a random and a targeted regression each hit, give the second database with
``--pair``, then press :kbd:`9`:

.. code-block:: bash

    covsight view uvm.cdb --pair pss.cdb --names names.yaml --pss-space space.json

.. literalinclude:: ../../../tests/tui/pictures/pairs-80x24.txt
   :language: none

The first database is A, the ``--pair`` one is B. ``--names`` pairs what the two name
differently, and ``--pss-space`` tells the bins that a PSS model rules out; both are
optional, and only this view uses them. :ref:`show-pairs` explains the columns and the
two files. A narrow screen shows fewer columns.

A row is a pair of covergroups. What has no partner is in no row: the lines above the
rows count it after ``Not compared``. Bins that were hit although the model rules them
out come before that, in red, as ``CONTRADICTIONS``. :kbd:`v` lists both by name, with
the infeasible bins and the notes.

:kbd:`Enter` opens a pair and lists its bins with the hits in A and in B. The bins that
only one side hits come first, and :kbd:`s` shows one kind at a time:

.. literalinclude:: ../../../tests/tui/pictures/pairs-open-80x24.txt
   :language: none

The other views show database A.

Scripts and Bug Reports
=======================

``--screen`` prints one screen as text and exits, so it needs no terminal.
``--keys`` presses keys first, and ``--size`` sets the width and height:

.. code-block:: bash

    covsight view coverage.cdb --keys "3 / addr_c enter" --size 100x30 --screen

The keys are separated by spaces. A word that is not the name of a key, such as
``addr_c``, is typed; write ``text:down`` to type a word that is one. Without
``--screen``, the viewer presses the keys and then stays open.

Such a command and its output make a good bug report. To process the numbers,
use the ``show`` command instead: ``-of json`` prints data for scripts.

Keys
====

.. covsight-keys::
