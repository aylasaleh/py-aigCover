import argparse
import sys
from dataclasses import dataclass
from itertools import product        # add at the top

@dataclass
class Mapping: 
    area: float
    time: float
    map: list[tuple[str, str]]
    sig: str = ""

cells = {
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

def equiv_logic(nodes, name, ref, inp_map={}):
    #base case: reached inputs and reference gate is finished with no mismatches
    if set(ref) <= {"a", "b", "c"}:
        if ref in inp_map and inp_map[ref] != name:
            return []             #already mapped to a different node
        new_inp_map = inp_map.copy()
        new_inp_map[ref] = name         
        return [new_inp_map]

    #reached inputs but refrence gate still not finished
    if name not in nodes:
        return []
    
    gate, operands = nodes[name]
    ref_gate = ref[0]

    if gate != ref_gate:
        return []

    ref_children = ref[1:]

    partial = [inp_map]
    # try the children in the given order
    for op, child in zip(operands, ref_children):
        new_partial = []
        for p in partial: 
            new_partial += equiv_logic(nodes, op, child, p)
        partial = new_partial

    partial2 = []
    # AND2 has 2 inputs so swap children
    if gate == "AND2":
        partial2 = [inp_map]
        for op, child in zip(operands, reversed(ref_children)):
            new_partial = []
            for p in partial2: 
                new_partial += equiv_logic(nodes, op, child, p)
            partial2 = new_partial
    
    return partial + partial2

def main():
    # draw has its own arguments (FILE MAPPING), so hand it off before argparse
    if len(sys.argv) > 1 and sys.argv[1] == "draw":
        import draw
        draw.main(sys.argv[2:])
        return

    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["map", "delay"])
    parser.add_argument("file_path")
    args = parser.parse_args()

    mode = args.mode
    file_path = args.file_path

    nodes = {}
    inp_Arrival = {}

    with open(file_path, "r") as f:
        for line in f:
            parts = line.split()
            if not parts or parts[0].startswith("#"):
                continue
            if parts[0] == ".inputs":
                inputs = parts[1:]
            elif parts[0] == ".node":
                name, gate, *operands = parts[1:]
                nodes[name] = (gate, operands)
            elif parts[0] == ".root":
                root = parts[1]
            elif parts[0] == ".arrival": 
                inp_Arrival[parts[1]] = int(parts[2])

    # reorder nodes so every child comes before its parent
    ordered = {}
    def visit(n):
        if n in nodes and n not in ordered:
            for op in nodes[n][1]:
                visit(op)
            ordered[n] = nodes[n]
    visit(root)
    nodes = ordered

    # table[node] = {arrival_time: Mapping}
    table = {inp: {inp_Arrival.get(inp, 0): Mapping(0, inp_Arrival.get(inp, 0), [], "")} for inp in inputs}
    for name in nodes:
        table[name] = {}

    #for each node
    for node_name, (gate, operands) in nodes.items():
        #try to fit each gate to that end node
        for gate_name, gate in cells.items():
            #check if gate logic is compatible with the node's logic
            cell_inps = equiv_logic(nodes, node_name, gate["nodes"], {})
            for d in cell_inps:
                cell_inp = list(d.values())
                #try every combination of the inputs' arrival-time options
                for combo in product(*(table[inp].values() for inp in cell_inp)):
                    new_Area = gate["area"] + sum(m.area for m in combo)
                    new_time = gate["time"] + max(m.time for m in combo)
                    new_sig = gate_name + '(' + ','.join(sorted(m.sig for m in combo if m.sig)) + ')'

                    #compare only against the entry for the same arrival time
                    old = table[node_name].get(new_time)
                    if old is None or (new_Area, new_sig) < (old.area, old.sig):
                        used = [(gate_name, node_name)]
                        for m in combo:
                            used = used + m.map
                        table[node_name][new_time] = Mapping(new_Area, new_time, used, new_sig)

    if mode == "map":
        best = min(table[root].values(), key=lambda m: (m.area, m.sig))
        print(f"AREA {best.area}")
    else:
        best = table[root][min(table[root])]      # earliest root time; already min area for that time
        print(f"DELAY {best.time}")
        print(f"AREA {best.area}")

    for pair in sorted(best.map):
        print(f"{pair[0]} {pair[1]}")



if __name__ == "__main__":
    main()