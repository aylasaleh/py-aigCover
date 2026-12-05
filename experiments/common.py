"""Shared pieces for the experiments: the cell library, the file parser/writer,
a pattern matcher, and helpers that measure a finished cover.

This file is independent of run.py on purpose, so the experiments can change
without touching the graded program. A cover is a dict {node: (cell, inputs)}:
the cell whose pattern is rooted at that node, and the subject nodes or primary
inputs feeding it.
"""
from dataclasses import dataclass, field

CELLS = {
    "INV":   {"area": 2, "time": 1, "nodes": ("INV", "a")},
    "NAND2": {"area": 3, "time": 1, "nodes": ("INV", ("AND2", "a", "b"))},
    "AND2":  {"area": 4, "time": 2, "nodes": ("AND2", "a", "b")},
    "NOR2":  {"area": 3, "time": 2, "nodes": ("AND2", ("INV", "a"), ("INV", "b"))},
    "NAND3": {"area": 4, "time": 2, "nodes": ("INV", ("AND2", ("AND2", "a", "b"), "c"))},
    "AOI21": {"area": 4, "time": 2, "nodes": ("AND2", ("INV", "a"), ("INV", ("AND2", "b", "c")))},
    "OAI21": {"area": 4, "time": 2, "nodes": ("INV", ("AND2", ("INV", ("AND2", ("INV", "a"), ("INV", "b"))), "c"))},
    "XNOR2": {"area": 8, "time": 3, "nodes": ("AND2", ("INV", ("AND2", "a", ("INV", "b"))), ("INV", ("AND2", ("INV", "a"), "b")))},
    "XOR2":  {"area": 8, "time": 3, "nodes": ("INV", ("AND2", ("INV", ("AND2", "a", ("INV", "b"))), ("INV", ("AND2", ("INV", "a"), "b"))))},
}


def pattern_size(pattern):
    """Number of AND2/INV nodes a pattern covers (its pattern inputs not counted)."""
    if isinstance(pattern, str):
        return 0
    return 1 + sum(pattern_size(child) for child in pattern[1:])


@dataclass
class Circuit:
    inputs: list
    nodes: dict                      # name -> (gate, (operand, ...))
    roots: list
    arrival: dict = field(default_factory=dict)

    def order(self):
        """Nodes reachable from the roots, every node after its operands."""
        order, seen = [], set()
        for r in self.roots:
            stack = [(r, False)]
            while stack:
                n, expanded = stack.pop()
                if n not in self.nodes:
                    continue
                if expanded:
                    order.append(n)
                    continue
                if n in seen:
                    continue
                seen.add(n)
                stack.append((n, True))
                for op in self.nodes[n][1]:
                    stack.append((op, False))
        return order


def parse(path):
    inputs, nodes, roots, arrival = [], {}, [], {}
    with open(path) as f:
        for line in f:
            tok = line.split("#")[0].split()
            if not tok:
                continue
            if tok[0] == ".inputs":
                inputs += tok[1:]
            elif tok[0] == ".node":
                nodes[tok[1]] = (tok[2], tuple(tok[3:]))
            elif tok[0] == ".root":
                roots += tok[1:]
            elif tok[0] == ".arrival":
                arrival[tok[1]] = int(tok[2])
    return Circuit(inputs, nodes, roots, arrival)


def write(circuit, path, comment=""):
    with open(path, "w") as f:
        if comment:
            f.write(f"# {comment}\n")
        f.write(".inputs " + " ".join(circuit.inputs) + "\n")
        for pi, t in circuit.arrival.items():
            if t:
                f.write(f".arrival {pi} {t}\n")
        for name, (gate, ops) in circuit.nodes.items():
            f.write(f".node {name} {gate} {' '.join(ops)}\n")
        for r in circuit.roots:
            f.write(f".root {r}\n")


# ---------------------------------------------------------------- matching

def matches(nodes, name, pattern):
    """Every way `pattern` fits with its root at subject node `name`.

    Returns a list of input tuples, one per distinct match. AND2 children are
    tried in both orders. A pattern input name (a, b, c) that appears twice must
    bind the same node both times.
    """
    found, seen = [], set()
    for inputs, _ in _match(nodes, name, pattern, {}):
        key = tuple(dict.fromkeys(inputs))     # drop repeats (XOR's doubled a, b)
        if key not in seen:
            seen.add(key)
            found.append(key)
    return found


def _match(nodes, name, ref, binding):
    if isinstance(ref, str):                    # pattern input
        if binding.get(ref, name) != name:
            return []
        return [([name], {**binding, ref: name})]
    if name not in nodes:
        return []
    gate, ops = nodes[name]
    if gate != ref[0]:
        return []
    kids = ref[1:]
    orders = [kids] if gate == "INV" else [kids, kids[::-1]]
    out = []
    for order in orders:
        partial = [([], binding)]               # every order starts from the same binding
        for op, kid in zip(ops, order):
            partial = [(ins + sub, b2)
                       for ins, b in partial
                       for sub, b2 in _match(nodes, op, kid, b)]
        out += partial
    return out


# ---------------------------------------------------------------- measuring covers

def cover_area(cover):
    return sum(CELLS[cell]["area"] for cell, _ in cover.values())


def cover_delay(circuit, cover):
    """Latest root arrival of a cover, with primary inputs at their .arrival times."""
    arr = dict((pi, circuit.arrival.get(pi, 0)) for pi in circuit.inputs)
    for n in circuit.order():                   # operands before users
        if n in cover:
            cell, ins = cover[n]
            arr[n] = CELLS[cell]["time"] + max(arr[i] for i in ins)
    return max(arr[r] for r in circuit.roots)


def check_cover(circuit, cover):
    """Every root is covered and every cell input is a primary input or a covered node."""
    for r in circuit.roots:
        assert r in cover, f"root {r} not covered"
    for n, (cell, ins) in cover.items():
        assert any(tuple(ins) == m for m in matches(circuit.nodes, n, CELLS[cell]["nodes"])), \
            f"{cell} does not match at {n}"
        for i in ins:
            assert i in circuit.inputs or i in cover, f"{i} feeds {n} but is not covered"
