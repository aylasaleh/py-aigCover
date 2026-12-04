"""Draw a subject tree and its cover as SVG.

Usage (through run.py):  python3 run.py draw FILE MAPPING
FILE is the subject tree, MAPPING is the output of `run.py map` or `run.py delay`.
The SVG is written to standard output.
"""
import sys
from xml.sax.saxutils import escape

# one fixed colour per library cell, so every picture uses the same colours
CELL_COLOURS = {
    "INV":   "#4C78A8",
    "NAND2": "#F58518",
    "AND2":  "#54A24B",
    "NOR2":  "#E45756",
    "NAND3": "#72B7B2",
    "AOI21": "#B279A2",
    "OAI21": "#9D755D",
    "XNOR2": "#D4A72C",
    "XOR2":  "#FF7FA0",
}
UNCOVERED = "#9E9E9E"
INPUT_FILL = "#ECECEC"

# layout, in pixels
LEAF_GAP = 84       # horizontal distance between neighbouring leaves
LEVEL_GAP = 96      # vertical distance between tree levels
NODE_R = 26         # node circle radius
MARGIN = 40
TITLE_H = 70
LEGEND_W = 230


def read_tree(path):
    """Return (inputs, nodes, root); nodes maps name -> (gate, [children])."""
    inputs, nodes, root = [], {}, None
    with open(path) as f:
        for line in f:
            parts = line.split("#", 1)[0].split()
            if not parts:
                continue
            if parts[0] == ".inputs":
                inputs += parts[1:]
            elif parts[0] == ".node":
                name, gate, *children = parts[1:]
                nodes[name] = (gate, children)
            elif parts[0] == ".root":
                root = parts[1]
    return inputs, nodes, root


def read_mapping(path):
    """Return (area, delay, {node: pattern}) from a map or delay output."""
    area = delay = None
    patterns = {}
    with open(path) as f:
        for line in f:
            parts = line.split()
            if len(parts) != 2:
                continue
            if parts[0] == "AREA":
                area = parts[1]
            elif parts[0] == "DELAY":
                delay = parts[1]
            else:
                patterns[parts[1]] = parts[0]
    return area, delay, patterns


def cover_owner(nodes, root, patterns):
    """Map every node to the pattern root that covers it.

    In a tree cover, a node belongs to the nearest pattern root at or above it,
    so walking down from the root and switching owner at each pattern root is enough.
    """
    owner = {}
    stack = [(root, None)]
    while stack:
        name, current = stack.pop()
        if name not in nodes:
            continue                      # primary input
        if name in patterns:
            current = name
        owner[name] = current
        for child in nodes[name][1]:
            stack.append((child, current))
    return owner


def layout(nodes, root):
    """Place the tree with the root at the top.

    Returns (positions, leaves): positions maps node name -> (x, y);
    leaves is a list of (input name, x, y, parent) with one entry per use of a primary input.
    """
    pos, leaves = {}, []
    next_x = [0]

    def place(name, depth, parent):
        y = depth * LEVEL_GAP
        if name not in nodes:
            x = next_x[0] * LEAF_GAP
            next_x[0] += 1
            leaves.append((name, x, y, parent))
            return x
        xs = [place(child, depth + 1, name) for child in nodes[name][1]]
        x = sum(xs) / len(xs)
        pos[name] = (x, y)
        return x

    sys.setrecursionlimit(max(10000, 4 * len(nodes)))
    place(root, 0, None)
    return pos, leaves


