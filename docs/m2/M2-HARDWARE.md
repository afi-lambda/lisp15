# M2 on the board — the serial channel and what the board answered

Version 1.0 (2026-12-16).

The M2 machine (CAR and CDR on the five-bit command port) runs on the Colorlight 5A-75B
and answers a framed serial protocol on the board's measured pins. This file describes
the channel, the gates, and the run.

It adds no new command to the machine: the seventeen machine codes (`0..17`) are driven
through a host frame, and the host reads back `err`, `done`, `hp`, `sp`, `obj` and `q`
from the reply.

## Pins

    port      FPGA pin   board net                        provenance
    clk       P6         25 MHz oscillator                documented on every revision
    uart_tx   P11        J19 DATA_LED-                   measured on this bench
    uart_rx   M13        J19 KEY+, pull-up               measured on this bench

`tools/colorlight_5a_75b.lpf` carries the three `LOCATE` lines and
`FREQUENCY NET "clk" 25.0 MHz`. The build driver (`tools/synth_board.py`) refuses a
constraint file that places no pin or omits a port, and nextpnr is never given
`--lpf-allow-unconstrained`: an unplaced pin is a build failure, not a warning.

On this bench the board is the `FTDI Dual RS232-HS` on hub `1-1` port 1: interface 0 is
JTAG (`/dev/ttyUSB0`, used only by `openFPGALoader`), interface 1 is the serial line
(`/dev/ttyUSB1`). The Tang Nano's `SIPEED USB Debugger` is a separate device on port 4;
its presence means `openFPGALoader` needs `--cable-index 1 -b colorlight --detect`
(idcode `0x41111043`, ECP5 LFE5U-25).

## Protocol (`src/lisp15/wire.py`)

Request, 21 bytes, host to board:

    off  len  field
    0    1    sync 0xA5
    1    1    command: 0..17 machine codes, 0xFE IDENT
    2    3    a, little-endian 18 bits
    5    3    b, little-endian 18 bits
    8    12   din, little-endian 90 bits
    20   1    sum of bytes 1..19, low 8 bits

Reply, 30 bytes, board to host, always the same length:

    off  len  field
    0    1    sync 0x5A
    1    1    status: 0 ok, 1 bad checksum, 2 unknown command
    2    1    err from the machine
    3    1    done from the machine
    4    2    hp, little-endian 13 bits
    6    2    sp, little-endian 10 bits
    8    3    obj, little-endian 18 bits
    11   18   q, little-endian 144 bits
    29   1    sum of bytes 1..28, low 8 bits

A refused frame (bad checksum, unknown command) executes nothing; its reply carries
status 1 or 2 and the machine's current state. `IDENT` is answered without touching the
machine and carries `0x1A2` in `obj` and `LISP15-M2-BOARD!` (little-endian, 128 bits) in
`q`, so a host can tell this build from an older one or from silence.

Both ends import `wire.py`: the RTL takes the constants, the host takes the builders and
parsers, and `tests/test_m2_board.py` asserts the RTL module uses the same wire module.

## RTL (`src/lisp15/uart.py`, `src/lisp15/board.py`)

- `UartRx` / `UartTx`: 8N1 at 115200, divisor 217 from 25 MHz. The receive pin goes
  through an `FFSynchronizer(init=1)` before anything samples it; the receiver arms on
  an idle observation; `data` is combinational on the strobe cycle.
- `M2Bench`: the M2 machine plus the protocol state machine (`WAIT_SYNC`, `PAYLOAD`,
  `DECIDE`, `WAIT_DONE`, `TX`), byte interface exposed, no UART.
- `M2Board`: `M2Bench` behind the two UARTs and the three pins. A power-on counter in a
  reset-less domain (`por`) holds a synchronous reset on the `sync` domain for 15
  cycles, so every register starts at its Amaranth `init` value (`hp` = 207, FSM in
  IDLE, `done` low) and the protocol starts in `WAIT_SYNC`. `SIM = True` leaves the clock
  nets to the simulator; the logic is the same.
- `EchoTop`: the wire proof — a byte received is a byte sent back, with no memory, no
  machine and no framing.

## Gates

