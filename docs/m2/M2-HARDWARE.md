# M2 on the board — the serial channel and the recorded smoke test

Version 1.1 (2026-12-16).

The M2 machine (CAR and CDR on the five-bit command port) runs on the Colorlight 5A-75B
and answers a framed serial protocol on the board's measured pins. This file describes
the channel, the gates, and the run whose manifest and verdict are retained beside it:
`docs/m2/m2-board-manifest.json` and `docs/m2/m2-board-verdict.json`.

It adds no new command to the machine: the eighteen machine codes (`0..17`) are driven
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
(idcode `0x41111043`, ECP5 LFE5U-25), and `--freq 100000` is the JTAG clock that loads
reliably here. The UART is carried by three jumper wires (`P11 → adapter RX`,
`M13 ← adapter TX`, `GND`); `tools/gate_echo.sh` is how to tell the wire from the design
before blaming the core.

## Protocol (`src/lisp15/wire.py`)

Request, 21 bytes, host to board:

    off  len  field
    0    1    sync 0xA5
    1    1    command: 0..17 machine codes, 0xFE IDENT
    2    3    a, little-endian 18 bits in a 24-bit slot
    5    3    b, little-endian 18 bits in a 24-bit slot
    8    12   din, little-endian 90 bits in a 96-bit slot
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

The high bits of each request slot above the machine's width are ignored padding: the
builder refuses a value that does not fit its field, the parser returns the full slot
values, and the RTL truncates them.

A refused frame (bad checksum, unknown command) executes nothing; its reply carries
status 1 or 2 and the machine's idle state. `IDENT` is answered without touching the
machine and carries `0x1A2` in `obj` and `LISP15-M2-BOARD!` (little-endian, 128 bits) in
`q`, so a host can tell an answering board from silence — it names the protocol, not the
build or its sha256.

The channel is a stop-and-wait bench protocol, not a queue: the host sends one frame and
reads the 30-byte reply before sending the next. A byte that arrives while the protocol is
executing or transmitting a reply is not queued; the protocol stops ignoring input when
the last reply byte is handed to the transmitter, not when its stop bit has finished on
the pin, which is why the host waits for the whole reply. A partial request leaves it in `PAYLOAD`
with no timeout; the sync byte is recognised only where a request starts (it is legal
payload), so loss of framing needs a reconfiguration or reset before retrying.

## RTL (`src/lisp15/uart.py`, `src/lisp15/board.py`)

- `UartRx` / `UartTx`: 8N1 at 115200, divisor 217 from 25 MHz. The receive pin goes
  through an `FFSynchronizer(init=1)` before anything samples it; the receiver arms on
  an idle observation; a byte is accepted only when its stop bit is sampled high (a low
  stop bit is a framing error and drops the byte); `data` is combinational on the strobe
  cycle.
- `M2Bench`: the M2 machine plus the protocol state machine (`WAIT_SYNC`, `PAYLOAD`,
  `DECIDE`, `WAIT_DONE`, `TX`), byte interface exposed, no UART.
- `M2Board`: `M2Bench` behind the two UARTs and the three pins. A power-on counter in a
  reset-less `por` domain holds the resettable `sync` registers in synchronous reset for
  the first 15 rising edges (`power_on_cycles - 1`; the `por` counter itself is not
  reset), so the machine's registers start at their Amaranth `init` values (`hp` = 207,
  FSM in IDLE, `done` low) and the protocol starts in `WAIT_SYNC`. `SIM = True` leaves
  the clock nets to the simulator; the logic is the same.
- `M2ByteTop`: `M2Bench` as top-level byte ports, for byte-level simulation.
- `EchoBench` / `EchoTop`: the wire proof — one byte in flight, a byte received is a byte
  sent back, with no memory, no machine and no framing. A byte arriving on the same edge
  the pending byte leaves is kept (the transmitter sees the old byte, the new one stays
  pending); a byte arriving while a pending byte cannot leave sets `overrun`.

## Gates

Simulation (in `pytest`, 8 tests, `tests/test_m2_board.py`):

1. the wire format against literal request/reply byte vectors, refusals (sync, length,
   checksum, oversized field), and the RTL/host constants agree;
2. the echo probe, both lines driven and decoded bit by bit (`0x00 0xFF 0x55 0xA3`); a
   low stop bit produces no reply and the next valid byte is still echoed;
3. `EchoBench` directed: simultaneous dequeue/enqueue loses neither byte, and a byte
   arriving while one cannot leave sets `overrun` without replacing it;
