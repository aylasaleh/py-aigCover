"""Numbers and plots for the "Report" items of the handout (Option 5).

  cd experiments && python3 report.py

Writes into ../slides/fig/ :
  late_map.svg, late_delay.svg   item 1: draw pictures of both covers of late.txt
  late_curve.svg                 item 2: min area for every root arrival of late.txt
  runtime.svg                    item 4: run.py time (both modes) vs tree size
  work.svg                       item 4: timing-mode work vs arrival times kept per node
and prints every number used on the slides (also saved as results/report.md).
"""
import os
import subprocess
import sys
import time
from itertools import product

import common
from common import CELLS, matches, parse, write
from gen import random_tree
from mappers import area_dp

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")
FIG = os.path.join(ROOT, "slides", "fig")
TESTS = os.path.join(ROOT, "tests")
TMP = os.path.join(HERE, "results", "report_tmp")
LATE = os.path.join(TESTS, "cover", "visible", "late.txt")

lines = []


def say(s=""):
    print(s)
    lines.append(s)


def run(*args):
    return subprocess.run([sys.executable, os.path.join(ROOT, "run.py"), *args],
                          capture_output=True, text=True, check=True, cwd=ROOT).stdout


# ---------------------------------------------------------------- tiny SVG plotter

def plot(path, series, title, xlabel, ylabel, marks=(), step=False, logy=False):
    """series: [(label, colour, [(x, y), ...])]; marks: [(x, y, label, colour)]."""
    import math
    W, H, L, R, T, B = 640, 400, 70, 170, 50, 60
    pts = [p for _, _, s in series for p in s] + [(x, y) for x, y, _, _ in marks]
    fy = (lambda v: math.log10(v)) if logy else (lambda v: v)
    x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
    y0, y1 = min(fy(p[1]) for p in pts), max(fy(p[1]) for p in pts)
    if not logy:
        y0 = min(0, y0)
    pad = (y1 - y0) * 0.08 or 1
    y1 += pad
    if logy:
        y0 -= pad
    if x1 == x0:
        x1 += 1
    sx = lambda x: L + (x - x0) / (x1 - x0) * (W - L - R)
    sy = lambda y: T + (1 - (fy(y) - y0) / (y1 - y0)) * (H - T - B)
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" '
         f'font-family="Helvetica, Arial, sans-serif" font-size="13">',
         f'<rect width="{W}" height="{H}" fill="white"/>',
         f'<text x="{L}" y="28" font-size="16" font-weight="bold">{title}</text>']
    # axes and ticks
    o.append(f'<line x1="{L}" y1="{H-B}" x2="{W-R}" y2="{H-B}" stroke="#333"/>')
    o.append(f'<line x1="{L}" y1="{T}" x2="{L}" y2="{H-B}" stroke="#333"/>')
    xs = sorted({p[0] for p in pts})
    xt = xs if len(xs) <= 12 else [x0 + (x1 - x0) * k / 5 for k in range(6)]
    for x in xt:
        o.append(f'<line x1="{sx(x):.1f}" y1="{H-B}" x2="{sx(x):.1f}" y2="{H-B+5}" stroke="#333"/>')
        o.append(f'<text x="{sx(x):.1f}" y="{H-B+20}" text-anchor="middle">{x:g}</text>')
    if logy:
        yt = [10 ** k for k in range(math.floor(y0), math.ceil(y1) + 1)]
    else:
        yt = [y0 + (y1 - pad - y0) * k / 5 for k in range(6)]
    for y in yt:
        if not (y0 <= fy(y) <= y1):
            continue
        o.append(f'<line x1="{L}" y1="{sy(y):.1f}" x2="{W-R}" y2="{sy(y):.1f}" stroke="#eee"/>')
        o.append(f'<text x="{L-8}" y="{sy(y)+4:.1f}" text-anchor="end">{y:g}</text>')
    o.append(f'<text x="{(L+W-R)/2}" y="{H-15}" text-anchor="middle">{xlabel}</text>')
    o.append(f'<text transform="translate(18,{(T+H-B)/2}) rotate(-90)" text-anchor="middle">{ylabel}</text>')
    for k, (label, colour, s) in enumerate(series):
        s = sorted(s)
        if step:
            d = []
            for i, (x, y) in enumerate(s):
                if i:
                    d.append(f"{sx(x):.1f},{sy(s[i-1][1]):.1f}")
                d.append(f"{sx(x):.1f},{sy(y):.1f}")
        else:
            d = [f"{sx(x):.1f},{sy(y):.1f}" for x, y in s]
        o.append(f'<polyline points="{" ".join(d)}" fill="none" stroke="{colour}" stroke-width="2.5"/>')
        for x, y in s:
            o.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="4" fill="{colour}"/>')
        ly = T + 10 + 22 * k
        o.append(f'<line x1="{W-R+15}" y1="{ly}" x2="{W-R+35}" y2="{ly}" stroke="{colour}" stroke-width="3"/>')
        o.append(f'<text x="{W-R+40}" y="{ly+4}">{label}</text>')
    for x, y, label, colour in marks:
        o.append(f'<circle cx="{sx(x):.1f}" cy="{sy(y):.1f}" r="9" fill="none" stroke="{colour}" stroke-width="3"/>')
        o.append(f'<text x="{sx(x)+13:.1f}" y="{sy(y)-10:.1f}" fill="{colour}" font-weight="bold">{label}</text>')
    o.append("</svg>")
    with open(path, "w") as f:
        f.write("\n".join(o))