Simulation (in `pytest`, 6 tests, `tests/test_m2_board.py`):

1. wire format round-trip and refusals, and the RTL/host constants agree;
2. echo probe, receive and transmit lines driven and decoded bit by bit (`0x00 0xFF
   0x55 0xA3`);
3. framed protocol on the byte bench: IDENT, CONS, READ_HEAP, dangling and live DEREF,
   READ_SYM, CAR, CDR, bad checksum, unknown command, refused CAR — all compared with
   the values the M2 RTL produces on the boot image;
4. `M2Board` through the real UARTs, bit by bit on both lines, IDENT answered and
   `hp == 207` after reset;
5. the hardware gate's plan/drift check and its refusals for an unnamed or mismatched
   bitstream; the byte bench passes the clean sequence and both controls;
6. the pin file places all three ports and a missing port is refused.

Independent Verilog simulation: `sh tools/gate_echo.sh` drives `build/m2_echo.v` bit by
bit under Verilator and prints `GATE ECHO OK` (5 bytes echoed). The same testbench also
runs against the yosys-mapped netlist.

Build (`python3 tools/synth_board.py --top board`):

    LFE5U-25F-6CABGA256, 25 MHz constraint met
    TRELLIS_COMB 1734 / 24288, TRELLIS_FF 624 / 24288, DP16KD 14 / 56
    post-route fmax 58.02 MHz on $glbnet$clk$TRELLIS_IO_IN
    bitstream build/m2_board.bit, sha256 b05c95261c2568499e4f7ba3f12bf05adc942258753be32d6023133d4b5559e2
    manifest build/m2_board.inputs.json (sources, pins, fmax, utilization, digests)

Hardware gate (`python3 tools/m2_hw.py --port /dev/ttyUSB1 --bitstream
build/m2_board.bit --json verdict.json`):

1. the bitstream's sha256 and the manifest's pin map are checked before the port opens;
2. IDENT must answer with `0x1A2` and the magic word;
3. the 16-command sequence (the frozen table in `m2_hw.py`, re-derived from the Amaranth
   simulation by `--plan` before any port opens) is compared on every reply field:
   reset state hp 207/sp 0, row 0 = `0x40004004E`, dangling DEREF refused with err 4 and
   `q` kept, CONS(NIL,NIL) = `0x100CF` with hp 208, row 207 = `0x800020000`, READ_SYM 1 =
   `0x2001001`, live DEREF, CAR/CDR = NIL, READ_NAME 1 and 22, CHECK = 1, ATOM = T,
   NULL = T, EQ identical = T, EQ distinct fixnums = NIL, CAR of NIL refused with err 4;
4. two negative controls: a frame with one flipped checksum byte answers status 1 and
   changes no machine field; an unknown command answers status 2 and changes nothing.

Run on the board on 2026-12-16, after `openFPGALoader -b colorlight --cable-index 1
--freq 100000 build/m2_board.bit`:

    board /dev/ttyUSB1: ok (19/19 checks)        (twice, each time after a re-flash; 2.5 s)

## What the run shows, and what it does not

Shown on the programmed device:

- the M2 machine executes every command class of the frozen sequence and returns the same
  values as the Amaranth simulation of the same RTL on the same boot image;
- the frame layer refuses a bad checksum and an unknown command without executing them;
- the values that can only come from the image embedded in the block RAM — heap row 0,
  symbol record 1, name 1 and name 22 — are read back through the machine. The image
  reached the EBR contents of this bitstream; this is a readback of the programmed
  device, not just a behavioural test of the builder.

Not shown, and not claimed:

- the test plan's Level 3 section still lists clock, interactive execution and resource
  use; this run covers the board's serial channel, reset state and the boot image
  readback of the M2 machine, not the M10 interactive terminal (reader, evaluator,
  printer);
- the bitstream is loaded into SRAM (volatile); the SPI flash is not written. A power
  cycle returns the board to the design in flash;
- `tools/m2_hw.py --plan` and `--sim` are the portable forms of the gate; the board run
  itself needs the bench and its three jumper wires (`P11 → adapter RX`,
  `M13 ← adapter TX`, `GND`).
