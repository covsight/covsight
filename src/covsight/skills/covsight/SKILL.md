---
name: covsight
description: Answer questions about hardware verification coverage with the covsight command line - overall percentage, top gaps and uncovered bins, covergroups, coverpoints and crosses, tests in a regression, line/branch/toggle/assertion coverage, uncovered source lines, what changed between two runs, what a random and a targeted regression each hit, and whether the testpoints of a testplan are closed. Also imports Verilator coverage.dat and merges runs. Use when there is a coverage database (.cdb, .ncdb, or Verilator coverage.dat), or when asked what is not covered, where to work next, or whether coverage went up or down.
---

# covsight

`covsight show VIEW DATABASE` reads a coverage database and prints one view of
it. It never changes the database.

## Which command answers which question

These print tables, cut to 20 entries of each list. Add `-of text` for every
entry, or `-of json` to process the result.

| Question | Command |
|---|---|
| How good is coverage overall? | `covsight show summary cov.cdb -l 0` |
| What are the top gaps? Where should I work next? | `covsight show hotspots cov.cdb` |
| Which bins are not covered? | `covsight show gaps cov.cdb` |
| Which bins are waived or infeasible, and why? | `covsight show gaps cov.cdb --waived` |
| Which bins of one covergroup are not covered? | `covsight show gaps cov.cdb -m cg_fifo` |
| How far is each coverpoint and cross of a covergroup? | `covsight show covergroups cov.cdb -m cg_fifo` |
| How often was each bin hit? | `covsight show bins cov.cdb -m cg_fifo` |
| Which bins were hit only once? | `covsight show bins cov.cdb --min-hits 1 --max-hits 1` |
| Which runs hit a bin, and how often? | `covsight show bins cov.cdb --tests -m "cg_fifo.cp_level.full"` |
| How many items are full, partial or empty? | `covsight show metrics cov.cdb` |
| Which tests ran, with what seed, and did they pass? | `covsight show tests cov.cdb` |
| What did each seed add? Do more seeds still help? | `covsight show runs cov.cdb --order seed` |
| Which runs matter most for coverage? | `covsight show runs cov.cdb --order best -l 10` |
| Which runs are enough to keep the coverage? | `covsight show runs cov.cdb --keep -of text` |
| What changed between two runs? | `covsight show compare old.cdb new.cdb` |
| What does only one of two regressions hit (random and targeted, UVM and PSS)? | `covsight show pairs uvm.cdb pss.cdb --list only_a --list only_b` |
| What is the line and branch coverage of each file? | `covsight show code-coverage cov.cdb` |
| Which source lines were not hit? | `covsight show source cov.cdb --uncovered -f dma.sv` |
| Which signals did not toggle? | `covsight show toggle cov.cdb --uncovered` |
| Were the assertions and cover properties hit? | `covsight show assertions cov.cdb` |
| What is in each design instance? | `covsight show hierarchy cov.cdb -d 2` |
| Which testpoints of the plan are closed, and why are the others not? | `covsight testplan closure cov.cdb --testplan plan.yaml` |
| Is stage V1 of the plan done? | `covsight testplan closure cov.cdb --testplan plan.yaml --stage V1` |

## Bins that a PSS model rules out

`--pss-space space.json` on `show summary`, `show gaps`, `show bins` and `show pairs` reads the output
of `pssc cov space model.pss --json` (not in a released pssc yet). Bins that the model's
constraints make impossible get the status `infeasible` and the constraint's line.

- Report every `pss_space.contradictions` entry first: the bin was hit although the model
  says it cannot be. The model and the export disagree, or the bench broke a constraint.
- Pass on `pss_space.notes`: the export may be of another model or another version.
- `testplan closure` does not have the option. `view` and `report -of html` have it only with
  `--pair`, for the comparison of two databases; the rest of what they show ignores the export.

## Two regressions side by side

`covsight show pairs uvm.cdb pss.cdb --names names.yaml --pss-space space.json` compares the
covergroups that both databases have, paired by the last part of their type name.
`show compare` is for an older and a newer database of one bench, and pairs none of these.

- Always say what was not compared: the unpaired bins, the covergroups without a partner
  (`--list unpaired_covergroups`) and the ambiguous names. Do not work out a percentage.