4. the protocol on the byte bench: transmitter backpressure (ready 1 cycle in 3) still
   yields complete replies; IDENT, a corrupt frame and an unknown command `0x21` (low
   five bits = CONS) assert neither the machine's `start` nor a region strobe; a padding
   bit in a slot is ignored; a partial request leaves the state in `PAYLOAD` and a
   following sync byte is consumed as payload;
5. `M2Board` through the real UARTs: `reset_active` is high before the first edge and
   after edges 1..14 and low after edge 15; after release a bit-banged READ_SYM 1 answers
   status 0, err 0, done 1, hp 207, sp 0, obj 0, q `0x2001001`, every decoded byte with a
   high stop bit;
6. the gate's `--plan`/idle-snapshot drift, exact-length judgment (empty, missing,
   extra, checksum-valid wrong field all fail), IDENT preflight (a bad or absent IDENT
   sends no command), a short reply stops the transcript, `check_bitstream`'s refusals
   (missing manifest, wrong sha, wrong top, wrong pin map, wrong clock), and the byte
   bench passes the whole 24-check gate;
7. the pin file places the three ports, `check_timing` refuses zero/two clocks, a
   non-clk clock and a bad constraint, and a failed rebuild over an existing manifest
   publishes no manifest and leaves no staging directory;
8. the stop-and-wait property: with the transmitter blocked during a reply, a complete
   second request (CONS) is ignored; releasing the transmitter sends exactly the first
   reply and `hp` stays 207.

Independent Verilog simulation: `sh tools/gate_echo.sh` drives the Amaranth-emitted
`build/m2_echo.v` bit by bit under Verilator and requires the exact line `GATE ECHO OK`
plus five `ok:` lines, with the testbench's own exit status preserved; a wrong byte, a
low stop bit or no reply at all is fatal (`$fatal(1)`, with a watchdog on the reply start
edge). This tests the simulated pins, not jumper continuity: the loaded `EchoTop` on the
board is the bench wiring probe. `--selftest` builds two mutants of the emitted Verilog
(receiver tied idle; inverted transmit bit), requires each substitution to change the
source and each mutant to compile, and requires the simulator to exit non-zero with its
own diagnostic (`FAIL: no reply start bit` / `FAIL: sent … got …`);
`GATE ECHO SELFTEST OK`.

Build (`python3 tools/synth_board.py --top board`), manifest retained at
`docs/m2/m2-board-manifest.json`:

    LFE5U-25F-6CABGA256, 25 MHz constraint, seed 1, heap placer, router2
    yosys 0.52, nextpnr-ecp5 0.7-1+b3, ecppack 1.4-2+b5
    TRELLIS_COMB 1700 / 24288, TRELLIS_FF 624 / 24288, DP16KD 14 / 56
    post-route estimate 57.80 MHz on $glbnet$clk$TRELLIS_IO_IN (25 MHz constraint met)
    bitstream build/m2_board.bit, sha256 c290a7d1269f84bae6a5af2b2320f36771dfb8bdab73cac11f354e6117be2995

The build is staged: inputs are resolved and checked first, the previous manifest is
removed when the build starts (a failed rebuild leaves no record), outputs move into
`build/` and the manifest is written last by rename. The manifest records the top, pin
map, seed, tool versions, placer/router arguments, fmax, utilization and the sha256 of
every source and artifact. `57.80 MHz` is nextpnr's post-route estimate for this build,
not a measured maximum board clock.

## The recorded run (`docs/m2/m2-board-verdict.json`)

Command:

    python3 tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit \
        --program --json build/m2_hardware_verdict.json

The gate first checks the file against its manifest (sha256 c290a7d1…, top
`lisp15.board:M2Board`, pins `{clk: P6, uart_tx: P11, uart_rx: M13}`, exactly one timed
clock whose routed name is the supported board clock, constrained at 25 MHz with a
finite achieved frequency that meets it) — local consistency between the file and its
build record, not an attestation of the device. It then writes the exact hashed bytes
to a private copy (`build/.verified-m2_board.bit`), runs `openFPGALoader -b colorlight
--cable-index 1 --freq 100000 build/.verified-m2_board.bit`, requires exit 0 and a
`Done` line, removes the copy, and only then opens the port. The verdict records the
original artifact path and its digest beside the loader's own invocation, so a rebuild
between hashing and programming cannot substitute another bitstream, one bench run
records programming and the serial verdict together, and a failed programming run leaves
the port unopened.

    board /dev/ttyUSB1: ok (24/24 checks), 52.2 s (programming at 100 kHz ~49.7 s,
    serial exchange phase ~2.5 s; both are host wall-clock, not core latency)

