"""Run one alternative mapper on a file, as its own process, like run.py.

  python3 alt.py greedy FILE    prints AREA and DELAY of the greedy cover
  python3 alt.py pareto FILE    prints DELAY, AREA and ENTRIES (table entries kept) of timing_pareto

bench.py times these against `python3 run.py map|delay FILE`, so both sides
include the same Python start-up and file parsing.
"""
import sys

from common import cover_area, cover_delay, parse
from mappers import greedy, timing_pareto


def main():
    kind, path = sys.argv[1], sys.argv[2]
    c = parse(path)
    if kind == "greedy":
        cover = greedy(c)
        print(f"AREA {cover_area(cover)}")
        print(f"DELAY {cover_delay(c, cover)}")
    elif kind == "pareto":
        stats = {}
        cover = timing_pareto(c, stats=stats)
        print(f"DELAY {cover_delay(c, cover)}")
        print(f"AREA {cover_area(cover)}")
        print(f"ENTRIES {stats['entries']}")
    else:
        sys.exit(f"unknown mapper {kind!r}: use greedy or pareto")


if __name__ == "__main__":
    main()
