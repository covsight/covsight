A PSS model, what pssc says about its bins, and two regressions of it.

- `wb_dma_cov.pss`: the model. Its line 17 makes three bins of a cross impossible.
- `space.json`: `pssc cov space wb_dma_cov.pss --json`, from a pssc that is not released
- `targeted.cdb`, `random.cdb`: runs that pssc chose for coverage, and random ones
- `uvm.cdb`: the merged runs of a UVM bench (wb_dma) with two covergroups like the model's.
  Paths of the machine it ran on are replaced by `/work/bench`.
- `expected-pairs.json`: what a comparison of them must say, computed without covsight's comparison