The retained verdict is copied from `build/m2_hardware_verdict.json` without rewriting
paths: its `program` block names the original artifact (`build/m2_board.bit`), its
sha256, the private loader copy (`build/.verified-m2_board.bit`, removed after the run),
the loader command actually executed and its exit status.

The 24 checks: IDENT; 20 commands; two negative controls; one follow-up observation.
IDENT names the protocol implementation, not the build or its sha256.

- 20 commands, from the reset state: READ_HEAP 0 (`q = 0x40004004E`, hp 207, sp 0);
  dangling DEREF refused (err 4, `q` kept); CONS(7, NIL) (`obj = 0x100CF`, hp 208);
  READ_HEAP 207 (`q = 0x800000007`); CAR → 7; CDR → NIL; CDR(NIL) → `0x10003` (the
  symbol path); READ_SYM 1 → `0x2001001`; live DEREF; READ_NAME 1 and 22; CHECK → 1;
  ATOM → T; NULL → T; EQ identical → T; EQ distinct fixnums → NIL; PUSH with a non-zero
  pattern in the 90-bit `din` field (`0x123456789ABCDEF0123`, 73 significant bits; the
  upper 17 bits are not shown to survive transport) (sp 1); READ_STACK 0 → that frame;
  NOP (preserves `q`); CAR of an atom refused (err 4, `q` keeps the non-NIL frame).
  Distinct codes exercised: `0, 1, 2, 3, 4, 5, 7, 11, 12, 13, 14, 15, 16, 17` (14 of
  the 18 codes). Not exercised on the board: POP (6), READ_UCODE (8), READ_RBUF (9),
  READ_PBUF (10).
- Controls: a CONS frame with valid operands and one flipped checksum byte answers
  status 1; an unknown wire command `0x21` (low five bits alias CONS) with valid
  operands answers status 2. Both replies must match the full idle snapshot (err 4,
  done 0, hp 208, sp 1, obj `0x100CF`, `q` = the 90-bit frame); then a valid READ_HEAP
  207 shows no observed allocation and no change to heap row 207 (`q = 0x800000007`,
  hp 208). The direct evidence that IDENT and the refused frames execute nothing is the
  byte-bench check that neither `start` nor a region strobe is asserted; the reply
  comparisons are what the wire shows. Exact cardinality applies to the list of replies
  handed to `judge`: the serial reader takes 30 bytes and drains between exchanges, so it
  does not establish that no surplus bytes appeared on the wire.
- On the byte bench the same table passes (24/24).

The retained run is the fresh run after the runner change; two earlier runs of the
same RTL through the same gate also passed 24/24 each. The retained run recorded
`build/m2_board.bit` sha256 `c290a7d1269f84bae6a5af2b2320f36771dfb8bdab73cac11f354e6117be2995`
and manifest sha256
`6986fcbf7145bf1a92032c9b48834b8e01cc35f6323814ff61ce684235f5649f`).

## What the run shows, and what it does not

Shown on the programmed device (a recorded board smoke test):

- the M2 machine executes 14 of its 18 command codes, including every command class of
  the frozen sequence, and returns the same values as the Amaranth simulation of the
  same RTL on the same boot image;
- CAR and CDR are distinguished (CAR of CONS(7, NIL) is 7, CDR is NIL), CDR's symbol
  path is witnessed (CDR(NIL) = `0x10003`), `din` is witnessed non-zero (PUSH and
  READ_STACK), and a refusal preserves a non-NIL `q`;
- the frame layer refuses a corrupt checksum and an aliasing unknown command, matching
  the full idle snapshot, with no delayed side effect;
- the values that exist only in the boot image's block RAM — heap row 0 (`0x40004004E`),
  symbol record 1 (`0x2001001`), name 1 and name 22 — are read back through the machine.
  That is a readback of those values on the programmed device, not a verification of the
  whole image and not an attribution of the 14 block RAM primitives.

Not shown, and not claimed:

- the test plan's Level 3 is not fully exercised: no interactive terminal (reader,
  evaluator, printer), no printer or reader; the panel banner and CONTRACT row refer to
  this recorded smoke test, which the portable panel gate does not reproduce;
- the bitstream is loaded into SRAM (volatile); the SPI flash is not written. A power
  cycle returns the board to the design in flash;
- the board run needs the bench and its three jumper wires; `tools/m2_hw.py --plan` and
  `--sim` are its portable forms.
