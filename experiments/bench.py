"""Run both experiments (each alternative against run.py) and write results/*.csv and results/summary.md.

  cd experiments && python3 bench.py            # full run
  cd experiments && python3 bench.py --quick    # small sizes only, for a smoke test
"""
import csv
import glob
import os
import statistics
import subprocess
import sys
import time

from common import CELLS, check_cover, cover_area, cover_delay, parse, write
from gen import random_tree
from mappers import area_dp, greedy, timing_full, timing_pareto

HERE = os.path.dirname(os.path.abspath(__file__))
TESTS = os.path.join(HERE, "..", "tests")
OUT = os.path.join(HERE, "results")
QUICK = "--quick" in sys.argv
SEEDS = range(3) if QUICK else range(5)


def timed(fn, *args, **kw):
    t0 = time.perf_counter()
    result = fn(*args, **kw)
    return result, time.perf_counter() - t0


RUN_PY = os.path.join(HERE, "..", "run.py")
ALT_PY = os.path.join(HERE, "alt.py")
REPEATS = 1 if QUICK else 3


def as_file(c, path=None):
    """A path to give a program: the case's own file, or c written to results/."""
    if path is None:
        os.makedirs(OUT, exist_ok=True)
        path = os.path.join(OUT, "bench_input.txt")
        write(c, path)
    return path


