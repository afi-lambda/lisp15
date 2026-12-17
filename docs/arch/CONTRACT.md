# What the figures must show

The RTL is authoritative for what M1 implements. The figures are derived from
it, which prevents drift, but derivation proves nothing about completeness: a
figure generated from the code cannot tell you a behaviour is missing from the
drawing, only that the drawing matches the code.

The set is a sequence of nine, not an inventory of nine. The first seven
teach M1, which is built and on a board; the eighth documents M2, implemented in
simulation and run on a board in a recorded smoke test; the ninth documents M3, which is
implemented in simulation and synthesis with no board build. Each owns one coordinate
system or one moment, and the reader walks them in order:

- **floorplan** — one scale for every region: rows vertical, bits horizontal,
  filled to occupancy, so proportion, sparsity and the cost on the part are one
  picture instead of three lists;
- **wordplane** — the whole domain of 2^18 object words, coloured by verdict.
  CHECK and DEREF are regions of a plane, not a list of cases, and the one word
  that changes when the heap top moves is visible;
- **boot image** — the 207 rows decoded: 26 owned blocks under one bump
  pointer, the 26 links that travel, and one symbol expanded from its name entry
  through its record and its PLIST to the shared name list;
- **commands** — all sixteen codes at once, each cell measured: which region it
  strobes, what it captures, what it can raise;
- **legality** — the appendix to the plane: sixteen witness words in rows you
  can quote;
- **M2 dispatch** — the operand space of M2, every class of 18-bit word and what
  each of the two new commands does with it, marked as a specification rather than
  an observation;
-  **traces** — a successful and a refused command on the same clock ruler,
  because "what did the refusal leave untouched" is invisible in a state graph;
M3 symbols — the intern fixture's record, PNAME pair and name entry, the
alternating property list after an insert, the one-row replacement, and the
guard/priority rules, drawn from the M3 fixture table with the simulation,
synthesis and recorded board result (22/22, `docs/m3/M3-HARDWARE.md`).

Documentation that used to be a picture is text: the command table, rendered by
`tools/check_figure_contract.py`, the boot image contents in `docs/m1/M1-EXIT.md`,
and the port list, which is now a row of the floor plan rather than a box.

## Obligations

