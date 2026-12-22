#####################
CLI Command Reference
#####################

Complete reference for all ``covsight`` sub-commands and options.

.. argparse::
   :module: covsight.cli.main
   :func: build_parser
   :prog: covsight

For workflow-oriented usage see the user guides:

* :doc:`../working-with-coverage/analyzing` — ``show`` commands workflow
* :doc:`../working-with-coverage/viewer` — ``view``, the terminal viewer, and its keys
* :doc:`../working-with-coverage/merging` — ``merge`` options
* :doc:`../reporting/exporting` — ``show code-coverage`` export formats
* :doc:`../working-with-coverage/test-history` — ``history query`` / ``history stats``
* :doc:`../working-with-coverage/testplan` — ``testplan import`` / ``testplan closure`` / ``testplan export-junit``