- Give the number of runs of both sides. More hits from more runs is not a better bench.
- `--names` pairs items with different names; `Warning: entry ...` means an entry was not
  used. Look at `--list unpaired_a --list unpaired_b` for likely renames, and ask the user
  before you write one: `coverpoints: [{covergroup: cg_stop, a: target, b: tgt}]`.
  The lists `covergroups` (`a`, `b`) and `bins` (also `coverpoint`) work the same way.
- Without `--pss-space`, "neither" may include bins that are impossible.
- Waivers are not applied, and hits of runs that did not pass count.

## The interactive viewer is for people

`covsight view cov.cdb` opens a full-screen viewer that needs a terminal and a
person at the keyboard. Do not run it yourself: the `show` commands print the same
data. Suggest it to someone who wants to look around in a database. With
`--waivers waivers.json` it shows which waiver covers a bin, and why; with
`--testplan plan.yaml` it lists the testpoints with their state and reason (key `8`), and
`Enter` opens one to show its tests and bins, and `v` shows what blocks each stage gate.
`--pair pss.cdb` adds the comparison of `show pairs` (key `9`), with the same `--names` and
`--pss-space`.

## Listing the top gaps

1. `covsight show hotspots cov.cdb` prints three ranked lists, 10
   entries each unless `-l` says otherwise:
   - **Covergroups with low coverage** (below 80%; change it with `-t`): the
     largest gaps first, by missing percentage times weight. This is the
     answer to "what are the top gaps?".
   - **Incomplete coverpoints and crosses**: only those already partly
     covered, fewest missing bins first. Items at 0% are not in it.
   - **Closest to complete**: items with at most 5 bins left, the quick wins.
2. For each covergroup that matters, list its missing bins:
   `covsight show gaps cov.cdb -m cg_fifo`.

`gaps` alone does not rank: it lists bins in database order, so its first rows
are not the most important ones.

## Keeping the output short

These work on every `show` view except `metrics`:

- `-l N` (`--limit`) shows at most N entries of each list. `-l 0` shows none,
  only the totals. Without `-l`, a table has at most 20 entries of each list, and
  `-of text`, `-of json` and files written with `-o` have them all (`hotspots`: 10
  of each list, always). When entries are left out the full count is still given: the
  last lines in text, `list_counts` in JSON (`shown`, `matched`, `total`; only with
  `-l` or `-m`, and for `hotspots`). Report the full count, not the number of rows you saw.
- `-m PATTERN` (`--match`) keeps names that contain PATTERN, ignoring case.
  With `*` or `?` it must match whole parts of the name: `'cg_*'` matches
  `pkg::cg_arb` but not `my_cg_arb`. Quote it for the shell.

Totals above a list always describe the whole database, not the rows shown.

## Reading the numbers

- `summary` and `metrics` give the mean over covergroups; `gaps` gives covered
  bins over all bins. The two percentages differ on the same database and both
  are right. Say which one you quote; `overall_method` in the JSON names it.
- A bin is covered when its hits reach its goal (`at_least`), so a bin with
  some hits can still be a gap. `show compare` lists a bin only when it crosses its
  goal; a covered bin that only one database has is newly covered or lost too.
- A covergroup below a top-level instance has an `instance` path in JSON, and
  that path before its name in text. Covergroups of one name in different
  instances are separate: give the path when you name one.
- Crosses are included, marked `"cross": true` in JSON and `cross` in text.
- `show gaps` leaves out waived and infeasible bins, and says how many there are:
  report that number and the reasons too. Bins have a `status` and `reason` in JSON.
- Hits of failing runs count in `count` and `overall_coverage`, not for closure. A bin
  with `goal_met` true and status `unhit` was hit only by failing runs: it is not in
  `show gaps`, which counts such bins. `show summary` then prints a "Closure" line too.
- `show runs`: a run adds a bin when it brings the hits of all runs so far to the
  goal, so the same run adds more or less in another order. Runs with "no recorded
  hits" are unknown, not useless: pass on the fix that the output gives.
- `show bins --tests`: text lists 5 runs per bin, or all when the pattern leaves one
  bin. "Not known from which run" means just that, not that no run hit the bin.
- `show runs --keep` gives a small set, not the smallest: do not call it the minimum.
  It looks at covergroup bins only. A run it leaves out may still be the one that
  finds a bug or covers other code, so say that before anyone drops runs.
