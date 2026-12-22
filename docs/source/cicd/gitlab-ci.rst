##########
GitLab CI
##########

The example below shows a complete coverage workflow for GitLab CI: merge
coverage, export Cobertura for the GitLab coverage visualization, and publish
a text report as a job artifact.

Full Workflow Example
=====================

.. code-block:: yaml

    stages:
      - test
      - coverage

    run_tests:
      stage: test
      script:
        - make run_all_tests   # produces test_*.ncdb
      artifacts:
        paths:
          - test_*.ncdb

    coverage:
      stage: coverage
      script:
        - pip install covsight

        # Merge
        - covsight merge -o merged.ncdb test_*.ncdb

        # Coverage gate
        - |
          COV=$(covsight show summary merged.ncdb -of json | jq -r '.overall_coverage')
          echo "Coverage: ${COV}%"
          python3 -c "import sys; sys.exit(0 if float('$COV') >= 80 else 1)" \
            || (echo "Coverage below 80%" && exit 1)

        # Export Cobertura for the GitLab coverage visualization
        - covsight show code-coverage merged.ncdb --output-format cobertura --source-root . -o coverage.xml

        # Code coverage tables, kept as an artifact
        - covsight show code-coverage merged.ncdb -of text -o coverage_report.txt

      coverage: '/Coverage:\s+(\d+\.\d+)%/'

      artifacts:
        reports:
          coverage_report:
            coverage_format: cobertura
            path: coverage.xml
        paths:
          - coverage_report.txt
        expire_in: 1 week

Verilator Projects
==================

.. code-block:: yaml

    - covsight merge --input-format vltcov -o merged.ncdb tests/*/coverage.dat
