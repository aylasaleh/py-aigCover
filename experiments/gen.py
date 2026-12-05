"""Random AND2/INV subject trees for the scaling experiments.

  python3 gen.py tree N SEED [MAX_ARRIVAL] > file.txt

A tree has N nodes plus the AND2s that join leftover subtrees into one root.
"""
import random
import sys

from common import Circuit, write


def _build(n_nodes, rng, n_inputs):
    inputs = [f"i{k}" for k in range(n_inputs)]
    nodes, free = {}, []          # free: nodes nobody uses yet

    def operand():
        if free and rng.random() < 0.6:                  # grow an unused subtree
            return free.pop(rng.randrange(len(free)))
        return rng.choice(inputs)                        # primary input leaf

    for k in range(n_nodes):
        name = f"n{k}"
        if rng.random() < 0.45:
            nodes[name] = ("INV", (operand(),))
        else:
            nodes[name] = ("AND2", (operand(), operand()))
        free.append(name)
    while len(free) > 1:                                 # join everything into one root
        a, b = free.pop(), free.pop()
        name = f"n{len(nodes)}"
        nodes[name] = ("AND2", (a, b))
        free.append(name)
    return inputs, nodes, free[0]


def random_tree(n_nodes, seed, max_arrival=0):
    rng = random.Random(seed)
    inputs, nodes, root = _build(n_nodes, rng, max(3, n_nodes // 4))
    arrival = {pi: rng.randint(0, max_arrival) for pi in inputs} if max_arrival else {}
    return Circuit(inputs, nodes, [root], arrival)


if __name__ == "__main__":
    kind, n, seed = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
    extra = int(sys.argv[4]) if len(sys.argv) > 4 else 0
    c = random_tree(n, seed, extra)
    write(c, "/dev/stdout", f"random {kind} n={n} seed={seed} param={extra}")
