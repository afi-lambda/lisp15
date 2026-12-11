# What the figures must show

The RTL is authoritative for what M1 implements. The figures are derived from
it, which prevents drift, but derivation proves nothing about completeness: a
figure generated from the code cannot tell you a behaviour is missing from the
drawing, only that the drawing matches the code.

This file is the contract for that second question. Each obligation names what
must be visible, which figure carries it, and what independently checks it.
`tools/check_figure_contract.py` enforces the mechanical half; the rest is
checked by the tests named here.

## Obligations

| id | must be visible | figure | evidence |
|----|-----------------|--------|----------|
| O1 | command port signals and widths | architecture | every test drives it through the harness |
| O2 | region shapes and mapped EBR counts | architecture | `tools/synth_m1.py` output (heap 8, stack 3, names 2, syms 1, ucode and buffers in LUTRAM) |
| O3 | object encoding, encoding validity against liveness, and which words are legal | data formats, FSM error column | `test_obj_01_check_and_deref_are_different`, `test_obj_04_reserved_classes` |
| O4 | the cons row, car and cdr in two 18-bit banks | data formats | `test_cell_layout`, `test_heap_02_fields_initialised` |
| O5 | symbol record fields and T's record | data formats, boot image | `test_T_record_literal`, `test_obj_02_T_record` |
| O6 | name entry is 16 characters and owns the length | data formats | `test_name_store_full_width`, `test_name_store_packing` |
| O7 | frame is five 18-bit words | data formats | `test_stk_01_frame_round_trip` |
| O8 | states and transitions | FSM | `test_heap_05_first` (handshake), `tools/gate_sim.sh` (timing) |
| O9 | every opcode and its architectural effect | FSM command table | one fixture per command, listed by the checker |
| O10 | which error wins, and that a failure changes nothing | FSM error column and footer | `test_cons_rejects_invalid_operands`, `test_cons_issues_no_read_strobe`, `test_heap_04_exhaustion`, `test_stk_02_overflow` |
| O11 | boot image composition and size | boot image | `test_boot_counts`, `test_boot_matches_golden` |
| O12 | a read returns on the third clock edge, not before | FSM cycle trace | `tools/gate_sim.sh` latency check |

## Deliberately not drawn

- internal read and write enables per command, except where they are the point
  (the two strobe fixtures);
- the address slice expressions (`a_r[:12]`, `a_r[:9]`, `a_r[:8]`) beyond the
  fact that each region has its own index width;
- the mux structure of `q` and the shape of the validity switch;
- RAM inference idioms and register placement. These are implementation
  choices a rewrite may legitimately change.

## Known gaps

`tools/check_figure_contract.py` lists three commands with no fixture: NOP,
READ_RBUF and READ_PBUF. They are accepted, with the reason recorded in the
checker, and they are the only ones allowed to stay uncovered: anything else
makes the check fail.

## Using it

    .venv/bin/python tools/synth_m1.py          # the FSM figure reads build/m1.v
    .venv/bin/python tools/render_diagrams.py
    .venv/bin/python tools/render_fsm.py
    .venv/bin/python tools/render_test_storyboard.py
    .venv/bin/python tools/check_figure_contract.py

The last command exits non-zero if a command or error code is not drawn, or if
a command has no fixture and no recorded reason.
