Databases and expected JSON for `tests/test_show_snapshots.py`.

- `regress.cdb`: 60 random seeds of a UVM bench (wb_dma), covergroups with crosses
- `runs.cdb`: `regress.cdb` plus which run hit each bin (its `contrib/` members)
- `pss1.cdb`, `pss2.cdb`: two runs written by pssc, covergroups and code coverage
- `expect/`: output of the show commands; the test's docstring says how to update it
