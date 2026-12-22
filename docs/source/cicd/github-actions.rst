##############
GitHub Actions
##############

The examples below show a complete coverage workflow for GitHub Actions: run tests,
merge coverage, export to Codecov, publish a text report as an artifact, and gate the
build on a minimum coverage threshold.

Full Workflow Example
=====================

.. code-block:: yaml

    name: Coverage

    on:
      push:
        branches: [main]
      pull_request:

    jobs:
      coverage:
        runs-on: ubuntu-latest

        steps:
          - uses: actions/checkout@v4

          - uses: actions/setup-python@v5
            with:
              python-version: "3.11"

          - name: Install covsight
            run: pip install covsight

          - name: Run tests
            run: make run_all_tests   # produces test_*.ncdb or test_*.dat

          - name: Merge coverage
            run: covsight merge -o merged.ncdb test_*.ncdb

          - name: Check coverage threshold
            run: |
              COV=$(covsight show summary merged.ncdb -of json | jq -r '.overall_coverage')
              echo "Coverage: ${COV}%"
              python -c "import sys; sys.exit(0 if float('$COV') >= 80 else 1)" \
                || (echo "Coverage below 80%" && exit 1)

          - name: Export LCOV for Codecov
            run: covsight show code-coverage merged.ncdb --output-format lcov > coverage.info

          - name: Upload to Codecov
            uses: codecov/codecov-action@v4
            with:
              files: ./coverage.info

          - name: Write the code coverage report
            run: covsight show code-coverage merged.ncdb -of text -o coverage_report.txt

          - name: Upload the report
            uses: actions/upload-artifact@v4
            with:
              name: coverage-report
              path: coverage_report.txt

Verilator Projects
==================

Replace the merge step if your tests produce ``.dat`` files:

.. code-block:: yaml

    - name: Merge Verilator coverage
      run: covsight merge --input-format vltcov -o merged.ncdb tests/*/coverage.dat

Cobertura: Pull-Request Coverage Summary
=========================================

Most GitHub coverage actions read Cobertura XML.  The steps below export it
and post a line/branch coverage table on the pull request.
``--source-root`` makes file paths relative to the checkout, which is what
the actions (and GitHub's file links) expect.

.. code-block:: yaml

    permissions:
      pull-requests: write

    steps:
      # ... checkout, run tests, merge (as above) ...

      - name: Export Cobertura
        run: >
          covsight show code-coverage merged.ncdb
          --output-format cobertura
          --source-root ${{ github.workspace }}
          -o coverage.xml

      - name: Coverage summary
        uses: irongut/CodeCoverageSummary@v1.3.0
        with:
          filename: coverage.xml
          format: markdown
          output: both
          thresholds: "60 80"

      - name: Comment on the pull request
        if: github.event_name == 'pull_request'
        uses: marocchino/sticky-pull-request-comment@v2
        with:
          path: code-coverage-results.md

The Cobertura file holds line and branch coverage only.  Toggle, expression
and FSM coverage, and functional coverage, are in ``covsight show summary``
and ``covsight report``.