- "No toggle coverage in this database" means none was collected. It does not
  mean 0%.

## Testplan closure

- `testplan closure` prints text by default; `-of json` gives `testpoints[]`:
  `name`, `stage`, `status`, `reason`, `tests`, `bins`. Quote `reason`: it names the
  test or bin that is missing. Without `--testplan` it uses the plan stored in the
  database.
- `closed`: all its tests ran and passed, and every bin it names is hit or excused by
  a waiver. `tests_only`: the tests passed, but the plan names no coverage for it, so
  say so. Both count as closed.
- Not closed: `error` (the plan names coverage that is not in the database, often a
  typo), `failing` (also a must-fail test that passed), `not_run`, `open` (bins not
  hit), `no_test`. These block a gate.
- `deferred` and `must_fail` pass a gate but are not done: report them with their reason.
- `--stage V2` checks V1 and V2, and exits 1 when a testpoint blocks the gate
  (`stage_gate` in JSON, with all of them in `blocking`). That exit is a verdict, not a
  broken command.
- Waivers stored in the database apply; `--waivers FILE` replaces them,
  also in `testplan export-junit`, `show bins`, `show gaps` and `show summary`. Merging
  databases of different designs drops the stored ones, so pass the file then. When
  you report the second coverage number, add how many bins are waived or infeasible.
  Mention `stale` waivers (the bin is hit) and `unmatched` ones (no such bin).
- `testplan export-junit cov.cdb --testplan plan.yaml -o closure.xml` writes the same
  verdicts for a CI system: testpoints that block are failures, `deferred`, `must_fail`
  and `na` are skipped. It exits 0 whatever they are; use `--stage` for a gate.
- `--limit`, `--match` and `--filter-status` shorten the list, never the gate.
- `covsight report cov.cdb -of html -o report.html --testplan plan.yaml` writes one HTML
  file for people without covsight: summary, gates, testpoints with their
  reasons, gaps, waived bins and runs. It takes `--waivers FILE` too. `--pair pss.cdb` adds
  the comparison of `show pairs`, with the same `--names` and `--pss-space`. Do not read it
  yourself: `testplan closure` and `show bins` have the same data.

## JSON

Add `-of json` to any view; up to version 0.3 it was the default. It has every entry
unless `-l` or `-m` is given. The main lists:

| View | List |
|---|---|
| `gaps` | `uncovered_bins[]`: `covergroup`, `coverpoint`, `bin`, `count`, `at_least` |
| `hotspots` | `hotspots.low_coverage_covergroups[]`: `covergroup`, `coverage`, `gap`, `impact_score` |
| `covergroups` | `covergroups[]` |
| `bins` | `bins[]`: `covergroup`, `coverpoint`, `bin`, `count`, `at_least`, `goal_met`; with `--tests`, also `tests[]`: `name`, `seed`, `hits`, and `hits_without_run` when not all hits have a known run |
| `pairs` | `pairs[]`: `covergroup`, `paired`, `hit_a`, `hit_b`, `both`, `only_a`, `only_b`, `neither`, `infeasible`, `unpaired_a`, `unpaired_b`; `bins.only_a[]` and so on for each: `covergroup`, `coverpoint`, `bin`, `hits_a`, `hits_b`; `unpaired_covergroups[]`, `ambiguous[]` |
| `tests` | `tests[]`: `name`, `seed`, `passed` |
| `runs` | `runs[]`: `name`, `seed`, `passed`, `bins_hit`, `bins_added`, `covered_bins`; `runs_without_hits[]`, `note`; with `--keep`, `summary.kept_runs` |

## Getting a database

- From Verilator:
  `covsight convert -if vltcov coverage.dat -o t1.cdb --test-name t1 --seed 1 --status pass`
- From several runs: `covsight merge t1.cdb t2.cdb -o all.cdb`
  When the designs differ, the merged file loses its waivers without a message: pass
  them with `--waivers FILE` afterwards.

## When a command fails

A failure prints one line, `Error: ...`, and exits 1. So does a failed stage gate. A wrong option exits 2 and
prints the usage. `--debug` adds the Python traceback. For options not listed
here: `covsight show VIEW --help`.
