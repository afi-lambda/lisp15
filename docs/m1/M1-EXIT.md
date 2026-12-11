# M1 exit — objects, boot image, elementary operations

Version 2.0 (2026-12-11), 18-bit objects, supersedes version 1.0 (32-bit).

## Delivered

- `src/lisp15/objects.py`: the 18-bit encoding of M0-R2 — tag in 17:16, a 12-bit
  cons row index with the top four bits reserved, SYMBOL and FUNCTION sharing
  tag `10`, CHARACTER/SPECIAL/BOXED/reserved under tag `11` with a two-bit
  subtag. `check()` is the encoding test and `is_live()` the dereference test;
  they are deliberately separate.
- `src/lisp15/boot.py`: the 26-symbol image re-encoded, not redesigned — 119
  name characters, 207 rows of 36 bits, records without a length field, name
  entries carrying their own length, and `image_checksum()` over the decoded
  image.
- `src/lisp15/mem.py`, `src/lisp15/m1.py`: command-port FSM with per-command
  read enables, heap and stack allocation, symbol and name readout, ATOM,
  NULL, EQ, CHECK, and DEREF, which is the command that turns a well-formed
  pointer into a read and therefore the one that refuses a dangling one.
- `tests/`: 40 tests across four files, boot image frozen in
  `tests/test_golden.py`.

## Gates

Level 1–2 (the M1 gate in the test plan):

1. `pytest -q tests/test_m1.py::test_heap_05_first` — 1 passed, run first.
2. `pytest -q` — 40 passed.
3. `sh tools/gate_sim.sh` — Verilator 5.032 on the emitted Verilog: GATE SIM OK
   at 385 ns. Covers HP = 207, DEREF of the row at HP refused with no strobe,
   then the first CONS = 0x100CF with HP 208, row 207 through both READ_HEAP
   and DEREF, record 1 = 0x2001001, name 1 with its length, name 22 at full
   width, and the one-cycle read latency.
4. `PYTHONPATH=src python3 tools/synth_m1.py` — 14 DP16KD, 546 LUT4, 268 FF,
   1004 cells on LFE5U-25F.

Level 3 ("Memory initialization") stays an M10 gate, per test plan section 1.

## Where the 14 blocks come from

The declared shapes add up to 16 blocks at M1 sizes; the build maps 14, and the
reason matters. The heap contributes 8 (4096 rows of 36 bits), the stack 3
(512 frames of 90 bits), the symbol records 1, the names 2. The name store maps
to two blocks rather than four because no command writes it, so yosys sees a
constant memory and trims the columns that never change: the entries are 133
significant bits, not 144. The microcode region and the two buffers became
LUTRAM.

That is a content-dependent projection, exactly the hazard the M10 gate exists
for, and it is the same hazard the 32-bit build had. Nothing here proves the
packed image; the behavioural tests prove the builder, the gate simulation
proves the Verilog that yosys read, and only a readback on the programmed device
proves the EBR contents.

## Corrections carried over

Version 1.0's note about x1/x2/x4/x9/x18 widths still stands: x36 uses both
ports and x72 is not a single-EBR mode.

## Carried to later milestones

- M2: CDR(NIL) reads record 0 and returns its PLIST, because NIL is symbol 0.
- M3: interning "NIL" returns 0x20000, the symbol itself, not 0.
- M8: fixnum overflow promotes to a boxed 32-bit integer; today the class is
  reserved and every BOXED word is invalid.
