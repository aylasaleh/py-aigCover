import argparse
from dataclasses import dataclass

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

def equiv_logic(nodes, name, ref):
    #base case: reached inputs and reference gate is finished with no mismatches
    if set(ref) <= {"a", "b", "c"}:            
        return True

    #reached inputs but refrence gate still not finished
    if name not in nodes:
            return False
    
    gate, operands = nodes[name]
    ref_gate = ref[0]

    if gate != ref_gate:
        return False

    ref_children = ref[1:]

    # try the children in the given order
    if all(equiv_logic(nodes, op, child) for op, child in zip(operands, ref_children)):
        return True

    # AND2 has 2 inputs so swap children
    if gate == "AND2":
        return all(equiv_logic(nodes, op, child) for op, child in zip(operands, reversed(ref_children)))

    return False

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["map", "delay"])
    parser.add_argument("file_path")
    args = parser.parse_args()

    mode = args.mode
    file_path = args.file_path

    nodes = {}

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

    #initialize table with inputs set to 0
    table: dict[str, int] = {inp: 0 for inp in inputs}

    #for each node
    for name, (gate, operands) in nodes.items():
        #try to fit each gate to that end node
        for gate in cells:
            #check if gate logic is compatible with the node's logic
            if equiv_logic(nodes, name, gate["nodes"]):
                #check if cost is less than current cost
                if table[name] > gate[mode] + sum(table[op] for op in operands):
                    table[name] = gate[mode] + sum(table[op] for op in operands)




if __name__ == "__main__":
    main()