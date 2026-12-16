# Review: pull request #8, the M2 machine on the Colorlight 5A-75B

You reviewed the M2 specification and its simulation milestone through eleven rounds
(advice_m2-rereview11 is attached as the last one for the house style). This is a new
branch, `feat/m2-hardware`, PR #8 against `main` (9419f0b). Delta attached; the files are
passed as context.

## What it claims

- `src/lisp15/uart.py`, `wire.py`, `board.py`: the M2 machine behind a 21-byte request /
  30-byte reply protocol on a 115200 8N1 UART, pins P6 (25 MHz clk), P11 (uart_tx), M13
  (uart_rx, pull-up); power-on reset counter releases after 15 cycles (hp = 207); IDENT
  command 0xFE answers without touching the machine.
- `tools/synth_board.py`: yosys synth_ecp5 + nextpnr-ecp5 with the lpf (never
  --lpf-allow-unconstrained), ecppack, manifest of pins/fmax/utilization/digests; refuses
  an lpf that places no pin or omits a port.
- `tools/m2_hw.py`: the hardware gate. --plan re-derives the frozen 16-command table from
  the Amaranth simulation (m2_run.Machine on the boot image) and refuses drift; --sim runs
  the gate on the byte bench (M2ByteTop); board mode checks bitstream sha256 + manifest
  pins, IDENT, the 16 replies on every field, and two negative controls (bad checksum ->
  status 1, unknown command -> status 2, neither changes machine state); JSON verdict.
- `tools/gate_echo.sh` + `tools/tb_echo.v`: Verilator simulation of the emitted echo
  Verilog with both lines driven/decoded bit by bit.
- Tests: 6 in tests/test_m2_board.py. Docs: docs/m2/M2-HARDWARE.md, m2-spec status
  -> implemented, M2 panel regenerated, README/CONTRACT/NOTES.

## Measured on this tip (deb2238), from an empty build/

    panels: 8 reproduce HEAD; 29 of 29 sweep claims fail when broken
    pytest -q: 89 passed
    tools/test_inventory.py: 89
    sh tools/gate_sim.sh: GATE SIM OK
    sh tools/gate_echo.sh: GATE ECHO OK
    tools/check_m1_frozen.py: identical to 25b2c6f
    tools/m2_spec.py --check: clean
    tools/check_figure_contract.py: complete
    tools/m2_fixtures.py: 51 fixtures (29 result, 22 refusal)

    tools/synth_board.py --top board: TRELLIS_COMB 1734, TRELLIS_FF 624, DP16KD 14,
        fmax 58.02 MHz at 25 MHz; bitstream sha256
        b05c95261c2568499e4f7ba3f12bf05adc942258753be32d6023133d4b5559e2
    openFPGALoader -b colorlight --cable-index 1 --freq 100000 build/m2_board.bit
    tools/m2_hw.py --port /dev/ttyUSB1 --bitstream build/m2_board.bit: 19/19 checks
        (three runs today, each after a re-flash; 2.5 s each)

## What I want from you

Review as before: every claim must be no stronger than what the checks establish; defects
in the RTL, the protocol, the gate, the tests or the docs; what must change before this
merges to main. Is PR #8 mergeable as it stands, or what blocks it?
