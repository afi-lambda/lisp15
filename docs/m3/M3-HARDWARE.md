# M3 on the board — M3 commands over the framed serial channel

Version 1.0 (2026-12-17).

The M3 machine (symbols, properties, APVAL; command codes 18..22) runs on the
Colorlight 5A-75B over the same measured serial pins and framing as M2. This file
records the board top, the build and the run whose manifest and verdict are
retained beside it: `docs/m3/m3-board-manifest.json` and
`docs/m3/m3-board-verdict.json`.

M2 board support is untouched: `src/lisp15/board.py` (`M2Board`/`M2Bench`),
`src/lisp15/wire.py` and `tools/m2_hw.py` are not modified. The M3 board lives in
the new module `src/lisp15/m3_board.py` (`M3Board`, `M3Bench`, `M3ByteTop`), built
by `tools/synth_m3_board.py` through the existing staged `synth_board.build` flow.

## Pins and clock

Same three measured pins and LPF as M2:

    port      FPGA pin   board net
    clk       P6         25 MHz oscillator
    uart_tx   P11        J19 DATA_LED-
    uart_rx   M13        J19 KEY+, pull-up

`tools/colorlight_5a_75b.lpf` supplies the three `LOCATE` lines and the 25 MHz
clock constraint; nextpnr is never given `--lpf-allow-unconstrained`.

## Protocol

The request frame is 21 bytes (sync 0xA5, command, a, b, din, checksum) and the
reply is 30 bytes (sync 0x5A, status, err, done, hp, sp, obj, q, checksum), exactly
as in `docs/m2/M2-HARDWARE.md`.  M3 differences:

- Accepted command byte range is `0..22` on the five-bit machine port; codes
  `23..31` and wire values above 22 answer status `BAD_CMD` (2) without touching
  the machine.  Codes 18..22 are `INTERN`, `PROPERTY_GET`, `PROPERTY_PUT`,
  `APVAL_GET`, `APVAL_SET`.
- IDENT (0xFE) answers with `obj = 0x1A3` and
  `q = int.from_bytes(b"LISP15-M3-BOARD!", "little")`; this distinguishes an M3
  board from the M2 board's `0x1A2`/`LISP15-M2-BOARD!` identity.
- The stop-and-wait channel, ignored padding bits, refused-frame snapshot
  semantics and partial-frame behaviour are the same as M2.

## Build

    PYTHONPATH=src .venv/bin/python tools/synth_m3_board.py

Result (`build/m3_board.inputs.json`, copied to `docs/m3/m3-board-manifest.json`):

    top lisp15.m3_board:M3Board, seed 1, LFE5U-25F CABGA256, 25 MHz constraint
    TRELLIS_COMB 3598 / 24288, TRELLIS_FF 1234 / 24288, DP16KD 16 / 56, IO 3 / 197
    post-route estimate 50.296749 MHz on $glbnet$clk$TRELLIS_IO_IN
    bitstream build/m3_board.bit sha256 f4ca307566135759e2cf2354fc912e82ab71520ece64b658adbfe7660e63d318
    manifest  sha256 4f329137122e0dc162af5216d35fc00671b6fdf551b1775731ce2f79ab9e09c8

The 50.30 MHz figure is nextpnr's post-route estimate for this build, not a
measured maximum board clock.

## Gate and recorded run

    PYTHONPATH=src .venv/bin/python tools/m3_hw.py --plan
    PYTHONPATH=src .venv/bin/python tools/m3_hw.py --sim
    PYTHONPATH=src .venv/bin/python tools/m3_hw.py \
        --port /dev/serial/by-id/usb-FTDI_Dual_RS232-HS-if01-port0 \
        --bitstream build/m3_board.bit --program \
        --json build/m3_hardware_verdict.json

`--plan` re-derives the frozen rows from the M3 RTL (`tools/m3_run.py`) and refuses
drift.  `--sim` sends the same frames through `M3ByteTop` (byte-level, no UART).
Board mode verifies the bitstream against its manifest (sha256, top `M3Board`, the
three pins, one timed 25 MHz clock met), programs a private copy of the exact hashed
bytes with `openFPGALoader -b colorlight --cable-index 1 --freq 100000`, then opens
the serial port and runs the frame exchange.

The sequence is IDENT, then 18 commands: READ_HEAP 0; CONS(7, NIL) at row 207; CAR
and CDR of that row; CDR(NIL); READ_SYM 1; READ_NAME 1; INTERN "M3" miss and hit;
PROPERTY_GET of absent CAR; PROPERTY_PUT insert CAR=7; PROPERTY_GET present;
APVAL_GET NIL (present NIL, 0x60000); APVAL_GET absent on symbol 26; APVAL_SET
insert 9; APVAL_GET present; READ_NAME 26; READ_HEAP 207.  Two controls follow: a
CONS frame with a corrupt checksum must answer status 1 and leave the idle snapshot
unchanged, and a frame for wire command 0x21 (whose low five bits alias CONS) must
answer status 2 and change nothing.  A final READ_HEAP 207 checks that the channel
still answers and that the observed row and heap pointer are unchanged; it does not
prove that no delayed side effect occurred elsewhere.  Each reply is compared as a
whole (status, err, done, hp, sp, obj, q).

Recorded result (2026-12-17, `/dev/serial/by-id/usb-FTDI_Dual_RS232-HS-if01-port0`):

    board: ok (22/22 checks), 52.86 s
    programming: openFPGALoader Done, returncode 0, artifact sha256 above
    verdict: docs/m3/m3-board-verdict.json

The run covers the legacy M2 commands exercised above, all five M3 commands, identity,
two refused-frame controls and a post-control observation.  It does not claim a
measured maximum board clock, exhaustive error-path coverage, full 512-symbol
capacity on hardware, or a warm-reset feature (M3-08 is unchanged).
