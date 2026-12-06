# AI usage

Tool: Claude (Anthropic), used through Claude Code in the Claude desktop app.
This file lists every session in which I used it for this project, what I asked for, and what it changed.

## Sessions

### Nov 26: example inputs

- Asked for example subject-tree inputs in the handout's format, to try my parser on.
- No project files were changed.

### Nov 26: first version of `run.py`

- Explanations:
  - how to read a file's first line and then the rest in a loop;
  - how to traverse the parsed node list;
  - how to run `grade.py`;
- Claude edited `run.py` on request:
  - fixed syntax errors and printing errors;
  - added the `argparse` command line (`map` / `delay`);
  - rewrote the library as nested tuples (`("INV", ("AND2", "a", "b"))`);
- Claude wrote a version of input mappings in `equiv_logic`. I asked it to undo that so I could write the mappings myself, and it reverted the change.

### Dec 4: `draw` and the timing mode

- Support code: Claude wrote `draw.py` and the few lines in `run.py`'s `main()` that hand `draw FILE MAPPING` to it.
- Explanations:
  - what was missing for full coverage;
  - what "the alphabetically smaller signature" means;
  - which AND2 inputs can be swapped;
  - area recovery in delay mode.
- Claude proposed code in the chat for these ideas. It did not edit `run.py` in this session.
- I wrote and committed:
  - signatures;
  - table entries indexed by arrival time;
  - area recovery.


### Dec 5: matching and the alternatives study

- Explanations:
  - how `equiv_logic` tells different bindings apart;
- Research: Claude suggested published approaches and alternatives to try.
- Claude wrote `experiments/` (support code):
  - `common.py`, the parser and checks for the experiments;
  - `gen.py`, the random tree generator;
  - `mappers.py`, the alternative mappers;
  - `bench.py`;
  - `README.md`.

### Dec 5–6: report, alternatives, slides

- Explanations:
  - what was still missing against the handout;
  - what each file in `experiments/` does;
  - the papers: DAGON (Keutzer 1987), Rudell's thesis (1989), and Chaudhary & Pedram (1992) on area under delay constraints;
  - Pareto pruning and the area–delay curve;
- Code review of `run.py`, with no changes made. Claude pointed out:
  - the parser does not strip a `#` comment after tokens;
  - a second `.inputs` line replaces the first;
  - `map` mode builds the whole timing table;
  - pattern lists are copied into every table entry.
- Support code in `experiments/`:
  - wrote `report.py`, which produces Report items 1–4;
  - wrote `alt.py`, which runs greedy or Pareto as its own process;
  - rewrote `bench.py` so both alternatives are timed against `python3 run.py`;
  - removed the DAG experiment;
  - checked that the generated trees parse with `run.py`;
  - re-ran the results;
  - deleted leftover scratch files.
- Deleted my own extra test cases (`tests/mine/`) at my request.
- Slides:
  - built the first decks;
  - converted them to PowerPoint;
  - restyled them in black and white Times New Roman, keeping the figures in colour;
  - rewrote titles and wording to follow the slide-outline guidelines;
  - added diagrams: the nine pattern trees drawn with `run.py draw`, the two NAND3 matches, and `late.txt` covered with only INV/AND2 against `run.py map`;
  - wrote pseudocode for `equiv_logic`;
  - exported `slides.pdf` and `presentation.pdf` from my PowerPoint files;
  - removed leftover placeholders.
- I edited the final PowerPoint files myself.
