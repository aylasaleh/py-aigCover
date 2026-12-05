# Alternatives study

Python 3.10+, standard library only. Run everything from this folder:

```
cd experiments
python3 bench.py           # both experiments, about 13 s
python3 bench.py --quick   # smaller sizes, 3 seeds: a smoke test
```

The run writes `results/summary.md` (Markdown tables) and one CSV per experiment.
Before any experiment runs, `bench.py` checks the mappers: every cover must be legal, and
the DP mappers must reproduce the AREA/DELAY of every public case in `tests/cover/` (see the "Sanity" table).

To make one random input to inspect, draw or give to `run.py`:

```
python3 gen.py tree 200 7 6 > rand200.txt   # 200 nodes, seed 7, input arrivals 0..6
```

`python3 report.py` makes the numbers and figures for the handout's report items
(written to `results/report.md` and `../slides/fig/`).

## Files

| file | contents |
|---|---|
| `common.py` | cell library, parser/writer, pattern matcher (both AND2 orders, all matches), cover area/delay, legality check |
| `mappers.py` | `greedy` and `timing_pareto` (the alternatives); `area_dp` and `timing_full` (the handout's DP, used for the sanity check, report item 3 and counting run.py's table) |
| `gen.py` | random tree generator (seeded, so runs repeat exactly) |
| `alt.py` | runs `greedy` or `timing_pareto` on one file as its own process, like `run.py` |
| `bench.py` | runs the experiments and writes `results/` |
| `report.py` | report items 1–4: draw pictures, area–delay curve, one-order matching, run times |

## Experiments

Both alternatives are compared with the graded program itself. `bench.py` runs
`python3 run.py map|delay FILE` and `python3 alt.py greedy|pareto FILE` on the same files,
each as its own process, so both times include the same Python start-up and parsing (median
of 3 runs).

**1. Greedy vs my run.py (area mode).** `greedy` works top-down. At each node it takes
the matching pattern that covers the most subject nodes (ties: smaller area), then continues
at that pattern's inputs, and never revisits a choice. Measured: the AREA of each, greedy's
area above run.py's, greedy's delay, and run time. Inputs: the public cases, then random
trees of 25 to 1600 nodes, 5 seeds each.

**2. My run.py (every arrival time) vs Pareto pairs only (timing mode).** `run.py delay`
keeps, at every node, the smallest area for every arrival time a cover can reach, and tries
every combination of its inputs' entries. `timing_pareto` drops any entry that another entry
beats on both arrival and area. Its table, sorted by arrival, then has strictly falling
areas, so "cheapest input cover that arrives by D" is a binary search. Measured: whether
both give the same delay and area (they must), the table entries stored, run time, and the
area–delay curve at the root (`root_curve`, `arrival:area` pairs). run.py does not print its
table size, so `run_py_entries` is counted with `timing_full`, which builds the same table.
Inputs: `late.txt`, then random trees of 25 to 800 nodes with input arrivals 0..6.

## Reading

1. K. Keutzer, "DAGON: Technology Binding and Local Optimization by DAG Matching,"
   *Proc. 24th ACM/IEEE Design Automation Conference (DAC)*, 1987, pp. 341–347.
   Introduced technology mapping as tree covering. The subject DAG is cut into trees at
   multi-fanout nodes, and each tree is covered optimally by dynamic programming, as in
   tree-grammar code generation for compilers (experiment 1).
2. R. Rudell, *Logic Synthesis for VLSI Design*, PhD thesis, University of California,
   Berkeley, 1989 (Memorandum UCB/ERL M89/49). The tree mapper in Berkeley's MIS. It
   adds timing-driven mapping, where each node keeps covers for several arrival times, and
   compares ways of partitioning the DAG (experiment 2).
3. K. Chaudhary and M. Pedram, "A Near Optimal Algorithm for Technology Mapping
   Minimizing Area under Delay Constraints," *Proc. 29th DAC*, 1992, pp. 492–498.
   Keeps an area–delay trade-off curve at every node and prunes points that another point
   beats on both. A required time at the root then picks the minimum-area cover
   (experiment 2).

Check page numbers and author lists against the publisher's page before citing.