# ---------------------------------------------------------------- timing table with counters

def timing_table(circuit):
    """The table run.py builds: {node: {arrival: min area}}; also counts combinations tried."""
    nodes = circuit.nodes
    table = {pi: {circuit.arrival.get(pi, 0): 0} for pi in circuit.inputs}
    combos = 0
    for n in circuit.order():
        entries = {}
        for cell, spec in CELLS.items():
            for ins in matches(nodes, n, spec["nodes"]):
                for combo in product(*(table[i].items() for i in ins)):
                    combos += 1
                    t = spec["time"] + max(ti for ti, _ in combo)
                    a = spec["area"] + sum(ai for _, ai in combo)
                    if t not in entries or a < entries[t]:
                        entries[t] = a
        table[n] = entries
    return table, combos


# ---------------------------------------------------------------- items

def item1():
    say("## Item 1: late.txt, area mode vs timing mode")
    os.makedirs(TMP, exist_ok=True)
    c = parse(LATE)
    for mode in ("map", "delay"):
        out = run(mode, LATE)
        path = os.path.join(TMP, f"late_{mode}.out")
        with open(path, "w") as f:
            f.write(out)
        with open(os.path.join(FIG, f"late_{mode}.svg"), "w") as f:
            f.write(run("draw", LATE, path))
        cover = {}
        for line in out.splitlines():
            tok = line.split()
            if tok[0] in CELLS:
                cover[tok[1]] = None
        say(f"{mode}: " + " | ".join(out.strip().splitlines()))
    say("arrivals: " + ", ".join(f"{p}={c.arrival.get(p, 0)}" for p in c.inputs))
    say()


def item2():
    say("## Item 2: late.txt, minimum area for every reachable root arrival")
    c = parse(LATE)
    table, _ = timing_table(c)
    root = c.roots[0]
    curve = sorted(table[root].items())
    say("arrival : min area   " + "  ".join(f"{t}:{a}" for t, a in curve))
    m_area = int(run("map", LATE).split()[1])
    d = run("delay", LATE).split()
    d_delay, d_area = int(d[1]), int(d[3])
    m_delay = min(t for t, a in curve if a == m_area)
    say(f"area-mode cover: arrival {m_delay}, area {m_area};  timing-mode cover: arrival {d_delay}, area {d_area}")
    plot(os.path.join(FIG, "late_curve.svg"),
         [("min area", "#4C78A8", curve)],
         "late.txt: area-delay curve at the root", "root arrival time", "minimum area",
         marks=[(m_delay, m_area, "map", "#E45756"), (d_delay, d_area, "delay", "#54A24B")],
         step=False)
    say()


