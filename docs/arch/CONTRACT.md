# What the figures must show

The RTL is authoritative for what M1 implements. The figures are derived from
it, which prevents drift, but derivation proves nothing about completeness: a
figure generated from the code cannot tell you a behaviour is missing from the
drawing, only that the drawing matches the code.

The figure set was cut back after a review asked what a picture can show that a
300-line module cannot. Four figures remain, and each answers a question the
code makes hard:

- **architecture** — what exists, at what width, and what it costs on the part;
- **data formats** — one shared bit ruler, so tag, payload and packed rows can
  be compared instead of read off slices;
- **legality** — one row per kind of word, CHECK against DEREF at two heap
  tops, because the two rules only separate when the same word is asked twice;
- **traces** — a successful and a refused command on the same clock ruler,
  because "what did the refusal leave untouched" is invisible in a state graph.

Documentation that used to be a picture is now text: the command table below,
rendered by `tools/check_figure_contract.py`, and the boot image contents in
`docs/m1/M1-EXIT.md`.

## Obligations

| id | must be visible | where | evidence |
|----|-----------------|-------|----------|
| O1 | command port signals and widths | architecture | every test drives it through the harness |
| O2 | region shapes and mapped EBR counts | architecture | `tools/synth_m1.py` output (heap 8, stack 3, names 2, syms 1, ucode and buffers in LUTRAM) |
| O3 | object encoding, and that validity is not liveness | data formats, legality | `test_obj_01_check_and_deref_are_different`, `test_obj_04_reserved_classes` |
| O4 | the cons row, car and cdr in two 18-bit banks | data formats | `test_cell_layout`, `test_heap_02_fields_initialised` |
| O5 | symbol record fields and T's record | data formats | `test_T_record_literal`, `test_obj_02_T_record` |
| O6 | name entry is 16 characters and owns the length | data formats | `test_name_store_full_width`, `test_name_store_packing` |
| O7 | frame is five 18-bit words | data formats | `test_stk_01_frame_round_trip` |
| O8 | the three clocks: latch, execute, capture | traces | `test_heap_05_first`, `tools/gate_sim.sh` |
| O9 | every opcode and its architectural effect | command table (text) | one fixture per command, listed by the checker |
| O10 | which error wins, and that a failure changes nothing | traces, command table | `test_cons_rejects_invalid_operands`, `test_cons_issues_no_read_strobe`, `test_heap_04_exhaustion`, `test_stk_02_overflow` |
| O11 | boot image composition and size | `M1-EXIT.md`, `test_golden` | `test_boot_counts`, `test_boot_matches_golden` |
| O12 | which words are objects, and which of those may be dereferenced | legality table | `test_obj_01_check_and_deref_are_different`, legality's own assertions |

## Deliberately not drawn

- the state graph: three states with no branches are described in one sentence
  in `docs/m1/READING-M1.md` and shown implicitly by the edge ruler;
- internal read and write enables per command, except where they are the point;
- the address slice expressions beyond the fact that each region has its own
  index width;
- the mux structure of `q` and the shape of the validity switch;
- RAM inference idioms and register placement. These are implementation
  choices a rewrite may legitimately change.

## Known gaps

`tools/check_figure_contract.py` lists three commands with no fixture: NOP,
READ_RBUF and READ_PBUF. They are accepted, with the reason recorded in the
checker, and they are the only ones allowed to stay uncovered: anything else
makes the check fail.

## Using it

    .venv/bin/python tools/synth_m1.py            # the architecture counts
    .venv/bin/python tools/render_diagrams.py
    .venv/bin/python tools/render_legality.py     # asserts before drawing
    .venv/bin/python tools/render_traces.py       # simulates before drawing
    .venv/bin/python tools/check_figure_contract.py

The last command exits non-zero if a command has no row in the table, no
fixture, or no recorded reason, or if a figure is missing or not well-formed
XML.
