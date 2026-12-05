"""The mappers compared in the alternatives study.

  area_dp        dynamic programming for minimum area (the method in the handout)
  greedy         alternative 1: largest matching pattern first, top-down, no lookahead
  timing_full    timing mode keeping the best area at EVERY arrival time (as in run.py)
  timing_pareto  alternative 2: keep only Pareto-optimal (arrival, area) pairs

Every mapper returns a cover {node: (cell, inputs)}. Signature tie-breaking from
the handout is not reproduced here: ties are broken by cell name, which can pick
a different cover of the same area/delay but never changes the numbers compared.
"""
from bisect import bisect_right
from itertools import product

from common import CELLS, matches, pattern_size


def _extract(best, roots, nodes):
    """Follow the chosen cell at each root down through its inputs."""
    cover, stack = {}, list(roots)
    while stack:
        n = stack.pop()
        if n not in nodes or n in cover:
            continue
        _, cell, ins = best[n]
        cover[n] = (cell, ins)
        stack.extend(ins)
    return cover


# ---------------------------------------------------------------- area mode

def area_dp(circuit):
    """Bottom-up DP: best[n] = cheapest cover of the subtree at n."""
    nodes, best = circuit.nodes, {}

    def cost(i):
        return 0 if i not in nodes else best[i][0]

    for n in circuit.order():
        for cell, spec in CELLS.items():
            for ins in matches(nodes, n, spec["nodes"]):
                cand = (spec["area"] + sum(cost(i) for i in ins), cell, ins)
                if n not in best or cand < best[n]:
                    best[n] = cand
    return _extract(best, circuit.roots, nodes)


def greedy(circuit):
    """Top-down: at each node take the pattern that swallows the most subject
    nodes (ties: smaller area), then continue at that pattern's inputs.
    Each choice is final and never looks at what it leaves below."""
    nodes, cover, stack = circuit.nodes, {}, list(circuit.roots)
    while stack:
        n = stack.pop()
        if n not in nodes or n in cover:
            continue
        _, _, cell, ins = min((-pattern_size(spec["nodes"]), spec["area"], cell, ins)
                              for cell, spec in CELLS.items()
                              for ins in matches(nodes, n, spec["nodes"]))
        cover[n] = (cell, ins)
        stack.extend(ins)
    return cover


# ---------------------------------------------------------------- timing mode

def _timing_extract(table, circuit):
    """Root at its earliest arrival; each entry remembers the arrival it used at each input."""
    root = circuit.roots[0]
    cover, stack = {}, [(root, min(table[root]))]
    while stack:
        n, t = stack.pop()
        if n not in circuit.nodes or n in cover:
            continue
        _, cell, ins, in_times = table[n][t]
        cover[n] = (cell, ins)
        stack.extend(zip(ins, in_times))
    return cover


def _input_table(circuit):
    return {pi: {circuit.arrival.get(pi, 0): (0, None, (), ())} for pi in circuit.inputs}


def timing_full(circuit, stats=None):
    """table[n] = {arrival: (min area, cell, inputs, input arrivals)} for every
    arrival that some cover of n reaches. Each match tries every combination of
    its inputs' entries, so the work grows with the product of the table sizes."""
    nodes, table = circuit.nodes, _input_table(circuit)
    for n in circuit.order():
        entries = {}
        for cell, spec in CELLS.items():
            for ins in matches(nodes, n, spec["nodes"]):
                for combo in product(*(table[i].items() for i in ins)):
                    t = spec["time"] + max(ti for ti, _ in combo)
                    a = spec["area"] + sum(e[0] for _, e in combo)
                    if t not in entries or a < entries[t][0]:
                        entries[t] = (a, cell, ins, tuple(ti for ti, _ in combo))
        table[n] = entries
    if stats is not None:
        stats["entries"] = sum(len(table[n]) for n in nodes if n in table)
    return _timing_extract(table, circuit)


def timing_pareto(circuit, stats=None):
    """Same answer, but each node keeps only entries that no other entry beats
    on both arrival and area. Sorted by arrival, areas then strictly decrease, so
    "cheapest cover arriving by deadline D" is the last entry with arrival <= D,
    found by binary search. A match is evaluated once per candidate output time
    instead of once per combination of input entries."""
    nodes, table = circuit.nodes, _input_table(circuit)
    times = {pi: sorted(t) for pi, t in table.items()}   # sorted arrivals per node

    def cheapest_by(i, deadline):
        k = bisect_right(times[i], deadline)
        return None if k == 0 else times[i][k - 1]

    for n in circuit.order():
        cand = {}
        for cell, spec in CELLS.items():
            d = spec["time"]
            for ins in matches(nodes, n, spec["nodes"]):
                for T in sorted({d + t for i in ins for t in times[i]}):
                    picks = [cheapest_by(i, T - d) for i in ins]
                    if None in picks:
                        continue
                    t = d + max(picks)
                    a = spec["area"] + sum(table[i][ti][0] for i, ti in zip(ins, picks))
                    if t not in cand or a < cand[t][0]:
                        cand[t] = (a, cell, ins, tuple(picks))
        # prune: walk by arrival, keep an entry only if it is smaller than every faster one
        table[n], times[n], smallest = {}, [], float("inf")
        for t in sorted(cand):
            if cand[t][0] < smallest:
                table[n][t] = cand[t]
                times[n].append(t)
                smallest = cand[t][0]
    if stats is not None:
        stats["entries"] = sum(len(table[n]) for n in nodes if n in table)
        stats["root_curve"] = [(t, table[circuit.roots[0]][t][0]) for t in times[circuit.roots[0]]]
    return _timing_extract(table, circuit)