| id | must be visible | where | evidence |
|----|-----------------|-------|----------|
| O1 | command port signals and widths | floorplan, drawn to the bit scale | `figures_model.regions` reads every width and depth from the machine; the field boundaries are stated and then asserted against the packers on every boot row |
| O2 | region shapes and mapped block RAM counts | floorplan | `figures_model.measured_blocks` parses `build/m1_netlist.v` (heap 8, stack 3, names 2, syms 1; ucode and buffers use no DP16KD, which is a count and not a claim about how they are implemented) |
| O3 | object encoding, and that validity is not liveness | wordplane, legality | `test_obj_01_check_and_deref_are_different`, `test_obj_04_reserved_classes`, `test_figures.py::test_plane_rule_is_the_rtl_rule` |
| O4 | the cons row, car and cdr in two 18-bit halves, car low | floorplan field ruler | `test_cell_layout`, and `figures_model.fields` checks `make_cell` |
| O5 | symbol record fields, index low | floorplan field ruler | `test_T_record_literal`, `figures_model.fields` decodes every boot record |
| O6 | name entry is 16 characters and owns the length | floorplan field ruler | `test_name_store_full_width`, `test_name_store_packing`, `figures_model.fields` decodes every name |
| O7 | frame is five 18-bit words | floorplan field ruler | `test_stk_01_frame_round_trip` |
| O8 | the three clocks: latch, execute, capture, and why a read needs the third | command panel, traces | `test_heap_05_first`, `test_figures.py::test_command_panel_claims`, `tools/gate_sim.sh` |
| O9 | every opcode and its architectural effect | command atlas, command table (text) | a fixture per command or a written gap, listed by the checker; `test_figures.py::test_command_sweep_claims`, `test_figures.py::test_the_command_table_is_the_machines_behaviour` |
| O10 | which error wins, and that a refusal changes no result and moves no pointer | command panel, traces, command table | `test_cons_rejects_invalid_operands`, `test_cons_issues_no_read_strobe`, `test_heap_04_exhaustion`, `test_stk_02_overflow`; a refusal is not a silent clock - an empty POP raises `STACK_EMPTY`, leaves `q` and `sp` alone, and still asserts `stack.r_en` at address 511, the low nine bits of `sp-1` wrapping |
| O11 | boot image composition and size, and how a symbol reaches its name | boot image panel, `M1-EXIT.md`, floorplan occupancy | `test_boot_counts`, `test_boot_matches_golden`, `figures_model.boot_rows`, `test_figures.py::test_boot_image_claims` |
| O13 | what M2 adds, class by class, and that it ran in simulation and in a recorded board smoke test | M2 dispatch, `docs/m2/M2-SPEC.md`, `docs/m2/M2-HARDWARE.md` | `tools/m2_spec.py --check`, `tools/m2_run.py` over the fixture table, `tests/test_m2_spec.py`, `tests/test_m2_board.py`, `tools/m2_hw.py` (recorded run retained in `docs/m2/`) |
| O12 | which words are objects, and which of those may be dereferenced | wordplane (whole domain), legality (witnesses) | `test_obj_01_check_and_deref_are_different`, `figures_model.plane_claims`, `test_figures.py::test_plane_rule_is_the_rtl_rule` |
| O14 | what M3 adds: intern and PNAME/property rows, insert versus replace, guards and status | M3 symbols, `docs/m3/M3-SPEC.md`, `docs/m3/M3-FIXTURES.md`, `docs/m3/M3-HARDWARE.md` | `tools/m3_spec.py --check`, `tools/m3_fixtures.py --check`, `tests/test_m3.py`, `tests/test_m3_board.py`, `tests/test_figures.py::test_m3_panel_prints_its_claims`, `tools/gate_m3_sim.sh`, `tools/m3_hw.py` (recorded run retained in `docs/m3/`) |

## Deliberately not drawn

- the state graph: three states with no branches are described in one sentence
  in `docs/m1/READING-M1.md` and shown implicitly by the edge ruler;
- internal read and write enables per command, except where they are the point;
- the address slice expressions beyond the fact that each region has its own
  index width;
- the mux structure of `q` and the shape of the validity switch;
- RAM inference idioms and register placement. These are implementation
  choices a rewrite may legitimately change;
- a poster. The word plane composed over the floor plan was considered and is
  not needed while the two are read in order.

## What the sequence is not

It is not a specification and not a rewrite source. A drawing here states what
exists and which words are legal; it does not state the guard expressions, the
error priority, or why a region was shaped the way it was. Those stay in the
module, in the command table and in the tests.

## Known gaps

`tools/check_figure_contract.py` lists three commands with no fixture: NOP,
READ_RBUF and READ_PBUF. They are accepted, with the reason recorded in the
checker, and they are the only ones allowed to stay uncovered: anything else
makes the check fail.

## Using it

    .venv/bin/python tools/synth_m1.py            # the netlist the plan reads
    .venv/bin/python tools/render_floorplan.py    # asserts shapes, fills, blocks
    .venv/bin/python tools/render_wordplane.py    # asserts all 262144 verdicts
    .venv/bin/python tools/render_bootimage.py    # decodes the image first
    .venv/bin/python tools/render_command.py      # simulates before drawing
    .venv/bin/python tools/render_atlas.py        # sweeps all sixteen codes
    .venv/bin/python tools/render_legality.py     # the same rows, as a table
    .venv/bin/python tools/render_traces.py       # simulates before drawing
    .venv/bin/python tools/render_m2.py           # specification, not observation
    .venv/bin/python tools/check_figure_contract.py

The last command exits non-zero if a command has no row in the table, no
fixture, or no recorded reason, or if a figure is missing or not well-formed
XML.