def run_program(args):
    """Run `python3 ARGS...` as its own process (as the grader runs run.py).

    Returns ({KEY: number} from the output's 'KEY value' lines, median wall time in ms).
    The time includes Python start-up and parsing, the same for every program.
    """
    times, out = [], ""
    for _ in range(REPEATS):
        t0 = time.perf_counter()
        out = subprocess.run([sys.executable, *args], capture_output=True, text=True, check=True).stdout
        times.append(1000 * (time.perf_counter() - t0))
    values = {}
    for line in out.splitlines():
        tok = line.split()
        if len(tok) == 2 and tok[0].isupper():
            try:
                values[tok[0]] = int(float(tok[1]))
            except ValueError:
                pass
    return values, round(sorted(times)[len(times) // 2], 1)


def expected(path):
    """AREA / DELAY lines of a .out file (or {} if there is none)."""
    out = {}
    if os.path.exists(path):
        for line in open(path):
            tok = line.split()
            if tok and tok[0] in ("AREA", "DELAY"):
                out[tok[0]] = int(float(tok[1]))
    return out


def public_cases():
    """(name, path, expected, mode) for every public test."""
    cases = []
    for path in sorted(glob.glob(os.path.join(TESTS, "cover", "visible", "*.txt"))):
        name = os.path.basename(path)[:-4]
        cases.append((name, path, os.path.join(TESTS, "cover", "expected", name + ".out")))
    return [(n, p, expected(e), "delay" if "DELAY" in expected(e) else "map") for n, p, e in cases]


def save(name, rows):
    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, name + ".csv"), "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def md_table(rows, cols):
    lines = ["| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
    for r in rows:
        lines.append("| " + " | ".join(str(r[c]) for c in cols) + " |")
    return "\n".join(lines)


# ---------------------------------------------------------------- 0. sanity

def sanity():
    """Every mapper must give a legal cover, and the DP mappers must match the expected outputs."""
    rows = []
    for name, path, exp, mode in public_cases():
        c = parse(path)
        dp, g = area_dp(c), greedy(c)
        full, par = timing_full(c), timing_pareto(c)
        for cover in (dp, g, full, par):
            check_cover(c, cover)
        row = {"case": name, "mode": mode,
               "expected_area": exp.get("AREA"), "expected_delay": exp.get("DELAY", "-")}
        if mode == "map":
            row["dp_area"] = cover_area(dp)
            row["ok"] = cover_area(dp) == exp["AREA"]
        else:
            row["dp_area"] = f"{cover_delay(c, par)}/{cover_area(par)}"
            row["ok"] = (cover_delay(c, full), cover_area(full)) == (cover_delay(c, par), cover_area(par)) \
                == (exp["DELAY"], exp["AREA"])
        rows.append(row)
    return rows


# ---------------------------------------------------------------- 1. greedy vs run.py

def exp_greedy():
    rows = []
    for name, path, _, _ in public_cases():
        c = parse(path)
        rows.append(_greedy_row(name, c, path))
    sizes = [25, 50, 100] if QUICK else [25, 50, 100, 200, 400, 800, 1600]
    for n in sizes:
        for s in SEEDS:
            rows.append(_greedy_row(f"tree{n}/s{s}", random_tree(n, s)))
    return rows


def _greedy_row(name, c, path=None):
    path = as_file(c, path)
    mine, t_mine = run_program([RUN_PY, "map", path])
    g, t_g = run_program([ALT_PY, "greedy", path])
    return {"case": name, "nodes": len(c.nodes),
            "run_py_area": mine["AREA"], "greedy_area": g["AREA"],
            "greedy_over_run_py_%": round(100 * (g["AREA"] / mine["AREA"] - 1), 1),
            "greedy_delay": g["DELAY"],
            "run_py_ms": t_mine, "greedy_ms": t_g}


# ---------------------------------------------------------------- 2. run.py (every arrival) vs Pareto

def exp_pareto():
    rows = []
    for name, path, _, mode in public_cases():
        if mode == "delay":
            rows.append(_pareto_row(name, parse(path), path))
    sizes = [25, 50, 100] if QUICK else [25, 50, 100, 200, 400, 800]
    for n in sizes:
        for s in SEEDS:
            rows.append(_pareto_row(f"tree{n}/s{s}", random_tree(n, s, max_arrival=6)))
    return rows


def _pareto_row(name, c, path=None):
    path = as_file(c, path)
    mine, t_mine = run_program([RUN_PY, "delay", path])
    par, t_p = run_program([ALT_PY, "pareto", path])
    # run.py does not print its table size; timing_full builds the same table
    # (the least area for every arrival time at every node), so it is counted here.
    full_stats = {}
    timing_full(c, stats=full_stats)
    curve = {}
    timing_pareto(c, stats=curve)
    return {"case": name, "nodes": len(c.nodes),
            "run_py_delay": mine["DELAY"], "run_py_area": mine["AREA"],
            "pareto_delay": par["DELAY"], "pareto_area": par["AREA"],
            "same_answer": (mine["DELAY"], mine["AREA"]) == (par["DELAY"], par["AREA"]),
            "run_py_entries": full_stats["entries"], "pareto_entries": par["ENTRIES"],
            "run_py_ms": t_mine, "pareto_ms": t_p,
            "root_curve": " ".join(f"{t}:{a}" for t, a in curve["root_curve"])}


# ---------------------------------------------------------------- summary

def by_size(rows, key, cols):
    """Average the numeric columns over seeds, grouped by `key`(row)."""
    groups = {}
    for r in rows:
        groups.setdefault(key(r), []).append(r)
    out = []
    for k, rs in groups.items():
        avg = {"group": k}
        for col in cols:
            vals = [r[col] for r in rs if isinstance(r[col], (int, float)) and not isinstance(r[col], bool)]
            avg[col] = round(statistics.mean(vals), 2) if vals else "-"
        out.append(avg)
    return out


def main():
    parts = ["# Alternatives study results", "",
             "Generated by `python3 bench.py`" + (" --quick" if QUICK else "") + ".", ""]

    s = sanity()
    save("sanity", s)
    parts += ["## Sanity: DP mappers vs expected outputs", "",
              md_table(s, ["case", "mode", "expected_area", "expected_delay", "dp_area", "ok"]), ""]
    if not all(r["ok"] for r in s):
        print("SANITY FAILED", file=sys.stderr)

    g = exp_greedy()
    save("greedy_vs_run_py", g)
    timing_note = ("Times: median of {} runs of each program as its own `python3` process, "
                   "so both include Python start-up (about 25 ms) and parsing.".format(REPEATS))
    parts += ["## 1. Greedy (largest pattern first) vs my run.py, area mode", "",
              "`run_py_area` is the AREA printed by `python3 run.py map`; `greedy_area` by "
              "`python3 alt.py greedy`. " + timing_note, "",
              "Public cases:", "",
              md_table([r for r in g if not r["case"].startswith("tree")],
                       ["case", "nodes", "run_py_area", "greedy_area", "greedy_over_run_py_%",
                        "run_py_ms", "greedy_ms"]), "",
              f"Random trees, mean over {len(SEEDS)} seeds:", "",
              md_table(by_size([r for r in g if r["case"].startswith("tree")],
                               lambda r: r["case"].split("/")[0],
                               ["nodes", "run_py_area", "greedy_area", "greedy_over_run_py_%",
                                "run_py_ms", "greedy_ms"]),
                       ["group", "nodes", "run_py_area", "greedy_area", "greedy_over_run_py_%",
                        "run_py_ms", "greedy_ms"]), ""]

    p = exp_pareto()
    save("run_py_vs_pareto", p)
    parts += ["## 2. Timing mode: my run.py (every arrival time) vs Pareto pairs only", "",
              "`run_py_*` from `python3 run.py delay`; `pareto_*` from `python3 alt.py pareto`. "
              "`run_py_entries` is the size of run.py's table, counted with `timing_full`, "
              "which builds the same table, because run.py does not print it. " + timing_note, "",
              md_table([r for r in p if not r["case"].startswith("tree")],
                       ["case", "nodes", "run_py_delay", "run_py_area", "pareto_delay", "pareto_area",
                        "run_py_entries", "pareto_entries", "run_py_ms", "pareto_ms", "root_curve"]), "",
              f"Random trees (input arrivals 0..6), mean over {len(SEEDS)} seeds:", "",
              md_table(by_size([r for r in p if r["case"].startswith("tree")],
                               lambda r: r["case"].split("/")[0],
                               ["nodes", "run_py_entries", "pareto_entries", "run_py_ms", "pareto_ms"]),
                       ["group", "nodes", "run_py_entries", "pareto_entries", "run_py_ms", "pareto_ms"]),
              "", "run.py and Pareto gave the same delay and area on every input: "
              + str(all(r["same_answer"] for r in p)), ""]

    os.makedirs(OUT, exist_ok=True)
    with open(os.path.join(OUT, "summary.md"), "w") as f:
        f.write("\n".join(parts))
    print("\n".join(parts))


if __name__ == "__main__":
    main()
