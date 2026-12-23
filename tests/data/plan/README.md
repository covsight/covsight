A real testplan with the coverage it is judged on, for tests of closure.

- `bench.cdb`: the merged runs of a UVM bench (wb_dma), 10 of them must-fail
- `bench-plan.json`: its plan, 122 rows in the stages V1 to V3
- `bench-waivers.json`: waivers for bins that a known defect of the design blocks
- `bench-expect.json`: the state of each row, from the reference the closure rules were agreed on

Paths of the machine it ran on are replaced by `/work/bench`.