def lighten(hex_colour, amount=0.75):
    r, g, b = (int(hex_colour[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (round(c + (255 - c) * amount) for c in (r, g, b))
    return f"#{r:02X}{g:02X}{b:02X}"


def text(x, y, s, size=12, anchor="middle", weight="normal", fill="#222", halo=False):
    extra = ' stroke="white" stroke-width="4" paint-order="stroke"' if halo else ""
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" text-anchor="{anchor}" '
            f'font-weight="{weight}" fill="{fill}"{extra}>{escape(s)}</text>')


def render(tree_path, mapping_path):
    inputs, nodes, root = read_tree(tree_path)
    area, delay, patterns = read_mapping(mapping_path)
    owner = cover_owner(nodes, root, patterns)
    pos, leaves = layout(nodes, root)

    def colour_of(name):
        o = owner.get(name)
        return CELL_COLOURS.get(patterns.get(o), UNCOVERED) if o else UNCOVERED

    # shift the tree into the drawing area
    ox, oy = MARGIN + NODE_R, MARGIN + TITLE_H + NODE_R
    tree_w = max([x for x, _ in pos.values()] + [x for _, x, _, _ in leaves] + [0])
    tree_h = max([y for _, y in pos.values()] + [y for _, _, y, _ in leaves] + [0])
    width = ox + tree_w + NODE_R + MARGIN + LEGEND_W
    used_cells = sorted(set(patterns.values()))
    legend_h = 40 + 26 * (len(used_cells) + 4)
    height = max(oy + tree_h + NODE_R + MARGIN, MARGIN + TITLE_H + legend_h + MARGIN)

    def P(x, y):
        return x + ox, y + oy

    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width:.0f}" height="{height:.0f}" '
           f'viewBox="0 0 {width:.0f} {height:.0f}" font-family="Helvetica, Arial, sans-serif">',
           f'<rect x="0" y="0" width="{width:.0f}" height="{height:.0f}" fill="white"/>']

    # title with the total area (and the root arrival in timing mode)
    title = f"Cover of {tree_path.split('/')[-1]}: total area {area if area is not None else '?'}"
    if delay is not None:
        title += f", root arrival {delay}"
    out.append(text(MARGIN, MARGIN + 6, title, size=20, anchor="start", weight="bold"))
    out.append(text(MARGIN, MARGIN + 30,
                    f"{len(patterns)} patterns over {len(nodes)} nodes; root {root} at the top",
                    size=13, anchor="start", fill="#555"))

    # edges: thick and coloured inside a pattern, thin and grey between patterns
    for name, (gate, children) in nodes.items():
        x1, y1 = P(*pos[name])
        for child in children:
            if child in nodes:
                x2, y2 = P(*pos[child])
                inside = owner.get(child) == owner.get(name) and owner.get(name) is not None
            else:
                continue                              # leaf edges drawn below
            if inside:
                out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                           f'stroke="{colour_of(name)}" stroke-width="7" stroke-linecap="round"/>')
            else:
                out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                           f'stroke="#888" stroke-width="1.5" stroke-dasharray="5 4"/>')
    for inp, x, y, parent in leaves:
        x1, y1 = P(*pos[parent])
        x2, y2 = P(x, y)
        out.append(f'<line x1="{x1:.1f}" y1="{y1:.1f}" x2="{x2:.1f}" y2="{y2:.1f}" '
                   f'stroke="#888" stroke-width="1.5" stroke-dasharray="5 4"/>')

    # primary inputs as leaves (one box per use, since an input may feed several leaves)
    for inp, x, y, parent in leaves:
        cx, cy = P(x, y)
        out.append(f'<rect x="{cx - 20:.1f}" y="{cy - 14:.1f}" width="40" height="28" rx="4" '
                   f'fill="{INPUT_FILL}" stroke="#666" stroke-width="1.2"/>')
        out.append(text(cx, cy + 4.5, inp, size=13, weight="bold"))

    # subject nodes: name and type, filled with the colour of their pattern
    for name, (gate, _) in nodes.items():
        cx, cy = P(*pos[name])
        c = colour_of(name)
        is_root = name in patterns
        out.append(f'<circle cx="{cx:.1f}" cy="{cy:.1f}" r="{NODE_R}" fill="{lighten(c)}" '
                   f'stroke="{c}" stroke-width="{3.5 if is_root else 2}"/>')
        out.append(text(cx, cy - 2, name, size=12, weight="bold"))
        out.append(text(cx, cy + 12, gate, size=10, fill="#444"))

    # pattern name at the node where each pattern is rooted
    for name, cell in patterns.items():
        if name not in pos:
            continue
        cx, cy = P(*pos[name])
        out.append(text(cx + NODE_R + 4, cy - NODE_R + 6, cell, size=14, anchor="start",
                        weight="bold", fill=CELL_COLOURS.get(cell, UNCOVERED), halo=True))

    # legend
    lx = ox + tree_w + NODE_R + MARGIN
    ly = MARGIN + TITLE_H
    out.append(f'<rect x="{lx - 12}" y="{ly - 22}" width="{LEGEND_W - 16}" height="{legend_h}" '
               f'rx="6" fill="#FAFAFA" stroke="#CCC"/>')
    out.append(text(lx, ly, "Legend", size=14, anchor="start", weight="bold"))
    row = ly + 26
    for cell in used_cells:
        c = CELL_COLOURS.get(cell, UNCOVERED)
        count = sum(1 for v in patterns.values() if v == cell)
        out.append(f'<circle cx="{lx + 9}" cy="{row - 4}" r="8" fill="{lighten(c)}" stroke="{c}" stroke-width="2"/>')
        out.append(text(lx + 26, row, f"{cell} pattern x{count}", size=12, anchor="start"))
        row += 26
    if any(o is None for o in owner.values()):
        out.append(f'<circle cx="{lx + 9}" cy="{row - 4}" r="8" fill="{lighten(UNCOVERED)}" stroke="{UNCOVERED}" stroke-width="2"/>')
        out.append(text(lx + 26, row, "not covered", size=12, anchor="start"))
        row += 26
    out.append(f'<line x1="{lx}" y1="{row - 4}" x2="{lx + 18}" y2="{row - 4}" stroke="#555" stroke-width="7" stroke-linecap="round"/>')
    out.append(text(lx + 26, row, "edge inside a pattern", size=12, anchor="start"))
    row += 26
    out.append(f'<line x1="{lx}" y1="{row - 4}" x2="{lx + 18}" y2="{row - 4}" stroke="#888" stroke-width="1.5" stroke-dasharray="5 4"/>')
    out.append(text(lx + 26, row, "edge between patterns", size=12, anchor="start"))
    row += 26
    out.append(f'<rect x="{lx - 1}" y="{row - 14}" width="20" height="16" rx="3" fill="{INPUT_FILL}" stroke="#666"/>')
    out.append(text(lx + 26, row, "primary input", size=12, anchor="start"))
    row += 26
    out.append(text(lx, row, "Bold ring and label: pattern root", size=11, anchor="start", fill="#555"))

    out.append("</svg>")
    return "\n".join(out)


def main(argv):
    if len(argv) != 2:
        sys.exit("usage: python3 run.py draw FILE MAPPING")
    print(render(argv[0], argv[1]))


if __name__ == "__main__":
    main(sys.argv[1:])