def item3():
    say("## Item 3: matching AND2 inputs in one order only")
    original = common._match

    def one_order(nodes, name, ref, binding):
        # same as common._match, but AND2 children are tried only in the written order
        if isinstance(ref, str):
            if binding.get(ref, name) != name:
                return []
            return [([name], {**binding, ref: name})]
        if name not in nodes:
            return []
        gate, ops = nodes[name]
        if gate != ref[0]:
            return []
        partial = [([], binding)]
        for op, kid in zip(ops, ref[1:]):
            partial = [(ins + sub, b2) for ins, b in partial
                       for sub, b2 in one_order(nodes, op, kid, b)]
        return partial

    # A tree of my own where AOI21 only fits with the AND2 inputs swapped:
    # at r the INV(AND2) is the first child, but AOI21 is written AND2(INV(a), INV(AND2(b,c))).
    os.makedirs(TMP, exist_ok=True)
    swap = os.path.join(TMP, "aoi_swap.txt")
    with open(swap, "w") as f:
        f.write(".inputs a b c\n.node t1 AND2 b c\n.node i1 INV t1\n"
                ".node i2 INV c\n.node r AND2 i1 i2\n.root r\n")
    for path in (os.path.join(TESTS, "cover", "visible", "aoi21.txt"), swap):
        c = parse(path)
        both = area_dp(c)
        common._match = one_order
        import mappers
        mappers.matches = common.matches
        one = area_dp(c)
        common._match = original
        a_both = sum(CELLS[x]["area"] for x, _ in both.values())
        a_one = sum(CELLS[x]["area"] for x, _ in one.values())
        name = os.path.basename(path)
        say(f"{name}: both orders area {a_both} {sorted((v[0], k) for k, v in both.items())}; "
            f"one order area {a_one} {sorted((v[0], k) for k, v in one.items())}")
    say()


def item4():
    say("## Item 4: run time of run.py, random trees, input arrivals 0..6 (median of 3 seeds)")
    os.makedirs(TMP, exist_ok=True)
    sizes = (50, 100, 250, 500, 1000, 2000, 4000)
    rows = {"map": [], "delay": []}
    work = []
    say("| nodes | map ms | delay ms | avg entries/node | max entries/node | combinations | combinations/node |")
    say("|---|---|---|---|---|---|---|")
    for n in sizes:
        ms = {"map": [], "delay": []}
        stats = []
        for seed in (1, 2, 3):
            c = random_tree(n, seed, 6)
            path = os.path.join(TMP, f"tree{n}_{seed}.txt")
            write(c, path)
            for mode in ms:
                t0 = time.perf_counter()
                run(mode, path)
                ms[mode].append((time.perf_counter() - t0) * 1000)
            table, combos = timing_table(c)
            k = [len(table[x]) for x in c.nodes]
            stats.append((len(c.nodes), sum(k) / len(k), max(k), combos))
        med = lambda v: sorted(v)[1]
        nn, avg, mx, cb = (med([s[i] for s in stats]) for i in range(4))
        for mode in ms:
            rows[mode].append((n, med(ms[mode])))
        work.append((avg, cb / nn))
        say(f"| {n} | {med(ms['map']):.0f} | {med(ms['delay']):.0f} | {avg:.1f} | {mx} | {cb} | {cb / nn:.1f} |")
    plot(os.path.join(FIG, "runtime.svg"),
         [("map", "#4C78A8", rows["map"]), ("delay", "#F58518", rows["delay"])],
         "run.py wall time (incl. ~25 ms Python start-up)", "tree nodes", "ms")
    plot(os.path.join(FIG, "work.svg"), [("timing DP", "#B279A2", work)],
         "Timing mode: work per node vs table size", "average arrival times kept per node",
         "combinations tried per node")
    say()


if __name__ == "__main__":
    os.makedirs(FIG, exist_ok=True)
    item1()
    item2()
    item3()
    item4()
    with open(os.path.join(HERE, "results", "report.md"), "w") as f:
        f.write("# Report items\n\nGenerated by `python3 report.py`.\n\n" + "\n".join(lines) + "\n")
